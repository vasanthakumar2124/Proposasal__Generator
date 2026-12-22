# ProposalCraft AI - Architecture Guide

> **Audit Date:** September 2026  
> **Status:** Read-only audit — no code was modified  
> **Purpose:** Complete architecture understanding before any restructuring

---

## 1. Project Overview

ProposalCraft AI is an AI-powered proposal-generation SaaS that transforms client requirements (manual input or RFP documents) into professional software development proposals. The system uses deterministic business engines, RAG retrieval, LLM generation, and quality rubrics to produce grounded, client-specific proposals.

**Core Capabilities:**
- Multi-tenant SaaS with organization/workspace isolation
- AI proposal generation via LangGraph workflow (7 nodes)
- RFP document upload and requirement extraction
- RAG-powered knowledge retrieval from Qdrant
- Section-specific token-budgeted writer batching
- Deterministic business engines (pricing, SLA, timeline, etc.)
- Company Profile integration for proposal grounding
- Real-time generation status via SSE
- Proposal lifecycle management (draft → review → approved → sent)
- Collaborative editing with AI-assisted content improvement
- PDF/DOCX/PPTX/HTML export with consistent rendering
- Analytics dashboard and billing integration

**Tech Stack:**
- Backend: FastAPI + Python 3.12
- Frontend: React 19 + TypeScript + Vite + TanStack Query + Redux + Tailwind + shadcn/ui
- Database: MongoDB (Atlas) via Motor async driver
- Task Queue: Celery + Redis
- Vector Store: Qdrant
- LLM: Groq (primary), Gemini, Cerebras, NVIDIA (fallback chain)
- Embeddings: Sentence Transformers (local) or OpenAI

---

## 2. Current Directory Structure

