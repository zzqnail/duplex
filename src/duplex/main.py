import logging

from fastapi import FastAPI

from duplex.core.health import router as health_router

logging.basicConfig(level=logging.INFO)

app = FastAPI()
app.include_router(health_router, prefix="/health", tags=["health"])
