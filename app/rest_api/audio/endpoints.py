"""HTTP assets and WebSocket transport for live transcription."""

import asyncio
import logging
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse

from app.domain.models.transcription import InvalidAudioFrame
from app.service_layer.services.transcription import TranscriptionSession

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
async def transcribe(socket: WebSocket):
    origin = socket.headers.get("origin")
    if origin and urlsplit(origin).netloc != socket.headers.get("host"):
        await socket.close(code=1008)
        return
    await socket.accept()
    try:
        try:
            engine = socket.app.state.container.speech_engine()
            session = await TranscriptionSession.start(engine.create_recognizer)
        except Exception:
            # Vosk raises a plain Exception for invalid model directories.
            logging.getLogger(__name__).exception("Could not initialize recognition")
            await socket.close(code=1011, reason="Model unavailable")
            return
        await socket.send_json({"type": "ready"})
        while True:
            message = await asyncio.wait_for(socket.receive(), timeout=30)
            if message["type"] == "websocket.disconnect":
                return
            if message.get("text") == "stop":
                result = await session.finish()
                await socket.send_json({"type": result.kind, "text": result.text})
                await socket.close()
                return
            result = await session.accept(message.get("bytes") or b"")
            await socket.send_json({"type": result.kind, "text": result.text})
    except InvalidAudioFrame as exc:
        await socket.close(code=1003, reason=str(exc))
    except TimeoutError:
        await socket.close(code=1001, reason="Idle timeout")
    except WebSocketDisconnect:
        return
