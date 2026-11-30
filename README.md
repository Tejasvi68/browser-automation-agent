# AURA Browser Automation Agent

AURA is a web application for describing browser tasks in plain English and having an AI agent carry them out in a Playwright-controlled Chromium browser. The project combines a React workspace with a FastAPI service, a LangGraph agent loop, visual step history, human approval gates, reusable workflows, and an encrypted credential vault.

This guide describes the implementation currently present in `backend/` and `frontend/`.

## Implemented features

| Feature | Current implementation |
| --- | --- |
| Sign-in | Firebase Authentication UI supports Google sign-in, email/password sign-in, account creation, and password reset. The frontend sends Firebase ID tokens to FastAPI. |
| Plain-language browser tasks | A task, maximum steps, and timeout are sent to the backend. The run is created in SQL storage and executed as a background task. |
| Agent planning and execution | A LangGraph state machine retrieves relevant memory, inspects the page, asks a structured-output LLM planner for an action, checks the safety gate, executes with Playwright, and loops or finalizes. |
| Browser controls | Navigate, click, type, scroll, press keys, extract visible text, open/switch/close tabs. Actions capture a screenshot and step result for the run history. |
| Page understanding | DOM analysis identifies visible interactive elements and assigns stable-for-the-step IDs and selectors. A screenshot vision analyzer is implemented as an optional recovery aid; the default automation service currently leaves it disabled. |
| Human approval | Sensitive actions can pause a run. The workspace shows the proposed action and lets the user approve or reject it. Active runs can also be stopped. |
| Progress and replay | The frontend polls run status, shows a step timeline and captured browser screenshots, and provides controls to replay the captured step sequence. |
| Run history and export | The latest 30 runs for the signed-in user can be reopened or deleted when inactive. Extracted output can be downloaded as JSON or CSV. |
| Credential vault | Users can create, inspect, update, and delete website credential profiles and reusable form fields. Secrets are encrypted with Fernet before storage and referenced in planner prompts through placeholders. |
| Reusable workflows | A run can be saved with a name and optional five-field cron schedule. Saved workflows can be listed and replayed from their original task prompt. |
| Recurring schedules | APScheduler runs cron-scheduled workflows while the backend process is running. The scheduler uses an in-memory job store, so jobs are not restored automatically after a server restart. |
| Voice input | The browser can provide live speech recognition; recorded audio is sent to Groq Whisper for a final transcript when the API key is configured. |
| Workflow memory | Successful runs and site notes are embedded in ChromaDB. Similar examples are retrieved for the same user and added to future planner context. |
| MCP tools | A FastMCP server exposes `run_web_task`, `extract_page_data`, and `replay_workflow` to MCP-compatible clients. |

### Implemented boundaries

- The active LLM factory currently constructs Groq chat models. `openai/gpt-oss-120b` is the default model name, and a secondary Groq API key can be configured as a fallback. Although the dependency list includes a Google GenAI integration, it is not selected by the current factory.
- Screenshot-based vision analysis is present in the code but is not enabled in the default automation service.
- A saved workflow's replay starts a new run from its task prompt; it does not blindly execute a fixed recorded sequence.
- Cron schedules are kept in process memory and are not persistent across restarts. The current API provides save, list, and replay workflow operations; it does not expose workflow editing or deletion.
- Authentication uses Firebase in the app. A development-only `dev-token:` path is available to backend tests when Firebase service credentials are absent.
- No deployment-specific hosting, TLS termination, or production operations configuration is included in this repository.

## How a task runs

1. The signed-in user enters a natural-language task and optional step and timeout limits in the Workspace.
2. FastAPI creates a run record, returns its ID, and starts execution in the background.
3. The agent retrieves similar successful workflows and safe credential labels for that user.
4. Playwright opens Chromium. The DOM analyzer snapshots the page and formats useful controls for the planner.
5. LangGraph coordinates planning, safety review, action execution, retry/self-heal handling, and finalization. The planner can choose from the browser action set documented above.
6. If the action is sensitive, execution pauses until the user approves or rejects it. The user can stop an active run from the UI.
7. The backend stores action logs, results, summary, status, and screenshot references. The frontend polls the run and presents its progress and captured screenshots.
8. A completed run can be exported or saved as a reusable workflow. Successful runs also become user-scoped vector memory.

The YAML defaults are 15 agent steps, a 30-second step timeout, a 300-second run timeout, headless Chromium, and a 1280 by 720 viewport. The workspace initially requests 12 steps and 180 seconds; request limits and defaults are defined separately in the API schema and service.

## Technology stack

