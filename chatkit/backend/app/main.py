"""FastAPI entrypoint for the ChatKit Todo agent backend."""

from __future__ import annotations

from pathlib import Path

from dotenv import load_dotenv

# Load .env files so OPENAI_API_KEY and other vars are available.
_backend_dir = Path(__file__).resolve().parent.parent
load_dotenv(_backend_dir / ".env")
load_dotenv(_backend_dir.parent / ".env.local")

from chatkit.server import StreamingResult
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response, StreamingResponse

from .auth import verify_jwt_token
from .server import TodoChatServer

app = FastAPI(title="ChatKit Todo Agent API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

chatkit_server = TodoChatServer()


@app.post("/chatkit")
async def chatkit_endpoint(request: Request) -> Response:
    """Proxy the ChatKit web component payload to the server implementation."""
    # Extract JWT from Authorization header
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        return JSONResponse(
            status_code=401,
            content={"error": "Missing or invalid Authorization header"},
        )

    token = auth_header[len("Bearer "):]
    try:
        user_id = verify_jwt_token(token)
    except Exception:
        return JSONResponse(
            status_code=401,
            content={"error": "Invalid or expired token"},
        )

    if not user_id:
        return JSONResponse(
            status_code=401,
            content={"error": "Invalid token: no user_id"},
        )

    # Pass user_id in context for the agent to use
    payload = await request.body()
    result = await chatkit_server.process(
        payload,
        {"request": request, "user_id": user_id},
    )

    if isinstance(result, StreamingResult):
        return StreamingResponse(result, media_type="text/event-stream")
    if hasattr(result, "json"):
        return Response(content=result.json, media_type="application/json")
    return JSONResponse(result)
