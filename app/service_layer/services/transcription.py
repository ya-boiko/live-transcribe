"""One ordered recognition session per audio stream."""

import asyncio
from collections.abc import Callable
from typing import Protocol

from app.domain.models.transcription import Transcript, validate_frame


class SpeechRecognizer(Protocol):
    def accept(self, frame: bytes) -> Transcript: ...
    def finish(self) -> str: ...


class TranscriptionSession:
    def __init__(self, recognizer: SpeechRecognizer) -> None:
        self.recognizer = recognizer

    @classmethod
    async def start(cls, factory: Callable[[], SpeechRecognizer]) -> TranscriptionSession:
        return cls(await asyncio.to_thread(factory))

    async def accept(self, frame: bytes) -> Transcript:
        validate_frame(frame)
        return await asyncio.to_thread(self.recognizer.accept, frame)

    async def finish(self) -> Transcript:
        return Transcript("done", await asyncio.to_thread(self.recognizer.finish))
