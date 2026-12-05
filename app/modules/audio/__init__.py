"""Streaming Russian speech recognition over mono PCM16 at 16 kHz."""

import asyncio
import json
import os
from functools import cache
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse

router = APIRouter()
assets = Path(__file__).with_name("static")
model_lock = asyncio.Lock()


@cache
def load_model():
    from vosk import Model

    path = Path(os.getenv("VOSK_MODEL_PATH", "models/vosk-model-small-ru-0.22"))
    if not path.is_dir():
        raise FileNotFoundError(path)
    return Model(str(path))


def recognize(recognizer, audio: bytes) -> dict:
    if recognizer.AcceptWaveform(audio):
        return {"type": "final", "text": json.loads(recognizer.Result())["text"]}
    return {"type": "partial", "text": json.loads(recognizer.PartialResult())["partial"]}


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
    from vosk import KaldiRecognizer

    origin = socket.headers.get("origin")
    if origin and urlsplit(origin).netloc != socket.headers.get("host"):
        await socket.close(code=1008)
        return
    await socket.accept()
    try:
        try:
            async with model_lock:
                model = await asyncio.to_thread(load_model)
            recognizer = await asyncio.to_thread(KaldiRecognizer, model, 16000)
        except Exception:
            # Vosk raises a plain Exception for invalid model directories.
            import logging

            logging.getLogger(__name__).exception("Could not initialize recognition")
            await socket.close(code=1011, reason="Model unavailable")
            return
        await socket.send_json({"type": "ready"})
        while True:
            message = await asyncio.wait_for(socket.receive(), timeout=30)
            if message["type"] == "websocket.disconnect":
                return
            if message.get("text") == "stop":
                result = await asyncio.to_thread(recognizer.FinalResult)
                await socket.send_json({"type": "done", "text": json.loads(result)["text"]})
                await socket.close()
                return
            audio = message.get("bytes")
            if not audio or len(audio) > 3200 or len(audio) % 2:
                await socket.close(code=1003, reason="Expected 1-1600 PCM16 samples")
                return
            await socket.send_json(await asyncio.to_thread(recognize, recognizer, audio))
    except TimeoutError:
        await socket.close(code=1001, reason="Idle timeout")
    except WebSocketDisconnect:
        return
