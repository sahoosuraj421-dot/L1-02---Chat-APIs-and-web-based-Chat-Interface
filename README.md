# AI Chatbot — FastAPI + Gemini + SQLite

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)
![Google Gemini](https://img.shields.io/badge/Gemini%20API-Free%20Tier-4285F4?logo=googlegemini&logoColor=white)

A full-stack conversational AI chatbot built with **FastAPI**, **SQLite (SQLAlchemy)**, **Google Gemini (Free Tier)** (with optional **Hugging Face Inference** support), and a modern, dependency-free **HTML/CSS/JavaScript** chat interface.

---

## Project Overview

This project exposes an AI assistant through structured REST APIs and pairs it with a browser-based chat interface:

1. **Frontend (`frontend/index.html`)** generates and stores a unique `session_id` in `localStorage`, checks backend health via `GET /health`, loads previous messages via `GET /history/{session_id}`, and sends new prompts to `POST /chat`.
2. **Backend (`backend/main.py`)** validates incoming requests with Pydantic, fetches the last 20 turns for that `session_id` from SQLite (`backend/database.py`), and passes the conversation context to the LLM layer.
3. **LLM Service (`backend/llm_service.py`)** calls Google Gemini's `generateContent` REST API (or Hugging Face `InferenceClient` if configured), handles retries/fallbacks and upstream errors cleanly, and returns structured JSON responses.
4. **Persistence (`backend/database.py`)** stores every user and assistant turn in `backend/chatbot.db` so conversations survive page reloads and server restarts.

---

## Preview

![AI Chatbot UI](Output%20%20Image/Output.png)

---

## Features

- **REST APIs with Structured JSON** — `POST /chat`, `GET /health`, `GET /history/{session_id}`, and `DELETE /history/{session_id}` backed by explicit Pydantic request/response schemas and OpenAPI docs at `/docs`.
- **Session-Based Conversation Memory** — Persists chat turns per `session_id` in SQLite and sends the most recent 20 messages as context on each turn.
- **Google Gemini Free Tier + Automatic Fallback** — Configured for `gemini-3.5-flash-lite` with minimized thinking latency (`thinkingLevel: "low"`) and automatic fallback across `gemini-3.5-flash-lite`, `gemini-3.1-flash-lite`, and `gemini-3.6-flash` during temporary `503` demand spikes.
- **Optional Hugging Face Support** — Switch between `gemini` and `huggingface` via `LLM_PROVIDER` in `backend/.env`.
- **Modern Chat Web UI** — Responsive chat-bubble layout, animated typing-dot loading indicator, live `/health` status pill, **New Chat** session reset, XSS-safe `textContent` rendering, and a runtime-configurable **API URL** setting.
- **UTF-8 Logging** — Rotating file logs (`backend/chatbot.log`) and console output.

---

## Tech Stack

| Layer | Technology |
| --- | --- |
| **Backend** | Python 3.10+, FastAPI, Uvicorn, Pydantic |
| **Database** | SQLite, SQLAlchemy |
| **LLM** | Google Gemini REST API (`generateContent`), Hugging Face `InferenceClient` (optional) |
| **Frontend** | HTML5, CSS3, Vanilla JavaScript |

---

## Project Structure

```text
L1-02/
├── backend/
│   ├── .env               # Local API keys & config (git-ignored, create locally)
│   ├── database.py        # SQLAlchemy engine, get_db dependency, and ChatHistory model
│   ├── llm_service.py     # Gemini & Hugging Face client with fallback & error mapping
│   ├── main.py            # FastAPI app, REST endpoints, CORS, validation, and logging
│   └── requirements.txt   # Python dependencies
├── frontend/
│   └── index.html         # Modern single-page chat UI
├── Output  Image/
│   └── Output.png
├── .gitignore
└── README.md
```

---

## Prerequisites

- **Python 3.10 or higher** ([download](https://www.python.org/downloads/))
- **A free Google Gemini API key** from [Google AI Studio](https://aistudio.google.com/apikey) *(or a Hugging Face token if using Hugging Face)*

---

## How to Run This Project

Run the following steps from the project root folder (`L1-02`):

### 1. Clone the repository

```bash
git clone https://github.com/sahoosuraj421-dot/L1-02---Chat-APIs-and-web-based-Chat-Interface.git
cd L1-02---Chat-APIs-and-web-based-Chat-Interface
```

### 2. Create and activate a virtual environment

**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**Windows (Command Prompt):**
```cmd
python -m venv .venv
.venv\Scripts\activate.bat
```

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r backend/requirements.txt
```

### 4. Configure `backend/.env`

Create a file named `.env` inside the `backend/` folder (`backend/.env`) and add your free Gemini API key:

```env
LLM_PROVIDER=gemini
GEMINI_API_KEY=your_actual_gemini_api_key_here
GEMINI_MODEL=gemini-3.5-flash-lite
DATABASE_URL=sqlite:///./chatbot.db
```

*(Optional: To use Hugging Face instead of Gemini, set `LLM_PROVIDER=huggingface`, `HUGGINGFACE_API_KEY=hf_...`, and a supported `MODEL_NAME`.)*

### 5. Start the backend server

With `.venv` active, run from the project root (`L1-02`):

```bash
python -m uvicorn main:app --app-dir backend --reload
```

*(Or from inside `backend/`: `python -m uvicorn main:app --reload`)*

### 6. Open the Web UI and API Docs

- **Web Chat UI:** [http://localhost:8000](http://localhost:8000)
- **Interactive Swagger Docs:** [http://localhost:8000/docs](http://localhost:8000/docs)
- **Health Check:** [http://localhost:8000/health](http://localhost:8000/health)

### 7. Optional: Run the UI separately / Configure API URL

You can also open `frontend/index.html` directly in a browser or serve it on another port:
- Click **API URL** in the top-right header of the chat UI, enter your backend URL (e.g. `http://localhost:8000`), and click **Save** (saved in `localStorage`).
- Or pass it via query string: `frontend/index.html?api=http://localhost:8001`.

---

## API Reference

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/` | Serves `frontend/index.html` |
| `GET` | `/health` | Returns `{"status": "healthy"}` |
| `POST` | `/chat` | Accepts `session_id` + `message`, persists both turns, and returns structured JSON |
| `GET` | `/history/{session_id}` | Returns chronological saved messages for a session |
| `DELETE` | `/history/{session_id}` | Deletes saved messages for a session |

### Example `POST /chat`

**cURL (macOS / Linux / Git Bash):**
```bash
curl -X POST "http://localhost:8000/chat" \
  -H "Content-Type: application/json" \
  -d '{"session_id": "demo-session", "message": "Hello!"}'
```

**PowerShell (Windows):**
```powershell
Invoke-RestMethod -Method Post -Uri "http://localhost:8000/chat" `
  -ContentType "application/json" `
  -Body '{"session_id": "demo-session", "message": "Hello!"}'
```

**Response (`200 OK`):**
```json
{
  "success": true,
  "session_id": "demo-session",
  "answer": "Hi there! How can I help you today?",
  "latency": 1.12
}
```

### HTTP Status Codes

| Status | Meaning |
| --- | --- |
| `200` | Request succeeded |
| `400` | Invalid `session_id`, unsupported model, or safety-blocked prompt |
| `422` | Empty/whitespace-only or invalid request body |
| `429` | Upstream LLM rate limit reached |
| `502` | Invalid API key or upstream provider connection error |
| `503` | Missing API key configuration or all upstream models temporarily busy |
| `504` | Upstream LLM request timed out |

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
| `DATABASE_URL` | No | `sqlite:///./chatbot.db` | SQLAlchemy connection string (relative `./` resolves to `backend/`) |
| `ALLOWED_ORIGINS` | No | `*` | Comma-separated CORS allowed origins |

---

## Troubleshooting

- **`Fatal error in launcher ... Scripts\uvicorn.exe`**: Run `python -m uvicorn ...` instead of bare `uvicorn` so Windows uses the active `.venv` Python.
- **`GEMINI_API_KEY is not configured`**: Make sure `backend/.env` exists and contains your real Google AI Studio key, then restart the server.
- **`Offline` status badge in the UI**: Verify the backend is running on port `8000` (or click **API URL** in the header to point the UI to the running backend address).
- **Temporary `503` high demand errors**: The backend automatically retries across `gemini-3.5-flash-lite`, `gemini-3.1-flash-lite`, and `gemini-3.6-flash`. If all are briefly busy, wait a few seconds and try again.
