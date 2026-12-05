"""HTTP assets and WebSocket transport for live transcription."""

from pathlib import Path

from fastapi import APIRouter, WebSocket
from fastapi.responses import FileResponse

from app.rest_api.audio.websocket import serve_transcription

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


@router.websocket("/ws/transcribe")
async def transcribe(socket: WebSocket) -> None:
    await serve_transcription(socket, socket.app.state.container.transcription_service())
