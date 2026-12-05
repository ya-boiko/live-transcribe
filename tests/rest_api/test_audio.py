import json

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.adapters.speech import vosk
from app.main import create_app


@pytest.fixture
def client(monkeypatch, tmp_path):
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

    monkeypatch.setenv("VOSK_MODEL_PATH", str(tmp_path))
    monkeypatch.setattr(vosk, "Model", lambda path: object())
    monkeypatch.setattr(vosk, "KaldiRecognizer", Recognizer)
    with TestClient(create_app()) as test_client:
        yield test_client


def test_partial_final_and_flush(client):
    with client.websocket_connect("/audio/transcribe") as socket:
        assert socket.receive_json() == {"type": "ready"}
        for kind, text in [("partial", "one"), ("final", "one two")]:
            socket.send_bytes(bytes(3200))
            assert socket.receive_json() == {"type": kind, "text": text}
        socket.send_text("stop")
        assert socket.receive_json() == {"type": "done", "text": "three"}


@pytest.mark.parametrize("frame", [b"", b"x", bytes(3202)])
def test_invalid_frame(client, frame):
    with client.websocket_connect("/audio/transcribe") as socket:
        socket.receive_json()
        socket.send_bytes(frame)
        with pytest.raises(WebSocketDisconnect) as error:
            socket.receive_json()
        assert error.value.code == 1003


def test_matching_origin_can_connect_on_custom_port(client):
    headers = {"host": "localhost:9010", "origin": "http://localhost:9010"}
    with client.websocket_connect("/audio/transcribe", headers=headers) as socket:
        assert socket.receive_json() == {"type": "ready"}


@pytest.mark.parametrize("origin", ["http://other.example:9010", "http://localhost:9011"])
def test_origin_with_different_host_or_port_is_rejected(client, origin):
    headers = {"host": "localhost:9010", "origin": origin}
    with (
        pytest.raises(WebSocketDisconnect) as error,
        client.websocket_connect("/audio/transcribe", headers=headers),
    ):
        pytest.fail("Unexpected accepted connection")
    assert error.value.code == 1008
