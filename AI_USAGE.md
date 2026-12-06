# AI Usage & Design Decisions


## Key Architecture & AI Decisions

### 1. Soft Delete vs. Hard Delete for Users
I chose **soft delete** (`is_active = False` + `deleted_date`) instead of hard delete when removing user accounts. With hard delete, deleting an HR or Employee user would break historical attribution—for example, you would end up seeing policy documents uploaded by `NULL`, or lose user details in `audit_logs` and the Admin AI usage dashboard. Soft delete keeps all foreign keys intact while immediately invalidating the user's JWT (`get_current_user` checks `is_active == True`), and a partial unique index on active emails still allows re-adding a removed email later.

### 2. Managing Conversation Context (Sliding Window + Incremental Summarization)
To maintain conversation continuity without letting token usage grow unbounded on long sessions, I combined a **sliding window of 6 messages** with **incremental rolling summarization**:
* The last **6 messages** are always passed verbatim so immediate follow-up questions keep full detail.
* Once older messages roll past the 6-message window (or unsummarized text exceeds ~**1,500 tokens**), the summarizer folds only the newly rolled-off slice into `chat_sessions.summary` and updates `summarized_message_count`—so older messages are never re-summarized from scratch.
* **Trade-off:** This adds a small extra LLM call on long sessions and can compress minor wording from much earlier turns, but keeps prompt size bounded (O(1)) and remembers earlier facts like leave dates or balances. If the summarizer hits a quota limit, the system gracefully falls back to the sliding window + existing summary instead of failing the chat.

### 3. Gemini Model Selection & Fallback Strategy
I split models by responsibility across three separate roles so lightweight tasks never consume chat quota:
* **Embeddings:** `gemini-embedding-001` (`output_dimensionality=768`) for vectorizing policy chunks and search queries in `pgvector`.
* **Summarization (2 models):** `gemini-3.5-flash-lite` (primary, 500 RPD) with `gemini-2.5-flash-lite` as fallback.
* **Chat & Tool Calling (4 models):** Originally, I prioritized the heavier thinking models (`gemini-4-hydrogen` and `gemini-3.8-flash`) ahead of lighter/faster models (`gemini-3.6-flash`, `gemini-3.1-flash-lite`). However, during live testing I found that heavy free-tier demand on those models caused frequent `503 UNAVAILABLE` and `504 DEADLINE_EXCEEDED` timeouts, making chat extremely slow. I changed the strategy to prioritize faster models first (`gemini-3.6-flash` → `gemini-3.1-flash-lite`), keep the heavier models as fallback (`gemini-4-hydrogen` → `gemini-3.8-flash`), lower the upstream timeout to 12 seconds, use `ThinkingLevel.LOW`, and stick to the working model across tool iterations within a turn.

### 4. Redis Rate Limiting & Daily Token Budget
I used Redis for two controls per user:
* **Request Rate Limit (Fixed Window):** `10` chat messages per `1` minute per user (returns `429` + logs `RATE_LIMIT_HIT`).
* **Daily Token Budget:** `50,000` total tokens per user per UTC day across all models (returns `429` + logs `TOKEN_BUDGET_EXCEEDED`, resetting automatically at midnight UTC).

**Fixed Window vs. Sliding Window Trade-off:**  
The Fixed Window strategy is very light on memory and simple to implement (`INCR` + `EXPIRE`), though it has a known edge-case drawback: a user could send 10 requests in the last second of one minute and 10 requests in the first second of the next minute, causing the system to receive 20 requests in 2 seconds. A Sliding Window solves this by storing request timestamps in a Redis Sorted Set and removing entries older than 60 seconds, but it consumes more memory and complexity. For an internal HR chatbot, Fixed Window is the ideal fit.

### 5. Confidence / Relevance Threshold (`0.63`)
Finding the right similarity threshold was tricky because cosine similarity scores with `gemini-embedding-001` (768 dims) sit in a fairly narrow range between real HR matches and loosely related missing topics. I ran empirical similarity tests across 4 representative queries:
* `"How many sick days do I get?"` → **`0.7373`** *(in-policy)*
* `"Health Insurance"` → **`0.6622`** *(short in-policy query)*
* `"What is the pet insurance policy?"` → **`0.6333`** *(missing HR topic — near-miss)*
* `"Who won the World Cup?"` → **`0.4802`** *(off-topic)*

Testing `0.55` produced false-positive citations on missing topics, while `0.70` caused false negatives on short valid queries. I set **`RAG_SIMILARITY_THRESHOLD = 0.63`** as a practical balance for this corpus (configurable via `.env`). With more time, I would run a larger labeled evaluation set (50–200 queries) and pair vector search with keyword search + a reranker for sharper separation.

### 6. Preventing the AI from Accessing Other Users' Data (UUIDs & Server-Side Identity)
To make sure the assistant can never read or act on another employee's data:
* **UUIDs for User IDs:** Every user (as well as chat sessions and leave requests) uses a random `UUIDv4` instead of sequential integers (`1, 2, 3...`), preventing ID guessing or enumeration.
* **Zero `user_id` Access for the AI:** None of the agent's tools accept a `user_id` or `employee_id` parameter (`get_employee_leave_balance` takes empty `{}` arguments). Instead, the backend resolves the logged-in user strictly server-side from the verified JWT via `get_current_user` / `require_employee` and injects `employee.id` directly into tool execution—so even if a prompt injection tries to ask for another employee's balance or spoof an ID, the AI has no way to reach anyone else's records.
