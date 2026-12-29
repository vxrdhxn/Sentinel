"""AWS connections: which profiles the server has, and whether a target's one works.

Only for admins of the workspace that may use the server's own access (``server:use``).
Profile names, the account ID and the caller's ARN are
returned; credentials never are.
"""

from __future__ import annotations

import logging
from collections.abc import Callable

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from backend.app.api.v1.targets import get_target_store
from backend.app.auth.dependencies import AUTH_RESPONSES, require_permission
from backend.app.auth.roles import Permission
from backend.app.aws.location import AwsLocation, parse_aws_url
from backend.app.aws.reader import (
    AwsAccessDenied,
    AwsConnectionError,
    AwsReader,
    BotoAwsReader,
)
from backend.app.config import settings
from backend.app.targets.store import TargetStore

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/aws",
    tags=["aws"],
    dependencies=[
        Depends(require_permission(Permission.TARGET_MANAGE)),
        Depends(require_permission(Permission.SERVER_USE)),
    ],
    responses=AUTH_RESPONSES,
)


class AwsProfilesResponse(BaseModel):
    enabled: bool
    profiles: list[str]


class AwsServiceAccess(BaseModel):
    name: str
    ok: bool
    """Whether the credentials may read it; a scan skips what they may not."""


class AwsCheckResponse(BaseModel):
    ok: bool
    account: str | None = None
    arn: str | None = None
    regions: list[str] = []
    bucket_count: int = 0
    services: list[AwsServiceAccess] = []
    error: str | None = None


def get_aws_reader_factory() -> Callable[[AwsLocation], AwsReader]:
    return BotoAwsReader


@router.get("/profiles", response_model=AwsProfilesResponse)
def list_profiles() -> AwsProfilesResponse:
    """Profile names in the server's AWS configuration, to build ``aws://<profile>`` URLs."""
    if not settings.aws_enabled:
        return AwsProfilesResponse(enabled=False, profiles=[])
    import boto3
    from botocore.exceptions import BotoCoreError

    try:
        profiles = sorted(boto3.Session().available_profiles)
    except BotoCoreError as exc:
        logger.warning("Reading the AWS configuration failed (%s)", type(exc).__name__)
        profiles = []
    return AwsProfilesResponse(enabled=True, profiles=profiles)


@router.post(
    "/targets/{target_id}/check",
    response_model=AwsCheckResponse,
    responses={404: {"description": "Not an AWS target"}, 409: {"description": "Off"}},
)
def check_aws_connection(
    target_id: str,
    targets: TargetStore = Depends(get_target_store),
    reader_factory: Callable[[AwsLocation], AwsReader] = Depends(get_aws_reader_factory),
) -> AwsCheckResponse:
    """Sign in to the target's account and say what a scan could read. Changes nothing."""
    if not settings.aws_enabled:
        raise HTTPException(
            status_code=409, detail="AWS targets are turned off; set AWS_ENABLED=true"
        )
    target = targets.get(target_id)
    if target is None or not target.is_aws:
        raise HTTPException(status_code=404, detail="AWS target not found")
    try:
        reader = reader_factory(parse_aws_url(target.url))
        identity = reader.identity()
        regions = reader.regions()
        services = [_access("IAM", lambda: next(iter(reader.access_keys()), None))]
        services += [
            _access(
                f"Secrets Manager ({region})",
                lambda region=region: next(iter(reader.secrets(region)), None),
            )
            for region in regions
        ]
        buckets: list[str] = []
        services.append(_access("S3", lambda: buckets.extend(reader.buckets())))
    except AwsConnectionError as exc:
        return AwsCheckResponse(ok=False, error=str(exc))
    return AwsCheckResponse(
        ok=True,
        account=identity.account,
        arn=identity.arn,
        regions=list(regions),
        bucket_count=len(buckets),
        services=services,
    )


def _access(name: str, read: Callable[[], object]) -> AwsServiceAccess:
    try:
        read()
    except AwsAccessDenied:
        return AwsServiceAccess(name=name, ok=False)
    return AwsServiceAccess(name=name, ok=True)
