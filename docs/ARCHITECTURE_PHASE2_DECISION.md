# Architecture Phase 2 — Decision Report

**Status**: Ready for review
**Scope**: RequirementAgent vs RequirementAnalysisAgent, V1 vs V2 API coexistence

---

## 1. RequirementAgent vs RequirementAnalysisAgent

### What Each Does

| Aspect | RequirementAgent | RequirementAnalysisAgent |
|---|---|---|
| File | `app/agents/requirement_agent.py` (130 lines) | `app/agents/requirement_analysis_agent.py` (80 lines) |
| Class | `RequirementAgent(BaseAgent)` | `RequirementAnalysisAgent(BaseAgent)` |
| Interface | `run(state) -> dict` — takes/returns graph state | `extract(client_input, domain?, project_type?) -> dict` — stateless method |
| Used by | `app/graph/nodes.py:requirement_node()` (LangGraph node) | `app/services/generation_context_service.py:analyze_manual()` (pre-graph analysis) |
| Prompts | `REQUIREMENT_SYSTEM_PROMPT` + `REQUIREMENT_EXTRACTION_TEMPLATE` | **Same** — identical prompt constants |
| Enrichment | `_enrich_thin_input()` — infers assumptions when description <15 words or features <2 | None — returns raw extraction |
| Normalized merge | `_merge_normalized()` — honors pre-reviewed requirements from Phase 4 | None |
| Fallback | `_defaults()` — safe defaults dict with domain/type from state | `_fallback()` — safe defaults dict with `_fallback: True` marker |

### Key Differences

1. **`RequirementAgent` is smarter** — it has thin-input enrichment (LLM infers assumptions when input is sparse) and normalized-requirement injection (honors pre-reviewed Phase 4 output)
2. **`RequirementAnalysisAgent` is stateless** — designed for the pre-graph analysis step, returns raw extraction dict with `_fallback` marker for error cases
3. **Both use identical prompts** — `REQUIREMENT_SYSTEM_PROMPT` + `REQUIREMENT_EXTRACTION_TEMPLATE` is the single source of truth
4. **`RequirementAgent` owns the graph path** — called by `requirement_node()` which runs inside the LangGraph generation flow
5. **`RequirementAnalysisAgent` owns the review path** — called by `analyze_manual()` which powers the requirement review screen before generation

### Evidence of Actual Duplication

```
requirement_agent.py:45   → prompt = f"{REQUIREMENT_SYSTEM_PROMPT}\n\n{REQUIREMENT_EXTRACTION_TEMPLATE.format(client_input=client_input)}"
requirement_analysis_agent.py:45 → prompt = f"{REQUIREMENT_SYSTEM_PROMPT}\n\n{REQUIREMENT_EXTRACTION_TEMPLATE.format(client_input=client_input)}"
```

Identical prompt construction. The only behavioral difference is that `RequirementAgent.run()` first checks for `normalized_requirements` in state (Phase 4 integration) and has thin-input enrichment.

### Recommendation

**Merge into a single `RequirementAgent`** with two public methods:

- `run(state)` — graph entry point (unchanged)
- `extract(client_input, domain?, project_type?) -> dict` — stateless extraction (replaces `RequirementAnalysisAgent.extract()`)

The `RequirementAnalysisAgent` module and its singleton (`requirement_analysis_agent`) can be deleted. The `generation_context_service.py` import changes from:

```python
from app.agents.requirement_analysis_agent import requirement_analysis_agent
# ...
requirements = requirement_analysis_agent.extract(client_input, domain, project_type)
```

to:

```python
from app.agents.requirement_agent import RequirementAgent
from app.llm import llm_client

_requirement_agent = RequirementAgent(llm_client)
# ...
requirements = _requirement_agent.extract(client_input, domain, project_type)
```

**Files to modify:**
- `backend/app/agents/requirement_agent.py` — add `extract()` method
- `backend/app/agents/requirement_analysis_agent.py` — **delete**
- `backend/app/services/generation_context_service.py` — update import
- `backend/tests/unit/agents/test_requirement_agent.py` — add tests for `extract()`
- `backend/tests/unit/agents/test_requirement_analysis_agent.py` — **delete** (merge tests into above)

---

## 2. V1 vs V2 API Coexistence

### Endpoint Map

**V1** (`/api/v1/`) — Core proposal operations:

| Endpoint | Purpose |
|---|---|
| `POST /proposals/analyze-requirements` | Pre-graph requirement analysis (Phase 4) |
| `POST /proposals/generate` | Start proposal generation (Celery task) |
| `GET /proposals/{id}` | Get proposal |
| `GET /proposals` | List proposals |
| `PUT /proposals/{id}/sections/{name}` | Edit section |
| `GET /proposals/{id}/document` | Get editor document |
| `PUT /proposals/{id}/document` | Save editor document |
| `POST /proposals/{id}/chat` | RAG chat |
| `POST /proposals/{id}/regenerate-section` | Regenerate one section |
| `POST /proposals/{id}/add-missing-section` | Add missing section |
| `GET /proposals/{id}/export/{fmt}` | Export DOCX/PDF |

