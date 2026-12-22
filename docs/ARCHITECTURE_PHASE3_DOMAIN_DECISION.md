# Architecture Phase 3 — Domain Organization Decision

## 1. Current Structure

```
backend/app/
├── services/                          # Flat service layer (23 files)
│   ├── ai_edit_service.py             # AI-assisted editing (Phase 11.5)
│   ├── auth_service.py
│   ├── client_service.py
│   ├── commercial_intelligence_service.py  # Commercial CRUD (Phase 8)
│   ├── company_profile_service.py
│   ├── generated_proposal_service.py
│   ├── generation_context_service.py
│   ├── intelligence_decision_service.py
│   ├── kb_sync_service.py             # KB sync (RAG domain)
│   ├── member_service.py
│   ├── organization_service.py
│   ├── project_service.py
│   ├── proposal_collab_service.py
│   ├── proposal_service.py
│   ├── proposal_version_service.py
│   ├── rfp_service.py                 # RFP CRUD + extraction
│   ├── search_service.py              # Cross-entity search
│   ├── template_service.py
│   ├── upload_service.py              # File upload utility
│   ├── user_service.py
│   └── workspace_service.py
│
├── commercial/                        # Existing domain module (Phase 8)
│   ├── __init__.py                    # exports run_commercial_analysis
│   ├── bid.py
│   ├── confidence.py
│   ├── config.py
│   ├── cost.py
│   ├── engine.py                      # Pure function: run_commercial_analysis()
│   ├── revenue.py
│   └── snapshot.py
│
├── intelligence/                      # Existing domain module (Phase 5)
│   ├── __init__.py                    # exports build_opportunity_intelligence
│   ├── engine.py                      # Orchestrator
│   ├── extract.py
│   ├── gaps.py
│   ├── requirements.py
│   ├── risks.py
│   ├── scores.py
│   ├── utils.py
│   └── win_strategy.py
│
├── lifecycle/                         # Existing domain module
│   ├── __init__.py
│   └── machine.py
│
├── rag/                               # Existing domain module (Phase 6)
│   ├── __init__.py
│   ├── client.py
│   ├── embeddings.py
│   ├── ingestor.py
│   ├── retriever.py
│   ├── router.py
│   ├── service/
│   └── ...
│
└── engines/                           # Legacy engine layer (mostly orphaned)
    ├── commercial_engine.py           # Orphaned stub (active code in app/commercial/)
    └── ...
```

---

## 2. Candidate-by-Candidate Analysis

### Candidate 1: rfp_service.py

| Attribute | Detail |
|---|---|
| **Path** | `backend/app/services/rfp_service.py` (247 lines) |
| **Responsibility** | RFP document lifecycle: upload, text extraction, AI-powered requirement extraction, compliance matrix generation, brief compilation, CRUD persistence |
| **Exports** | `RfpService` class, `rfp_service` singleton, `build_compliance_matrix()`, `compile_rfp_brief()`, `extract_text_from_file()` |
| **Consumers** | `app/api/v2/projects.py` (10+ usages), `app/services/generation_context_service.py` (1 import: `compile_rfp_brief`) |
| **Tests** | `tests/unit/api/test_rfp.py` (dedicated), `test_product_e2e.py`, `test_generation_gate.py`, `test_commercial_intelligence.py` (all monkeypatch extraction agent) |
| **Domain** | RFP Processing — cross-cutting (feeds generation, intelligence, commercial) |
| **Current location appropriate?** | **Yes.** RFP service is consumed by multiple unrelated consumers (v2/projects.py, generation_context_service). It is not subordinate to a single domain module. |
| **Would moving improve discoverability?** | No. Moving to `app/rfp/` would create a 1-file module that duplicates what `app/services/` already provides. |
| **Would moving create circular imports?** | No direct risk, but would require updating 4+ test files that monkeypatch `app.services.rfp_service.*` paths. |
| **Recommendation** | **KEEP** |
| **Risk** | None — current location is appropriate for a cross-cutting service |

