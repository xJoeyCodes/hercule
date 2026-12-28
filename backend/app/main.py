import asyncio
import logging
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.health import router as health
from app.api.investigations import router
from app.core.config import settings
from app.db.database import engine, initialize_database
from app.db.history import History

logging.basicConfig(level=logging.INFO)


def create_app(bind=engine):
    @asynccontextmanager
    async def lifespan(application):
        initialize_database(bind)
        application.state.history = History(bind)
        application.state.history.recover()
        tasks = application.state.tasks = set()
        try:
            yield
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)

    application = FastAPI(title="Hercule", lifespan=lifespan)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=[str(settings.frontend_url).rstrip("/")],
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "Last-Event-ID"],
    )
    application.include_router(health)
    application.include_router(router)
    return application


app = create_app()

if __name__ == "__main__":
    uvicorn.run(app, host=settings.backend_host, port=settings.backend_port)
