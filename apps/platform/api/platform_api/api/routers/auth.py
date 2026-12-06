"""How the web app signs people in, and who is signed in (ADR-0029)."""

from dataclasses import asdict

from fastapi import APIRouter

from platform_api.api.auth import AuthenticatorDep, CallerDep
from platform_api.api.deps import UNAUTHENTICATED
from platform_api.api.schemas import AuthConfigOut, CognitoAuthConfig, DevAuthConfig, DisabledAuthConfig, MeOut
from platform_api.services.auth import CognitoPublicConfig, DevPublicConfig

router = APIRouter()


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


@router.get("/me", operation_id="getMe", responses=UNAUTHENTICATED)
def me(caller: CallerDep) -> MeOut:
    return MeOut.model_validate(caller)