### Candidate 2: upload_service.py

| Attribute | Detail |
|---|---|
| **Path** | `backend/app/services/upload_service.py` (54 lines) |
| **Responsibility** | File upload validation (extension whitelist, size limit) and persistence to disk |
| **Exports** | `UploadService` class, `upload_service` singleton, `ALLOWED_EXTENSIONS` |
| **Consumers** | `app/services/rfp_service.py` (1 import), `app/rag/router.py` (1 import) |
| **Tests** | None — no dedicated tests exist |
| **Domain** | Infrastructure / Cross-cutting utility |
| **Current location appropriate?** | **Yes.** It is a generic utility used by multiple domains (RFP + RAG). It has no domain model. |
| **Would moving improve discoverability?** | No. It is a 54-line utility — putting it in its own module would be over-engineering. |
| **Would moving create circular imports?** | No — but 2 consumers would need import path updates. |
| **Recommendation** | **KEEP** |
| **Risk** | None — correct location for a cross-cutting utility |

### Candidate 3: search_service.py

| Attribute | Detail |
|---|---|
| **Path** | `backend/app/services/search_service.py` (404 lines) |
| **Responsibility** | Unified tenant-scoped search across Proposals, Projects, Clients, and RFPs |
| **Exports** | 5 public async functions: `search_proposals`, `search_projects`, `search_clients`, `search_rfps`, `global_search` |
| **Consumers** | `app/api/v1/search.py` (only consumer — 6 usages) |
| **Tests** | `tests/unit/test_search.py` (495 lines, 16 test classes, comprehensive) |
| **Domain** | Cross-cutting search (spans 4 entity types) |
| **Current location appropriate?** | **Yes.** Search crosses all entity boundaries — it does not belong to any single domain. Its location in `app/services/` is appropriate for a cross-cutting concern. |
| **Would moving improve discoverability?** | No. Moving to `app/search/` would create a 1-file module. |
| **Would moving create circular imports?** | No — single consumer, simple update. |
| **Recommendation** | **KEEP** |
| **Risk** | None |

### Candidate 4: commercial_intelligence_service.py

| Attribute | Detail |
|---|---|
| **Path** | `backend/app/services/commercial_intelligence_service.py` (138 lines) |
| **Responsibility** | CRUD persistence for commercial intelligence rows (get, list, upsert with audit log) |
| **Exports** | `CommercialIntelligenceService` class, `commercial_intelligence_service` singleton |
| **Consumers** | `app/api/v2/projects.py` (lines 22, 492-537: GET/PUT `/commercial`) |
| **Tests** | `tests/unit/api/test_commercial_intelligence.py` (27 scenarios), `test_analytics.py`, `test_product_e2e.py` |
| **Domain** | Commercial Intelligence (Phase 8) |
| **Current location appropriate?** | **Partially.** The `app/commercial/` domain module already exists with `engine.py` (pure computation). The service is the persistence layer for that same domain. Splitting persistence from computation across two top-level directories (`app/services/` + `app/commercial/`) makes the domain boundary less visible. |
| **Would moving improve discoverability?** | **Yes.** Moving to `app/commercial/service.py` groups the commercial domain's persistence with its computation. The v2/projects.py router already imports from both `app.commercial` and `app.services.commercial_intelligence_service` — consolidating under one directory makes the dependency chain obvious. |
| **Would moving create circular imports?** | **No.** The service imports only from `app.infrastructure.database`, `app.infrastructure.audit`, and `app.config.settings`. The `app/commercial/` module has no imports from `app/services/`. No circular dependency possible. |
| **Would moving require changing many imports?** | **3 files**: `app/api/v2/projects.py` (1 import), `app/analytics/service.py` (direct collection access, no import change needed), 4 test files (monkeypatch paths). |
| **Recommendation** | **MOVE** |
| **Destination** | `app/commercial/service.py` |
| **Risk** | Low — 3 import sites, all in backend |

### Candidate 5: ai_edit_service.py

