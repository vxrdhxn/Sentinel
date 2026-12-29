from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import ValidationError
from sqlalchemy.orm import Session

from backend.app.api.v1.schemas.target import TargetListResponse, TargetUpdateRequest
from backend.app.auth.dependencies import AUTH_RESPONSES, get_workspace_db, require_permission
from backend.app.auth.roles import Permission, permissions_for
from backend.app.config import settings
from backend.app.models.user import User
from backend.app.scans.remote import RemoteRepositoryPolicy, UnsafeRepositoryURLError
from backend.app.targets.models import RepositoryTarget
from backend.app.targets.postgres_store import PostgresTargetStore
from backend.app.targets.store import (
    TargetAlreadyExistsError,
    TargetInUseError,
    TargetNotFoundError,
    TargetStore,
)

router = APIRouter(
    prefix="/targets",
    tags=["targets"],
    dependencies=[Depends(require_permission(Permission.READ))],
    responses=AUTH_RESPONSES,
)


def get_target_store(db: Session = Depends(get_workspace_db)) -> TargetStore:
    return PostgresTargetStore(db)


def get_remote_policy() -> RemoteRepositoryPolicy:
    """Rules for remote repository URLs, from settings (#101)."""
    return RemoteRepositoryPolicy.from_settings()


def _check_remote_url(target: RepositoryTarget, policy: RemoteRepositoryPolicy, user: User) -> None:
    uses_server = target.is_kubernetes or target.is_aws or target.is_local
    if uses_server and Permission.SERVER_USE not in permissions_for(user):
        # These would be read with the server's own access, which is not this user's.
        raise HTTPException(
            status_code=422,
            detail=[
                {
                    "type": "value_error",
                    "loc": ["body", "url"],
                    "msg": "Use the https:// address of a repository; clusters, cloud accounts "
                    "and folders on this server are not available to your account",
                }
            ],
        )
    if target.is_kubernetes:
        if not settings.kubernetes_enabled:
            raise HTTPException(
                status_code=422,
                detail="Kubernetes targets are turned off; set KUBERNETES_ENABLED=true",
            )
        return
    if target.is_aws:
        if not settings.aws_enabled:
            raise HTTPException(
                status_code=422, detail="AWS targets are turned off; set AWS_ENABLED=true"
            )
        return
    if target.is_local:
        return
    try:
        policy.check(target.url)
    except UnsafeRepositoryURLError as exc:
        # Same shape as request validation errors, so clients show it on the url field.
        raise HTTPException(
            status_code=422,
            detail=[{"type": "value_error", "loc": ["body", "url"], "msg": str(exc)}],
        ) from None


@router.post(
    "",
    response_model=RepositoryTarget,
    status_code=status.HTTP_201_CREATED,
)
def register_target(
    target: RepositoryTarget,
    request: Request,
    response: Response,
    store: TargetStore = Depends(get_target_store),
    policy: RemoteRepositoryPolicy = Depends(get_remote_policy),
    user: User = Depends(require_permission(Permission.TARGET_MANAGE)),
) -> RepositoryTarget:
    _check_remote_url(target, policy, user)
    try:
        store.add(target)
    except TargetAlreadyExistsError:
        raise HTTPException(status_code=409, detail="Target already exists") from None
    response.headers["Location"] = str(request.url_for("get_target", target_id=target.id))
    return target


@router.get("", response_model=TargetListResponse)
def list_targets(store: TargetStore = Depends(get_target_store)) -> TargetListResponse:
    return TargetListResponse(items=store.list())


@router.get("/{target_id}", response_model=RepositoryTarget)
def get_target(
    target_id: str,
    store: TargetStore = Depends(get_target_store),
) -> RepositoryTarget:
    target = store.get(target_id)
    if target is None:
        raise HTTPException(status_code=404, detail="Target not found")
    return target


@router.patch(
    "/{target_id}",
    response_model=RepositoryTarget,
    responses={404: {"description": "Target not found"}},
)
def update_target(
    target_id: str,
    changes: TargetUpdateRequest,
    store: TargetStore = Depends(get_target_store),
    policy: RemoteRepositoryPolicy = Depends(get_remote_policy),
    user: User = Depends(require_permission(Permission.TARGET_MANAGE)),
) -> RepositoryTarget:
    """Change a target's provider, URL or default branch.

    Scans that have already started keep the old values.
    """
    current = store.get(target_id)
    if current is None:
        raise HTTPException(status_code=404, detail="Target not found")
    try:
        updated = changes.apply_to(current)
    except ValidationError as exc:
        raise HTTPException(
            status_code=422,
            detail=[
                {"type": error["type"], "loc": ["body", *error["loc"]], "msg": error["msg"]}
                for error in exc.errors(include_url=False, include_input=False)
            ],
        ) from None
    _check_remote_url(updated, policy, user)
    try:
        store.update(updated)
    except TargetNotFoundError:
        raise HTTPException(status_code=404, detail="Target not found") from None
    return updated


@router.delete(
    "/{target_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_permission(Permission.TARGET_MANAGE))],
    responses={
        404: {"description": "Target not found"},
        409: {"description": "A scan of the target is pending or running"},
    },
)
def delete_target(
    target_id: str,
    store: TargetStore = Depends(get_target_store),
) -> Response:
    """Delete a target and its scan history. Its findings are kept, detached from it."""
    try:
        store.delete(target_id)
    except TargetNotFoundError:
        raise HTTPException(status_code=404, detail="Target not found") from None
    except TargetInUseError:
        raise HTTPException(
            status_code=409,
            detail="Target has a pending or running scan; cancel it or wait for it to finish",
        ) from None
    return Response(status_code=status.HTTP_204_NO_CONTENT)
