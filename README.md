**HR Policy Assistant (Agentic RAG)**  
An internal HR chatbot that answers employee policy questions using retrieval-augmented generation (**PostgreSQL + pgvector + Google Gemini**) and performs strictly guarded actions on the authenticated employee's behalf (checking leave balances and drafting leave requests for explicit confirmation).  
![](data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAnEAAAACCAYAAAA3pIp+AAAABmJLR0QA/wD/AP+gvaeTAAAACXBIWXMAAA7EAAAOxAGVKw4bAAAANklEQVR4nO3OQQmAABRAsSeYxZy/lHd7GMACBrCCNxG2BFtmZquOAAD4i3Ot7mr/egIAwGvXA7GTBde8bLBeAAAAAElFTkSuQmCC)  
**Roles & Capabilities**  
| | | |  
|-|-|-|  
| **Role** | **Capabilities** | **Restrictions** |   
| **Admin** | Add/remove (soft-delete) HR & Employee accounts, view per-user AI token usage dashboard, view full audit log | Cannot upload, edit, or delete policy documents; cannot access HR or Employee endpoints |   
| **HR** | Upload, edit, and hard-delete policy documents (immediately wipes vectors), review leave request inbox (approve/reject), browse employee chat sessions (with cited sources & tool calls) | Cannot manage user accounts or view Admin dashboards |   
| **Employee** | Chat with HR assistant, resume or start chat sessions, review & confirm drafted leave requests via modal popup, view own leave balances & requests | Cannot access other employees' sessions, balances, or requests; cannot reach HR or Admin routes |   
   
