from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from src.application.realtime.connection_manager import connection_manager

router = APIRouter()


@router.websocket("/api/ws")
async def dashboard_socket(websocket: WebSocket):
    """Dashboard channel only: the browser receives {"type", "payload"} frames pushed from
    the event bus. Course mode accepts every client. Controllers do not connect here: they
    use the device HTTP routes or MQTT."""
    await connection_manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()  # frames from the browser are ignored
    except WebSocketDisconnect:
        pass
    finally:
        connection_manager.disconnect(websocket)