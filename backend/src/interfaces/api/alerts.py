from datetime import datetime
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from src.application.alerts.dto import AlertDto
from src.application.alerts.service import AlertService, InvalidAlertFilterError
from src.infrastructure.persistence.alert_repository import AlertRepository
from src.infrastructure.persistence.session import get_db

router = APIRouter(prefix="/api", tags=["Alerts"])


def get_service(db: Session = Depends(get_db)) -> AlertService:
    return AlertService(AlertRepository(db))


@router.get(
    "/alerts",
    response_model=list[AlertDto],
    summary="List alerts, newest first",
    responses={400: {"description": "status is not one of active, resolved, all."}},
)
def list_alerts(
    status_filter: str = Query(
        default="active", alias="status", description="active (default), resolved or all"
    ),
    limit: int = Query(default=50, ge=1, le=200),
    since: Optional[datetime] = Query(default=None, description="Only alerts created at or after this time"),
    location_id: Optional[UUID] = Query(default=None),
    zone_id: Optional[UUID] = Query(default=None),
    service: AlertService = Depends(get_service),
):
    try:
        return service.list_alerts(status_filter, limit, since, location_id, zone_id)
    except InvalidAlertFilterError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc