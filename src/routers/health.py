from fastapi import APIRouter
from fastapi.responses import JSONResponse

from src.services.health import run_all, run_check

router = APIRouter()


def _respond(result: dict) -> JSONResponse:
    return JSONResponse(result, status_code=200 if result["status"] == "ok" else 503)


@router.get("", summary="Salud de bus, metro y Consorcio (503 si alguno falla)")
def health() -> JSONResponse:
    return _respond(run_all())


@router.get("/bus", summary="Salud del bus urbano (contrasta con Rober)")
def health_bus() -> JSONResponse:
    return _respond(run_check("bus"))


@router.get("/metro", summary="Salud del metro (contrasta con la web del metro)")
def health_metro() -> JSONResponse:
    return _respond(run_check("metro"))


@router.get("/ctagr", summary="Salud del Consorcio (API del CTAN)")
def health_ctagr() -> JSONResponse:
    return _respond(run_check("ctagr"))
