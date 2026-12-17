from fastapi import APIRouter
from fastapi.responses import JSONResponse

from src.services.health import check_bus

router = APIRouter()


@router.get("/bus", summary="Salud del servicio de bus (contrasta con Rober)")
def health_bus() -> JSONResponse:
    result = check_bus()
    return JSONResponse(result, status_code=200 if result["status"] == "ok" else 503)
