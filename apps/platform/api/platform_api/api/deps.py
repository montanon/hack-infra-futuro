"""Session dependencies shared by the routers."""

from typing import Annotated, Any

from fastapi import Depends, Path
from sqlalchemy.orm import Session

from hif_db.service import DatabaseService, get_db, read_session
from hif_db.session import get_session

SessionDep = Annotated[Session, Depends(get_session)]
ReadDep = Annotated[Session, Depends(read_session)]
DbDep = Annotated[DatabaseService, Depends(get_db)]
# Any: FastAPI's own type for OpenAPI response extras.
# A case id as a path parameter: Postgres bigint, so a larger one is a 422, not a 500.
CaseId = Annotated[int, Path(ge=1, le=2**63 - 1)]

UNAUTHENTICATED: dict[int | str, dict[str, Any]] = {
    401: {"description": "No valid Cognito access token"},
    403: {"description": "The account has no verified e-mail"},
    503: {"description": "Authentication is not configured, or Cognito is unreachable"},
}
