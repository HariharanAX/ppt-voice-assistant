# PPT Voice Assistant — Setup Guide

## System Requirements

| Requirement | Details |
|-------------|---------|
| Python | 3.11 or higher |
| PostgreSQL | 15+ with `pgvector` extension |
| LibreOffice | For PPTX to PDF conversion |
| Poppler | For PDF to PNG slide images (`pdftoppm`) |
| Browser | Chrome / Edge (needed for voice speech recognition) |

## API Keys Needed

| Service | Purpose | Free? |
|---------|---------|-------|
| Groq | LLM chat (answers questions) | Yes — [console.groq.com](https://console.groq.com) |
| Google TTS (gTTS) | Text-to-speech | Yes — no key needed |
| Sentence-Transformers | Embeddings (local) | Yes — runs locally, no key |

---

## Step-by-Step Setup

### 1. Clone the project

```bash
git clone <your-repo-url>
cd ppt
```

### 2. Create Python virtual environment

```bash
python -m venv .venv
```

Activate it:

- **macOS / Linux:**
  ```bash
  source .venv/bin/activate
  ```
- **Windows (PowerShell):**
  ```powershell
  .venv\Scripts\Activate.ps1
  ```
- **Windows (CMD):**
  ```cmd
  .venv\Scripts\activate.bat
  ```

### 3. Install Python dependencies

```bash
pip install -r requirements.txt
pip install sentence-transformers gtts
```

### 4. Install system tools

#### macOS

```bash
brew install --cask libreoffice
brew install poppler
```

#### Windows

1. **LibreOffice** — Download from [libreoffice.org](https://www.libreoffice.org/download/download/) and install. Add to PATH:
   ```
   C:\Program Files\LibreOffice\program\
   ```

2. **Poppler** — Download from [github.com/osudl/poppler-windows](https://github.com/osudl/poppler-windows/releases). Extract and add the `bin` folder to PATH:
   ```
   C:\poppler\Library\bin\
   ```

#### Linux (Ubuntu/Debian)

```bash
sudo apt install libreoffice poppler-utils
```

### 5. Set up PostgreSQL with pgvector

#### Option A: Docker (recommended, works on all OS)

```bash
docker run -d `
  --name ppt-postgres `
  -e POSTGRES_USER=postgres `
  -e POSTGRES_PASSWORD=postgres `
  -e POSTGRES_DB=ppt_assistant `
  -p 5433:5432 `
  pgvector/pgvector:pg16
```

#### Option B: Native PostgreSQL

1. Install PostgreSQL 15+
2. Install pgvector extension:
   - **macOS:** `brew install pgvector`
   - **Windows:** Download from [pgvector releases](https://github.com/pgvector/pgvector/releases) and follow install instructions
   - **Linux:** `sudo apt install postgresql-16-pgvector`
3. Create the database:
   ```sql
   CREATE DATABASE ppt_assistant;
   ```

### 6. Configure environment variables

Copy the example and edit:

```bash
cp .env.example .env
```

Edit `.env`:

```env
DATABASE_URL=postgresql://postgres:postgres@localhost:5433/ppt_assistant
XAI_API_KEY=gsk_YOUR_GROQ_API_KEY
XAI_BASE_URL=https://api.groq.com/openai/v1
XAI_CHAT_MODEL=llama-3.3-70b-versatile
APP_DATA_DIR=./data
```

Only 5 variables needed:

| Variable | Required | Description |
|----------|----------|-------------|
| `DATABASE_URL` | Yes | PostgreSQL connection string |
| `XAI_API_KEY` | Yes | Groq API key (get free at console.groq.com) |
| `XAI_BASE_URL` | Yes | Groq API URL |
| `XAI_CHAT_MODEL` | Yes | LLM model name |
| `APP_DATA_DIR` | No | Data directory (default: `./data`) |

### 7. Run the app

```bash
# macOS / Linux
PYTHONPATH=. streamlit run app.py

# Windows (PowerShell)
$env:PYTHONPATH="."
streamlit run app.py

# Windows (CMD)
set PYTHONPATH=.
streamlit run app.py
```

App opens at **http://localhost:8501**

### 8. Run tests

```bash
# macOS / Linux
PYTHONPATH=. pytest tests/ -v

# Windows (PowerShell)
$env:PYTHONPATH="."
pytest tests/ -v
```

---

## How to Use

1. Open the app in Chrome/Edge
2. Upload a `.pptx` file using the sidebar
3. Click **Process PPT** — waits while slides are parsed and indexed
4. Use **Previous / Next** buttons to navigate slides manually
5. Click **Push to Ask** and speak your question. The app will:
   - Find the most relevant slide
   - Navigate to it
   - Answer your question
   - Speak the answer automatically

---

## Windows-Specific Notes

- **Speech recognition:** Only works in Chrome and Edge. Firefox does not support the Web Speech API.
- **LibreOffice PATH:** After installing, make sure `soffice.exe` is in your system PATH. Test: `soffice --version`
- **Poppler PATH:** After extracting, make sure `pdftoppm.exe` is in PATH. Test: `pdftoppm -v`
- **Docker Desktop:** Required if using Docker for PostgreSQL. Download from [docker.com](https://www.docker.com/products/docker-desktop/)
- **Long paths:** If you get path errors, enable long paths:
  ```powershell
  # Run as Administrator
  New-ItemProperty -Path "HKLM:\SYSTEM\CurrentControlSet\Control\FileSystem" -Name "LongPathsEnabled" -Value 1 -PropertyType DWORD -Force
  ```
- **First run is slow:** The sentence-transformers model (`all-mpnet-base-v2`, ~420MB) downloads on first use. Subsequent runs use the cached model.

---

## Project Structure

```
ppt/
├── app.py                  # Streamlit main app
├── src/
│   ├── config.py           # Settings from .env
│   ├── db.py               # Database connection + schema
│   ├── embed_store.py      # Local embeddings + vector store
│   ├── ppt_ingest.py       # PPTX parsing + slide indexing
│   ├── rag.py              # RAG: answer questions with slide context
│   ├── tts.py              # Text-to-speech (Google TTS)
│   ├── commands.py         # Navigation command parsing
│   ├── state.py            # Streamlit session state helpers
│   └── voice_stt_component/# Browser speech-to-text component
├── tests/
│   ├── unit/
│   └── integration/
├── .env                    # Your local config (not committed)
├── .env.example            # Template
└── requirements.txt
```

---

## Troubleshooting

| Problem | Solution |
|---------|----------|
| `ModuleNotFoundError: No module named 'src'` | Set `PYTHONPATH=.` before running |
| `LibreOffice not found` | Install LibreOffice and ensure `soffice` is in PATH |
| `pdftoppm not found` | Install Poppler and ensure `pdftoppm` is in PATH |
| `connection refused` on database | Start PostgreSQL / Docker container |
| Voice button not working | Use Chrome or Edge browser |
| `401 Invalid API Key` | Check your Groq API key in `.env` |
| Slow first run | Model download (~420MB) happens once, then cached |
