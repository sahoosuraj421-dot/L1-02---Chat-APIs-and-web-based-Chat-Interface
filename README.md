# AI Chatbot — FastAPI + Gemini + SQLite

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)
![Google Gemini](https://img.shields.io/badge/Gemini%20API-Free%20Tier-4285F4?logo=googlegemini&logoColor=white)

A lightweight, full-stack conversational AI chatbot built with **FastAPI**, **SQLite (SQLAlchemy)**, **Google Gemini (Free Tier)** (with optional **Hugging Face Inference** support), and a dependency-free **HTML/CSS/JavaScript** frontend.

---

## Preview

![AI Chatbot UI](Output%20%20Image/Screenshot%202026-12-04%20160826.png)

---

## Features

- **Session-Based Conversation Memory** — Persists chat history per browser session in SQLite and feeds the most recent 20 turns back to the model for contextual replies.
- **Google Gemini Free Tier Support** — Configured out of the box for `gemini-3.5-flash-lite` with minimized thinking latency (`thinkingLevel: "low"`) and automatic fallback across Flash-Lite/Flash models on transient `503` demand spikes.
- **Optional Hugging Face Support** — Switch between `gemini` and `huggingface` via a single environment variable (`LLM_PROVIDER`).
- **Modern Web Chat UI** — Responsive chat-bubble interface with live `/health` connection status, animated typing-dot loading indicator, persistent session history (`localStorage` + SQLite), XSS-safe `textContent` rendering, and a configurable **API URL** setting in the header (or via `?api=...`).
- **Built-in API Docs & Logging** — Interactive Swagger UI at `/docs` and UTF-8 rotating logs in `backend/chatbot.log`.

---

## Tech Stack

| Layer | Technology |
| --- | --- |
| **Backend** | Python, FastAPI, Uvicorn, Pydantic |
| **Database** | SQLite, SQLAlchemy |
| **LLM** | Google Gemini REST API (`generateContent`), Hugging Face `InferenceClient` (optional) |
| **Frontend** | HTML5, CSS3, Vanilla JavaScript |

---

## Project Structure

```text
L1-02/
├── backend/
│   ├── .env               # Local API keys & config (git-ignored, create locally)
│   ├── database.py        # SQLAlchemy engine, session dependency, and ChatHistory model
│   ├── llm_service.py     # Gemini & Hugging Face integration with fallback & error mapping
│   ├── main.py            # FastAPI app, routes, CORS, validation, and logging
│   └── requirements.txt   # Python dependencies
├── frontend/
│   └── index.html         # Single-page chat UI
├── Output  Image/
│   └── Screenshot 2026-12-04 160826.png
├── .gitignore
└── README.md
```

---

## Quick Start

### 1. Clone the repository

```bash
git clone https://github.com/sahoosuraj421-dot/L1-02.git
cd L1-02
```

### 2. Create and activate a virtual environment

**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install backend dependencies

```bash
pip install -r backend/requirements.txt
```

### 4. Configure `backend/.env` (Free Gemini API Key)

1. Generate a free API key from [Google AI Studio](https://aistudio.google.com/apikey).
2. Create `backend/.env` with the following configuration:

```env
LLM_PROVIDER=gemini
GEMINI_API_KEY=your_actual_gemini_api_key_here
GEMINI_MODEL=gemini-3.5-flash-lite
DATABASE_URL=sqlite:///./chatbot.db
```

### 5. Run the application

From the project root (`L1-02`) with `.venv` active:

```bash
python -m uvicorn main:app --app-dir backend --reload
```

*(Or from inside `backend/`: `python -m uvicorn main:app --reload`)*

Open in your browser:
- **Chat UI:** [http://localhost:8000](http://localhost:8000)
- **Swagger API Docs:** [http://localhost:8000/docs](http://localhost:8000/docs)
- **Health Check:** [http://localhost:8000/health](http://localhost:8000/health)

### Optional: Configure the Frontend API URL

You can also open `frontend/index.html` directly or host it separately on another port/origin:
- Click **API URL** in the top-right header of the UI to enter and save a custom backend URL (persisted in `localStorage`), or
- Pass it as a query parameter, e.g. `frontend/index.html?api=http://localhost:8001`.

---

## API Reference

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/` | Serves `frontend/index.html` |
| `GET` | `/health` | Returns `{"status": "healthy"}` |
| `POST` | `/chat` | Sends a user message, saves the exchange, and returns the AI response |
| `GET` | `/history/{session_id}` | Returns chronological chat history for a session |
| `DELETE` | `/history/{session_id}` | Clears stored chat history for a session |

### Example `POST /chat`

**Request:**
```json
{
  "session_id": "demo-session",
  "message": "Hello!"
}
```

**Response:**
```json
{
  "success": true,
  "session_id": "demo-session",
  "answer": "Hi there! How can I help you today?",
  "latency": 1.12
}
```

---

## Environment Variables

| Variable | Required | Default | Description |
| --- | --- | --- | --- |
| `LLM_PROVIDER` | No | `auto` | `gemini` or `huggingface` |
| `GEMINI_API_KEY` | Yes (for Gemini) | — | API key from Google AI Studio |
| `GEMINI_MODEL` | No | `gemini-3.5-flash-lite` | Gemini model ID |
| `HUGGINGFACE_API_KEY` | Yes (for HF) | — | Hugging Face access token |
| `MODEL_NAME` | No | `Qwen/Qwen2.5-7B-Instruct` | Hugging Face model ID |
| `HF_PROVIDER` | No | `auto` | Hugging Face Inference provider (`auto`, `together`, etc.) |
| `DATABASE_URL` | No | `sqlite:///./chatbot.db` | SQLAlchemy connection string |
| `ALLOWED_ORIGINS` | No | `*` | Comma-separated CORS origins |

---

## Troubleshooting

- **`Fatal error in launcher ... Scripts\uvicorn.exe`**: Run `python -m uvicorn ...` instead of bare `uvicorn` so Windows uses your active `.venv` Python.
- **`GEMINI_API_KEY is not configured`**: Ensure `backend/.env` exists and contains your valid Google AI Studio key, then restart the server.
- **Temporary `503` high demand errors**: The backend automatically falls back across `gemini-3.5-flash-lite`, `gemini-3.1-flash-lite`, and `gemini-3.6-flash`. If all are briefly busy, wait a few seconds and retry.
