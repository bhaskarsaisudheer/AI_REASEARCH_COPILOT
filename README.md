# Research Copilot

Multi-agent research workspace. A FastAPI orchestrator routes each turn to research, planning, and writing agents. Those agents call tools against a ChromaDB memory. A model router sends research to Llama 3.3 when that endpoint is up, and planning or writing to OpenAI.

```mermaid
flowchart LR
  UI[Next.js workspace] --> API[FastAPI]
  API --> Orchestrator
  Orchestrator --> Router[Model router]
  Router --> OpenAI
  Router --> Llama[Llama 3.3]
  Orchestrator --> Agents[Research, plan, write]
  Agents --> Tools[search_memory and save_note]
  Tools --> Chroma[(ChromaDB)]
  API --> Postgres[(PostgreSQL)]
```

The desk is running locally at [http://127.0.0.1:3000](http://127.0.0.1:3000). The API is at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

## Stack

| Piece | Role |
| --- | --- |
| Next.js | Research desk: sessions, transcript, run trace, memory |
| FastAPI | Orchestrator, tool calling, model routing |
| ChromaDB | Semantic memory over document chunks |
| PostgreSQL | Sessions, messages, and original documents in Docker |
| SQLite | Same schema for a local run when `DATABASE_URL` is unset |
| OpenAI | Planning and writing. Optional embeddings |
| Llama 3.3 | Research turns through an OpenAI-compatible endpoint |
| Docker Compose | Postgres, API, desk, and an optional Ollama profile |

## What a turn does

1. The orchestrator saves the user message and chooses research, planning, writing, or a combination.
2. Semantic search pulls matching chunks from ChromaDB into the prompt.
3. Each specialist can call `search_memory` or `save_note`.
4. Research output is passed into planning, then into writing.
5. The transcript, tool trace, and sources are stored with the session.

An empty library is seeded with four starter notes: model routing, ChromaDB memory, the three agents, and a one-week evaluation. Ask from the welcome prompts and those notes come back as sources.

With no `OPENAI_API_KEY` and no Llama endpoint, a turn still searches memory and labels itself `retrieval-only`. It does not invent a generated answer. The header pills show OpenAI and Llama as offline until those providers answer.

## Project layout

```
backend/app
  agents/        orchestrator, specialist prompts, tool loop
  llm/           OpenAI and Llama clients, routing policy
  rag/           chunking, embeddings, ChromaDB store
  routers/       sessions, memory, health
  services/      documents and starter library
frontend/        Next.js desk
docker-compose.yml
.env.example
```

## Run locally

This is the setup already running on this machine. It uses SQLite at `backend/data/copilot.db`.

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

```bash
cd frontend
npm install
npm run dev
```

Open [http://localhost:3000](http://localhost:3000).

## Run with Docker

Docker Compose is the full stack: PostgreSQL, the API, and the Next.js desk. Docker was not available on the machine used to build this project, so Compose itself has not been started here.

```bash
cp .env.example .env
docker compose up --build
```

Open [http://localhost:3000](http://localhost:3000). API docs are at [http://localhost:8000/docs](http://localhost:8000/docs). The first backend start downloads the local embedding model into the `model-cache` volume.

### Llama 3.3

Llama is reached through an OpenAI-compatible base URL. The default inside Compose is Ollama on the host at `http://host.docker.internal:11434/v1`, model `llama3.3`.

```bash
ollama pull llama3.3
```

`llama3.3` is the 70B model. For a laptop, set `LLAMA_MODEL` to a smaller tag you have pulled. To run Ollama in Compose instead:

```bash
docker compose --profile llama up -d ollama
docker compose exec ollama ollama pull llama3.3
```

Then set `LLAMA_BASE_URL=http://ollama:11434/v1` in `.env` and recreate the backend.

In `auto` mode, research turns use Llama when `/v1/models` answers, and planning or writing use OpenAI. If only one provider is up, every agent uses it.

## Configuration

Copy `.env.example` to `.env` when you want keys. Leave `DATABASE_URL` unset for the local SQLite run. Compose sets PostgreSQL itself.

| Variable | Purpose |
| --- | --- |
| `OPENAI_API_KEY` | Enables OpenAI for planning, writing, and routing |
| `OPENAI_MODEL` | Chat model, default `gpt-4o-mini` |
| `LLAMA_BASE_URL` | OpenAI-compatible Llama endpoint |
| `LLAMA_MODEL` | Default `llama3.3` |
| `ROUTING_MODE` | `auto`, `openai`, or `llama` |
| `EMBEDDING_BACKEND` | `local` MiniLM, or `openai` |
| `CORS_ORIGINS` | Desk origins, including `localhost` and `127.0.0.1` |

## Tests

```bash
make test
```

Tests use SQLite and a deterministic hash embedding so they do not download a model or call OpenAI. The latest run was 17 passed.

A live check against the running API also passed: health, four seeded documents, a ChromaDB search with the memory note ranked first, and a full turn that returned `event: done` with ChromaDB passages and no error event.