| Layer | Technologies in the project | Use |
| --- | --- | --- |
| Frontend | React 19, JavaScript, Vite 8 | Single-page application and development/build tooling |
| Frontend UI | Tailwind CSS 4, Lucide React | Styling, responsive interface, icons, and controls |
| Frontend API and auth | Axios, Firebase JavaScript SDK | Backend requests and Firebase Authentication |
| Backend API | Python, FastAPI, Uvicorn, Pydantic, pydantic-settings | REST endpoints, validation, ASGI server, and configuration |
| Agent orchestration | LangGraph, LangChain, LangChain Core | Stateful agent workflow and model interface |
| LLM | LangChain Groq / Groq API; optional secondary Groq key | Browser-action planning and optional screenshot analysis |
| Browser automation | Playwright with Chromium | Page navigation and interaction |
| Page perception | DOM analysis and optional multimodal model analysis | Interactive element snapshots and optional screenshot recovery hints |
| Database | SQLAlchemy, SQLite by default | Runs, reusable workflows, credential profiles, and credential fields |
| Workflow memory | ChromaDB | Embedding and similarity retrieval for prior successful runs and site notes |
| Authentication | Firebase JS SDK, Firebase Admin SDK | Sign-in in the web app and ID-token verification in FastAPI |
| Security | `cryptography` Fernet | Encryption of saved passwords and reusable credential values |
| Scheduling | APScheduler | In-process cron-triggered automation runs |
| Tool integration | FastMCP / MCP | Browser automation tools for MCP-compatible clients |
| Voice and observability | Groq Whisper, optional Langfuse callbacks | Speech transcription and optional agent tracing |
| Configuration | python-dotenv, YAML config | Environment settings and agent/browser defaults |
| Backend dependencies for development | pytest, pytest-asyncio, HTTPX | Test and API testing dependencies |

## Repository layout

```text
browser-automation-agent/
├── backend/
│   ├── app/
│   │   ├── agent/       # LangGraph, planner, executor, state, prompts
│   │   ├── api/routes/  # Automation, runs, vault, transcription, workflows
│   │   ├── browser/     # Playwright lifecycle, actions, screenshots
│   │   ├── core/        # LLM factory and Firebase token verification
│   │   ├── database/    # SQLAlchemy engine and models
│   │   ├── memory/      # Chroma-backed workflow memory
│   │   ├── mcp/         # FastMCP server and tools
│   │   ├── perception/  # DOM and optional screenshot analysis
│   │   ├── schemas/     # API request and response models
│   │   ├── security/    # Human approval manager and encrypted vault
│   │   └── services/    # Run orchestration and cron scheduler
│   ├── configs/agent_config.yaml
│   ├── tests/
│   ├── requirements.txt
│   └── pytest.ini
└── frontend/
    ├── src/api/         # Axios client and Firebase token attachment
    ├── src/components/  # Layout, browser workspace, timeline, results
    ├── src/hooks/       # Voice input
    ├── src/pages/       # Auth, Workspace, Saved Workflows, Vault
    ├── src/firebase.js  # Firebase web configuration
    └── package.json
```

## API surface

Protected REST routes use a Firebase bearer token. `/health` is public. FastAPI's interactive schema is available at `/docs` while the service is running.

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/health` | Service and configured model health information |
| `POST` | `/run` | Create and start an automation run |
| `GET` | `/runs` | List the current user's latest 30 runs |
| `GET` | `/runs/{run_id}` | Get run status and progress for polling |
| `POST` | `/runs/{run_id}/approve` | Approve or reject a paused action |
| `POST` | `/runs/{run_id}/stop` | Stop an active or approval-paused run |
| `DELETE` | `/runs/{run_id}` | Delete an inactive run from history |
| `GET` | `/runs/{run_id}/export?format=json\|csv` | Download extracted data |
| `POST`, `GET` | `/vault/credentials` | Create or list the current user's vault profiles |
| `GET`, `PUT`, `DELETE` | `/vault/credentials/{credential_id}` | Read, update, or delete an owned credential profile |
| `POST` | `/transcribe` | Transcribe an uploaded audio prompt using Groq Whisper |
| `POST`, `GET` | `/workflows` | Save a run as a workflow or list saved workflows |
| `POST` | `/workflows/{workflow_id}/replay` | Start a new run from a saved workflow's task prompt |
| `GET` | `/screenshots/{path}` | Serve captured run screenshots to the frontend |

The separate MCP server exposes `run_web_task`, `extract_page_data`, and `replay_workflow` tools.

## Data model

- **ExecutionRun:** owner ID, user task, status, plan, step log, extracted data, final summary, error, and timestamps.
- **SavedWorkflow:** owner ID, name, description, original task prompt, saved steps, optional cron expression, and creation time.
- **UserCredential:** owner ID, label, domain, username, encrypted password, and creation time.
- **CredentialField:** owner ID, credential reference, field name, and encrypted field value.

The default database URL is `sqlite:///./browser_agent.db`, resolved from the backend working directory. `DATABASE_URL` can be used to configure a different SQLAlchemy database URL supported by the installed driver.

## Run locally

### Prerequisites

