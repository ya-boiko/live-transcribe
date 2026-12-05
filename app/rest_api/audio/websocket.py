"""Translate between the browser WebSocket protocol and the transcription service."""

import asyncio
import logging
from collections.abc import AsyncIterator
from urllib.parse import urlsplit

from fastapi import WebSocket, WebSocketDisconnect

from app.domain.models.transcription import InvalidAudioFrame
from app.service_layer.services.transcription import RecognizerUnavailable, TranscriptionService


async def receive_frames(socket: WebSocket) -> AsyncIterator[bytes]:
    while True:
        message = await asyncio.wait_for(socket.receive(), timeout=30)
        if message["type"] == "websocket.disconnect":
            raise WebSocketDisconnect(message.get("code", 1000))
        if message.get("text") == "stop":
            return
        yield message.get("bytes") or b""


async def serve_transcription(socket: WebSocket, service: TranscriptionService) -> None:
    origin = socket.headers.get("origin")
    if origin and urlsplit(origin).netloc != socket.headers.get("host"):
        await socket.close(code=1008)
        return
    await socket.accept()
    try:
        async for event in service.stream(receive_frames(socket)):
            if event == "ready":
                await socket.send_json({"type": "ready"})
            else:
                await socket.send_json({"type": event.kind, "text": event.text})
        await socket.close()
    except RecognizerUnavailable:
        logging.getLogger(__name__).exception("Could not initialize recognition")
        await socket.close(code=1011, reason="Model unavailable")
    except InvalidAudioFrame as exc:
        await socket.close(code=1003, reason=str(exc))
    except TimeoutError:
        await socket.close(code=1001, reason="Idle timeout")
    except WebSocketDisconnect:
        return
