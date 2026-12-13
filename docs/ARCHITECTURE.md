# Project Control Room — Architecture

**Author:** Vicky Danko  
**Project:** Coding Temple AI Software Engineering Capstone  
**Version:** MVP — December 2026

## 1. System overview

Control Room is a local, full-stack audit and compliance management application. It separates the presentation layer, business logic, relational persistence and language model inference. The architecture below describes the implemented MVP, rather than the initial Day 2 proposal.

```mermaid
flowchart TD
    U[Employee browser] -->|localhost:8503| F
    subgraph Docker Compose network
        F[Streamlit frontend] -->|HTTP JSON / multipart + Bearer JWT| B[FastAPI backend :8001]
        B --> V[Pydantic validation and authorization]
        V --> S[SQLAlchemy]
        V --> R[RAG pipeline]
        V --> FS[File management]
        R --> E[Sentence Transformers]
        R --> C[Embedded ChromaDB]
        R -->|HTTP :11434| O[Ollama - Llama 3.2 3B]
    end
    S --> DB[(SQLite)]
    FS --> D[(Original files)]
    C --> CV[(Vector index)]
    E --> EC[(Embedding cache)]
    O --> OM[(Model storage)]
    subgraph control_room_data volume
        DB
        D
        CV
    end
```

The backend is also accessible on `http://localhost:8001` for API testing and Swagger documentation at `/docs`. The frontend and backend host ports are bound to loopback. Ollama is accessible internally on the Compose network, not through a published host port.

## 2. Application layers

| Layer | Responsibility | Implementation |
|---|---|---|
| Presentation | Login, dashboard, forms, filtered tables, AI chat | `frontend/app.py`, `frontend/views/`, `frontend/styles.py` |
| API client | HTTP requests, bearer tokens, response handling | `frontend/api_client.py` |
| API and business logic | Authentication, CRUD, reporting, file lifecycle and AI | `backend/` |
| Validation | Request and response schemas | `backend/schemas.py` |
| Relational persistence | Models, sessions and database initialization | `backend/models.py`, `backend/database.py` |
| Retrieval and generation | Extraction, chunking, embeddings, indexing, retrieval, prompts and model calls | `rag/` |
| Verification | Automated tests | `tests/` |

## 3. Relational data model

SQLite stores application records. SQLAlchemy defines relationships and manages persistence. The diagram is a logical relationship view, not a complete column-level schema.

```mermaid
erDiagram
    USERS ||--o{ FINDINGS : "response owner"
    USERS o|--o{ FINDINGS : "assigned employee"
    USERS o|--o{ FINDINGS : "assigned PM"
    USERS ||--o{ TASKS : owns
    USERS ||--o{ DOCUMENTS : uploads
    USERS ||--o{ QUESTIONNAIRES : assigned
    USERS ||--o{ QUESTIONNAIRE_ATTACHMENTS : uploads
    FINDINGS o|--o{ TASKS : relates_to
    QUESTIONNAIRES o|--o{ TASKS : relates_to
    QUESTIONNAIRES ||--o{ QUESTIONNAIRE_ATTACHMENTS : contains
```

| Table | Purpose |
|---|---|
| users | Employee identity, password hash, role and active status |
| findings | Audit findings, risk, assignment, remediation deadlines, status and archive flag |
| tasks | Employee-owned tasks, priority, deadlines and optional finding/questionnaire links |
| documents | Repository metadata, version, storage path and indexing status |
| questionnaires | Client, business line, application scope, assigned analyst, deadline and status |
| questionnaire_attachments | Files associated with questionnaires and their upload metadata |

A task may relate to a finding, a questionnaire, both or neither. Its owner is derived from the authenticated employee. Findings are archived rather than permanently deleted. Questionnaire attachments are separate from the policy knowledge base.

## 4. Authentication and authorization

```mermaid
sequenceDiagram
    actor Employee
    participant UI as Streamlit
    participant API as FastAPI
    participant DB as SQLite
    Employee->>UI: Email and password
    UI->>API: POST /auth/login
    API->>DB: Retrieve employee
    API->>API: Verify password and active account
    API-->>UI: JWT access token
    UI->>API: Protected request with Bearer token
    API->>DB: Check current employee and permissions
    API-->>UI: Authorized response or error
```

