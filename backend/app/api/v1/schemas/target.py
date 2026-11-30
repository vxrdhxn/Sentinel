from __future__ import annotations

from pydantic import BaseModel

from backend.app.targets.models import RepositoryTarget


class TargetListResponse(BaseModel):
    """All registered repository scan targets, ordered by ID."""

    items: list[RepositoryTarget]
