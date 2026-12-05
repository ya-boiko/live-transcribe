"""HTTP assets and WebSocket transport for live transcription."""

from pathlib import Path

from dependency_injector.wiring import Provide, inject
from fastapi import APIRouter, Depends, WebSocket
from fastapi.responses import FileResponse

from app.rest_api.audio.dependencies import require_allowed_origin
from app.rest_api.audio.websocket import serve_transcription
from app.service_layer.services.transcription import TranscriptionService

router = APIRouter()
assets = Path(__file__).with_name("static")


@router.get("/", include_in_schema=False)
def index():
    return FileResponse(assets / "index.html")


@router.get("/capture.js", include_in_schema=False)
def capture():
    return FileResponse(assets / "capture.js", media_type="text/javascript")


@router.get("/client.js", include_in_schema=False)
def client():
    return FileResponse(assets / "client.js", media_type="text/javascript")


@router.websocket("/ws/transcribe", dependencies=[Depends(require_allowed_origin)])
@inject
async def transcribe(
    socket: WebSocket,
    service: TranscriptionService = Depends(Provide["transcription_service"]),
) -> None:
    await serve_transcription(socket, service)
