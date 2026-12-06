# SevaAI Project Architecture

This document describes the current implementation in this workspace. The diagrams show the request flow implemented by the React and FastAPI code.

## System overview

```mermaid
flowchart LR
    Citizen["Citizen / Admin"]
    Browser["React + Vite UI<br/>App.jsx, pages, components"]
    APIClient["Axios API client<br/>services/api.js"]
    FastAPI["FastAPI application<br/>backend/main.py"]
    Routers["API routers<br/>chat, schemes, eligibility,<br/>services, admin, translations, speech"]
    DB[("SQLAlchemy database<br/>SQLite by default")]
    Embed["SentenceTransformer<br/>embeddings"]
    LLM["Configured LLM provider<br/>optional external or local model"]
    Translate["Translation service<br/>curated terms + provider fallback"]
    Official["Official government source URLs"]

    Citizen --> Browser
    Browser --> APIClient
    APIClient --> FastAPI
    FastAPI --> Routers
    Routers --> DB
    Routers --> Embed
    Routers --> LLM
    Routers --> Translate
    Official --> Routers
```

## Citizen chat request flow

```mermaid
flowchart TD
    A["User submits a message<br/>Home.jsx"] --> B["POST /api/chat<br/>api.js -> routers/chat.py"]
    B --> C["Load or create session<br/>and conversation context"]
    C --> D["Scrub sensitive values<br/>extract profile details"]
    D --> E["Classify intent"]

    E -->|Greeting, thanks, short dialogue| F["Localized response template"]
    E -->|General non-civic question| G["Configured general-chat model"]
    G -->|Model unavailable| H["Clear unavailable response"]
    E -->|Nearby service request| I["Search CivicCenter records"]
    E -->|Scheme or civic question| J["Translate query as needed<br/>and choose category"]
    J --> K["RAG search over approved,<br/>active SchemeChunk records"]
    K --> L{"Evidence sufficient?"}
    L -->|No| M["Abstain: verified information unavailable"]
    L -->|Yes| N["Grounded response generation<br/>using retrieved scheme context"]
    N --> O["Validate answer against context"]
    O --> P["Build official source citations"]
    F --> Q["Return ChatResponse"]
    H --> Q
    I --> Q
    M --> Q
    P --> Q
    Q --> R["Display answer, sources,<br/>follow-ups and status in chat"]
```

### What happens in chat

1. `frontend/src/pages/Home.jsx` sends the message, selected language/category, and a browser-session ID through `frontend/src/services/api.js`. The browser also sends an HttpOnly session-owner cookie.
2. `backend/routers/chat.py` loads only sessions matching the cookie owner, scrubs PII (including bank-account numbers), recursively sanitizes profile values, extracts profile facts, and calls the rule-based intent recognizer.
3. Greetings and other simple turns can use local response templates. Non-civic general questions bypass civic RAG and use `LLMEngine.generate_general_response()`. If no configured model can answer, the API reports that limitation instead of making up an answer.
4. Scheme and civic questions use the RAG pipeline. It selects only active schemes and chunks marked approved, scores their relevance, and returns a bounded set of scheme sections. Missing evidence leads to an abstention.
5. For a supported civic answer, the response generator uses the retrieved context; the answer validator checks the generated answer against that context. The API returns sources, retrieval metadata, and the answer to the UI.
6. Conversation messages and compact context are stored by `ConversationManager` in the database. The browser keeps the active session ID in `sessionStorage`; session IDs are high-entropy, and the database stores a hash of the separate owner-cookie token.

The chat retrieval endpoint currently passes a similarity cutoff of `0.60`. The RAG module also supports keyword overlap and metadata/category ranking; it is not a plain keyword lookup.

## Other feature flows

| Feature | Frontend | API and backend flow |
|---|---|---|
| Browse schemes | `frontend/src/pages/Schemes.jsx` | `GET /api/schemes` filters active schemes by approval status, category, and search text. The serializer translates display fields for the requested language. |
| Scheme details | Scheme cards/details | `GET /api/schemes/{scheme_id}` returns a translated scheme record. |
| Check eligibility | `frontend/src/pages/Eligibility.jsx` | `POST /api/eligibility/check` loads the selected active scheme and evaluates its structured `eligibility_rules` with the deterministic `EligibilityEngine`. Results are `MATCHED`, `NOT_MATCHED`, or `UNKNOWN`. |
| Required documents | `frontend/src/pages/Documents.jsx` | Uses scheme information and the document utilities to present listed documents. Listed items are not automatically a guarantee that every item is mandatory. |
| Nearby service centres | `frontend/src/pages/NearbyServices.jsx` | `GET /api/services/nearby` searches the `CivicCenter` table by location fields or coordinates; GPS results are ordered using Haversine distance. |
| Interface language | Header and language selector | `POST /api/translations/interface` dynamically translates interface labels for Telugu, Malayalam, Marathi, or Punjabi when a bundled translation is unavailable. Scheme and response translation is handled in the backend translation pipeline. |
| Speech output | Chat message controls | `POST /api/speech/tts` generates audio for supported text/language requests. |
| Admin scheme/source management | `frontend/src/pages/Admin.jsx` | `/api/admin/*` handles username/password sign-in, session checks, authenticated password changes, scheme edits, source ingestion, review/approval, activation/deactivation, and logout. Protected operations require the signed admin cookie. |

