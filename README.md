# Project Control Room

**AI-powered audit and compliance management platform**

Coding Temple — AI Software Engineering Capstone | December 2026

## Overview

Project Control Room centralizes audit findings, remediation activities, personal tasks, compliance questionnaires, and policy documentation. Its retrieval-augmented generation (RAG) assistant helps employees locate policy-related information and review supporting sources.

### Business problem

Compliance professionals often manage deadlines, findings, questionnaires, and policy references across disconnected systems. Control Room brings these workflows together to improve visibility, consistency, and efficiency.

**User story:** As a compliance analyst, I want to track audit findings, manage tasks, and quickly find answers to audit-related questions so that I can provide confident and consistent answers while completing tasks efficiently and on time.

## Key features

- **Dashboard:** Findings, personal tasks, and questionnaire metrics; independent reporting-period filters; top five outstanding personal tasks ordered by due date and priority.
- **Findings:** Create, filter, edit, assign, track remediation status, close, reopen, and archive audit findings.
- **My Tasks:** Manage personal tasks, deadlines, priorities, and optional relationships to findings and questionnaires.
- **Questionnaires:** Track client questionnaires, application scope, deadlines, analyst assignments, status, and attachments.
- **Document Repository:** Upload, download, update metadata, replace, archive, and delete policy documents according to employee permissions. Track document indexing status.
- **AI Assistant:** Ask policy questions, review source citations and document metadata, and clear session-based chat history.
- **Authentication:** JWT-based authentication, password hashing, active-account checks, and role-based authorization.

## Technology stack

| Layer | Technology |
| --- | --- |
| Frontend | Streamlit, pandas |
| Backend | Python 3.12, FastAPI, Uvicorn |
| Relational database | SQLite, SQLAlchemy |
| Validation | Pydantic |
| Authentication | JWT, password hashing |
| Vector database | ChromaDB |
| Embeddings | Sentence Transformers (`all-MiniLM-L6-v2`) |
| Language model | Ollama (`llama3.2:3b`) |
| Text extraction | pypdf, python-docx, Python text processing |
| Testing | pytest, FastAPI TestClient |
| Deployment | Docker, Docker Compose |
| Version control | Git, GitHub |

## Architecture

For detailed system architecture, database relationships, and RAG workflows, see the [Technical Architecture Documentation](docs/ARCHITECTURE.md).

Control Room uses three Docker services on a shared network. ChromaDB is embedded in the backend rather than deployed as a separate service.

```mermaid
flowchart TD
    U[Employee browser] -->|localhost:8503| F[Streamlit frontend]
    subgraph Compose[Docker Compose network]
        F -->|HTTP / JWT| B[FastAPI backend :8001]
        B --> A[Authentication and Pydantic validation]
        A --> S[SQLAlchemy]
        A --> R[RAG pipeline]
        A --> D[Document and attachment storage]
        R --> E[Sentence Transformers]
        E --> C[Embedded ChromaDB]
        C --> R
        R -->|HTTP :11434| O[Ollama / Llama 3.2 3B]
    end
    S --> V[(Persistent application data)]
    D --> V
    C --> V
    E --> H[(Embedding cache)]
    O --> M[(Ollama model volume)]
```

The backend owns application logic, validation, authorization, database access, file management, and AI retrieval. The frontend communicates with the backend through HTTP APIs.

### Data model

Six related tables support the application:

| Table | Responsibility |
| --- | --- |
| Users | Employee accounts, roles, and authentication |
| Findings | Audit findings, assignments, risk, and remediation |
| Tasks | Employee-owned work items and optional finding/questionnaire links |
| Documents | Repository metadata, versions, and indexing status |
| Questionnaires | Client assessments, analyst assignments, and deadlines |
| Questionnaire attachments | Files associated with questionnaires |

### AI workflow

1. An authorized manager or administrator uploads a policy document.
2. The backend stores the original file and metadata.
3. Supported text is extracted, split into overlapping chunks, embedded, and indexed in ChromaDB.
4. An authenticated employee submits a question.
5. The question is embedded and relevant chunks are retrieved. Retrieval checks document eligibility and current metadata against the relational database.
6. The prompt builder supplies retrieved context to Ollama.
7. The backend validates citation labels and returns an answer, source metadata, and a disclaimer, or an insufficient-information response when appropriate.

