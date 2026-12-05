import pytest

from app.domain.models.transcription import StreamSignal, Transcript
from app.service_layer.services.transcription import TranscriptionService


@pytest.mark.asyncio
async def test_interrupted_input_does_not_finalize_an_unfinished_recording():
    class Recognizer:
        def accept(self, frame: bytes) -> Transcript:
            return Transcript("partial", "one")

        def finish(self) -> str:
            pytest.fail("A disconnected stream must not be flushed")

    async def frames():
        yield bytes(3200)
        raise ConnectionError

    events = TranscriptionService(Recognizer).stream(frames())
    assert await anext(events) is StreamSignal.READY
    assert await anext(events) == Transcript("partial", "one")
    with pytest.raises(ConnectionError):
        await anext(events)
