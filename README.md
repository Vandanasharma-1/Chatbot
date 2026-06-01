#  Medical RAG Chatbot

A realistic, startup-style AI chatbot application built for learning.
Powered by **RAG** (Retrieval Augmented Generation) over your medical PDFs.

---

##  Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                         USER BROWSER                            │
│                      Next.js Frontend :3000                     │
│   [Login] → [Sidebar: Sessions] → [Chat] → [Analytics]         │
└──────────────────────┬──────────────────────────────────────────┘
                       │ HTTP / Server-Sent Events (SSE)
                       │
┌──────────────────────▼──────────────────────────────────────────┐
│                    FastAPI Backend :8000                         │
│                                                                  │
│   /api/auth/*     → JWT auth (login, register, me)              │
│   /api/chat/*     → Sessions + streaming messages               │
│   /api/documents/*→ PDF upload + RAG processing                 │
│   /api/analytics/*→ Usage stats + logs                          │
│                                                                  │
│   ┌─────────────┐  ┌──────────────┐  ┌────────────────────┐   │
│   │ Auth Service│  │ Chat Service │  │    RAG Service     │   │
│   │ (JWT tokens)│  │(sessions/msg)│  │(embed/retrieve/gen)│   │
│   └─────────────┘  └──────────────┘  └────────────────────┘   │
└──────────┬──────────────────┬───────────────────┬──────────────┘
           │                  │                   │
    ┌──────▼──────┐    ┌──────▼──────┐    ┌──────▼──────┐
    │   SQLite    │    │  ChromaDB   │    │   Ollama    │
    │  :database  │    │  :8001      │    │  :11434     │
    │             │    │             │    │             │
    │ users       │    │ PDF chunks  │    │ llama3      │
    │ sessions    │    │ as vectors  │    │ (local LLM) │
    │ messages    │    │             │    │             │
    │ documents   │    └─────────────┘    └─────────────┘
    │ analytics   │
    └─────────────┘
```

---

##  Project Structure

```
medical-rag-chatbot/
│
├── backend/                    # FastAPI Python backend
│   ├── main.py                 # App entry point, middleware, routers
│   ├── requirements.txt        # Python dependencies
│   ├── .env.example            # Environment variable template
│   │
│   ├── routers/                # API endpoint handlers (HTTP layer)
│   │   ├── auth.py             # POST /login, /register, GET /me
│   │   ├── chat.py             # Sessions + streaming messages
│   │   ├── documents.py        # PDF upload + management
│   │   └── analytics.py        # Stats + logs
│   │
│   ├── services/               # Business logic (pure Python)
│   │   ├── auth_service.py     # Register, login, token verification
│   │   ├── chat_service.py     # Session management + message orchestration
│   │   └── rag_service.py      # PDF processing + retrieval + LLM streaming
│   │
│   ├── models/
│   │   └── schemas.py          # Pydantic request/response schemas
│   │
│   ├── database/
│   │   └── db.py               # SQLAlchemy models + DB connection
│   │
│   └── utils/
│       ├── logger.py           # Centralized logging setup
│       └── auth.py             # JWT creation/verification, password hashing
│
├── frontend/                   # Next.js React frontend
│   └── src/
│       ├── app/                # Next.js App Router pages
│       │   ├── layout.tsx      # Root layout with AuthProvider
│       │   ├── page.tsx        # Main chat page
│       │   ├── login/page.tsx  # Login/register page
│       │   └── analytics/page.tsx  # Analytics dashboard
│       │
│       ├── components/
│       │   ├── layout/
│       │   │   ├── Header.tsx  # Top bar with upload + user menu
│       │   │   └── Sidebar.tsx # Session list
│       │   └── chat/
│       │       ├── ChatArea.tsx     # Message list + streaming
│       │       ├── MessageBubble.tsx # Single message with sources
│       │       └── ChatInput.tsx    # Text input + send button
│       │
│       ├── hooks/
│       │   └── useAuth.ts      # Auth context + hook
│       │
│       ├── lib/
│       │   └── api.ts          # Axios API client (all backend calls)
│       │
│       └── types/
│           └── index.ts        # TypeScript type definitions
│
├── docker/
│   ├── backend.Dockerfile      # Python container recipe
│   └── frontend.Dockerfile     # Node.js container recipe
│
├── docker-compose.yml          # Orchestrates all services together
├── .gitignore
└── README.md
```

---

##  Quick Start

### Prerequisites

```bash
# 1. Install Ollama (local LLM runner)
curl -fsSL https://ollama.ai/install.sh | sh
ollama pull llama3        # Download the model (~4GB)
ollama serve              # Start Ollama server

# 2. Have Docker Desktop installed, OR Python 3.11+ and Node 20+
```

---

### Option A: Run with Docker (Recommended)

```bash
# Clone the project
cd medical-rag-chatbot

# Copy environment file
cp backend/.env.example backend/.env

# Start all services (backend + frontend + chromadb)
docker compose up --build

# Access:
# Frontend → http://localhost:3000
# Backend API docs → http://localhost:8000/docs
# ChromaDB → http://localhost:8001
```

---

### Option B: Run Locally (Development)

**Backend:**
```bash
cd backend

# Create and activate virtual environment
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Set up environment variables
cp .env.example .env
# Edit .env with your settings

# Create data directories
mkdir -p data/uploads logs

# Start the server
uvicorn main:app --reload --port 8000

# API docs available at: http://localhost:8000/docs
```

**Frontend:**
```bash
cd frontend

# Install dependencies
npm install

# Set up environment variables
cp .env.local.example .env.local

# Start development server
npm run dev

# App available at: http://localhost:3000
```

**ChromaDB:**
```bash
# Option 1: Docker (easiest)
docker run -p 8001:8000 chromadb/chroma

# Option 2: Python
pip install chromadb
chroma run --port 8001
```

---

##  Using the App

### 1. Register & Login
- Go to `http://localhost:3000`
- Register a new account
- Login with your credentials

### 2. Upload Your Medical PDF
- Click **"Upload PDF"** in the header
- Select `Medical_book.pdf` (or any medical PDF)
- Wait for processing (30-120 seconds depending on PDF size)
- You'll see "X docs ready" when complete

### 3. Start Chatting
- Click **"New Conversation"**
- Ask medical questions like:
  - "What are the symptoms of type 2 diabetes?"
  - "How does the cardiovascular system work?"
  - "What is the recommended treatment for hypertension?"
- Watch the streaming response appear token-by-token
- Expand **"sources"** to see which PDF pages were used

### 4. View Analytics
- Click **"Analytics"** in the header
- See message counts, response times
- View real-time application logs

---

##  Key Concepts Explained

### How RAG Works (Step by Step)

```
1. PDF UPLOAD
   Medical_book.pdf (500 pages)
         ↓
2. TEXT EXTRACTION
   PyPDFLoader extracts text from each page
         ↓
3. CHUNKING
   "Chapter 3: Diabetes... [1000 chars]"
   "...symptoms include polyuria... [1000 chars]"
   Each chunk overlaps 200 chars with the next
         ↓
4. EMBEDDING
   each chunk → SentenceTransformer → [0.23, -0.11, 0.87, ...] (384 numbers)
   These numbers capture the MEANING of the text
         ↓
5. STORAGE
   ChromaDB stores (text, vector, metadata) for each chunk
   
═══════════ (happens once at upload) ══════════════


6. USER ASKS: "What causes diabetes?"
         ↓
7. QUERY EMBEDDING
   "What causes diabetes?" → [0.21, -0.09, 0.85, ...] (same model!)
         ↓
8. SIMILARITY SEARCH
   ChromaDB finds 5 chunks whose vectors are closest to query vector
   = the 5 most semantically relevant passages
         ↓
9. CONTEXT INJECTION
   System: "You are a medical assistant..."
   Context: "[chunk 1 text] [chunk 2 text] ..."
   User: "What causes diabetes?"
         ↓
10. LLM GENERATION (Ollama streaming)
    Token by token → frontend shows typing effect
         ↓
11. SAVE TO DATABASE
    Both user message and AI response saved to SQLite
```

---

### How Session IDs Work

```
User has 3 conversations:
  session_id: "550e8400-e29b"  → "Diabetes questions"
  session_id: "7c8b9d2a-f1e3"  → "Heart disease research"
  session_id: "3a4b5c6d-7e8f"  → "Drug interactions"

Each session stores all its messages in the DB:
  messages table:
  ┌────────────┬───────────┬──────────────────────────────┐
  │ session_id │ role      │ content                      │
  ├────────────┼───────────┼──────────────────────────────┤
  │ 550e8400   │ user      │ "What causes diabetes?"      │
  │ 550e8400   │ assistant │ "Diabetes is caused by..."   │
  │ 550e8400   │ user      │ "What about Type 1?"         │
  │ 550e8400   │ assistant │ "Type 1 diabetes is..."      │
  └────────────┴───────────┴──────────────────────────────┘

UUID advantages over integer IDs (1, 2, 3...):
  ✓ Can't guess other users' session IDs
  ✓ Doesn't expose total session count
  ✓ Safe to put in URLs
  ✓ Can generate without database (useful in distributed systems)
```

---

### How Streaming Works

```
BACKEND (FastAPI):
  POST /api/chat/sessions/abc/stream
  → Returns StreamingResponse
  → Sends SSE events as Ollama generates tokens:

  data: {"token": "Diabetes", "done": false}
  data: {"token": " is", "done": false}
  data: {"token": " a", "done": false}
  data: {"token": " chronic", "done": false}
  ...
  data: {"token": "", "done": true, "sources": [...]}

FRONTEND (Next.js):
  const response = await fetch('/api/chat/sessions/abc/stream')
  const reader = response.body.getReader()
  
  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    
    // Parse the SSE chunk
    const token = parseToken(value)
    
    // Update React state → UI updates instantly
    setMessage(prev => prev + token)  ← This causes re-render!
  }

WHY THIS FEELS FAST:
  User sees first word in ~500ms instead of waiting 15s for full response
```

---

### How JWT Authentication Works

```
1. LOGIN:
   POST /api/auth/login { username, password }
   Server checks password hash → creates JWT token
   JWT payload: { user_id: 42, username: "john", exp: 1234567890 }
   Response: { access_token: "eyJhbGciOiJIUzI1NiJ9..." }

2. STORAGE:
   Frontend: localStorage.setItem('auth_token', token)

3. SUBSEQUENT REQUESTS:
   Every API call includes: Authorization: Bearer eyJhbGciOiJIUzI1NiJ9...
   Backend decodes token → extracts user_id → loads user from DB

4. EXPIRY:
   Token expires after 60 minutes
   User must login again (or use refresh tokens in production)

WHY NOT PASSWORDS ON EVERY REQUEST:
  ✓ Passwords are sensitive, tokens are safer to transmit
  ✓ Tokens can expire (passwords can't "expire")
  ✓ Tokens can be revoked (add to blocklist)
  ✓ Tokens work across services (microservices, mobile apps)
```

---

### How Logging Works

```
Every action generates a log entry:

2024-01-15 14:23:01 | INFO     | chat_service  | Message processed in 2340ms
2024-01-15 14:23:01 | INFO     | rag_service   | event=rag_query results=4 time_ms=234
2024-01-15 14:23:01 | INFO     | main          | POST /api/chat/sessions/abc/stream - 200 - 2341ms
2024-01-15 14:23:55 | ERROR    | rag_service   | ChromaDB connection timeout

Log files:
  logs/app.log      → All logs (rotates at 10MB, keeps 5 files)
  logs/errors.log   → Only errors (for quick health checks)

In production, logs are shipped to:
  - CloudWatch (AWS)
  - Stackdriver (GCP)
  - Datadog / Papertrail / Logtail
```

---

##  Configuration Reference

### Backend (`backend/.env`)
| Variable | Default | Description |
|----------|---------|-------------|
| `SECRET_KEY` | `dev-key` | JWT signing secret (change in production!) |
| `DATABASE_URL` | `sqlite:///./data/chatbot.db` | Database connection string |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama server URL |
| `OLLAMA_MODEL` | `llama3` | Model to use (llama3, mistral, phi3) |
| `CHROMA_HOST` | `localhost` | ChromaDB host |
| `CHROMA_PORT` | `8001` | ChromaDB port |
| `EMBEDDING_MODEL` | `all-MiniLM-L6-v2` | Sentence transformer model |
| `LOG_LEVEL` | `INFO` | Logging verbosity |

---

## 🐛 Troubleshooting

### "Cannot connect to Ollama"
```bash
# Make sure Ollama is running
ollama serve

# Check if the model is downloaded
ollama list

# Pull the model if not present
ollama pull llama3
```

### "ChromaDB connection error"
```bash
# Start ChromaDB
docker run -p 8001:8000 chromadb/chroma

# Or check if it's running
curl http://localhost:8001/api/v1/heartbeat
```

### "Slow responses"
- First response is always slower (model warm-up)
- Try a smaller model: `OLLAMA_MODEL=phi3` in `.env`
- Check `logs/app.log` for timing info

### "PDF not being searched"
- Check `documents` page - is `processed: true`?
- Check logs for embedding errors
- Make sure PDF contains selectable text (not scanned images)

---

##  Learning Exercises

Once you get the basic app running, try these:

1. **Add conversation summarization**: When a session gets long (>20 messages),
   summarize older messages to save context window space.

2. **Multiple document support**: Allow the user to choose WHICH document
   to search, not just the most recent one.

3. **Better session titles**: Use the LLM to generate a better title from
   the first message instead of just truncating it.

4. **Response caching**: If the same question is asked twice, return the
   cached response instead of calling the LLM again.

5. **Switch to PostgreSQL**: Change `DATABASE_URL` to a PostgreSQL connection
   string and see how easy it is with SQLAlchemy.

---

##  How This Relates to Real Company Code

| This Project | Real Production App |
|-------------|---------------------|
| SQLite | PostgreSQL + read replicas |
| Local ChromaDB | Pinecone / Weaviate cloud |
| Ollama (local) | OpenAI API / Anthropic API |
| localStorage tokens | httpOnly secure cookies |
| File-based logs | CloudWatch / Datadog |
| Docker Compose | Kubernetes + Helm charts |
| Single server | Load balancer + auto-scaling |
| Manual deploys | CI/CD pipeline (GitHub Actions) |

The **patterns** are identical. Only the scale differs.
