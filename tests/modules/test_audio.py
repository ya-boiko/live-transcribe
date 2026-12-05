import json

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.modules import audio


@pytest.fixture
def client(monkeypatch):
    class Recognizer:
        def __init__(self, model, rate):
            assert rate == 16000
            self.count = 0

        def AcceptWaveform(self, samples):
            self.count += 1
            return self.count == 2

        def PartialResult(self):
            return json.dumps({"partial": "one"})

        def Result(self):
            return json.dumps({"text": "one two"})

        def FinalResult(self):
            return json.dumps({"text": "three"})

    monkeypatch.setattr(audio, "load_model", object)
    monkeypatch.setattr("vosk.KaldiRecognizer", Recognizer)
    app = FastAPI()
    app.include_router(audio.router)
    return TestClient(app)


def test_partial_final_and_flush(client):
    with client.websocket_connect("/ws/transcribe") as socket:
        assert socket.receive_json() == {"type": "ready"}
        for kind, text in [("partial", "one"), ("final", "one two")]:
            socket.send_bytes(bytes(3200))
            assert socket.receive_json() == {"type": kind, "text": text}
        socket.send_text("stop")
        assert socket.receive_json() == {"type": "done", "text": "three"}


@pytest.mark.parametrize("frame", [b"", b"x", bytes(3202)])
def test_invalid_frame(client, frame):
    with client.websocket_connect("/ws/transcribe") as socket:
        socket.receive_json()
        socket.send_bytes(frame)
        with pytest.raises(WebSocketDisconnect) as error:
            socket.receive_json()
        assert error.value.code == 1003
