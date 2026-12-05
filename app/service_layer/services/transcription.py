"""Run an ordered recognition session for a stream of PCM frames."""

import asyncio
from collections.abc import AsyncIterable, AsyncIterator, Callable
from typing import Protocol

from app.domain.models.transcription import StreamSignal, Transcript, validate_frame


class SpeechRecognizer(Protocol):
    def accept(self, frame: bytes) -> Transcript: ...
    def finish(self) -> str: ...


class RecognizerUnavailable(Exception):
    pass


class TranscriptionService:
    def __init__(self, create_recognizer: Callable[[], SpeechRecognizer]) -> None:
        self.create_recognizer = create_recognizer

    async def stream(
        self, frames: AsyncIterable[bytes]
    ) -> AsyncIterator[StreamSignal | Transcript]:
        try:
            recognizer = await asyncio.to_thread(self.create_recognizer)
        except Exception as exc:
            raise RecognizerUnavailable from exc

        yield StreamSignal.READY
        async for frame in frames:
            validate_frame(frame)
            yield await asyncio.to_thread(recognizer.accept, frame)

        yield Transcript("done", await asyncio.to_thread(recognizer.finish))
