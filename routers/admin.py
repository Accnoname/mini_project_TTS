from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException
from pymongo.errors import PyMongoError
from sqlalchemy.exc import SQLAlchemyError
from models.user_models import User
from routers.user import require_permission
from services.sync import SyncBusy, run_sync

router = APIRouter(prefix="/admin", tags=["sync"])


@router.post("/sync")
def manual_sync(_admin: Annotated[User, Depends(require_permission("sync.run"))]):
    try:
        return run_sync()
    except SyncBusy:
        raise HTTPException(409, "Another sync is already running") from None
    except (PyMongoError, SQLAlchemyError):
        raise HTTPException(503, "Sync failed; inspect sync_logs and worker logs") from None
