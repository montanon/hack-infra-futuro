"""HTTP routes. Thin: parse, call a service, map errors. No queries here."""

from dataclasses import asdict
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from hif_db.health import database_ok
from hif_db.repositories import Located, ProjectGroup
from hif_db.service import DatabaseService, get_db, read_session
from hif_db.session import get_session
from platform_api.api.auth import AuthenticatorDep, CallerDep
from platform_api.api.schemas import (
    AuthConfigOut,
    CaseEventIn,
    CaseEventOut,
    CaseOut,
    CognitoAuthConfig,
    ComunaOut,
    DevAuthConfig,
    DisabledAuthConfig,
    EnabledEventOut,
    ExpedienteOut,
    ExpedienteSummary,
    Health,
    ItemCreate,
    ItemOut,
    MapProjectOut,
    MapProjectsOut,
    MeOut,
    NearbyProjectOut,
    ProjectOut,
    RegionOut,
    StepRejectedOut,
)
from platform_api.services import cases, items, projects
from platform_api.services.auth import CognitoPublicConfig, DevPublicConfig
from platform_api.services.seia_fsm_gen import Actor, State

router = APIRouter()
SessionDep = Annotated[Session, Depends(get_session)]
ReadDep = Annotated[Session, Depends(read_session)]
DbDep = Annotated[DatabaseService, Depends(get_db)]
# Any: FastAPI's own type for OpenAPI response extras.
_UNAUTHENTICATED: dict[int | str, dict[str, Any]] = {
    401: {"description": "No valid Cognito access token"},
    403: {"description": "The account has no verified e-mail"},
    503: {"description": "Authentication is not configured, or Cognito is unreachable"},
}


@router.get("/auth/config", operation_id="getAuthConfig")
def auth_config(authenticator: AuthenticatorDep) -> AuthConfigOut:
    """How the web app signs people in: Cognito's managed login, the dev user, or not at all."""
    match authenticator.public_config():
        case CognitoPublicConfig() as c:
            return CognitoAuthConfig.model_validate(asdict(c))
        case DevPublicConfig() as c:
            return DevAuthConfig.model_validate(asdict(c))
        case _:
            return DisabledAuthConfig(mode="disabled")


@router.get("/me", operation_id="getMe", responses=_UNAUTHENTICATED)
def me(caller: CallerDep) -> MeOut:
    return MeOut.model_validate(caller)


@router.get("/health", operation_id="getHealth", responses={503: {"description": "The database is unreachable"}})
def health(session: SessionDep) -> Health:
    if not database_ok(session):
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="database unreachable")
    return Health(status="ok", database="ok")


@router.get("/items", operation_id="listItems")
def list_items(session: SessionDep, limit: Annotated[int, Query(ge=1, le=100)] = 20) -> list[ItemOut]:
    return [ItemOut.model_validate(i) for i in items.list_items(session, limit)]


@router.post("/items", status_code=status.HTTP_201_CREATED, operation_id="createItem", responses=_UNAUTHENTICATED)
def create_item(payload: ItemCreate, session: SessionDep, _caller: CallerDep) -> ItemOut:
    try:
        item = items.create_item(session, payload.name)
    except items.InvalidItemError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc
    return ItemOut.model_validate(item)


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


def _case_out(session: Session, case_id: int, actor: Actor | None) -> CaseOut:
    case = cases.get_case(session, case_id)
    state = State(case.state)
    enabled = cases.enabled_events(state, actor, case.facts) if actor is not None else []
    return CaseOut(
        id=case.id,
        state=state,
        version=case.version,
        facts=case.facts,
        kernel_sha256=case.kernel_sha256,
        history=[CaseEventOut.model_validate(e) for e in cases.history(session, case_id)],
        enabled=[EnabledEventOut.model_validate(e) for e in enabled],
    )


def _conflict(reason: str, legal_source: str | None = None) -> JSONResponse:
    body = StepRejectedOut(reason=reason, legal_source=legal_source)
    return JSONResponse(status_code=status.HTTP_409_CONFLICT, content=body.model_dump())


@router.get("/cases/{case_id}", operation_id="getCase", responses={404: {"description": "No such case"}})
def get_case(case_id: int, session: ReadDep, actor: Actor | None = None) -> CaseOut:
    """The case's state, its history, and the events ``actor`` may fire now (for the role switcher)."""
    try:
        return _case_out(session, case_id, actor)
    except cases.CaseNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post(
    "/cases/{case_id}/events",
    operation_id="applyCaseEvent",
    response_model=CaseOut,  # the 409 body is StepRejectedOut, returned as a JSONResponse
    responses={
        **_UNAUTHENTICATED,
        404: {"description": "No such case"},
        409: {
            "model": StepRejectedOut,
            "description": "The kernel rejects the step, the case changed, or the key was used for another step",
        },
    },
)
def apply_case_event(case_id: int, payload: CaseEventIn, db: DbDep, caller: CallerDep) -> CaseOut | JSONResponse:
    """Take one kernel step on the case; a retry with the same idempotency key returns the first
    outcome. A system-only actor (the clock) fails validation (422)."""
    try:
        with db.transaction() as session:
            cases.apply_event(
                session,
                case_id,
                payload.event,
                payload.actor,
                idempotency_key=payload.idempotency_key,
                facts=payload.facts,
                triggered_by=caller.sub,
            )
            return _case_out(session, case_id, payload.actor)
    except cases.CaseNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except cases.StepRejectedError as exc:
        return _conflict(exc.rejection.reason, exc.rejection.legal_source)
    except (cases.StaleCaseError, cases.IdempotencyKeyReusedError) as exc:
        return _conflict(str(exc))