- Python and Node.js/npm versions compatible with the dependencies in the repository
- A Groq API key for agent planning and voice transcription
- A Firebase project with Authentication enabled for Google and email/password sign-in
- A Firebase Admin service-account JSON file for server-side ID-token verification
- Playwright Chromium browser binaries

### 1. Install backend dependencies

In PowerShell:

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
playwright install chromium
```

Create `backend/.env`:

```env
ENVIRONMENT=development
GROQ_API_KEY=your_groq_api_key
PRIMARY_MODEL=openai/gpt-oss-120b
FALLBACK_GROQ_API_KEY=
FIREBASE_CREDENTIALS_PATH=firebase-service-account.json
VAULT_ENCRYPTION_KEY=your_fernet_key
DATABASE_URL=sqlite:///./browser_agent.db
LANGFUSE_PUBLIC_KEY=
LANGFUSE_SECRET_KEY=
LANGFUSE_HOST=https://cloud.langfuse.com
```

Generate a Fernet key with:

```powershell
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Keep `.env` and the Firebase service-account file private and out of Git. The vault generates a temporary encryption key if `VAULT_ENCRYPTION_KEY` is blank; encrypted values then cannot be decrypted after the server process restarts. Set a stable key before saving credentials you need to keep.

Place the Firebase Admin service-account JSON at the configured path, or set `FIREBASE_CREDENTIALS_PATH` to its location. In development only, the backend has a `dev-token:` fallback when that file is missing; the frontend itself still needs Firebase web configuration to sign in normally.

### 2. Configure and start the frontend

Create `frontend/.env` using the Firebase web app values:

```env
VITE_API_BASE_URL=http://127.0.0.1:8000
VITE_FIREBASE_API_KEY=your_firebase_web_api_key
VITE_FIREBASE_AUTH_DOMAIN=your-project.firebaseapp.com
VITE_FIREBASE_PROJECT_ID=your-project-id
```

Then in a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open the local URL shown by Vite. The backend currently allows the Vite origins `http://localhost:5173` and `http://127.0.0.1:5173`.

### 3. Start the backend

Start from `backend/` so `.env`, `configs/agent_config.yaml`, the SQLite database, Chroma data, and screenshots resolve under the backend project:

```powershell
cd backend
.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload
```

The API defaults to `http://127.0.0.1:8000`. FastAPI docs are at `http://127.0.0.1:8000/docs` and health is at `http://127.0.0.1:8000/health`.

## Configuration reference

| Variable or file | Purpose |
| --- | --- |
| `GROQ_API_KEY` | Primary key used by the active Groq planner and vision model factory |
| `PRIMARY_MODEL` | Primary Groq model; defaults to `openai/gpt-oss-120b` |
| `FALLBACK_GROQ_API_KEY` | Optional second Groq key used as an LLM fallback |
| `GROQ_PLANNER_MODEL`, `GROQ_VISION_MODEL` | Optional fallback model names |
| `FIREBASE_CREDENTIALS_PATH` | Firebase Admin service-account JSON path |
| `VAULT_ENCRYPTION_KEY` | Fernet key for persistent credential encryption |
| `DATABASE_URL` | SQLAlchemy database URL; defaults to local SQLite |
| `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_HOST` | Optional Langfuse run tracing configuration |
| `backend/configs/agent_config.yaml` | Step and run limits, headless mode, viewport, approval actions, planner prompt |
| `VITE_API_BASE_URL` | Frontend FastAPI base URL |
| `VITE_FIREBASE_API_KEY`, `VITE_FIREBASE_AUTH_DOMAIN`, `VITE_FIREBASE_PROJECT_ID` | Firebase web authentication settings |

## Security notes and current limitations

- Firebase ID tokens protect the REST API, and run and vault queries are scoped to the authenticated user.
- The credential vault encrypts passwords and reusable fields before database storage. Use a stable Fernet key and protect its backup separately from the database.
- The safety gate can pause login, form submission, payment, deletion, password entry, vault-based entry, and other planner-flagged sensitive actions for human approval.
- Browser automation can still cause changes on external websites. Review the proposed action before approving it.
- Scheduled jobs use APScheduler's in-memory scheduler and are lost when the backend stops; saved workflow rows remain in the database, but schedules are not reloaded automatically at startup.
- Vision analysis is implemented but disabled in the default automation service.
- The Google GenAI package is present in backend requirements, but the current LLM factory uses Groq.
- MCP access is a separate integration path from the Firebase-protected REST UI; configure MCP client access only in a trusted environment.

## Existing test coverage

`backend/tests/` contains tests for the LangGraph run and approval pause, Playwright navigation and tabs, encrypted credential handling, sensitive-action approval, vector memory and user isolation, DOM analysis, API authentication, and MCP tool registration. These are test coverage areas, not a statement that the suite was run for this documentation update.

## Author

**Tejasvi Panoli**
