# PPT Voice Assistant (Streamlit)

Voice-first assistant for PowerPoint decks.

## Features
- Upload a single PPT/PPTX and parse slide text.
- Convert slides to images and render in Streamlit.
- Ask questions about current slide via browser microphone.
- Navigate slides with voice commands (`next`, `previous`, `go to slide 5`, semantic jump).
- Answers are spoken with ElevenLabs voice output.

## Prerequisites
- Python 3.11+
- PostgreSQL 15+ with `pgvector` extension
- `libreoffice` and `pdftoppm` (Poppler)

macOS example:
```bash
brew install libreoffice poppler
```

If LibreOffice is installed as an app bundle, this project also auto-detects:
`/Applications/LibreOffice.app/Contents/MacOS/soffice`

Quick checks:
```bash
which pdftoppm
/Applications/LibreOffice.app/Contents/MacOS/soffice --version
```

## Setup
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Set env vars in `.env` or shell:
- `DATABASE_URL`
- `XAI_API_KEY`
- `XAI_BASE_URL` (default `https://api.x.ai/v1`)
- `XAI_CHAT_MODEL` (default `grok-2-latest`)
- `XAI_EMBEDDING_MODEL` (default `text-embedding-3-small`)
- `ELEVENLABS_API_KEY`
- `ELEVENLABS_VOICE_ID`
- `APP_DATA_DIR` (optional, default `./data`)

## Run
```bash
streamlit run app.py
```

## Notes
- Single active presentation model: processing a new upload replaces old indexed content.
- Voice input uses browser `SpeechRecognition` API, so Chrome-based browsers are recommended.