Passwords are hashed; JWT signing uses a secret supplied through the environment. Backend authorization is the enforcement boundary; frontend controls provide role-aware navigation and actions. The four roles are reader, analyst, manager and admin. Analysts and higher roles can manage findings, personal tasks and questionnaires. Managers and admins can archive findings, manage repository documents, reassign questionnaires and delete questionnaire attachments. Authorized users can read repository documents and use the AI assistant. Personal tasks are restricted to their owner, including for administrators.

The initial administrator is created with `python -m backend.bootstrap_admin` inside the backend container. Account registration is exposed through the API; a dedicated administration UI is not part of this MVP.

## 5. Retrieval-augmented generation

### Document ingestion

```mermaid
flowchart TD
    A[Manager or admin uploads document] --> B[Validate authorization, metadata and file]
    B --> C[Store original file and SQL metadata]
    C --> D{Supported text extraction?}
    D -->|No| E[Unsupported status]
    D -->|Yes| F[Extract text from TXT, PDF or DOCX]
    F --> G[Chunk text]
    G --> H[Generate normalized embeddings]
    H --> I[Store chunks and metadata in ChromaDB]
    I --> J[Indexed status]
    F -. Processing error .-> K[Failed status]
    H -. Processing error .-> K
    I -. Processing error .-> K
```

The embedding model is `all-MiniLM-L6-v2` on CPU. Default chunk size is 150 words with 30 words of overlap. Other accepted file formats may be stored without being indexed. Scanned PDFs requiring OCR are not supported by the extraction pipeline. Replacement and metadata updates trigger reindexing; archived or deleted documents are excluded from retrieval.

### Question answering

```mermaid
flowchart TD
    Q[Employee question] --> A[JWT and input validation]
    A --> E[Embed question]
    E --> R[Search ChromaDB]
    R --> V[Validate active document and current metadata against SQLite]
    V --> C{Eligible chunks found?}
    C -->|No| F[Insufficient information response]
    C -->|Yes| P[Build context and source-labeled prompt]
    P --> O[Ollama generates answer]
    O --> S{Citation labels valid?}
    S -->|No| F
    S -->|Yes| T[Return answer, source metadata and disclaimer]
    F --> U[Display in Streamlit]
    T --> U
```

Retrieval defaults to five results and a maximum cosine distance of 0.8. The model is instructed to answer from supplied repository context and treat document content as reference material rather than instructions. Citation validation checks source-label syntax and range; it does not prove that a claim is supported by the cited text. Employees must verify answers against original documents before using them for compliance decisions.

The chat interface retains messages in Streamlit session state. Persistent conversations and contextual multi-turn retrieval are not implemented.

## 6. Deployment and persistence

| Service | Internal port | Host access |
|---|---:|---|
| frontend | 8503 | 127.0.0.1:8503 |
| backend | 8001 | 127.0.0.1:8001 |
| ollama | 11434 | Internal only |

| Named volume | Container path | Contents |
|---|---|---|
| control_room_data | /app/data | SQLite database, original documents, questionnaire attachments and ChromaDB |
| embedding_cache | /root/.cache/huggingface | Downloaded embedding model assets |
| ollama_data | /root/.ollama | Downloaded language models |

Compose overrides `API_BASE_URL`, `OLLAMA_URL` and `CHROMA_PATH` as appropriate for container networking and storage. The `.env.example` file documents configuration without including the JWT secret. See the [README](../README.md) for installation and model provisioning.

Ordinary `docker compose down` preserves named volumes; `docker compose down -v` removes them and can destroy application data. Local non-container execution uses separate runtime data unless explicitly configured otherwise.

## 7. Design tradeoffs and limitations

- SQLite and synchronous indexing simplify the educational MVP; concurrent enterprise workloads would benefit from a server database and background jobs.
- CPU inference enables local execution but can introduce latency. Model availability requires initial provisioning.
- Compose startup dependencies do not guarantee service readiness; explicit health checks and readiness orchestration are future improvements.
- Citation checks reduce malformed references but cannot guarantee factual correctness or eliminate prompt injection.
- Database, file and vector-index updates are not a single atomic transaction; stronger recovery and consistency controls would be needed for production.
- Questionnaire deletion, persistent AI history, dedicated administration UI and advanced reporting are deferred.
- This is a local educational MVP, not a production-certified compliance system. Production deployment would require security review, TLS, operational monitoring, backups, access governance and additional validation.

## 8. Verification status

The latest recorded automated regression run reported 108 passing tests. Subsequent frontend form changes were compiled and manually tested in Docker. Persistence was exercised across container shutdown and restart. These results describe the development environment; a fresh-clone installation and production-scale testing are not claimed.
