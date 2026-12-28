import logging

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.health import router
from app.core.config import settings

logging.basicConfig(level=logging.INFO)
app = FastAPI(title="Hercule")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[str(settings.frontend_url).rstrip("/")],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)
app.include_router(router)

if __name__ == "__main__":
    uvicorn.run(app, host=settings.backend_host, port=settings.backend_port)
