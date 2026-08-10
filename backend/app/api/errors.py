from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.domain.exceptions import EntityNotFoundError


async def entity_not_found_handler(request: Request, exc: EntityNotFoundError) -> JSONResponse:
    return JSONResponse(status_code=404, content={"detail": str(exc)})


def register_error_handlers(app: FastAPI) -> None:
    """Register shared exception-to-HTTP mappings. Called by the main app
    and by test fixtures so behavior is identical in both."""

    app.add_exception_handler(EntityNotFoundError, entity_not_found_handler)
