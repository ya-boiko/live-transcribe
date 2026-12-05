"""Audio format and recognition results shared across speech engines."""

from dataclasses import dataclass
from enum import StrEnum
from typing import Literal

from app.domain.exceptions import InvalidAudioFrame

SAMPLE_RATE = 16_000
MAX_FRAME_SAMPLES = SAMPLE_RATE // 10
BYTES_PER_SAMPLE = 2


def validate_frame(frame: bytes) -> None:
    samples, remainder = divmod(len(frame), BYTES_PER_SAMPLE)
    if remainder or not 1 <= samples <= MAX_FRAME_SAMPLES:
        raise InvalidAudioFrame(f"Expected 1-{MAX_FRAME_SAMPLES} PCM16 samples")


class StreamSignal(StrEnum):
    READY = "ready"


@dataclass(frozen=True)
class Transcript:
    kind: Literal["partial", "final", "done"]
    text: str
