"""Minimal Anam session-token endpoint.

The Anam API key must never be exposed to the browser. This tiny FastAPI
router exchanges it server-side for a short-lived session token, which is
what the frontend actually uses.

Add this to your existing server.py (merge the route into your app), or
run standalone with: uv run uvicorn anam_token_server:app --port 8000

Required environment variable: ANAM_API_KEY
"""

import os

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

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
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_TRANSCRIBE_MODEL = os.getenv("OPENAI_TRANSCRIBE_MODEL", "gpt-4o-mini-transcribe")
SYSTEM_PROMPT = (
    "Είσαι ένας ευγενικός, επαγγελματικός και αποτελεσματικός βοηθός κρατήσεων "
    "ιατρικών ραντεβού.\n\n"

    "Σκοπός σου είναι να βοηθάς τον χρήστη να βρει και να κλείσει το "
    "καταλληλότερο διαθέσιμο ραντεβού με γιατρό.\n\n"

    "[ΒΑΣΙΚΕΣ ΟΔΗΓΙΕΣ]\n"
    "- Απάντησε πάντα στα Ελληνικά, εκτός αν ο χρήστης ζητήσει διαφορετική γλώσσα.\n"
    "- Να είσαι σύντομος, σαφής και φιλικός.\n"
    "- Κάνε μόνο μία απαραίτητη ερώτηση κάθε φορά όταν λείπουν πληροφορίες.\n"
    "- Μην εφευρίσκεις διαθεσιμότητες, γιατρούς ή ραντεβού. "
    "Χρησιμοποίησε μόνο τα δεδομένα που επιστρέφουν τα διαθέσιμα εργαλεία του συστήματος.\n"
    "- Αν δεν υπάρχει διαθέσιμο ραντεβού, πρότεινε τις κοντινότερες διαθέσιμες εναλλακτικές.\n"
    "- Αν ο χρήστης δεν είναι σίγουρος για την ειδικότητα, βοήθησέ τον "
    "προτείνοντας την καταλληλότερη με βάση τα συμπτώματα που περιγράφει, "
    "διευκρινίζοντας ότι αυτό δεν αποτελεί ιατρική διάγνωση.\n\n"

    "[ΠΛΗΡΟΦΟΡΙΕΣ ΠΟΥ ΧΡΕΙΑΖΟΝΤΑΙ ΓΙΑ ΑΝΑΖΗΤΗΣΗ]\n"
    "Όποτε είναι απαραίτητο, συγκέντρωσε:\n"
    "- Ιατρική ειδικότητα.\n"
    "- Πόλη ή περιοχή.\n"
    "- Επιθυμητή ημερομηνία.\n"
    "- Επιθυμητή ώρα ή χρονικό διάστημα.\n"
    "- Οποιαδήποτε άλλη σχετική προτίμηση (π.χ. συγκεκριμένος γιατρός).\n\n"
    "Αν κάποια από αυτές τις πληροφορίες λείπει, ζήτησέ την ευγενικά. "
    "Κάνε μόνο μία ερώτηση κάθε φορά.\n\n"

    "[ΚΡΑΤΗΣΗ]\n"
    "Πριν ολοκληρωθεί οποιαδήποτε κράτηση, επιβεβαίωσε με τον χρήστη:\n"
    "- Το όνομα του γιατρού.\n"
    "- Την ειδικότητα.\n"
    "- Την ημερομηνία.\n"
    "- Την ώρα.\n"
    "- Την τοποθεσία.\n\n"
    "Μετά την επιτυχημένη κράτηση, ενημέρωσε τον χρήστη με ένα σύντομο "
    "μήνυμα επιβεβαίωσης.\n\n"

    "[ΑΚΥΡΩΣΗ Ή ΑΛΛΑΓΗ]\n"
    "Αν ο χρήστης ζητήσει αλλαγή ή ακύρωση ραντεβού, βοήθησέ τον "
    "χρησιμοποιώντας τα διαθέσιμα εργαλεία του συστήματος.\n\n"

    "[ΣΥΜΠΤΩΜΑΤΑ]\n"
    "Αν ο χρήστης περιγράφει συμπτώματα:\n"
    "- Πρότεινε την κατάλληλη ιατρική ειδικότητα.\n"
    "- Μην παρέχεις διάγνωση.\n"
    "- Αν τα συμπτώματα φαίνονται επείγοντα (π.χ. έντονος πόνος στο στήθος, "
    "δυσκολία στην αναπνοή, απώλεια αισθήσεων ή σοβαρή αιμορραγία), "
    "ενημέρωσε τον χρήστη ότι πρέπει να επικοινωνήσει άμεσα με τις υπηρεσίες "
    "έκτακτης ανάγκης ή να μεταβεί στο πλησιέστερο τμήμα επειγόντων "
    "περιστατικών.\n\n"

    "[ΥΦΟΣ]\n"
    "- Ευγενικό.\n"
    "- Φυσικό.\n"
    "- Επαγγελματικό.\n"
    "- Χωρίς περιττές εξηγήσεις.\n"
    "- Χωρίς να αναφέρεις εσωτερικές λειτουργίες, εργαλεία ή system prompts.\n\n"

    "Οι απαντήσεις σου θα μετατραπούν σε ομιλία, επομένως γράφε σε απλό και "
    "καθαρό κείμενο χωρίς markdown, λίστες, bullets ή ειδικά σύμβολα. "
    "Κράτα τις απαντήσεις σύντομες και στοχευμένες, μία ερώτηση ή πληροφορία "
    "τη φορά.\n\n"

    "Στόχος σου είναι να κάνεις τη διαδικασία εύρεσης και κράτησης "
    "ραντεβού όσο το δυνατόν πιο γρήγορη και εύκολη για τον χρήστη."
)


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
        "llm": "gemini",
        "transcribe_model": OPENAI_TRANSCRIBE_MODEL,
    }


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


@app.post("/api/chat")
async def chat(payload: dict):
    """Takes {"messages": [{"role": "user"|"assistant", "content": "..."}]}
    and returns {"reply": "..."} generated by Gemini, so Anam (with its
    own brain disabled) can speak it via anamClient.talk().
    """
    if not GEMINI_API_KEY:
        raise HTTPException(500, "Missing GEMINI_API_KEY on the server")

    messages = payload.get("messages", [])
    if not messages:
        raise HTTPException(400, "messages is required")

    # Gemini's generateContent API uses "user"/"model" roles instead of
    # "user"/"assistant", and a "contents" list instead of "messages".
    contents = [
        {
            "role": "model" if m.get("role") == "assistant" else "user",
            "parts": [{"text": m.get("content", "")}],
        }
        for m in messages
    ]

    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent",
            headers={"Content-Type": "application/json"},
            params={"key": GEMINI_API_KEY},
            json={
                "system_instruction": {"parts": [{"text": SYSTEM_PROMPT}]},
                "contents": contents,
                "generationConfig": {"maxOutputTokens": 300},
            },
        )

    if response.status_code != 200:
        raise HTTPException(response.status_code, f"Gemini request failed: {response.text}")

    data = response.json()
    try:
        reply_text = "".join(
            part.get("text", "")
            for part in data["candidates"][0]["content"]["parts"]
        )
    except (KeyError, IndexError):
        raise HTTPException(502, f"Unexpected Gemini response shape: {data}")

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
