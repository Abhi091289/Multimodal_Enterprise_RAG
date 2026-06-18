# 🧠 Enterprise Multi-Modal RAG Knowledge Assistant

A production-grade RAG system with **100% free models** — no paid APIs required.
Built with LangChain · LlamaIndex · ChromaDB · BGE embeddings · Groq · Gemini · LLaVA · RAGAS

---

## ✨ Features

| Feature | Implementation |
|---|---|
| Multi-modal ingestion | PDF, DOCX, PPTX, TXT, MP3, WAV |
| Image understanding | LLaVA 7B via Ollama (local) or Gemini 1.5 Flash |
| Text embeddings | BAAI/bge-large-en-v1.5 (local, free) |
| Multi-modal embeddings | CLIP ViT-B/32 (local, free) |
| LLM generation | Llama 3.3 70B via Groq (free API) |
| Long-context fallback | Gemini 1.5 Flash (free API, 1M ctx) |
| Reranking | ms-marco-MiniLM CrossEncoder (local, free) |
| Vector database | ChromaDB (local persistent) |
| Auth | JWT with RBAC (Admin/Editor/Viewer) |
| Department filtering | Namespace-level access control |
| Evaluation | RAGAS (faithfulness, relevancy, precision, recall) |
| Frontend | React + Vite + Tailwind |
| Streaming | Server-Sent Events (SSE) |

---

## 🚀 Quick Start (5 minutes)

### 1. Clone & setup

```bash
git clone <your-repo>
cd enterprise-rag
cp .env.example .env
```

### 2. Get free API keys (2 minutes)

| Service | URL | Free tier |
|---|---|---|
| **Groq** | https://console.groq.com | 14,400 req/day |
| **Google AI Studio** | https://aistudio.google.com | 1,500 req/day |

Edit `.env` and fill in your keys:
```env
GROQ_API_KEY=gsk_...
GOOGLE_API_KEY=AIza...
JWT_SECRET_KEY=run: python -c "import secrets; print(secrets.token_hex(32))"
```

### 3. Install Python dependencies

```bash
python -m venv venv
venv/Scripts/activate  
pip install -r requirements.txt
```

### 4. Start the backend

```bash
python main.py
```
API is running at **http://localhost:8000** · Swagger docs at **http://localhost:8000/docs**

### 5. Start the frontend (new terminal)

```bash
cd frontend
npm install
npm run dev
```
Frontend is running at **http://localhost:5173**

---

## 🎥 Optional: Vision model (LLaVA via Ollama)

For image captioning during document ingestion:

```bash
# Install Ollama: https://ollama.com
curl -fsSL https://ollama.com/install.sh | sh

# Pull LLaVA model (~4.7GB)
ollama pull llava:7b

# Start Ollama (runs in background)
ollama serve
```

> **Alternative**: Set `use_gemini_vision=true` when uploading to use the free Gemini API instead. No local model needed.

---

## 🔑 Default Accounts

| Username | Password | Role | Access |
|---|---|---|---|
| `admin` | `admin123` | Admin | Everything |
| `alice` | `user123` | Editor | Engineering dept |
| `bob` | `user123` | Viewer | Finance dept (query only) |

---

## 📁 Project Structure

```
enterprise-rag/
├── main.py                    # FastAPI app entry point
├── config.py                  # All settings (env vars)
├── requirements.txt
├── .env.example
│
├── ingestion/
│   ├── document_loader.py     # PDF/DOCX/PPTX → text + images
│   ├── chunker.py             # Semantic chunking
│   ├── embedder.py            # BGE-Large + CLIP embeddings
│   ├── vision_captioner.py    # LLaVA / Gemini image captions
│   ├── audio_transcriber.py   # faster-whisper transcription
│   └── pipeline.py            # Full ingestion orchestration
│
├── retrieval/
│   ├── vectorstore.py         # ChromaDB setup
│   ├── retriever.py           # Retrieval + RBAC filtering
│   └── reranker.py            # CrossEncoder reranking
│
├── generation/
│   ├── llm.py                 # Groq + Gemini model setup
│   ├── prompts.py             # System prompts
│   └── rag_chain.py           # Full RAG chain (streaming)
│
├── auth/
│   ├── models.py              # User models + in-memory DB
│   ├── jwt_handler.py         # JWT create/verify
│   └── rbac.py                # Permission dependencies
│
├── api/routes/
│   ├── auth.py                # /api/auth/*
│   ├── ingest.py              # /api/ingest/*
│   ├── query.py               # /api/query/*
│   └── admin.py               # /api/admin/*
│
├── evaluation/
│   ├── ragas_eval.py          # RAGAS evaluation pipeline
│   └── golden_dataset.json    # Test Q&A pairs
│
├── frontend/                  # React + Vite + Tailwind
│   ├── src/
│   │   ├── pages/
│   │   │   ├── Login.jsx      # Auth page
│   │   │   ├── Chat.jsx       # Streaming chat with citations
│   │   │   ├── Documents.jsx  # Upload + document library
│   │   │   └── Admin.jsx      # RAGAS scores + analytics
│   │   ├── components/
│   │   │   └── Layout.jsx     # Sidebar navigation
│   │   ├── api.js             # Axios client + SSE streaming
│   │   └── AuthContext.jsx    # Auth state management
│
└── docker-compose.yml
```

---

## 🔌 API Reference

### Auth
```
POST /api/auth/login          # Get JWT token
GET  /api/auth/me             # Current user
GET  /api/auth/users          # List users (Admin)
POST /api/auth/users          # Create user (Admin)
```

### Ingestion
```
POST   /api/ingest/upload        # Upload file (multipart)
GET    /api/ingest/status/{id}   # Poll job status
GET    /api/ingest/documents     # List documents
DELETE /api/ingest/documents     # Delete document (Admin)
GET    /api/ingest/stats         # Vector store stats
```

### Query
```
POST /api/query/              # Full answer (non-streaming)
POST /api/query/stream        # Streaming SSE response
POST /api/query/clear-memory  # Clear conversation history
```

### Admin
```
GET  /api/admin/stats         # Dashboard stats
POST /api/admin/eval/run      # Trigger RAGAS evaluation
GET  /api/admin/eval/results  # Get evaluation results
GET  /api/admin/eval/status   # Check if eval is running
```

---

## 🧪 Generate Your Own Golden Dataset

```bash
# After ingesting some documents:
python -c "
from evaluation.ragas_eval import generate_golden_dataset
generate_golden_dataset(num_questions_per_chunk=3)
print('Golden dataset created!')
"
```

---

## 🐳 Docker Deployment

```bash
cp .env.example .env
# Fill in your API keys in .env

docker-compose up --build
```

- Backend: http://localhost:8000
- Frontend: http://localhost:5173

---



## 📦 Tech Stack (All Free)

| Component | Technology |
|---|---|
| Primary LLM | Llama 3.3 70B via Groq |
| Long-context LLM | Gemini 1.5 Flash |
| Embeddings | BAAI/bge-large-en-v1.5 |
| Multi-modal embed | CLIP ViT-B/32 |
| Vision | LLaVA 1.6 7B (Ollama) |
| Audio | faster-whisper large-v3 |
| Reranker | ms-marco-MiniLM CrossEncoder |
| Vector DB | ChromaDB |
| Evaluation | RAGAS + Groq judge |
| Backend | FastAPI + Python 3.11 |
| Frontend | React 18 + Vite + Tailwind |
