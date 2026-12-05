"""Vosk integration for mono PCM16 streams."""

import json
from pathlib import Path
from threading import Lock

from vosk import KaldiRecognizer, Model

from app.domain.models.transcription import SAMPLE_RATE, Transcript


class VoskEngine:
    def __init__(self, model_path: Path):
        self.model_path = model_path
        self.model: Model | None = None
        self.lock = Lock()

    def create_recognizer(self) -> VoskRecognizer:
        with self.lock:
            if self.model is None:
                if not self.model_path.is_dir():
                    raise FileNotFoundError(self.model_path)
                self.model = Model(str(self.model_path))
            model = self.model
        return VoskRecognizer(KaldiRecognizer(model, SAMPLE_RATE))


class VoskRecognizer:
    def __init__(self, decoder: KaldiRecognizer):
        self.decoder = decoder

    def accept(self, frame: bytes) -> Transcript:
        if self.decoder.AcceptWaveform(frame):
            return Transcript("final", json.loads(self.decoder.Result())["text"])
        return Transcript("partial", json.loads(self.decoder.PartialResult())["partial"])

    def finish(self) -> str:
        return json.loads(self.decoder.FinalResult())["text"]
