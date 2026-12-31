import logging

from fastapi import FastAPI, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from duplex.core import db

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI()


@app.get("/ping")
def ping():
    return {"message": "pong!"}


@app.get("/health/db")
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