## Roles and permissions

| Capability | Reader | Analyst | Manager | Admin |
| --- | --- | --- | --- | --- |
| View dashboard, findings, questionnaires | Yes | Yes | Yes | Yes |
| Read/download repository documents and questionnaire attachments | Yes | Yes | Yes | Yes |
| Use AI Assistant | Yes | Yes | Yes | Yes |
| Create/edit findings and questionnaires | No | Yes | Yes | Yes |
| Manage own tasks | No | Yes | Yes | Yes |
| Upload questionnaire attachments | No | Yes | Yes | Yes |
| Reassign questionnaires/delete attachments | No | No | Yes | Yes |
| Archive findings | No | No | Yes | Yes |
| Manage repository documents | No | No | Yes | Yes |
| Register employee accounts through API | No | No | No | Yes |

Task ownership is enforced by the backend. Manager and administrator privileges do not grant access to another employee's personal tasks.

## Repository structure

```text
project-control-room/
├── backend/             # FastAPI, models, schemas, authentication, API modules
│   ├── main.py
│   ├── database.py
│   ├── models.py
│   ├── schemas.py
│   ├── bootstrap_admin.py
│   └── Dockerfile
├── frontend/            # Streamlit application, API client, styles and views
│   ├── app.py
│   ├── api_client.py
│   ├── views/
│   └── Dockerfile
├── rag/                 # Extraction, chunking, embeddings, indexing, retrieval
├── tests/               # Automated tests and fixtures
├── docs/                # Supporting project documentation
├── .streamlit/          # Application theme
├── .env.example         # Environment configuration template
├── .dockerignore
├── .gitignore
├── docker-compose.yml
├── requirements.txt
└── README.md
```

Runtime databases, uploaded files, vector indexes, and local secrets are not intended for version control.

## Getting started

### Prerequisites

- Git
- Docker with Docker Compose v2 (Docker Desktop is suitable)
- Internet access for initial image, dependency, embedding-model, and language-model downloads
- Sufficient disk space and memory for local model inference
- Python 3.12 for optional local test execution and secret generation

### 1. Clone the repository

```bash
git clone https://github.com/vickydanko06/project-control-room.git
cd project-control-room
```

### 2. Configure the environment

```bash
cp .env.example .env
python3 -c "import secrets; print(secrets.token_hex(32))"
```

Copy the generated value into `SECRET_KEY` in your local `.env` file. Never commit or share this file. Keep the remaining defaults unless your environment requires changes. Docker Compose overrides the Ollama URL and ChromaDB path for container networking and storage.

### 3. Build and start the application

```bash
docker compose up -d --build
```

### 4. Provision the language model

```bash
docker compose exec ollama ollama pull llama3.2:3b
```

The initial download and first embedding operation may take several minutes. Model provisioning is a separate first-time setup step.

### 5. Create the initial administrator

```bash
docker compose exec backend python -m backend.bootstrap_admin
```

Follow the interactive prompts to create an administrator with a unique email and strong password. The bootstrap utility checks for an existing administrator. Additional accounts can be registered through the authorized API.

### 6. Open the application

| Service | URL |
| --- | --- |
| Streamlit application | http://localhost:8503 |
| FastAPI interactive documentation | http://localhost:8001/docs |
| Backend status | http://localhost:8001/ |

Log in with the administrator credentials created during setup. A fresh installation starts with its own database and no demonstration policy documents.

### Service management

```bash
docker compose ps
docker compose logs --tail=50 backend
docker compose logs --tail=50 frontend
docker compose logs --tail=50 ollama
```

To stop the application while retaining its data:

```bash
docker compose down
```

Restart with `docker compose up -d`. Rebuild changed application code with `docker compose up -d --build`.

Named volumes retain application data, embedding cache, and Ollama models. **Do not use `docker compose down -v` unless you intend to remove those volumes and their contents.** Local non-container runtime data is separate from Docker volume data.

## Usage guide