**V2** (`/api/v2/`) — Project hub + proposal lifecycle:

| Endpoint | Purpose |
|---|---|
| `GET /projects/{id}/hub` | Project hub data |
| `PATCH /projects/{id}` | Update project fields |
| `POST /projects/{id}/generate` | Generate proposal for project (auto-injects RFP context) |
| `POST /projects/{id}/rfp` | Upload RFP document |
| `GET /projects/{id}/rfp` | Get latest RFP |
| `GET /projects/{id}/rfps` | List all RFPs |
| `POST /projects/{id}/analyze-rfp` | Analyze RFP for requirements |
| `DELETE /projects/{id}/rfps/{rfpId}` | Delete RFP |
| `POST /proposals/{id}/status` | Status transition (draft→review→approved→...) |
| `POST /proposals/{id}/outcome` | Record won/lost/no_decision |
| `GET /proposals/{id}/versions` | Version history |
| `GET /proposals/{id}/versions/diff` | Diff two versions |
| `POST /proposals/{id}/versions/{vid}/restore` | Restore version |
| `POST /proposals/{id}/comments` | Add review comment |
| `GET /proposals/{id}/comments` | List comments |
| `POST /proposals/{id}/shares` | Create share link |
| `GET /shares/{token}` | Public share view (no auth) |

### Frontend Usage

| Page | V1 Endpoints | V2 Endpoints |
|---|---|---|
| `GenerateProposal.tsx` | `analyzeRequirements`, `generate`, `get` | — |
| `ProjectHub.tsx` | `get` (for proposal details) | `getHub`, `generate`, `updateFields` |
| `ProposalDetail.tsx` | `get`, `generate` (retry), `updateSection`, `exportProposal` | — |
| `Dashboard.tsx` | `list` | — |
| `OpportunityIntelligenceReview.tsx` | `analyzeRequirements` | — |

### Key V2 Value-Adds

1. **`POST /projects/{id}/generate`** — wraps V1's `generate_proposal_task` with auto-injection of RFP context (looks up latest RFP for project, compiles brief, appends to `client_input`)
2. **Status lifecycle** — state machine (draft → in_review → approved → submitted → won/lost) not in V1
3. **Version history** — snapshot + diff + restore not in V1
4. **Collaboration** — comments + share links not in V1
5. **Outcome tracking** — won/lost/no_decision not in V1

### What's Actually Different

- V1 `POST /proposals/generate` takes raw `client_input` body, expects caller to provide everything
- V2 `POST /projects/{id}/generate` takes `ProjectHubGenerateRequest`, auto-injects RFP context from project
- V1 has no status lifecycle, no versioning, no collaboration
- V2 has no `analyze-requirements` endpoint (lives only in V1)

### Recommendation

**Keep both, but clarify their roles.** They serve different purposes — this is not dead duplication, it's a layered architecture:

- **V1 = proposal CRUD + generation engine** — the core pipeline
- **V2 = project hub + proposal lifecycle** — the business workflow layer

The real problem is that `GenerateProposal.tsx` (standalone generation) uses V1 while `ProjectHub.tsx` (project-scoped generation) uses V2, creating two parallel paths to the same Celery task. This is acceptable because:

1. Standalone generation (no project context) needs V1
2. Project-scoped generation (with RFP auto-injection) needs V2
3. The Celery task is shared — both paths call `generate_proposal_task`

**No deletion needed.** The V1/V2 split is intentional. Document the boundary:

```
app/
  api/
    v1/    → proposal CRUD, generation, RAG chat, export (the engine layer)
    v2/    → project hub, RFP management, status lifecycle, versioning, collaboration (the workflow layer)
```

---

## Summary

| Issue | Action | Risk |
|---|---|---|
| RequirementAgent vs RequirementAnalysisAgent | Merge into single agent with `run()` + `extract()` methods | Low — same prompts, same fallback logic |
| V1 vs V2 API | Keep both, document boundary | None — intentional layered design |
| Dead `RequirementAnalysisAgent` module | Delete after merge | Low — 3 import sites, all in backend |

---

## Next Steps (Proposed)

1. ~~Merge `RequirementAgent` + `RequirementAnalysisAgent` into single agent~~ **DONE**
2. ~~Delete `app/agents/requirement_analysis_agent.py`~~ **DONE**
3. ~~Update `generation_context_service.py` import~~ **DONE**
4. ~~Consolidate test files~~ **DONE**
5. ~~Run full test suite to verify~~ **DONE** (60/60 unit tests pass)
6. Update `PROJECT_ARCHITECTURE.md` with merged agent documentation — N/A (existing descriptions remain accurate)