```
proposal_generator/
├── backend/
│   ├── app/
│   │   ├── main.py                          # FastAPI entrypoint
│   │   ├── dependencies.py                  # Minimal DB dependency
│   │   ├── api/
│   │   │   ├── deps.py                      # Auth, permission, pagination deps
│   │   │   ├── errors.py                    # Global error handlers
│   │   │   ├── v1/                          # V1 REST API (legacy + active)
│   │   │   │   ├── api.py                   # Router aggregation (19 routers)
│   │   │   │   ├── auth.py                  # Register/login/refresh/reset
│   │   │   │   ├── users.py                 # User profile
│   │   │   │   ├── organizations.py         # Org CRUD
│   │   │   │   ├── workspaces.py            # Workspace CRUD
│   │   │   │   ├── members.py               # Team member management
│   │   │   │   ├── clients.py               # Client CRUD
│   │   │   │   ├── company_profile.py       # Company Profile CRUD
│   │   │   │   ├── projects.py              # Project CRUD
│   │   │   │   ├── proposals.py             # Proposal CRUD + generation + export + editor
│   │   │   │   ├── templates.py             # Template management
│   │   │   │   ├── activity.py              # Activity feed
│   │   │   │   ├── realtime.py              # SSE for proposal status
│   │   │   │   ├── search.py                # Cross-entity search
│   │   │   │   └── __init__.py
│   │   │   └── v2/                          # V2 REST API (project-centric)
│   │   │       ├── api.py                   # V2 router aggregation
│   │   │       ├── projects.py              # Project hub + RFP + intelligence + commercial
│   │   │       └── proposals.py             # Proposal lifecycle + versions + collab + shares
│   │   ├── domain/
│   │   │   ├── events.py                    # Domain events + event type constants
│   │   │   ├── exceptions.py                # 10 domain exceptions
│   │   │   ├── entities/                    # Pydantic domain entities
│   │   │   │   ├── client.py
│   │   │   │   ├── company_profile.py
│   │   │   │   ├── organization.py
│   │   │   │   ├── project.py
│   │   │   │   ├── proposal.py
│   │   │   │   ├── user.py
│   │   │   │   └── workspace.py
│   │   │   └── interfaces/                  # Repository ABCs
│   │   │       ├── client_repo.py
│   │   │       ├── company_profile_repo.py
│   │   │       ├── org_repo.py
│   │   │       ├── project_repo.py
│   │   │       ├── proposal_repo.py
│   │   │       ├── user_repo.py
│   │   │       └── workspace_repo.py
│   │   ├── infrastructure/
│   │   │   ├── auth/                        # JWT, password hashing, token stores
│   │   │   ├── cache/                       # Redis cache + rate limit store
│   │   │   ├── database/
│   │   │   │   ├── mongodb.py               # Motor async client + 40+ indexes
│   │   │   │   ├── redis.py                 # Redis connection
│   │   │   │   └── mongo_repositories/      # MongoDB repository implementations
│   │   │   ├── di/container.py              # Service factory DI container
│   │   │   ├── email/                       # Email provider + templates
│   │   │   ├── events/                      # Event bus + event stream tailer
│   │   │   ├── log/                         # Audit logging
│   │   │   └── usage/                       # Usage metering
│   │   ├── services/                        # Business logic services
│   │   │   ├── auth_service.py              # Auth lifecycle
│   │   │   ├── client_service.py
│   │   │   ├── company_profile_service.py   # Company Profile CRUD
│   │   │   ├── generated_proposal_service.py # Generation orchestration + finalization
│   │   │   ├── generation_context_service.py # Requirement normalization + intelligence
│   │   │   ├── intelligence_decision_service.py
│   │   │   ├── kb_sync_service.py           # Auto-ingest proposals into KB
│   │   │   ├── member_service.py
│   │   │   ├── organization_service.py
│   │   │   ├── project_service.py
│   │   │   ├── proposal_collab_service.py   # Comments + shares
│   │   │   ├── proposal_service.py          # Proposal CRUD + editor + lifecycle
│   │   │   ├── proposal_version_service.py  # Immutable version snapshots
│   │   │   ├── rfp_service.py               # RFP upload + extraction + compliance
│   │   │   ├── search_service.py            # Cross-entity search
│   │   │   ├── template_service.py
│   │   │   ├── upload_service.py            # File upload handling
│   │   │   ├── user_service.py
│   │   │   ├── workspace_service.py
│   │   │   └── ai_edit_service.py           # AI-assisted editing
│   │   ├── schemas/                         # Pydantic request/response models
│   │   ├── agents/                          # LLM-based agents
│   │   │   ├── base.py                      # BaseAgent with _llm_json()
│   │   │   ├── context_packager.py          # Section-specific token-budgeted context
│   │   │   ├── writer_agent.py              # Batched proposal writer
│   │   │   ├── reviewer_agent.py            # Proposal reviewer
│   │   │   ├── requirement_agent.py         # Graph-node requirement extractor
│   │   │   ├── requirement_analysis_agent.py # Pre-graph analysis agent
│   │   │   ├── rag_agent.py                 # RAG context synthesizer
│   │   │   ├── rfp_extraction_agent.py      # RFP document extractor
│   │   │   └── rubric_checker.py            # Quality rubric
│   │   ├── graph/                           # LangGraph workflow
│   │   │   ├── state.py                     # ProposalState TypedDict
│   │   │   ├── nodes.py                     # 7 graph nodes
│   │   │   ├── edges.py                     # Edge wiring + conditional routing
│   │   │   └── workflow.py                  # Compiled workflow singleton
│   │   ├── llm/                             # LLM provider abstraction
│   │   │   ├── client.py                    # Multi-provider with fallback chains
│   │   │   ├── models.py                    # Model registry + provider chains
│   │   │   ├── cache.py                     # Redis-backed LLM response cache
│   │   │   ├── embeddings.py                # Embedding service (4 models)
│   │   │   ├── tokenizer.py                 # Token counting (tiktoken or heuristic)
│   │   │   └── prompts/                     # All LLM prompt templates
│   │   ├── rag/                             # RAG pipeline
│   │   │   ├── vectorstore.py               # Qdrant client factory
│   │   │   ├── service.py                   # QdrantService (9 collections, org-scoped)
│   │   │   ├── retriever.py                 # Thin search wrapper
│   │   │   ├── chunker.py                   # Custom paragraph-based chunker
│   │   │   ├── splitter.py                  # LangChain splitter (unused)
│   │   │   ├── loader.py                    # PDF/DOCX/TXT loaders
│   │   │   ├── ingest.py                    # Ingestion pipeline + seed data
│   │   │   ├── router.py                    # RAG API endpoints
│   │   │   └── schemas.py                   # RAG Pydantic models
│   │   ├── engines/                         # Deterministic business engines
│   │   │   ├── base_engine.py               # Abstract base
│   │   │   ├── proposal_context_builder.py  # Orchestrates 16 engines
│   │   │   ├── pricing_engine.py
│   │   │   ├── timeline_engine.py
│   │   │   ├── sla_engine.py
│   │   │   ├── tech_stack_engine.py
│   │   │   ├── module_engine.py
│   │   │   ├── team_engine.py
│   │   │   ├── roi_engine.py
│   │   │   ├── risk_engine.py
│   │   │   ├── feature_engine.py
│   │   │   ├── automation_engine.py
│   │   │   ├── integration_engine.py
│   │   │   ├── support_engine.py
│   │   │   ├── diagram_engine.py
│   │   │   ├── industry_engine.py
│   │   │   └── template_engine.py
│   │   ├── commercial/                      # Commercial analysis engine
│   │   ├── intelligence/                    # Opportunity intelligence pipeline
│   │   ├── render/                          # Proposal rendering pipeline
│   │   ├── export/                          # Document export (PDF/DOCX/PPTX/HTML)
│   │   ├── billing/                         # Stripe billing integration
│   │   ├── analytics/                       # Dashboard analytics
│   │   ├── notifications/                   # In-app notifications + email
│   │   ├── admin/                           # Admin endpoints
│   │   ├── middleware/                       # Security headers, rate limiting, tenant context
│   │   ├── lifecycle/                       # Proposal status state machine
│   │   ├── templates/                       # Template rules + proposal structure
│   │   └── workers/                         # Celery worker + tasks
│   │       ├── celery_app.py                # Single Celery app
│   │       ├── tasks.py                     # generate_proposal task
│   │       └── worker_loop.py               # Async bridge
│   ├── tests/                               # 87 test files
│   ├── data/                                # Knowledge base seed data
│   ├── requirements.txt
│   └── .env                                 # Environment config (secrets)
├── frontend/
│   ├── src/
│   │   ├── App.tsx                          # React Router (34 routes)
│   │   ├── main.tsx                         # React entrypoint
│   │   ├── api/                             # API clients (22 files)
│   │   ├── types/                           # TypeScript types (13 files)
│   │   ├── pages/                           # Page components (34 files)
│   │   ├── components/                      # UI components (80 files)
│   │   │   ├── ui/                          # shadcn/ui primitives
│   │   │   ├── layout/                      # Sidebar, Topbar, AppLayout
│   │   │   ├── auth/                        # ProtectedRoute, PublicRoute
│   │   │   ├── proposal/                    # Status, Comments, Shares, Versions
│   │   │   ├── proposal-editor/             # Editor + AI editing + customization
│   │   │   ├── intelligence/                # Requirement analysis review components
│   │   │   ├── search/                      # Search/filter components
│   │   │   └── project/                     # ComplianceMatrix
│   │   ├── hooks/                           # Custom React hooks
│   │   ├── store/                           # Redux store (auth only)
│   │   ├── providers/                       # Auth, Query, Theme providers
│   │   ├── lib/                             # Utility functions
│   │   └── styles/                          # Global CSS
│   ├── package.json
│   └── tsconfig.json
└── PROJECT_ARCHITECTURE.md                  # This document
```

---

## 3. Backend Architecture

### Layer Structure

```
API Layer (FastAPI routers)
    ↓
DI Container (factory-based)
    ↓
Service Layer (business logic)
    ↓
Domain Layer (entities + interfaces)
    ↓
Infrastructure Layer (MongoDB, Redis, Qdrant, email, events)
```

### Key Design Patterns

1. **Dependency Injection** — `container.py` registers service factories; routers use `Depends(get_service(ServiceType))`
2. **Repository Pattern** — ABC interfaces in `domain/interfaces/`, MongoDB implementations in `infrastructure/database/mongo_repositories/`
3. **Event-Driven** — In-process `event_bus` publishes `DomainEvent` objects; `handlers.py` creates notifications
4. **Multi-Tenant** — Every query scoped by `organization_id` from JWT; RAG collections prefixed with `org_{id}_`
5. **Domain Entities** — Pydantic BaseModel with `_id` alias, `coerce_id` validator, `populate_by_name`

