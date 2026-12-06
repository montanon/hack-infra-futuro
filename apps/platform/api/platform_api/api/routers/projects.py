"""Projects near a point, one project with its expedientes, comunas and regions, and one expediente's ficha."""

from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Query, status

from hif_db.repositories import Located, ProjectGroup
from platform_api.api.deps import DbDep, SessionDep
from platform_api.api.schemas import (
    ComunaOut,
    ExpedienteFetchOut,
    ExpedienteFichaOut,
    ExpedienteOut,
    ExpedienteRecordOut,
    ExpedienteSummary,
    MapProjectOut,
    MapProjectsOut,
    NearbyProjectOut,
    ProjectOut,
    RegionOut,
)
from platform_api.api.similares_schemas import ExpedientePackOut
from platform_api.services import expedientes, projects, similares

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


@router.get("/map/projects", operation_id="listMapProjects", responses={422: {"description": "A malformed box"}})
def list_map_projects(
    session: SessionDep,
    *,
    west: Annotated[float, Query(ge=-180, le=180)],
    south: Annotated[float, Query(ge=-90, le=90)],
    east: Annotated[float, Query(ge=-180, le=180)],
    north: Annotated[float, Query(ge=-90, le=90)],
    limit: Annotated[int, Query(ge=1, le=projects.MAX_MAP_POINTS)] = projects.MAX_MAP_POINTS,
) -> MapProjectsOut:
    """Projects with a surveyed expediente inside the box (degrees, west < east, south < north), one point
    per project at its newest expediente there, for a map view; ``truncated`` says the limit cut it."""
    try:
        view = projects.in_box(session, west=west, south=south, east=east, north=north, limit=limit)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc
    return MapProjectsOut(
        projects=[
            MapProjectOut(
                id=p.project_id,
                seia_id=p.expediente.seia_id,
                name=p.expediente.name,
                lon=p.lon,
                lat=p.lat,
                instrument=p.expediente.instrument,
                listing_status=p.expediente.listing_status,
                typology_name=p.expediente.typology_name,
                comunas_text=p.expediente.comunas_text,
                filed_on=p.expediente.filed_on,
            )
            for p in view.points
        ],
        truncated=view.truncated,
        offshore=view.offshore,
    )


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
    responses={404: {"description": "No fetch was ever queued for that expediente"}},
)
def retry_expediente_fetch(seia_id: Annotated[int, Path(ge=1, le=2**63 - 1)], db: DbDep) -> ExpedienteFetchOut:
    """Put a failed or blocked fetch of the expediente's document index back in the queue."""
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
