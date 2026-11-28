from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from src.application.commands.dto import CommandLogDto, CommandRequest
from src.application.commands.service import CommandService
from src.application.devices.service import ActuatorNotFoundError
from src.domain.commands.base import REJECTED, InvalidCommandPayloadError, UnknownCommandError
from src.infrastructure.persistence.actuator_state_repository import ActuatorStateRepository
from src.infrastructure.persistence.command_log_repository import CommandLogRepository
from src.infrastructure.persistence.execution_log_repository import ExecutionLogRepository
from src.infrastructure.persistence.session import get_db
from src.application.alerts.wiring import build_event_bus

router = APIRouter(prefix="/api", tags=["Commands"])


def get_service(db: Session = Depends(get_db)) -> CommandService:
    return CommandService(
        ActuatorStateRepository(db),
        ExecutionLogRepository(db),
        CommandLogRepository(db),
        bus=build_event_bus(db),
    )


@router.post(
    "/commands",
    response_model=CommandLogDto,
    status_code=status.HTTP_200_OK,
    summary="Execute a command on an actuator",
    responses={
        409: {
            "model": CommandLogDto,
            "description": "Rejected: the command is not allowed in the actuator's current state.",
        },
        400: {"description": "Unknown command type or invalid payload (no log row is written)."},
        404: {"description": "No actuator with that device_id."},
    },
)
def create_command(req: CommandRequest, service: CommandService = Depends(get_service)):
    try:
        row = service.execute(req.command_type, req.device_id, req.payload)
    except ActuatorNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except (UnknownCommandError, InvalidCommandPayloadError) as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    if row.status == REJECTED:
        return JSONResponse(status_code=status.HTTP_409_CONFLICT, content=jsonable_encoder(row))
    return row  # "success" and "failed" are both 200 with the log row


@router.get(
    "/commands",
    response_model=list[CommandLogDto],
    summary="Command history, newest first",
)
def list_commands(
    limit: int = Query(default=50, ge=1, le=200),
    service: CommandService = Depends(get_service),
):
    return service.list_commands(limit)