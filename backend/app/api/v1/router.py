from fastapi import APIRouter

from backend.app.api.v1.api_keys import router as api_keys_router
from backend.app.api.v1.auth import router as auth_router
from backend.app.api.v1.aws import router as aws_router
from backend.app.api.v1.findings import router as findings_router
from backend.app.api.v1.governance import router as governance_router
from backend.app.api.v1.integrations import router as integrations_router
from backend.app.api.v1.invites import public_router as public_invites_router
from backend.app.api.v1.invites import router as invites_router
from backend.app.api.v1.kubernetes import router as kubernetes_router
from backend.app.api.v1.plugins import router as plugins_router
from backend.app.api.v1.rules import router as rules_router
from backend.app.api.v1.scans import router as scans_router
from backend.app.api.v1.server_settings import router as server_settings_router
from backend.app.api.v1.targets import router as targets_router
from backend.app.api.v1.users import router as users_router
from backend.app.api.v1.webhooks import router as webhooks_router

router = APIRouter()


@router.get("/version")
def get_version() -> dict[str, str]:
    return {"api_version": "v1"}


router.include_router(api_keys_router)
router.include_router(auth_router)
router.include_router(findings_router)
router.include_router(governance_router)
router.include_router(integrations_router)
router.include_router(invites_router)
router.include_router(public_invites_router)
router.include_router(kubernetes_router)
router.include_router(aws_router)
router.include_router(plugins_router)
router.include_router(rules_router)
router.include_router(scans_router)
router.include_router(server_settings_router)
router.include_router(targets_router)
router.include_router(users_router)
router.include_router(webhooks_router)
