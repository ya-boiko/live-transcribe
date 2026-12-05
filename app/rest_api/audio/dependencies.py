from urllib.parse import urlsplit

from fastapi import WebSocket, WebSocketException, status


async def require_allowed_origin(socket: WebSocket) -> None:
    origin = socket.headers.get("origin")
    if origin and urlsplit(origin).netloc != socket.headers.get("host"):
        raise WebSocketException(code=status.WS_1008_POLICY_VIOLATION)
