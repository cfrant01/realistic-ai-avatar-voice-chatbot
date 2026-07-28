"""Minimal Anam session-token endpoint with OpenAI for chat.

This is the OpenAI version of anam_token_server.py. It keeps the same
frontend API surface:

- POST /api/anam-session-token creates the short-lived Anam browser token.
- POST /api/chat takes {"messages": [...]} and returns {"reply": "..."}.

Run standalone with:
    uv run uvicorn anam_openai_token_server:app --port 8000

Required environment variables:
- ANAM_API_KEY
- ANAM_PERSONA_ID
- OPENAI_API_KEY

Optional:
- OPENAI_MODEL, defaults to gpt-4.1-mini
- OPENAI_TRANSCRIBE_MODEL, defaults to gpt-4o-mini-transcribe
"""

import os

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from anam_token_server import SYSTEM_PROMPT

load_dotenv(override=True)

app = FastAPI()

# Loosen for local dev; tighten to your actual frontend origin in production.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

ANAM_API_KEY = os.getenv("ANAM_API_KEY")
ANAM_PERSONA_ID = os.getenv("ANAM_PERSONA_ID")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")
OPENAI_TRANSCRIBE_MODEL = os.getenv("OPENAI_TRANSCRIBE_MODEL", "gpt-4o-mini-transcribe")


def anam_session_payload() -> dict:
    """Create an Anam session where our app controls the brain and microphone."""
    return {
        "personaConfig": {
            "personaId": ANAM_PERSONA_ID,
            "disableBrains": True,
        },
        "disableBrains": True,
    }


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "llm": "openai",
        "model": OPENAI_MODEL,
        "transcribe_model": OPENAI_TRANSCRIBE_MODEL,
    }


def normalize_messages(messages: list[dict]) -> list[dict]:
    """Keep only the fields OpenAI needs from the browser conversation."""
    normalized = []

    for message in messages:
        role = message.get("role")
        content = str(message.get("content", "")).strip()

        if role not in {"user", "assistant"} or not content:
            continue

        normalized.append({"role": role, "content": content})

    return normalized


@app.post("/api/transcribe")
async def transcribe(audio: UploadFile = File(...)):
    """Transcribe browser-recorded speech with OpenAI, biased for Greek."""
    if not OPENAI_API_KEY:
        raise HTTPException(500, "Missing OPENAI_API_KEY on the server")

    audio_bytes = await audio.read()
    if not audio_bytes:
        raise HTTPException(400, "audio is required")

    async with httpx.AsyncClient(timeout=60) as client:
        response = await client.post(
            "https://api.openai.com/v1/audio/transcriptions",
            headers={"Authorization": f"Bearer {OPENAI_API_KEY}"},
            data={
                "model": OPENAI_TRANSCRIBE_MODEL,
                "language": "el",
                "response_format": "json",
                "prompt": (
                    "Ελληνική ή κυπριακή ελληνική συνομιλία για ιατρικά ραντεβού. "
                    "Ονόματα, τηλέφωνα, ημέρες, ώρες και σύντομες περιγραφές συμπτωμάτων."
                ),
            },
            files={
                "file": (
                    audio.filename or "speech.webm",
                    audio_bytes,
                    audio.content_type or "audio/webm",
                )
            },
        )

    if response.status_code != 200:
        raise HTTPException(
            response.status_code,
            f"OpenAI transcription failed: {response.text}",
        )

    data = response.json()
    text = str(data.get("text", "")).strip()
    if not text:
        raise HTTPException(502, f"Unexpected transcription response shape: {data}")

    return {"text": text}


def extract_response_text(data: dict) -> str:
    """Extract assistant text from the Responses API payload."""
    output_text = data.get("output_text")
    if isinstance(output_text, str) and output_text.strip():
        return output_text.strip()

    chunks = []
    for item in data.get("output", []):
        if item.get("type") != "message":
            continue
        for part in item.get("content", []):
            if part.get("type") == "output_text":
                chunks.append(part.get("text", ""))

    reply = "".join(chunks).strip()
    if reply:
        return reply

    raise ValueError("No output_text found in OpenAI response")


@app.post("/api/chat")
async def chat(payload: dict):
    """Generate the assistant reply with OpenAI.

    Takes {"messages": [{"role": "user"|"assistant", "content": "..."}]}
    and returns {"reply": "..."} so Anam can speak it via anamClient.talk().
    """
    if not OPENAI_API_KEY:
        raise HTTPException(500, "Missing OPENAI_API_KEY on the server")

    messages = normalize_messages(payload.get("messages", []))
    if not messages:
        raise HTTPException(400, "messages is required")

    async with httpx.AsyncClient(timeout=60) as client:
        response = await client.post(
            "https://api.openai.com/v1/responses",
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {OPENAI_API_KEY}",
            },
            json={
                "model": OPENAI_MODEL,
                "instructions": SYSTEM_PROMPT,
                "input": messages,
                "max_output_tokens": 300,
            },
        )

    if response.status_code != 200:
        raise HTTPException(
            response.status_code,
            f"OpenAI request failed: {response.text}",
        )

    data = response.json()
    try:
        reply_text = extract_response_text(data)
    except ValueError as exc:
        raise HTTPException(502, f"Unexpected OpenAI response shape: {data}") from exc

    return {"reply": reply_text}


@app.post("/api/anam-session-token")
async def create_anam_session_token():
    if not ANAM_API_KEY:
        raise HTTPException(500, "Missing ANAM_API_KEY on the server")
    if not ANAM_PERSONA_ID:
        raise HTTPException(500, "Missing ANAM_PERSONA_ID on the server")

    async with httpx.AsyncClient() as client:
        response = await client.post(
            "https://api.anam.ai/v1/auth/session-token",
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {ANAM_API_KEY}",
            },
            json=anam_session_payload(),
        )

    if response.status_code != 200:
        raise HTTPException(
            response.status_code,
            f"Anam session-token request failed: {response.text}",
        )

    return response.json()
