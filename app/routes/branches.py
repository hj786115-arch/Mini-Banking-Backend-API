from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.branch import BranchResponse
from app.services import branch_service
from app.config.settings import settings


router = APIRouter(tags=["Branches"])


# ==========================================================
# GET ALL AVAILABLE BRANCHES
# ==========================================================
@router.get(
    "/branches",
    response_model=list[BranchResponse],
)
def get_branches(
    db: Annotated[Session, Depends(get_db)],
):
    """
    Public endpoint for loading bank branches
    during user registration.

    Only branches belonging to the configured
    default tenant are returned.
    """

    return branch_service.get_branches(
        db=db,
        tenant_id=settings.DEFAULT_TENANT_ID,
    )
