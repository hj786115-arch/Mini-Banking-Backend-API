from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr


# ==========================================================
# 1. ADMIN USER RESPONSE
# ==========================================================
class AdminUserResponse(BaseModel):
    id: int
    name: str
    email: str
    role: Literal["user", "admin"]
    is_verified: bool
    tenant_id: int
    branch_id: int | None

    model_config = ConfigDict(from_attributes=True)


# ==========================================================
# 2. ADMIN ROLE CHANGE REQUEST
# ==========================================================
class AdminRoleChangeRequest(BaseModel):
    new_role: Literal["user", "admin"]

    current_password: SecretStr = Field(
        ...,
        min_length=1,
    )


# ==========================================================
# 3. ADMIN ROLE CHANGE RESPONSE
# ==========================================================
class AdminRoleChangeResponse(BaseModel):
    message: str
    user_id: int
    role: Literal["user", "admin"]


# ==========================================================
# 4. ADMIN AUDIT LOG RESPONSE
# ==========================================================
class AdminAuditLogResponse(BaseModel):
    id: int
    actor_user_id: int
    target_user_id: int | None
    target_account_id: int | None
    target_transaction_id: int | None
    target_branch_id: int | None
    tenant_id: int
    action: str
    old_role: str | None
    new_role: str | None
    old_is_frozen: bool | None
    new_is_frozen: bool | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