![](data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAnEAAAACCAYAAAA3pIp+AAAABmJLR0QA/wD/AP+gvaeTAAAACXBIWXMAAA7EAAAOxAGVKw4bAAAANElEQVR4nO3OQQmAABRAsSdYxKY/jbnMIJ7FCt5E2BJsmZmt2gMA4C+Otbqr8+sJAACvXQ85TgYRMv3/cwAAAABJRU5ErkJggg==)  
**Quick Start (Docker Compose)**  
**Prerequisites**  
- Docker & Docker Compose  
- A free **Google Gemini API key** from [Google AI Studio](https://aistudio.google.com "https://aistudio.google.com")  
**1. Configure Environment**  
cp .env.example .env  
   
Edit .env and set your GEMINI_API_KEY (and a strong 32+ byte JWT_SECRET).  
**2. Start the Full Stack**  
docker-compose up --build  
   
On startup, the backend automatically initializes PostgreSQL + pgvector, runs the idempotent seed script (app/seed/seed_data.py), creates initial accounts and leave balances, and embeds the 3 sample policy documents in backend/app/seed/policies/.  
- **Frontend:** http://localhost:3000  
- **Backend API / Swagger UI:** http://localhost:8000/docs  
**3. Seeded Accounts**  
| | | |  
|-|-|-|  
| **Role** | **Email** | **Password** |   
| **Admin** | admin@company.com | admin123 |   
| **HR** | hr@company.com | hr123 |   
| **Employee** | alice@company.com | employee123 |   
| **Employee** | bob@company.com | employee123 |   
   
**Architecture Overview**  
React + Vite (Nginx :3000)  
         │  HTTP JSON + Authorization: Bearer <JWT>  
         ▼  
 FastAPI Backend (:8000)  
   ├── core/       Config, bcrypt + PyJWT + HTTPBearer RBAC, Redis rate limit & daily token budget  
   ├── models/     9 SQLAlchemy 2.0 tables (UUID PKs, pgvector Vector(768) HNSW index)  
   ├── services/   Auth, User, Audit, Leave, Policy RAG, async Gemini client, 3-tool Agent  
   └── routers/    /auth, /chat, /leave-*, /hr/*, /admin/*  
         │                       │                       │  
         ▼                       ▼                       ▼  
 PostgreSQL 15 + pgvector     Redis 7             Google Gemini API  
 (users, policies, chunks,    (per-minute RPM     (chat fallback chain,  
  leave, chat, audit, usage)   & daily token cap)  summarizer, embeddings)  
   
![](data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAnEAAAACCAYAAAA3pIp+AAAABmJLR0QA/wD/AP+gvaeTAAAACXBIWXMAAA7EAAAOxAGVKw4bAAAAM0lEQVR4nO3OUQmAQBBAwSdcjsu6HYxoDsEK/okwk2COmdnVGQAAf3GtalX76wkAAK/dDxFWBDkFf6+SAAAAAElFTkSuQmCC)  
**Key Decisions & Trade-offs**  
1. **JWT Auth Without Refresh Tokens (Deliberate Omission):**  
   
 Access tokens are HS256-signed JWTs with a 60-minute expiry (JWT_EXPIRE_MINUTES). Refresh token rotation/revocation is deliberately omitted per the assessment guidelines rather than shipping a half-implemented flow. Every authenticated request still verifies User.is_active == True in PostgreSQL so removed users are locked out immediately (401).  
2. **Soft Delete for Users vs. Hard Delete for Policy Documents:**  
  - **Users (** **is_active** **, ** **deleted_date** **):** Soft-deleted so audit_logs, token_usage, and leave_requests retain referential integrity for the Admin dashboard. A partial unique index (UNIQUE (email) WHERE is_active = true) lets Admins re-add a previously removed email cleanly.  
  - **Policies (** **ON DELETE CASCADE** **):** Hard-deleted from policy_documents, immediately cascading to policy_chunks in the same PostgreSQL transaction so zero stale vectors remain queryable.  
3. **768-Dim ** **pgvector** ** Embeddings (** **gemini-embedding-001** **):**  
 gemini-embedding-001 defaults to 3072 dimensions, which exceeds pgvector's standard 2000-dim HNSW index cap. Using Matryoshka truncation (output_dimensionality=768) enables fast native HNSW vector_cosine_ops indexing with 4× lower storage and strong retrieval quality.  
4. **Server-Side Tool Binding & Confirmation Modal:**  
   
 The agent exposes exactly 3 tools (search_policy, get_employee_leave_balance, draft_leave_request). None accept an employee_id parameter—identity is injected strictly from the verified JWT. draft_leave_request never writes to PostgreSQL; it returns a structured draft that opens an editable confirmation modal in React before calling POST /leave-requests.  
5. **Redis Fixed-Window Rate Limit & Daily Token Budget:**  
  - Request rate limit: 10 chat requests / 60s per user_id (INCR + EXPIRE in a pipeline) → returns 429 + logs RATE_LIMIT_HIT.  
  - Daily token budget: 50,000 tokens / UTC day per user_id (INCRBY + EXPIRE 86400) → returns 429 + logs TOKEN_BUDGET_EXCEEDED.  
  - *Trade-off:* Soft pre-check + post-increment is simple and reliable, though concurrent requests right at the 50k boundary can slightly overshoot on that final turn.  
6. **Async External I/O & CORS:**  
   
 All Gemini SDK calls run via asyncio.to_thread (and Redis via redis.asyncio) so slow upstream LLM calls never block FastAPI's event loop. CORS explicitly whitelists only local frontend origins (localhost:3000, localhost:5173, 127.0.0.1:5173).  
![](data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAnEAAAACCAYAAAA3pIp+AAAABmJLR0QA/wD/AP+gvaeTAAAACXBIWXMAAA7EAAAOxAGVKw4bAAAANUlEQVR4nO3OMQ2AUBBAsUfyVTCg9UygEBVsWGAjJK2CbjNzVGcAAPzFtapV7V9PAAB47X4AEWIEM8iQs0EAAAAASUVORK5CYII=)  
**If I Had More Time**  
1. **Hybrid Search + Reranker:** Combine pgvector cosine similarity with PostgreSQL full-text search (tsvector/BM25) and a cross-encoder reranker to widen the relevance gap between true matches and near-misses (e.g., *"pet insurance"* vs.  *"health insurance"*).  
2. **Production Auth & Migrations:** Add rotated HttpOnly refresh tokens with revocation, HTTPSRedirectMiddleware behind a TLS reverse proxy, and Alembic migrations instead of Base.metadata.create_all.  
3. **SSE Streaming & Live UI Updates:** Stream assistant responses via Server-Sent Events (showing live model/tool progress while thinking) and push real-time updates to HR's leave inbox.  
4. **Richer Document Ingestion & E2E Tests:** Support PDF/DOCX uploads, row-level locking on leave approvals, and Playwright end-to-end browser tests across all three roles.  
![](data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAnEAAAACCAYAAAA3pIp+AAAABmJLR0QA/wD/AP+gvaeTAAAACXBIWXMAAA7EAAAOxAGVKw4bAAAANUlEQVR4nO3OMQ2AABAAsSNhZscZXlheJwqQgQU2QtIq6DIze3UGAMBf3Gu1VcfXEwAAXrseop8EQrmJduIAAAAASUVORK5CYII=)  
