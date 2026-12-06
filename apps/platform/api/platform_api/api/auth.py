"""The authentication dependency (ADR-0026): maps the service's errors to 401, 403 and 503.

Every write route takes ``CallerDep``; reads do not, because all project data is public (ADR-0024).
"""

from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from platform_api.services.auth import (
    Authenticator,
    AuthNotConfiguredError,
    AuthUnavailableError,
    Caller,
    InvalidTokenError,
    MissingTokenError,
    UnverifiedEmailError,
)

# auto_error=False: a missing header is ours to answer (dev mode needs none), not a blanket 403.
_bearer = HTTPBearer(auto_error=False, description="A Cognito access token (ADR-0026).")


def get_authenticator(request: Request) -> Authenticator:
    """The authenticator ``create_app`` chose at start-up; tests override this dependency."""
    authenticator: Authenticator = request.app.state.authenticator
    return authenticator


def require_caller(
    authenticator: Annotated[Authenticator, Depends(get_authenticator)],
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> Caller:
    try:
        return authenticator.authenticate(credentials.credentials if credentials is not None else None)
    except MissingTokenError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, str(exc), headers={"WWW-Authenticate": "Bearer"}) from exc
    except InvalidTokenError as exc:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, str(exc), headers={"WWW-Authenticate": 'Bearer error="invalid_token"'}
        ) from exc
    except UnverifiedEmailError as exc:
        raise HTTPException(status.HTTP_403_FORBIDDEN, str(exc)) from exc
    except (AuthNotConfiguredError, AuthUnavailableError) as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc)) from exc


CallerDep = Annotated[Caller, Depends(require_caller)]
AuthenticatorDep = Annotated[Authenticator, Depends(get_authenticator)]
