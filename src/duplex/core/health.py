from fastapi import APIRouter

import logging

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from duplex.core import db

router = APIRouter()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@router.get("/ping")
def ping():
    return {"message": "pong!"}


@router.get("/db")
async def health_db(session: db.SessionDep):
    try:
        await session.execute(text("SELECT 1"))
        is_healthy = True
    except (SQLAlchemyError, OSError):
        logger.exception("Database connection failed")
        is_healthy = False

    if is_healthy:
        return {"status": "healthy"}
    else:
        raise HTTPException(status_code=503, detail="Database connection failed")
