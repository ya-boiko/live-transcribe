"""WebSocket endpoint for live transcription."""

from dependency_injector.wiring import Provide, inject
from fastapi import APIRouter, Depends, WebSocket

from app.rest_api.audio.dependencies import require_allowed_origin
from app.rest_api.audio.websocket import serve_transcription
from app.service_layer.services.transcription import TranscriptionService

router = APIRouter(prefix="/audio")


@router.websocket("/transcribe", dependencies=[Depends(require_allowed_origin)])
@inject
async def transcribe(
    socket: WebSocket,
    service: TranscriptionService = Depends(Provide["transcription_service"]),
) -> None:
    await serve_transcription(socket, service)
