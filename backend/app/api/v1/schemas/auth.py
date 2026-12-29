from typing import Annotated
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, field_validator, model_validator

from backend.app.auth.roles import Role
from backend.app.models.workspace import WORKSPACE_NAME_MAX_LENGTH, WorkspaceKind


def _normalize_email(value: str) -> str:
    value = value.strip().lower()
    if (
        "@" not in value
        or value.startswith("@")
        or value.endswith("@")
        or "." not in value.rsplit("@", 1)[-1]
    ):
        raise ValueError("Invalid email address")
    return value


Email = Annotated[str, Field(min_length=3, max_length=320), AfterValidator(_normalize_email)]
Password = Annotated[str, Field(min_length=8, max_length=128)]


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: Email
    password: Password
    account_type: WorkspaceKind = WorkspaceKind.PERSONAL
    team_name: str | None = Field(default=None, max_length=WORKSPACE_NAME_MAX_LENGTH)
    """Required for a team, and only for a team."""

    @model_validator(mode="after")
    def check_team_name(self) -> "RegisterRequest":
        self.team_name = (self.team_name or "").strip() or None
        if self.account_type is WorkspaceKind.TEAM and self.team_name is None:
            raise ValueError("Enter a name for your team")
        if self.account_type is WorkspaceKind.PERSONAL and self.team_name is not None:
            raise ValueError("Only a team has a team name")
        return self


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=128)
    account_type: WorkspaceKind | None = None
    """The kind of account the person chose. If the account is the other kind, a correct
    password is answered with 409 instead of a token. Omitted: not checked."""

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()


class WorkspaceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    kind: WorkspaceKind
    name: str
    server_access: bool
    """Whether it may scan with the server's own AWS, Kubernetes and folder access."""


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    role: str
    is_active: bool
    is_owner: bool
    """Created the workspace. In a team, the only one who manages people."""
    workspace: WorkspaceResponse


class AuthOptionsResponse(BaseModel):
    """What the sign-in screen may offer. Public: contains no user data."""

    self_registration: bool


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class UserListResponse(BaseModel):
    items: list[UserResponse]


class RoleUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Role


class PasswordChangeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)