| Module | Typical workflow |
| --- | --- |
| Dashboard | Review open/closed/total metrics and outstanding personal tasks. Change reporting filters independently. |
| Findings | Create a finding with a topic, risk, deadline, and required employee references. Manage assignment and remediation status. |
| My Tasks | Create a task with a title, priority, and due date. Optionally link a finding, questionnaire, or both. |
| Questionnaires | Enter client, line of business, application scope, deadline, and assigned analyst. Manage status and supporting files. |
| Document Repository | Upload a policy with title, version, published date, and file. Confirm indexing status before asking AI questions. |
| AI Assistant | Review service health, submit a question, expand source citations, and verify the answer against the original policy. |

### Try the AI assistant

Create a plain-text file named `sample_policy.txt` containing fictional policy information, for example:

```text
Internal Audit Policy — Demonstration Only
High-risk findings must be remediated within 30 days.
Employee access reviews must be conducted quarterly.
Managers must approve remediation before findings are closed.
```

Upload it as a manager or administrator, confirm that it is Indexed, and ask: **What is the remediation deadline for high-risk findings?** Review the answer and cited document. Then ask an unrelated question to observe insufficient-information handling.

Use fictional or authorized documentation only. The example is not a real compliance requirement.

### Representative API endpoints

| Method | Endpoint | Purpose |
| --- | --- | --- |
| POST | `/auth/login` | Authenticate employee |
| POST | `/auth/register` | Register employee (admin) |
| GET | `/auth/me` | Retrieve current employee |
| GET | `/dashboard` | Retrieve dashboard metrics |
| GET / POST | `/findings` | List or create findings |
| GET | `/tasks/me` | Retrieve personal tasks |
| POST | `/tasks` | Create personal task |
| GET / POST | `/questionnaires` | List or create questionnaires |
| GET / POST | `/documents` | List or upload documents |
| POST | `/ai/ask` | Ask a repository-grounded question |
| GET | `/ai/health` | Check AI service health |
| GET | `/ai/stats` | Review index and model statistics |

See FastAPI's interactive documentation for complete endpoint contracts and authorization requirements.

## Automated testing

The latest recorded full regression run before the final frontend-only form fixes reported **108 passing tests** and three warnings. Coverage areas include authentication, database relationships, findings, tasks, documents, questionnaires, dashboard metrics, retrieval, and AI endpoints. This is a test count, not a measured code-coverage percentage.

For local testing, create a Python 3.12 virtual environment and install dependencies:

```bash
python3.12 -m venv venv
source venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pytest -q
```

On Windows, use `venv\Scripts\activate` instead of the Unix activation command. Configure a local `.env` as described above. Dependency availability may vary by platform; the Docker application is the validated deployment path.

Manual validation also included role-based navigation, personal task isolation, document lifecycle operations, AI citations and fallback behavior, container restart persistence, and successful form reset and table refresh behavior.

## Security and AI safeguards

- Password hashing and JWT-based authentication.
- Active-account and role checks on protected backend requests.
- Server-enforced personal task ownership.
- Pydantic validation and file upload restrictions.
- Localhost-bound frontend and backend ports; Ollama is internal to the Compose network.
- Repository retrieval excludes archived and ineligible document versions.
- Citation label validation and insufficient-information fallback.
- AI responses include a professional-judgment disclaimer.

## MVP limitations and future enhancements

Control Room is an educational MVP, not a production-certified compliance system. AI responses can be inaccurate even when citations are valid; employees must verify source documents before relying on answers.

- AI chat history is session-only; persistent conversations and contextual follow-up questions are deferred.
- TXT, text-based PDF, and DOCX support indexing. Other accepted repository formats can be stored without AI indexing. OCR is not implemented.
- Indexing is synchronous; background processing and retry management are future enhancements.
- A dedicated account administration UI, employee lookup controls, and questionnaire deletion are not implemented.
- Advanced analytics, trend charts, exports, and per-question questionnaire tracking are future enhancements.
- Production deployment would require additional security review, TLS, backups, monitoring, migration strategy, and operational readiness controls.
- Compose startup ordering does not guarantee service readiness; the language model must be provisioned separately.

## Author

**Vicky Danko** — Coding Temple AI Software Engineering Capstone

[GitHub repository](https://github.com/vickydanko06/project-control-room) · [Portfolio](https://vickydanko06.github.io/Portfolio/)
