from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from backend.app.targets.models import RepositoryProvider, RepositoryTarget


class TargetListResponse(BaseModel):
    """All registered repository scan targets, ordered by ID."""

    items: list[RepositoryTarget]


class TargetUpdateRequest(BaseModel):
    """Fields of a target that can change. Omitted fields keep their value; the ID is fixed."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    provider: RepositoryProvider | None = None
    url: str | None = None
    default_branch: str | None = None

    def apply_to(self, target: RepositoryTarget) -> RepositoryTarget:
        """The updated target, validated like a new registration (raises ``ValidationError``)."""
        changes = self.model_dump(exclude_unset=True)
        if changes.get("provider") is None:
            changes.pop("provider", None)
        if changes.get("url") is None:
            changes.pop("url", None)
        # An explicit null clears the default branch.
        return RepositoryTarget.model_validate({**target.model_dump(), **changes})
