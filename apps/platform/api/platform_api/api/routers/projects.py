"""Projects near a point, one project with its expedientes, comunas and regions, and one expediente's ficha."""

from dataclasses import asdict
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Path, Query, Request, Response, status
from pydantic import BaseModel, Field, field_validator

from hif_db.repositories import Located, ProjectGroup
from platform_api.api.auth import CallerDep
from platform_api.api.deps import UNAUTHENTICATED, DbDep, SessionDep
from platform_api.api.schemas import (
    ComunaOut,
    ExpedienteFetchOut,
    ExpedienteFichaOut,
    ExpedienteOut,
    ExpedienteRecordOut,
    ExpedienteSummary,
    MapProjectsOut,
    NearbyProjectOut,
    ProjectOut,
    RegionOut,
)
from platform_api.api.similares_schemas import ExpedientePackOut
from platform_api.services import auth, expedientes, map_cache, projects, registration, similares
from platform_api.services.seia_fsm_gen import State

router = APIRouter()


@router.get("/projects", operation_id="listProjectsNear")
def list_projects_near(
    session: SessionDep,
    lat: Annotated[float, Query(ge=-90, le=90)],
    lon: Annotated[float, Query(ge=-180, le=180)],
    radius_m: Annotated[float, Query(gt=0, le=projects.MAX_RADIUS_M)] = 10_000,
    limit: Annotated[int, Query(ge=1, le=projects.MAX_PAGE)] = 50,
) -> list[NearbyProjectOut]:
    """Projects with a surveyed expediente within ``radius_m`` metres of the point, nearest first.
    Placeholder and missing locations are never included."""
    found = projects.near(session, lon=lon, lat=lat, radius_m=radius_m, limit=limit)
    return [
        NearbyProjectOut(
            id=n.project.id,
            name=n.project.name,
            distance_m=n.distance_m,
            lon=n.lon,
            lat=n.lat,
            expediente=ExpedienteSummary.model_validate(n.expediente),
        )
        for n in found
    ]


@router.get(
    "/map/projects",
    operation_id="listMapProjects",
    response_model=MapProjectsOut,
    responses={
        304: {"description": "The If-None-Match ETag is still current"},
        422: {"description": "A malformed box"},
    },
)
def list_map_projects(
    session: SessionDep,
    request: Request,
    *,
    west: Annotated[float, Query(ge=-180, le=180)],
    south: Annotated[float, Query(ge=-90, le=90)],
    east: Annotated[float, Query(ge=-180, le=180)],
    north: Annotated[float, Query(ge=-90, le=90)],
    limit: Annotated[int, Query(ge=1, le=projects.MAX_MAP_POINTS)] = projects.MAX_MAP_POINTS,
) -> Response:
    """Projects with a surveyed expediente inside the box (degrees, west < east, south < north), one point
    per project at its newest expediente there, for a map view; ``truncated`` says the limit cut it.
    Coordinates carry 5 decimals. The answer is cached until the inventory changes and carries an ETag: send
    it back as ``If-None-Match`` for a 304."""
    version = projects.inventory_version(session)
    headers = {"Cache-Control": "no-cache", "Vary": "Accept-Encoding"}
    etag = map_cache.etag_for(version, west=west, south=south, east=east, north=north, limit=limit)
    if etag in _etags(request.headers.get("if-none-match")):
        return Response(status_code=status.HTTP_304_NOT_MODIFIED, headers={**headers, "ETag": etag})
    try:
        answer = map_cache.get(session, west=west, south=south, east=east, north=north, limit=limit, version=version)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc
    headers["ETag"] = answer.etag
    if "gzip" in request.headers.get("accept-encoding", ""):
        # Already encoded: the GZip middleware leaves a response with a Content-Encoding alone.
        return Response(
            map_cache.gzipped(answer), media_type="application/json", headers={**headers, "Content-Encoding": "gzip"}
        )
    return Response(answer.body, media_type="application/json", headers=headers)


def _etags(header: str | None) -> set[str]:
    return {t.strip().removeprefix("W/") for t in header.split(",")} if header else set()


@router.get(
    "/expedientes/{seia_id}",
    operation_id="getExpediente",
    responses={404: {"description": "No expediente carries that e-SEIA id"}},
)
def get_expediente(
    seia_id: Annotated[int, Path(ge=1, le=2**63 - 1)], session: SessionDep, db: DbDep
) -> ExpedienteFichaOut:
    """One expediente for the ficha: its listing data, and its document pack when mined."""
    try:
        found = expedientes.ficha(session, seia_id)
    except expedientes.ExpedienteNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    fetch = expedientes.fetch_state(db, found, seia_id)
    return ExpedienteFichaOut(
        expediente=_expediente_out(found.located),
        pack=(
            ExpedientePackOut.model_validate(similares.expediente_payload(found.pack))
            if found.pack is not None
            else None
        ),
        records=[ExpedienteRecordOut(date=r.date, kind=r.kind, title=r.title, url=r.url) for r in found.records],
        fetch=ExpedienteFetchOut.model_validate(asdict(fetch)) if fetch is not None else None,
    )


