from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from backend.app.api.v1.schemas.target import TargetListResponse
from backend.app.targets.models import RepositoryTarget
from backend.app.targets.store import InMemoryTargetStore, TargetAlreadyExistsError, TargetStore

router = APIRouter(prefix="/targets", tags=["targets"])

_target_store = InMemoryTargetStore()


def get_target_store() -> TargetStore:
    return _target_store


@router.post("", response_model=RepositoryTarget, status_code=status.HTTP_201_CREATED)
def register_target(
    target: RepositoryTarget,
    request: Request,
    response: Response,
    store: TargetStore = Depends(get_target_store),
) -> RepositoryTarget:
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