| Attribute | Detail |
|---|---|
| **Path** | `backend/app/services/ai_edit_service.py` (108 lines) |
| **Responsibility** | AI-assisted content editing of proposal sections (improve, rewrite, shorten, expand, professional, grammar, tone) |
| **Exports** | `AIEditService` class, `ai_edit_service` singleton |
| **Consumers** | `app/api/v1/proposals.py` (lazy import at line 475, single endpoint) |
| **Tests** | `tests/unit/test_ai_edit_service.py` (342 lines), `tests/unit/test_ai_edit_api.py` (135 lines) |
| **Domain** | Proposal Editing (Phase 11.5) |
| **Current location appropriate?** | **Yes.** The service is stateless, has no domain model, and is consumed by a single endpoint in the proposals router. It fits naturally in `app/services/` alongside `proposal_service.py`, `proposal_collab_service.py`, and `proposal_version_service.py`. |
| **Would moving improve discoverability?** | No. Creating `app/ai-edit/` or similar would be over-engineering for a 108-line stateless service. |
| **Would moving create circular imports?** | No — but single consumer would need import path update. |
| **Recommendation** | **KEEP** |
| **Risk** | None |

### Candidate 6: kb_sync_service.py

| Attribute | Detail |
|---|---|
| **Path** | `backend/app/services/kb_sync_service.py` (185 lines) |
| **Responsibility** | KB synchronization: auto-ingest finalized proposals into Qdrant, update outcomes, compile cross-client leak markers |
| **Exports** | `KbSyncService` class, `kb_sync_service` singleton, `compile_proposal_markdown()` |
| **Consumers** | `app/services/proposal_service.py` (lines 323, 428), `app/services/generated_proposal_service.py` (lines 138, 321) |
| **Tests** | `tests/unit/api/test_kb_sync.py` (296 lines), `test_cross_client_leaks.py`, `test_product_e2e.py` |
| **Domain** | RAG / Knowledge Base |
| **Current location appropriate?** | **Partially.** The service's core dependencies are `app.rag.ingest`, `app.rag.schemas`, and `app.rag.qdrant_service`. It bridges the proposal lifecycle with the RAG ingestion pipeline. The `app/rag/` directory already contains `ingestor.py`, `service/`, and `router.py` — this service belongs to the same domain. |
| **Would moving improve discoverability?** | **Yes.** Moving to `app/rag/kb_sync.py` groups the RAG domain's KB sync logic with its ingestion pipeline. Currently, a developer looking at `app/rag/` would not find the KB sync service there, even though it is tightly coupled to RAG. |
| **Would moving create circular imports?** | **No.** The service imports from `app.infrastructure.database`, `app.rag.ingest`, `app.rag.schemas`, and `app.rag.qdrant_service`. The `app/rag/` module has no imports from `app/services/`. No circular dependency possible. |
| **Would moving require changing many imports?** | **4 files**: `app/services/proposal_service.py` (2 calls), `app/services/generated_proposal_service.py` (2 lazy imports), 3 test files (monkeypatch paths). |
| **Recommendation** | **MOVE** |
| **Destination** | `app/rag/kb_sync.py` |
| **Risk** | Low — 4 production + 3 test import sites |

### Candidate 7: intelligence engine

| Attribute | Detail |
|---|---|
| **Path** | `backend/app/intelligence/` (8 source files + `__init__.py`) |
| **Responsibility** | Deterministic requirement-intelligence analysis: extract, gaps, risks, requirements, win strategy, scoring, generation gate |
| **Exports** | `build_opportunity_intelligence` (via `__init__.py`) |
| **Consumers** | `app/services/generation_context_service.py` (lines 27, 785), `app/services/intelligence_decision_service.py` (line 24) |
| **Tests** | `tests/unit/intelligence/test_engine.py` (264 lines, 15 tests) |
| **Domain** | Intelligence (Phase 5) — already a well-structured domain module |
| **Current location appropriate?** | **Yes.** The `app/intelligence/` directory is already a well-organized domain module with clear internal structure (engine, extract, gaps, requirements, risks, scores, utils, win_strategy). It has a proper `__init__.py` that exports the public API. |
| **Would moving improve discoverability?** | No — it is already in the right place. |
| **Would moving create circular imports?** | N/A — no move recommended. |
| **Recommendation** | **KEEP** |
| **Risk** | None — already correct |