@router.post(
    "/expedientes/{seia_id}/fetch",
    operation_id="retryExpedienteFetch",
    responses={**UNAUTHENTICATED, 404: {"description": "No fetch was ever queued for that expediente"}},
)
def retry_expediente_fetch(
    seia_id: Annotated[int, Path(ge=1, le=2**63 - 1)], db: DbDep, _caller: CallerDep
) -> ExpedienteFetchOut:
    """Put a failed or blocked fetch of the expediente's document index back in the queue. Needs a signed-in
    caller: the map is public, re-queuing fetches of the SEIA is not."""
    fetch = expedientes.retry_fetch(db, seia_id)
    if fetch is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"no fetch for expediente {seia_id}")
    return ExpedienteFetchOut.model_validate(asdict(fetch))


@router.get("/projects/{project_id}", operation_id="getProject", responses={404: {"description": "No such project"}})
def get_project(project_id: Annotated[int, Path(ge=1, le=2**63 - 1)], session: SessionDep) -> ProjectOut:
    try:
        group = projects.get(session, project_id)
    except projects.ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return _project_out(group)


def _project_out(group: ProjectGroup) -> ProjectOut:
    regions = {region.code: region for _, region in group.comunas}
    return ProjectOut(
        id=group.project.id,
        name=group.project.name,
        expedientes=[_expediente_out(located) for located in group.expedientes],
        comunas=[ComunaOut.model_validate(comuna) for comuna, _ in group.comunas],
        regions=[RegionOut.model_validate(regions[code]) for code in sorted(regions)],
    )


def _expediente_out(located: Located) -> ExpedienteOut:
    e = located.expediente
    lon, lat = located.lon_lat if located.lon_lat is not None else (None, None)
    return ExpedienteOut(
        seia_id=e.seia_id,
        name=e.name,
        instrument=e.instrument,
        listing_status=e.listing_status,
        filed_on=e.filed_on,
        url=e.url,
        titular_name=e.titular_name,
        qualified_on=e.qualified_on,
        investment_usd=e.investment_usd,
        typology_letter=e.typology_letter,
        typology_name=e.typology_name,
        region_label=e.region_label,
        location_quality=e.location_quality,
        lon=lon,
        lat=lat,
    )


class ProjectRegistrationIn(BaseModel):
    name: str = Field(min_length=1, max_length=300, description="The project's name, as the titular gives it.")
    instrument: Literal["DIA", "EIA"] = Field(description="The instrument the titular will file.")
    idempotency_key: str = Field(
        min_length=1, max_length=200, description="A retry with the same key returns the same project."
    )

    @field_validator("name")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("el nombre no puede estar vacío")
        return value.strip()


class ProjectRegistrationOut(BaseModel):
    project_id: int
    expediente_id: int
    case_id: int
    name: str
    instrument: str = Field(description="DIA or EIA, as registered (a retry returns the first registration's).")
    state: State = Field(description="The case's kernel state: IDEA, until the titular moves it.")


@router.post(
    "/projects",
    operation_id="registerProject",
    status_code=status.HTTP_201_CREATED,
    responses={**UNAUTHENTICATED, 403: {"description": "Only the titular (or a dev session) registers a project"}},
)
def register_project(payload: ProjectRegistrationIn, db: DbDep, caller: CallerDep) -> ProjectRegistrationOut:
    """Register a project on the platform (HIF-40): a live case at the kernel's start, IDEA. The titular then
    moves it only through kernel steps (``assess_listed``, then ``file_dia`` or ``file_eia``) and uploads the
    DIA or EIA to the case. A retry with the same key returns the same project."""
    if not auth.may_act_as(caller, "titular"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo el titular (grupo «titular») puede registrar un proyecto.",
        )
    with db.transaction() as session:
        made = registration.register(
            session,
            name=payload.name,
            instrument=payload.instrument,
            idempotency_key=payload.idempotency_key,
            caller_sub=caller.sub,
        )
        return ProjectRegistrationOut(
            project_id=made.project.id,
            expediente_id=made.expediente.id,
            case_id=made.case.id,
            name=made.project.name,
            instrument=made.expediente.instrument or payload.instrument,
            state=State(made.case.state),
        )