### File Counts

| Layer | Files |
|-------|-------|
| API (v1 + v2) | 16 |
| Services | 22 |
| Domain entities | 7 |
| Domain interfaces | 7 |
| Schemas | 21 |
| Agents | 9 |
| Graph | 4 |
| LLM | 6 + 12 prompts |
| RAG | 10 |
| Engines | 17 |
| Infrastructure | ~25 |
| Workers | 3 |
| **Total backend/app/** | **~245** |

---

## 4. Frontend Architecture

### Layer Structure

```
Pages (route-level components)
    ↓
Components (reusable UI)
    ↓
Hooks (data fetching + mutations)
    ↓
API Clients (axios-based)
    ↓
Backend API
```

### Key Design Patterns

1. **Lazy Loading** — All pages use `React.lazy()` with `Suspense`
2. **TanStack Query** — Server state managed via `useQuery`/`useMutation` with cache invalidation
3. **Redux** — Only for auth state (`authSlice`); all other state via React Query
4. **shadcn/ui** — Primitive components (Button, Card, Dialog, Input, Table, Badge, Skeleton, Select, Toast)
5. **React Hook Form + Zod** — Form validation in create/edit forms
6. **SSE** — Real-time proposal generation status via `EventSource` with polling fallback

### File Counts

| Layer | Files |
|-------|-------|
| API clients | 22 |
| Types | 13 |
| Pages | 34 |
| Components | 80 |
| Hooks | 3 |
| Store | 3 |
| Providers | 3 |
| **Total frontend/src/** | **~159** |

---

## 5. Database Architecture

### MongoDB Collections (16 indexed)

| Collection | Purpose | Key Indexes |
|------------|---------|-------------|
| `users` | User accounts | unique email, org_id |
| `organizations` | Tenant orgs | unique slug |
| `workspaces` | Project workspaces | org_id |
| `clients` | Client records | org_id + status, text search |
| `company_profiles` | Company Profile (1 per org) | org_id + status |
| `projects` | Project records | org_id + status, text search |
| `proposals` | Saved proposals | org_id + status, project_id |
| `generated_proposals` | Generation-in-progress + finalized | org_id + status, project_id |
| `proposal_versions` | Immutable version snapshots | proposal_id |
| `proposal_comments` | Review comments | proposal_id |
| `proposal_shares` | Share links | token (unique), expires_at (TTL) |
| `templates` | Proposal templates | org_id + is_system |
| `activity_events` | Domain event log | proposal_id, org_id + created_at |
| `audit_logs` | Audit trail | org_id + created_at |
| `refresh_tokens` | JWT refresh tokens | token_hash (unique), user_id, expires_at (TTL) |
| `rfps` | RFP documents + extractions | project_id |

### Qdrant Collections (9 per org, org-scoped)

| Collection | Content |
|------------|---------|
| `org_{id}_proposal_examples` | Example proposals |
| `org_{id}_industry_knowledge` | Industry-specific knowledge |
| `org_{id}_technology_knowledge` | Technology knowledge |
| `org_{id}_pricing_data` | Pricing benchmarks |
| `org_{id}_case_studies` | Case studies |
| `org_{id}_best_practices` | Best practices |
| `org_{id}_automation_patterns` | Automation patterns |
| `org_{id}_compliance_standards` | Compliance standards |
| `org_{id}_past_proposals` | Auto-ingested finalized proposals |

---

## 6. API Architecture

### V1 API (19 routers under `/api/v1`)

| Prefix | Router | Purpose |
|--------|--------|---------|
| `/auth` | `auth_router` | Register, login, refresh, reset, verify |
| `/users` | `users_router` | User profile |
| `/orgs` | `orgs_router` | Organization CRUD |
| `/workspaces` | `workspaces_router` | Workspace CRUD |
| `/members` | `members_router` | Team management |
| `/clients` | `clients_router` | Client CRUD |
| `/company-profile` | `company_profile_router` | Company Profile CRUD |
| `/projects` | `projects_router` | Project CRUD |
| `/proposals` | `proposals_router` | Proposal CRUD + generation + export + editor |
| `/rag` | `rag_router` | Knowledge ingestion + search |
| *(none)* | `export_router` | Document export |
| `/billing` | `billing_router` | Stripe billing |
| `/analytics` | `analytics_router` | Dashboard analytics |
| `/admin` | `admin_router` | Admin endpoints |
| `/activity` | `activity_router` | Activity feed |
| `/realtime` | `realtime_router` | SSE proposal status |
| `/notifications` | `notifications_router` | In-app notifications |
| `/templates` | `templates_router` | Template management |
| `/search` | `search_router` | Cross-entity search |

### V2 API (2 routers under `/api/v2`)

| Prefix | Router | Purpose |
|--------|--------|---------|
| `/projects` | project hub router | Project hub + RFP + intelligence + commercial |
| `/proposals` | proposal lifecycle router | Status + versions + comments + shares |

**Note:** V2 is the active API surface used exclusively by the frontend. V1 is retained for backward compatibility.

---

## 7. Proposal Generation Flow

```
Frontend (GenerateProposal.tsx or ProjectHub.tsx)
  │
  ├─ Step 1-3: User input → analyze → review intelligence
  │
  └─ Step 4: Click "Generate"
      │
      ▼
POST /api/v1/proposals/generate (or V2 /projects/{id}/generate)
  │
  ├─ assert_generation_allowed() → checks readiness gate
  ├─ enforce_proposal_limit() → checks billing quota
  ├─ GeneratedProposalService.start_generation() → inserts status=processing doc
  │
  └─ generate_proposal_task.delay() → Celery async
      │
      ▼
  Redis broker → Celery worker (pool=solo)
      │
      ▼
  GeneratedProposalService.run_and_finalize()
      │
      ├─ Load Company Profile from MongoDB
      ├─ Compile leak-block markers (other client names)
      ├─ Build initial ProposalState
      │
      ▼
  proposal_workflow.ainvoke(state) → LangGraph
      │
      ├─ 1. requirement_node → RequirementAgent → structured requirements
      ├─ 2. business_engines_node → ProposalContextBuilder → 16 engines → business_context
      ├─ 3. rag_node → Qdrant search (5 collections + past_proposals) → RAGAgent → rag_context
      ├─ 4. writer_node → WriterAgent
      │     ├─ maybe_split_batch() → token budget check
      │     ├─ build_batch_context() → section-specific context selection
      │     │   ├─ _select_req_keys() → relevant requirements per batch
      │     │   ├─ _select_ctx_keys() → relevant business context per batch
      │     │   └─ _select_cp_keys() → relevant company profile per batch
      │     └─ _run_batch() → LLM call per batch (3 batches)
      ├─ 5. reviewer_node → ReviewerAgent → improved sections + scores
      ├─ 6. finalizer_node → merge drafts + engine sections + diagrams
      └─ 7. rubric_node → rubric_checker → quality gate
            │
            ├─ If passed → END
            ├─ If retries >= 2 → END
            ├─ If issues in finalizer-owned sections → END
            └─ If issues in writer-owned sections → back to step 4 (retry)
      │
      ▼
  run_and_finalize() continues:
      ├─ Persist final proposal to MongoDB
      ├─ Publish EVENT_PROPOSAL_GENERATED
      ├─ Create version snapshot
      ├─ Sync to KB (auto-ingest)
      │
      ▼
  Frontend polls/SSE → receives status → navigates to ProposalDetail
```

---

## 8. LLM Architecture

### Provider Chain

```
LLMClient.generate(prompt, complexity)
  │
  ├─ Resolve provider chain from TASK_MODEL_MAP[complexity]
  │   simple:  Groq fast → NVIDIA fast → Groq default
  │   medium:  Groq default → Groq fast → NVIDIA default
  │   complex: Groq default → Groq fast → NVIDIA default
  │
  ├─ Check cache (Redis, SHA-256 key, 24h TTL)
  │
  └─ Fallback loop:
      ├─ Try provider 1 → success? → cache + return
      ├─ Try provider 2 → success? → cache + return
      ├─ Try provider 3 → success? → cache + return
      └─ All failed → raise RuntimeError
```

### Provider Implementations

| Provider | SDK | Context Window | Notes |
|----------|-----|----------------|-------|
| Groq | `groq.Groq` | 24K tokens | Primary, fast inference |
| Gemini | `google.genai` | 1M tokens | Used for RFP extraction (large context) |
| Cerebras | `openai.OpenAI` (custom base_url) | 24K tokens | Mid-tier fallback |
| NVIDIA | `openai.OpenAI` (custom base_url) | 24K tokens | Free tier, last resort, 3x retry |

### Special Chains

- **RFP extraction:** Gemini → Cerebras → Groq default → Groq fast → NVIDIA (Gemini first for 1M context)
- **Writer batches:** Uses `complexity="medium"` → Groq default chain

### JSON Parsing

`generate_json()` strips markdown fences, extracts largest `{...}` block, attempts lightweight structural repair for model quirks (e.g., `[{"text"}]` → `["text"]`).

---

## 9. RAG Architecture

### Ingestion Flow

```
Upload (PDF/DOCX/TXT)
  → loader.py (extract text)
  → chunker.py (paragraph-based, 800 chars, 150 overlap)
  → embedding_service.embed_query() (sentence-transformers or OpenAI)
  → qdrant_service.insert_document() (org-scoped collection)
```

### Retrieval Flow

```
Query (during proposal generation)
  → embed query text
  → qdrant_service.search() across 5 collections:
      ├─ industry_knowledge
      ├─ best_practices
      ├─ technology_knowledge
      ├─ pricing_data
      └─ case_studies
  + past_proposals (filtered by client_id for won proposals)
  → RAGAgent.run() → LLM synthesizes insights
  → rag_context in ProposalState
```

### Key Design Decisions

- **Org scoping:** Collections prefixed with `org_{org_id}_` — derived server-side, never from client input
- **Paragraph-based chunker:** Custom `DocumentChunker` preferred over LangChain `RecursiveCharacterTextSplitter`
- **Seed data:** `ingest.py:seed_default_knowledge()` populates collections with ~30 hardcoded entries on first use
- **9 named collections:** Separate collections for different knowledge types

---

## 10. LangGraph Architecture

### State

```python
class ProposalState(TypedDict):
    raw_client_input: str
    organization_id: Optional[str]
    client_id: Optional[str]
    normalized_requirements: Optional[dict]    # Pre-extracted by normalization layer
    normalized_context: Optional[dict]         # Full context from normalization
    requirements: Optional[dict]              # Extracted by graph
    rag_context: Optional[dict]               # RAG retrieval results
    business_context: Optional[dict]          # Engine outputs
    company_profile: Optional[dict]           # Company Profile data
    proposal_draft: Optional[dict]            # Writer output
    review: Optional[dict]                    # Reviewer output
    final_proposal: Optional[dict]            # Finalizer output
    rubric_result: Optional[dict]             # Quality check results
    rubric_issues: Optional[list]             # Specific issues found
    rubric_retries: Optional[int]             # Retry counter
    leak_block_markers: Optional[list]        # Other client names
    error: Optional[str]                      # Error state
```

### Workflow

```
START → requirement → business_engines → rag → writer → reviewer → finalizer → rubric_check
                                                                      ↑              │
                                                                      │   (retry if   │
                                                                      └── writer-owned) → END
```

### Conditional Edge at rubric_check

- `passed=True` → END
- `retries >= 2` → END
- Issues in finalizer-owned sections → END
- Issues in writer-owned sections → back to writer

---

## 11. Celery/Redis Architecture

### Single Celery App

```python
# celery_app.py
celery_app = Celery("proposalcraft", broker=REDIS_URL, backend=REDIS_URL)
celery_app.conf.update(task_default_queue="proposalcraft", ...)
```

### Single Task

```python
# tasks.py
@celery_app.task(name="generate_proposal", bind=True, max_retries=1)
def generate_proposal_task(self, doc_id, client_input, org_id, user_id, ...):
    return run_async(_generate(...))
```

### Worker Configuration

- Pool: `--pool=solo` (Windows compatibility)
- Broker: Redis (`settings.REDIS_URL`)
- Result backend: Redis
- Queue: `proposalcraft`

### Flow

```
API → generate_proposal_task.delay(args) → Redis broker → Celery worker → run_async() → _generate()
```

---

## 12. Company Profile Architecture

### Storage

- **MongoDB collection:** `company_profiles` (one active profile per org)
- **Entity:** `app/domain/entities/company_profile.py` (~50 fields)
- **Repository:** `app/infrastructure/database/mongo_repositories/company_profile_repo.py`
- **Service:** `app/services/company_profile_service.py` (auto-upserts on create if exists)

### API

- `GET /api/v1/company-profile` — Fetch org's profile
- `POST /api/v1/company-profile` — Create (auto-upserts)
- `PUT /api/v1/company-profile` — Update

### Frontend

- `frontend/src/pages/CompanyProfile.tsx` — Full CRUD form with sections
- `frontend/src/api/companyProfile.ts` — API client
- `frontend/src/types/companyProfile.ts` — TypeScript types

### Integration with Proposal Generation

```
run_and_finalize()
  → CompanyProfileService.get_profile(org_id)
  → Builds company_profile dict with ~25 key fields
  → Injects into ProposalState.company_profile
  → Context packager: _select_cp_keys() selects relevant fields per batch
  → Writer prompt includes company_profile_json + anti-hallucination rules
```

### Section-Specific Company Profile Mapping (CP_KEYS_BY_BATCH)

| Batch | Fields Injected |
|-------|----------------|
| executive_summary | company_name, tagline, description, services, specializations, years_experience, project_count, key_clients, industries_served |
| client_understanding | company_name, industries_served, key_clients |
| requirement_analysis | company_name, technologies, certifications |
| proposed_solution | company_name, technologies, services, specializations, team_size, years_experience |
| security | company_name, certifications, sla_terms, insurance_coverage, nda_available |
| terms | company_name, legal_entity_name, payment_terms, billing_model, hourly_rates, minimum_project_size, sla_terms, warranty_period, maintenance_included, registration_number, tax_id, insurance_coverage, nda_available, terms_and_conditions_url |
| conclusion | company_name, tagline, support_hours, support_contact, proposal_footer |

---

## 13. Context Packaging Architecture

### Purpose

Send only relevant context to each writer LLM call to stay under token budget (default 5000 tokens).

### Three-Layer Selection

1. **Section-specific key selection** — `REQ_KEYS_BY_BATCH`, `CTX_KEYS_BY_BATCH`, `CP_KEYS_BY_BATCH` define which fields from requirements, business context, and company profile are relevant to each batch
2. **Mandatory key protection** — `_MANDATORY_REQ_KEYS` (domain, project_type, description, core_features) always included regardless of batch
3. **Token budget enforcement** — If selected context exceeds `WRITER_TARGET_INPUT_TOKENS`, truncate business context first, then requirements

### Dynamic Batch Splitting

```
maybe_split_batch(batch_keys, requirements, business_context, target_tokens)
  │
  ├─ Compute raw tokens for batch
  ├─ If fits → return single batch with budgeted context
  ├─ If multi-section batch exceeds → split into individual sections
  └─ If single section exceeds → apply budget truncation
```

### Public API

```python
build_batch_context(batch_keys, requirements, business_context, target_tokens, company_profile=None)
→ {"requirements_json": ..., "business_context_json": ..., "company_profile_json": ...}

maybe_split_batch(batch_keys, requirements, business_context, target_tokens, company_profile=None)
→ [(sub_batch_keys, context_payload), ...]
```

---

## 14. Proposal Lifecycle

### Status State Machine

```
                    ┌──────────┐
                    │  draft   │
                    └────┬─────┘
                         │ start_generation
                         ▼
                    ┌──────────┐     ┌──────────┐
                    │processing├────►│generating│
                    └────┬─────┘     └────┬─────┘
                         │                │ complete
                         │                ▼
                         │          ┌──────────┐
                         │          │  review  │
                         │          └──┬───┬───┘
                         │             │   │
                         ▼             ▼   ▼
                    ┌──────────┐  ┌──────────┐ ┌──────────┐
                    │  error   │  │ approved │ │ rejected │
                    └────┬─────┘  └────┬─────┘ └──────────┘
                         │ retry       │
                         │             │ send
                         │             ▼
                         │       ┌──────────┐
                         │       │   sent   │
                         │       └──────────┘
                         └───► (back to processing)
```

### Outcome Tracking

- `pending` → `won` / `lost` / `no_decision`
- Recorded via `POST /api/v2/proposals/{id}/outcome`

---

## 15. Frontend → Backend Flow

### Authentication

```
Login → POST /api/v1/auth/login → {access_token, refresh_token}
  → localStorage
  → axios interceptor adds Bearer header to all requests
  → 401 → auto-refresh via POST /api/v1/auth/refresh
  → refresh fails → redirect to /login
```

### Data Fetching

```
Page → useQuery({ queryKey, queryFn }) → TanStack Query cache
  → API client (axios) → backend endpoint
  → Response → cache → UI render
  → Stale-while-revalidate pattern
```

### Mutations

```
Form submit → useMutation({ mutationFn, onSuccess })
  → API client → backend endpoint
  → onSuccess → invalidateQueries → refetch → UI update
```

### Real-Time Updates

```
Generation started → EventSource(/api/v1/realtime/proposals/{id})
  → Server-Sent Events every 2s (ProposalEventTailer polls activity_events)
  → Frontend updates status → navigates to ProposalDetail on completion
  → Fallback: polling every 5s
```

---

## 16. Authentication/Security Flow

### Registration

```
POST /api/v1/auth/register
  → AuthService.register()
    → Create organization
    → Create user with hashed password
    → Issue JWT access + refresh tokens
```

### Login

```
POST /api/v1/auth/login
  → AuthService.login()
    → Find user by email
    → Check account lockout (5 failures → 30min lock)
    → Verify password
    → Reset failed attempts
    → Issue JWT access + refresh tokens
```

### Token Refresh (with reuse detection)

```
POST /api/v1/auth/refresh
  → Find refresh token hash in MongoDB
  → If already replaced (rotation) → revoke ALL user sessions
  → If valid → issue new pair, mark old as replaced
```

### Permission Checking

```
get_tenant_context(permission)
  → require_permission(permission)
    → get_current_user (JWT → User)
    → user.has_permission(permission) → checks explicit list + role defaults
    → 403 if denied
  → TenantContext(user, organization_id)
```

---

## 17. Duplicate Implementations

### 1. RequirementAgent vs RequirementAnalysisAgent

| Aspect | `RequirementAgent` | `RequirementAnalysisAgent` |
|--------|-------------------|---------------------------|
| Used in | `graph/nodes.py` (generation graph) | `generation_context_service.py` (pre-graph) |
| Extra features | Thin-input enrichment, normalized-requirements merge | Stateless, no enrichment |
| Shared code | Same prompt constants from `requirement.py` | Same prompt constants |

**Classification:** INTENTIONAL DUPLICATE — different contexts (graph node vs. normalization service). Could be consolidated but serves different callers.

### 2. V1 vs V2 API

- V1: 19 routers, comprehensive but older
- V2: 2 routers, project-centric, actively used by frontend
- Frontend exclusively uses V2 for project/proposal lifecycle operations

**Classification:** LEGACY (V1) + CANONICAL (V2). V1 retained for backward compatibility.

### 3. `app/database/mongodb.py` (deleted)

Was a dead duplicate of `app/infrastructure/database/mongodb.py`. Already removed in prior cleanup.

### 4. `app/domain/value_objects/` (deleted)

Was dead code — `email.py`, `money.py`, `permissions.py` never imported. Already removed.

### 5. `rag/splitter.py` vs `rag/chunker.py`

- `splitter.py`: LangChain `RecursiveCharacterTextSplitter` wrapper
- `chunker.py`: Custom paragraph-based `DocumentChunker`
- Only `chunker.py` is actively used

**Classification:** LEGACY — `splitter.py` is unused dead code.

### 6. `rfp_service.py` (standalone) vs RFP handling in `api/v2/projects.py`

- `rfp_service.py` handles RFP upload, extraction, compliance matrix
- `api/v2/projects.py` calls `rfp_service` functions
- No duplicate — `rfp_service` is the service layer, V2 projects is the API layer

**Classification:** NOT A DUPLICATE — correct layering.

---

## 18. Potential Dead Code

### Backend

| File/Module | Status | Evidence |
|-------------|--------|----------|
| `rag/splitter.py` | **SAFE TO DELETE** | Never imported; custom `chunker.py` is used instead |
| `commercial_intelligence_service.py` | **ACTIVELY USED** | Used by V2 projects.py |
| `rfp_service.py` | **ACTIVELY USED** | Used by V2 projects.py and generation_context_service.py |
| `upload_service.py` | **ACTIVELY USED** | Used by rfp_service.py and rag/router.py |
| `search_service.py` | **ACTIVELY USED** | Used by V1 search.py router |

### Frontend

| File/Module | Status | Evidence |
|-------------|--------|----------|
| `uiSlice.ts` | **SAFE TO DELETE** | Already removed in prior cleanup |
| `RenderBoundary.tsx` | **SAFE TO DELETE** | Already removed in prior cleanup |
| `search/index.ts` | **SAFE TO DELETE** | Already removed in prior cleanup |

### Unused Exports (cleaned in prior cleanup)

- `useProposals` (list) and `useDeleteProposal` from `hooks/useProposals.ts` — removed

---

## 19. Over-Engineering / Excessive Abstraction

### 1. DI Container Layer

**Current:** `container.py` registers 13 service factories; routers use `Depends(get_service(ServiceType))`

**Observation:** Most services are stateless and could be instantiated directly. The container adds indirection without clear benefit in a FastAPI context where `Depends` already handles DI.

**Risk if removed:** Low — services don't maintain state between requests. However, the pattern is consistent and well-established.

**Recommendation:** Keep for now — consistent pattern, easy to test, low overhead.

### 2. Domain Interfaces (Repository ABCs)

**Current:** 7 ABC interfaces in `domain/interfaces/`, 7 implementations in `infrastructure/database/mongo_repositories/`

**Observation:** All implementations are MongoDB-only. No alternative implementations exist. The interfaces add indirection without current benefit.

**Risk if removed:** Low for production — but interfaces are useful for testing (mocking).

**Recommendation:** Keep — standard DDD pattern, useful for testing.

### 3. Separate Schemas vs Entities

**Current:** `schemas/` has 21 Pydantic models; `domain/entities/` has 7 entities

**Observation:** Some schema models closely mirror entity models (e.g., `ProposalResponse` vs `Proposal` entity). This is standard FastAPI practice for separating persistence from API contracts.

**Risk if removed:** Medium — mixing persistence and API concerns would make future changes harder.

**Recommendation:** Keep — standard FastAPI practice.

### 4. Graph Nodes vs Direct Agent Calls

**Current:** `graph/nodes.py` wraps agent calls in thin node functions

**Observation:** Most nodes are 5-15 lines that delegate to agents. The node layer adds clarity to the graph but is thin.

**Risk if removed:** Low — but LangGraph requires callable nodes, so this is structurally necessary.

**Recommendation:** Keep — LangGraph requirement.

---

## 20. Legacy / Compatibility Code

### V1 API

- 19 routers still registered alongside V2
- Frontend exclusively uses V2
- V1 retained for backward compatibility and some active endpoints (auth, clients, company-profile, proposals CRUD, generation, export, templates, search)

### `rag/splitter.py`

- LangChain `RecursiveCharacterTextSplitter` wrapper
- Superseded by custom `DocumentChunker`
- Never imported

### `app/lifecycle/machine.py`

- Proposal status state machine
- Actively used by `proposal_service.py`
- Not legacy — essential

---

## 21. Files That Should NOT Be Moved

| File | Reason |
|------|--------|
| `app/main.py` | FastAPI entrypoint — convention to keep at root |
| `app/workers/celery_app.py` | Celery config — convention to keep in workers/ |
| `app/workers/tasks.py` | Celery task definitions — must stay with celery_app |
| `app/graph/workflow.py` | Compiled LangGraph — import path referenced by workers |
| `app/config/settings.py` | Settings loaded by .env — import path referenced everywhere |
| `app/infrastructure/di/container.py` | DI container — import path referenced by all routers |
| `app/api/v1/api.py` | V1 router aggregation — imported by main.py |
| `app/api/v2/api.py` | V2 router aggregation — imported by main.py |
| `frontend/src/App.tsx` | React Router — root component |
| `frontend/src/main.tsx` | React entrypoint |
| `frontend/src/store/index.ts` | Redux store — imported by main.tsx |

---

## 22. Files That Could Potentially Be Moved

| File | Current Location | Potential Location | Risk |
|------|-----------------|-------------------|------|
| `app/services/rfp_service.py` | `services/` | `app/rfp/service.py` | Low — would group RFP logic together |
| `app/services/upload_service.py` | `services/` | `app/infrastructure/storage/` | Low — infrastructure concern |
| `app/services/search_service.py` | `services/` | `app/search/service.py` | Low — would group search logic |
| `app/services/commercial_intelligence_service.py` | `services/` | `app/commercial/service.py` | Low — would group commercial logic |
| `app/services/ai_edit_service.py` | `services/` | `app/agents/ai_edit.py` | Low — agent-level concern |
| `app/services/kb_sync_service.py` | `services/` | `app/rag/kb_sync.py` | Low — RAG-related concern |
| `app/intelligence/engine.py` | `intelligence/` | `app/agents/intelligence.py` | Low — agent-level concern |

---

## 23. Files That Could Potentially Be Merged

| Files | Reason | Risk |
|-------|--------|------|
| `RequirementAgent` + `RequirementAnalysisAgent` | Near-duplicate functionality | Medium — different callers, different state shapes |
| `rag/splitter.py` into `rag/chunker.py` | splitter.py is dead code | Low — just delete splitter.py |
| `app/schemas/project.py` + `app/schemas/project_v2.py` | Related project schemas | Low — V2 adds hub-specific fields |
| `app/api/v1/projects.py` + `app/api/v2/projects.py` | V2 is active, V1 is legacy | Medium — V1 has different endpoints |

---

## 24. Proposed Humanized Architecture

The goal: "Can a new developer understand where to go without knowing the architecture history?"

### Proposed Backend Structure

```
backend/app/
├── main.py                              # FastAPI entrypoint (KEEP)
├── config/                              # Settings, constants, logging (KEEP)
│   ├── settings.py
│   ├── constants.py
│   └── logging_config.py
├── api/                                 # API layer
│   ├── deps.py                          # Auth, permission, pagination deps (KEEP)
│   ├── errors.py                        # Error handlers (KEEP)
│   ├── v1/                              # V1 API — group by domain
│   │   ├── api.py
│   │   ├── auth.py
│   │   ├── users.py
│   │   ├── organizations.py
│   │   ├── workspaces.py
│   │   ├── members.py
│   │   ├── clients.py
│   │   ├── company_profile.py
│   │   ├── projects.py
│   │   ├── proposals.py
│   │   ├── templates.py
│   │   ├── activity.py
│   │   ├── realtime.py
│   │   ├── search.py
│   │   └── notifications.py
│   └── v2/                              # V2 API — project-centric
│       ├── api.py
│       ├── projects.py
│       └── proposals.py
├── domain/                              # Domain layer (KEEP)
│   ├── events.py
│   ├── exceptions.py
│   ├── entities/
│   └── interfaces/
├── services/                            # Business logic (KEEP)
│   ├── auth_service.py
│   ├── client_service.py
│   ├── company_profile_service.py
│   ├── generated_proposal_service.py
│   ├── generation_context_service.py
│   ├── intelligence_decision_service.py
│   ├── kb_sync_service.py
│   ├── member_service.py
│   ├── organization_service.py
│   ├── project_service.py
│   ├── proposal_collab_service.py
│   ├── proposal_service.py
│   ├── proposal_version_service.py
│   ├── rfp_service.py
│   ├── search_service.py
│   ├── template_service.py
│   ├── upload_service.py
│   ├── user_service.py
│   ├── workspace_service.py
│   └── ai_edit_service.py
├── agents/                              # LLM-based agents (KEEP)
│   ├── base.py
│   ├── context_packager.py
│   ├── writer_agent.py
│   ├── reviewer_agent.py
│   ├── requirement_agent.py
│   ├── requirement_analysis_agent.py
│   ├── rag_agent.py
│   ├── rfp_extraction_agent.py
│   └── rubric_checker.py
├── graph/                               # LangGraph (KEEP)
│   ├── state.py
│   ├── nodes.py
│   ├── edges.py
│   └── workflow.py
├── llm/                                 # LLM abstraction (KEEP)
│   ├── client.py
│   ├── models.py
│   ├── cache.py
│   ├── embeddings.py
│   ├── tokenizer.py
│   └── prompts/
├── rag/                                 # RAG pipeline (DELETE splitter.py)
│   ├── vectorstore.py
│   ├── service.py
│   ├── retriever.py
│   ├── chunker.py
│   ├── loader.py
│   ├── ingest.py
│   ├── router.py
│   └── schemas.py
├── engines/                             # Deterministic engines (KEEP)
├── commercial/                          # Commercial analysis (KEEP)
├── intelligence/                        # Opportunity intelligence (KEEP)
├── render/                              # Rendering pipeline (KEEP)
├── export/                              # Document export (KEEP)
├── billing/                             # Stripe billing (KEEP)
├── analytics/                           # Dashboard analytics (KEEP)
├── notifications/                       # Notifications (KEEP)
├── admin/                               # Admin (KEEP)
├── middleware/                           # Security, rate limiting, tenant (KEEP)
├── lifecycle/                           # Status state machine (KEEP)
├── templates/                           # Template rules (KEEP)
├── infrastructure/                      # Infrastructure layer (KEEP)
│   ├── auth/
│   ├── cache/
│   ├── database/
│   ├── di/container.py
│   ├── email/
│   ├── events/
│   ├── log/
│   └── usage/
└── workers/                             # Celery (KEEP)
    ├── celery_app.py
    ├── tasks.py
    └── worker_loop.py
```

### Proposed Frontend Structure

The frontend is already well-organized. Minor cleanup:

```
frontend/src/
├── App.tsx
├── main.tsx
├── api/                   # API clients (KEEP)
├── types/                 # TypeScript types (KEEP)
├── pages/                 # Page components (KEEP)
├── components/            # UI components (KEEP)
│   ├── ui/                # shadcn/ui primitives (KEEP)
│   ├── layout/            # Sidebar, Topbar (KEEP)
│   ├── auth/              # Auth guards (KEEP)
│   ├── proposal/          # Proposal components (KEEP)
│   ├── proposal-editor/   # Editor + AI editing (KEEP)
│   ├── intelligence/      # Analysis review (KEEP)
│   ├── search/            # Search components (DELETE index.ts barrel)
│   └── project/           # ComplianceMatrix (KEEP)
├── hooks/                 # Custom hooks (KEEP)
├── store/                 # Redux (DELETE uiSlice)
├── providers/             # Context providers (KEEP)
├── lib/                   # Utilities (KEEP)
└── styles/                # CSS (KEEP)
```

---

## 25. Migration Plan

### Phase 1: Safe Deletions (LOW RISK)

1. Delete `rag/splitter.py` — unused, superseded by `chunker.py`
2. Verify no imports break

### Phase 2: Minor Cleanup (LOW RISK)

3. Remove unused `useProposals` and `useDeleteProposal` exports — already done
4. Remove `uiSlice.ts` — already done
5. Remove `RenderBoundary.tsx` — already done
6. Remove `search/index.ts` barrel — already done

### Phase 3: Potential Consolidation (MEDIUM RISK)

7. Consider merging `RequirementAgent` + `RequirementAnalysisAgent` — requires refactoring callers
8. Consider deleting V1 API endpoints that are fully superseded by V2 — requires confirming no external consumers

### Phase 4: Structural Improvements (LOW RISK)

9. Move `rfp_service.py` into a dedicated `app/rfp/` module if RFP logic grows
10. Move `commercial_intelligence_service.py` into `app/commercial/` module
11. Move `ai_edit_service.py` into `app/agents/` module

### NOT Recommended

- Do NOT merge services layer into API layer — different concerns
- Do NOT remove domain interfaces — useful for testing
- Do NOT remove DI container — consistent pattern
- Do NOT merge V1 and V2 APIs — V1 has different endpoint contracts
- Do NOT simplify context packaging — token-budgeted batching is essential for quality

---

## 26. Risk Assessment

### High Risk (Do Not Touch)

| Item | Risk |
|------|------|
| `app/main.py` startup sequence | Breaking startup breaks everything |
| `app/workers/celery_app.py` | Breaking Celery breaks proposal generation |
| `app/graph/workflow.py` | Breaking LangGraph breaks generation pipeline |
| `app/llm/client.py` | Breaking LLM client breaks all AI features |
| `app/agents/context_packager.py` | Breaking context packaging breaks writer quality |
| `app/agents/writer_agent.py` | Breaking writer breaks proposals |
| MongoDB indexes in `mongodb.py` | Breaking indexes breaks queries |
| JWT auth flow | Breaking auth locks out all users |

### Medium Risk (Test Thoroughly)

| Item | Risk |
|------|------|
| V1 API endpoints | Some may have external consumers |
| `generation_context_service.py` | Complex normalization logic |
| `proposal_service.py` | Core CRUD, editor, lifecycle |
| `render/` pipeline | Export quality depends on it |
| `billing/service.py` | Stripe integration |

### Low Risk (Safe to Modify)

| Item | Risk |
|------|------|
| Frontend components | Visual changes, easily tested |
| `analytics/service.py` | Read-only aggregation |
| `search_service.py` | Isolated functionality |
| `template_service.py` | Standalone CRUD |
| `notifications/` | Additive feature |

---

## 27. Recommended Cleanup Order

1. **Delete `rag/splitter.py`** — proven dead, zero imports
2. **Run full test suite** — verify no regressions
3. **Verify TypeScript compilation** — `npx tsc --noEmit`
4. **Document V1 vs V2 API surface** — confirm which V1 endpoints are still needed
5. **Consider RequirementAgent consolidation** — medium effort, low risk
6. **Consider service module moves** — low effort, low risk

---

## 28. Developer Quick Reference

### "If I want to change X, open Y."

| I want to... | Open |
|--------------|------|
| Change proposal generation flow | `backend/app/graph/workflow.py` + `backend/app/graph/nodes.py` |
| Change proposal prompts | `backend/app/llm/prompts/writer.py` |
| Change LLM provider or fallback | `backend/app/llm/client.py` + `backend/app/llm/models.py` |
| Change RAG retrieval | `backend/app/rag/service.py` + `backend/app/rag/retriever.py` |
| Change embeddings | `backend/app/llm/embeddings.py` |
| Change Qdrant config | `backend/app/rag/service.py` + `backend/app/config/settings.py` |
| Change Company Profile | `backend/app/services/company_profile_service.py` + `frontend/src/pages/CompanyProfile.tsx` |
| Change proposal sections | `backend/app/templates/section_rules.py` + `backend/app/templates/proposal_structure.json` |
| Change writer batching | `backend/app/agents/context_packager.py` + `backend/app/agents/writer_agent.py` |
| Change Celery config | `backend/app/workers/celery_app.py` |
| Change proposal retry | `frontend/src/pages/ProposalDetail.tsx` (retry handler) |
| Change PDF rendering | `backend/app/export/renderers/html.py` + `backend/app/render/pipeline.py` |
| Add an API endpoint | `backend/app/api/v1/` or `backend/app/api/v2/` + register in `api.py` |
| Change authentication | `backend/app/services/auth_service.py` + `backend/app/infrastructure/auth/` |
| Change frontend proposal editor | `frontend/src/pages/ProposalEditor.tsx` + `frontend/src/components/proposal-editor/` |
| Change frontend API calls | `frontend/src/api/v2.ts` (V2) or `frontend/src/api/proposals.ts` (V1) |
| Change MongoDB schema | `backend/app/domain/entities/` + `backend/app/infrastructure/database/mongodb.py` (indexes) |
| Change business engines | `backend/app/engines/` (16 engines orchestrated by `proposal_context_builder.py`) |
| Change intelligence analysis | `backend/app/intelligence/engine.py` + `frontend/src/components/intelligence/` |
| Change commercial analysis | `backend/app/commercial/engine.py` + `frontend/src/components/intelligence/commercial/` |
| Change RFP extraction | `backend/app/agents/rfp_extraction_agent.py` + `backend/app/services/rfp_service.py` |
| Change proposal quality checks | `backend/app/agents/rubric_checker.py` |
| Change notification system | `backend/app/notifications/service.py` + `backend/app/notifications/handlers.py` |
| Change billing limits | `backend/app/billing/limits.py` + `backend/app/billing/service.py` |
| Change analytics dashboard | `backend/app/analytics/service.py` + `frontend/src/pages/Dashboard.tsx` |
| Change search functionality | `backend/app/services/search_service.py` + `frontend/src/pages/Search.tsx` |
| Change templates | `backend/app/services/template_service.py` + `frontend/src/pages/Templates.tsx` |

---

*End of Architecture Guide*