---

## 3. Domain Relationships

Based on actual code dependencies (not hypothetical groupings):

```
RFP Domain
├── app/services/rfp_service.py          (CRUD + extraction + compliance)
├── app/api/v2/projects.py               (upload, analyze, list endpoints)
├── app/agents/rfp_extraction_agent.py   (AI extraction)
└── feeds into:
    ├── generation_context_service.py    (compile_rfp_brief)
    └── app/intelligence/                (RFP extraction → intelligence)

Intelligence Domain (already well-organized)
├── app/intelligence/engine.py           (orchestrator)
├── app/intelligence/extract.py          (document extraction)
├── app/intelligence/gaps.py             (gap analysis)
├── app/intelligence/requirements.py     (requirement intelligence)
├── app/intelligence/risks.py            (risk analysis)
├── app/intelligence/scores.py           (readiness scoring)
├── app/intelligence/win_strategy.py     (strategy assembly)
├── app/intelligence/utils.py            (shared helpers)
└── consumed by:
    ├── generation_context_service.py    (build_intelligence_payload)
    └── intelligence_decision_service.py (conflict_identity)

Commercial Domain (partially organized)
├── app/commercial/engine.py             (pure computation: run_commercial_analysis)
├── app/commercial/bid.py                (bid decision)
├── app/commercial/cost.py               (cost estimation)
├── app/commercial/revenue.py            (revenue resolution)
├── app/commercial/confidence.py         (confidence scoring)
├── app/commercial/snapshot.py           (reproducibility)
├── app/commercial/config.py             (configuration)
├── [PROPOSED] app/commercial/service.py (persistence: CRUD)
└── consumed by:
    └── app/api/v2/projects.py           (GET/PUT /commercial)

RAG Domain (partially organized)
├── app/rag/client.py                    (Qdrant client)
├── app/rag/embeddings.py                (embedding models)
├── app/rag/ingestor.py                  (ingestion pipeline)
├── app/rag/retriever.py                 (search + rerank)
├── app/rag/router.py                    (API endpoints)
├── [PROPOSED] app/rag/kb_sync.py        (KB sync for finalized proposals)
└── consumed by:
    ├── app/services/proposal_service.py
    └── app/services/generated_proposal_service.py

Cross-Cutting Services (correctly in app/services/)
├── search_service.py                    (cross-entity search)
├── upload_service.py                    (file upload utility)
├── ai_edit_service.py                   (AI editing for proposals)
├── auth_service.py, user_service.py     (auth)
├── organization_service.py, member_service.py, workspace_service.py  (multi-tenancy)
├── client_service.py, project_service.py  (CRM)
├── proposal_service.py, proposal_collab_service.py, proposal_version_service.py  (proposal CRUD)
├── generated_proposal_service.py        (generation orchestrator)
├── generation_context_service.py        (context normalization)
├── template_service.py                  (templates)
└── company_profile_service.py           (company profile)
```

---

## 4. Recommended Humanized Structure

### CURRENT → PROPOSED

```
CURRENT:
app/
├── services/
│   ├── commercial_intelligence_service.py   ← SPLIT from commercial domain
│   ├── kb_sync_service.py                   ← SPLIT from RAG domain
│   └── ... (20 other services)
├── commercial/
│   └── engine.py + helpers                  ← no persistence layer
├── rag/
│   └── client.py + ingestor.py + ...        ← no KB sync
└── intelligence/
    └── well-organized domain module          ← already correct

PROPOSED:
app/
├── services/
│   └── ... (18 other services — unchanged)
├── commercial/
│   ├── __init__.py
│   ├── engine.py                            ← unchanged
│   ├── bid.py, cost.py, revenue.py, ...     ← unchanged
│   └── service.py                           ← MOVED from services/commercial_intelligence_service.py
├── rag/
│   ├── __init__.py
│   ├── client.py, ingestor.py, ...          ← unchanged
│   ├── router.py                            ← unchanged
│   └── kb_sync.py                           ← MOVED from services/kb_sync_service.py
└── intelligence/
    └── (unchanged — already correct)
```

