"""Custom detection rules API (#136)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy.orm import Session

from backend.app.auth.dependencies import AUTH_RESPONSES, require_permission
from backend.app.auth.roles import Permission
from backend.app.database import get_db
from backend.app.rules.models import DetectionRule
from backend.app.rules.store import RuleAlreadyExistsError, RuleNotFoundError, RuleStore

router = APIRouter(
    prefix="/rules",
    tags=["rules"],
    dependencies=[Depends(require_permission(Permission.READ))],
    responses=AUTH_RESPONSES,
)
MANAGE = [Depends(require_permission(Permission.RULE_MANAGE))]


class RuleCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    description: str
    regex: str
    keywords: list[str] = Field(default_factory=list)
    entropy: float | None = None
    enabled: bool = True


class RuleUpdateRequest(BaseModel):
    """Fields to change; omitted ones keep their value. The id is fixed."""

    model_config = ConfigDict(extra="forbid")

    description: str | None = None
    regex: str | None = None
    keywords: list[str] | None = None
    entropy: float | None = None
    enabled: bool | None = None


class RuleListResponse(BaseModel):
    items: list[DetectionRule]


def get_rule_store(db: Session = Depends(get_db)) -> RuleStore:
    return RuleStore(db)


def _validated(values: dict) -> DetectionRule:
    try:
        return DetectionRule.model_validate(values)
    except ValidationError as exc:
        raise HTTPException(
            status_code=422,
            detail=[
                {"type": error["type"], "loc": ["body", *error["loc"]], "msg": error["msg"]}
                for error in exc.errors(include_url=False, include_input=False)
            ],
        ) from None


@router.get("", response_model=RuleListResponse)
def list_rules(store: RuleStore = Depends(get_rule_store)) -> RuleListResponse:
    return RuleListResponse(items=store.list())


@router.post(
    "",
    response_model=DetectionRule,
    status_code=status.HTTP_201_CREATED,
    dependencies=MANAGE,
    responses={409: {"description": "A rule with this id exists"}},
)
def create_rule(
    payload: RuleCreateRequest,
    request: Request,
    response: Response,
    store: RuleStore = Depends(get_rule_store),
) -> DetectionRule:
    """Add a rule. It runs in every scan started from now on, next to Gitleaks' own."""
    rule = _validated(payload.model_dump())
    try:
        created = store.add(rule)
    except RuleAlreadyExistsError:
        raise HTTPException(status_code=409, detail="A rule with this id exists") from None
    response.headers["Location"] = str(request.url_for("get_rule", rule_id=created.id))
    return created


@router.get("/{rule_id}", response_model=DetectionRule)
def get_rule(rule_id: str, store: RuleStore = Depends(get_rule_store)) -> DetectionRule:
    rule = store.get(rule_id)
    if rule is None:
        raise HTTPException(status_code=404, detail="Rule not found")
    return rule


@router.patch(
    "/{rule_id}",
    response_model=DetectionRule,
    dependencies=MANAGE,
    responses={404: {"description": "Rule not found"}},
)
def update_rule(
    rule_id: str,
    changes: RuleUpdateRequest,
    store: RuleStore = Depends(get_rule_store),
) -> DetectionRule:
    current = store.get(rule_id)
    if current is None:
        raise HTTPException(status_code=404, detail="Rule not found")
    update = changes.model_dump(exclude_unset=True)
    # Only entropy may be cleared with null; other nulls mean "unchanged".
    update = {k: v for k, v in update.items() if v is not None or k == "entropy"}
    rule = _validated({**current.model_dump(exclude={"created_at", "updated_at"}), **update})
    try:
        return store.update(rule)
    except RuleNotFoundError:
        raise HTTPException(status_code=404, detail="Rule not found") from None


@router.delete(
    "/{rule_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=MANAGE,
    responses={404: {"description": "Rule not found"}},
)
def delete_rule(rule_id: str, store: RuleStore = Depends(get_rule_store)) -> Response:
    """Remove a rule. Findings it already produced are kept."""
    try:
        store.delete(rule_id)
    except RuleNotFoundError:
        raise HTTPException(status_code=404, detail="Rule not found") from None
    return Response(status_code=status.HTTP_204_NO_CONTENT)
