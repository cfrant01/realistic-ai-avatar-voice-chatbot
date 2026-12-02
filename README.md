# Realistic AI Avatar Voice Chatbot

A browser-based AI avatar voice chatbot built with Anam, FastAPI, and either Gemini or OpenAI. The frontend records microphone audio, sends it to the backend for transcription and response generation, then asks the Anam avatar to speak the reply.

## Features

- Realistic streaming avatar powered by Anam
- Push-to-talk browser interface
- Server-side Anam session token creation
- OpenAI speech transcription endpoint
- Gemini chat backend in `anam_token_server.py`
- OpenAI chat backend in `anam_openai_token_server.py`
- Greek-first assistant prompt for medical appointment booking workflows

## Project Structure

```text
.
├── index.html
├── anam_token_server.py
├── anam_openai_token_server.py
├── requirements.txt
├── .env.example
└── .gitignore
```

## Setup

1. Create and activate a virtual environment.

```bash
python -m venv .venv
.venv\Scripts\activate
```

2. Install dependencies.

```bash
pip install -r requirements.txt
```

3. Create your local environment file.

```bash
copy .env.example .env
```

4. Fill in `.env` with your real API keys and persona IDs.

## Run Options

This project can run in two different LLM modes:

- **Gemini mode** uses `anam_token_server.py` for chat responses and still uses OpenAI for speech transcription.
- **OpenAI mode** uses `anam_openai_token_server.py` for both chat responses and speech transcription.

Choose one backend server depending on which LLM you want powering the avatar conversation.

Run the Gemini-backed server:

```bash
uvicorn anam_token_server:app --reload --port 8000
```

Or run the OpenAI-backed server:

```bash
uvicorn anam_openai_token_server:app --reload --port 8000
```

Then open `index.html` in a browser and keep the backend URL set to:

```text
http://localhost:8000
```

Click **Connect**, then hold the microphone button or the Space key to speak.

## Environment Variables

Copy `.env.example` to `.env` and set the required values:

- `ANAM_API_KEY`: create it from the [Anam authentication docs](https://anam.ai/docs/javascript-sdk/authentication)
- `ANAM_PERSONA_ID`: copy it from your Anam persona/project dashboard
- `OPENAI_API_KEY`: create it from the [OpenAI API keys page](https://platform.openai.com/api-keys). Required for OpenAI mode and for transcription in Gemini mode.
- `GEMINI_API_KEY`: create it from the [Google AI Studio API keys page](https://aistudio.google.com/app/apikey) if using `anam_token_server.py`


## Security Notes

- Keep API keys only on the backend.
- The browser receives only short-lived Anam session tokens.
- Rotate any key that has been accidentally shared or committed.
- Tighten CORS origins before deploying publicly.

## Suggested Repository Names

- `realistic-ai-avatar-voice-chatbot`
- `anam-ai-avatar-voice-chatbot`
- `voice-avatar-medical-assistant`

## Demo

[Download the avatar chatbot demo video](https://github.com/cfrant01/realistic-ai-avatar-voice-chatbot/releases/download/demo/Avatar_convo_DoctorAss.mp4) (70 MB).

https://github.com/user-attachments/assets/40b8446d-0782-410b-baf6-50b341741a77