**Total moves: 2 files.** Everything else stays.

---

## 5. Migration Order

| Order | File | From | To | Import Sites | Risk |
|---|---|---|---|---|---|
| 1 | `commercial_intelligence_service.py` | `app/services/` | `app/commercial/service.py` | 1 production + 4 test | Low |
| 2 | `kb_sync_service.py` | `app/services/` | `app/rag/kb_sync.py` | 2 production + 3 test | Low |

Both moves are low-risk because:
- No circular imports possible (verified by dependency analysis)
- Both destination modules already exist and are well-organized
- The source and destination are in the same backend package
- Each move affects ≤7 files total

---

## 6. Files That Should NOT Be Moved

| File | Reason |
|---|---|
| `rfp_service.py` | Cross-cutting service consumed by multiple unrelated domains (v2/projects.py + generation_context_service). Correct location in `app/services/`. |
| `upload_service.py` | Generic utility (54 lines) used by RFP + RAG. Correct location in `app/services/`. |
| `search_service.py` | Cross-cutting search spanning 4 entity types. Correct location in `app/services/`. |
| `ai_edit_service.py` | Stateless service for proposal editing. Correct location in `app/services/` alongside other proposal services. |
| `generation_context_service.py` | Core orchestration service. Correct location in `app/services/`. |
| `generated_proposal_service.py` | Generation orchestrator. Correct location in `app/services/`. |
| `proposal_service.py` | Proposal CRUD. Correct location in `app/services/`. |
| All `app/intelligence/*` files | Already a well-organized domain module. No changes needed. |
| All `app/commercial/*` files (except adding service.py) | Already a well-organized domain module. No changes needed. |
| All `app/rag/*` files (except adding kb_sync.py) | Already a well-organized domain module. No changes needed. |
| `app/engines/commercial_engine.py` | Orphaned stub — should be deleted separately, not moved. |

---

## 7. Final Decision Table

| # | Candidate | Decision | Destination | Risk | Confidence | Import Sites |
|---|---|---|---|---|---|---|
| 1 | `rfp_service.py` | **KEEP** | — | None | High | — |
| 2 | `upload_service.py` | **KEEP** | — | None | High | — |
| 3 | `search_service.py` | **KEEP** | — | None | High | — |
| 4 | `commercial_intelligence_service.py` | **MOVE** | `app/commercial/service.py` | Low | High | 1 prod + 4 test |
| 5 | `ai_edit_service.py` | **KEEP** | — | None | High | — |
| 6 | `kb_sync_service.py` | **MOVE** | `app/rag/kb_sync.py` | Low | High | 2 prod + 3 test |
| 7 | intelligence engine | **KEEP** | — | None | High | — |

**Summary: 5 KEEP, 2 MOVE, 0 MERGE, 0 DEFER, 0 INVESTIGATE**

---

## 8. Recommended Next Action

**Execute MOVE #1: `commercial_intelligence_service.py` → `app/commercial/service.py`**

This is the lowest-risk move with the highest confidence:
- Only 1 production import site (`app/api/v2/projects.py`)
- The destination module (`app/commercial/`) already exists and is well-organized
- The service is tightly coupled to the commercial domain
- No circular import risk (verified: service imports only from infrastructure, not from app/commercial/)
- 4 test files need monkeypatch path updates (mechanical, not behavioral)

After executing both moves, run the full affected test suite to verify:
- `test_commercial_intelligence.py` (27 scenarios)
- `test_kb_sync.py` (integration + unit tests)
- `test_cross_client_leaks.py`
- `test_product_e2e.py` (E2E flow)