## Scheme data and RAG lifecycle

```mermaid
flowchart LR
    Seed["backend/data/schemes.json"] --> Startup["Backend startup"]
    Startup --> DB[("Scheme records")]
    Startup --> SeedChunks["Create initial chunks<br/>only for new schemes<br/>or schemes with no chunks"]
    SeedChunks --> Chunks[("SchemeChunk records")]

    Admin["Admin submits official URL"] --> Extract["Source extraction"]
    Extract --> Review["Admin reviews extracted data"]
    Review -->|Approve and publish| DB
    Review -->|Approve and publish| Rebuild["Build/refresh section chunks"]
    Rebuild --> Chunks
    DB --> Search["RAG filters to active, approved schemes"]
    Chunks --> Search
    Search --> Embedding["Compute/store a missing embedding<br/>on first retrieval"]
    Embedding --> Search
```

- `backend/main.py` creates database tables and calls `seed_database()` when the FastAPI application starts.
- `backend/database/seed.py` inserts seed schemes without replacing an existing scheme. It preserves existing scheme chunks and creates initial chunks only when a scheme is new or has no chunks. The seed routine synchronizes the configured civic-centre records.
- `Scheme` stores the scheme narrative, structured eligibility rules, source and verification state. `SchemeChunk` stores section-sized searchable content and an embedding. Embeddings are stored as JSON in the database.
- The RAG query joins schemes to chunks and filters out unapproved or inactive records. If a chunk has no embedding, `backend/pipeline/rag.py` computes it and stores it during retrieval.
- Admin source ingestion first extracts data from a submitted official URL; an administrator must review and approve/publish it before it becomes an approved scheme source. Publishing rebuilds the scheme's search chunks.

## Main code map

### Frontend

- `frontend/src/App.jsx`: selects the active page, navigation, selected language, and scheme preselection for eligibility.
- `frontend/src/services/api.js`: Axios base URL and typed-by-convention API functions.
- `frontend/src/pages/Home.jsx`: chat state, session ID, and chat API requests.
- `frontend/src/pages/Schemes.jsx`: approved scheme search and category filtering.
- `frontend/src/pages/Eligibility.jsx`: profile form and eligibility submission.
- `frontend/src/pages/Documents.jsx` and `frontend/src/pages/NearbyServices.jsx`: document and location features.
- `frontend/src/pages/Admin.jsx`: admin authentication and management UI.

### Backend

- `backend/main.py`: FastAPI app, CORS, router registration, startup/shutdown lifecycle.
- `backend/routers/`: HTTP validation and feature-specific API orchestration.
- `backend/pipeline/intent_recognizer.py`: conversational intent routing.
- `backend/pipeline/rag.py`: approved-source retrieval, ranking, chunk grouping, embeddings.
- `backend/pipeline/llm.py`: grounded scheme-answer generation and optional general-chat model calls.
- `backend/pipeline/answer_validator.py`: checks generated civic answers against retrieved source context.
- `backend/pipeline/translator.py`: curated civic/scheme translations, automatic translations, and translation-failure warnings.
- `backend/pipeline/eligibility_engine.py`: deterministic rule evaluation.
- `backend/pipeline/conversation_manager.py`: chat history, profile context, and discussed-scheme state.
- `backend/services/location_service.py`: civic-centre lookup and distance calculation.
- `backend/services/admin_auth.py`: admin cookie authentication, local-only initial signup, and persistent password changes using a salted PBKDF2 hash.
- `backend/database/models.py`: SQLAlchemy table definitions.
- The TTS service scrubs PII before sending text to its external speech provider. Database and provider error logs report exception classes, not exception messages or request text.

## Configuration and runtime notes

- The frontend API base can be set with `VITE_API_BASE_URL`. Development defaults to `http://localhost:8001/api`; production defaults to the same-origin `/api` path, which can be reverse-proxied to the backend.
- The backend uses `DATABASE_URL`; its default is SQLite (`sqlite:///./sevaai.db`), relative to the backend process working directory.
- General chat needs a working configured model (`LLM_PROVIDER`, `LLM_MODEL`, and the provider's credentials when required). Scheme/civic lookup remains a separate, database-grounded path.
- Admin signup is restricted to local requests and should be enabled only temporarily for local initial setup. Public deployments should provision the initial admin credentials through the deployment environment and leave signup disabled. Authenticated password changes are stored in the `admin_credentials` database table as a salted PBKDF2 hash; HTTPS with Secure cookies is required.
- Behind a TLS-terminating reverse proxy, set `SESSION_OWNER_COOKIE_SECURE=true` or forward the external HTTPS scheme through trusted proxy headers so the chat owner cookie is issued with `Secure`.
- `FRONTEND_ORIGINS` must contain the exact deployed frontend origins when the frontend and backend use different origins. Do not use wildcard origins with credentialed CORS.
