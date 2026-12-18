"""Step 3: RFP document service.

Uploads an RFP file against a project, extracts structured requirements via
the RFP extraction agent, builds a compliance matrix (deterministic mapping of
each extracted requirement to our delivery capabilities), and persists the
result in the ``rfps`` collection.
"""

import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from bson import ObjectId
from fastapi import UploadFile

from app.agents.rfp_extraction_agent import rfp_extraction_agent
from app.infrastructure.database.mongodb import get_database
from app.rag.loader import load_docx, load_pdf, load_text_file
from app.services.upload_service import upload_service

logger = logging.getLogger("proposalcraft.rfp")

MAX_RFP_CHARS = 100_000

# Deterministic capability catalog: category -> keywords that indicate the
# agency can deliver that requirement out of the box. Requirements without a
# keyword match are marked "not_covered" so the matrix surfaces real gaps.
CAPABILITY_KEYWORDS: dict[str, list[str]] = {
    "functional": [
        "portal", "dashboard", "api", "workflow", "module", "integration",
        "import", "export", "report", "notification", "mobile", "web",
        "automation", "crud", "role", "permission", "search", "billing",
        "payments", "crm", "erp", "warehouse", "inventory", "ecommerce",
    ],
    "security": [
        "encryption", "rbac", "auth", "sso", "2fa", "audit", "hipaa",
        "gdpr", "pci", "soc2", "iso 27001", "token", "firewall", "vpn",
        "penetration", "vulnerability", "access control",
    ],
    "performance": [
        "uptime", "sla", "latency", "scale", "concurrency", "load",
        "high availability", "disaster recovery", "backup", "caching",
    ],
    "integration": [
        "api", "rest", "webhook", "sftp", "ldap", "saml", "crm", "erp",
        "payment gateway", "stripe", "sql", "data migration", "legacy",
    ],
    "compliance": [
        "hipaa", "gdpr", "pci", "soc2", "ferpa", "coppa", "iso", "sox",
        "audit", "retention", "breach", "data protection", "privacy",
    ],
    "support": [
        "support", "maintenance", "sla", "training", "documentation",
        "24/7", "helpdesk", "warranty",
    ],
    "deliverable": [
        "deliverable", "milestone", "report", "handover", "demo", "deploy",
        "go-live", "documentation", "source code",
    ],
}

COVERED_KEYWORDS = {
    "functional": [
        "portal", "dashboard", "api", "workflow", "module", "integration",
        "import", "export", "report", "notification", "automation", "crud",
        "role", "permission", "search", "billing", "payments", "crm", "erp",
    ],
    "security": ["encryption", "rbac", "auth", "sso", "audit", "hipaa", "gdpr", "pci", "soc2", "token"],
    "performance": ["uptime", "sla", "latency", "scale", "backup", "caching", "high availability"],
    "integration": ["api", "rest", "webhook", "crm", "erp", "sql", "data migration", "stripe"],
    "compliance": ["hipaa", "gdpr", "pci", "soc2", "ferpa", "iso", "audit", "data protection"],
    "support": ["support", "maintenance", "training", "documentation", "sla"],
    "deliverable": ["deliverable", "milestone", "deploy", "go-live", "documentation", "demo"],
}


def build_compliance_matrix(extraction: dict) -> dict:
    """Map each extracted requirement to a coverage status.

    covered      -> the agency demonstrably delivers this capability
    partial      -> the capability is achievable with configuration/build
    not_covered  -> no matching capability; surfaces as a real gap
    """
    requirements = extraction.get("key_requirements") or []
    rows = []
    for req in requirements:
        category = str(req.get("category") or "functional").lower()
        description = str(req.get("description") or "").lower()
        covered_keywords = COVERED_KEYWORDS.get(category, COVERED_KEYWORDS["functional"])
        capability_keywords = CAPABILITY_KEYWORDS.get(category, CAPABILITY_KEYWORDS["functional"])

        if any(k in description for k in covered_keywords):
            coverage = "covered"
            gap = ""
        elif any(k in description for k in capability_keywords):
            coverage = "partial"
            gap = "Delivery capability exists; confirm scope details in proposal"
        else:
            coverage = "not_covered"
            gap = "No matching capability in delivery catalog — address in proposal or flag to sales"

        rows.append({
            "requirement_id": req.get("id") or f"REQ-{len(rows) + 1}",
            "category": category,
            "description": req.get("description") or "",
            "mandatory": bool(req.get("mandatory", True)),
            "coverage": coverage,
            "gap": gap,
        })

    covered = sum(1 for r in rows if r["coverage"] == "covered")
    partial = sum(1 for r in rows if r["coverage"] == "partial")
    not_covered = sum(1 for r in rows if r["coverage"] == "not_covered")

    return {
        "rows": rows,
        "summary": {
            "total": len(rows),
            "covered": covered,
            "partial": partial,
            "not_covered": not_covered,
            "coverage_pct": round(covered / len(rows), 3) if rows else 0.0,
        },
    }


def compile_rfp_brief(extraction: dict) -> str:
    """Flatten an RFP extraction into a compact brief for generation input."""
    lines = []
    if extraction.get("title"):
        lines.append(f"RFP: {extraction['title']}")
    reqs = extraction.get("key_requirements") or []
    if reqs:
        lines.append("Key requirements:")
        for r in reqs[:40]:
            mandatory = "(mandatory)" if r.get("mandatory") else ""
            lines.append(f"- {r.get('description', '')} {mandatory}".strip())
    clauses = extraction.get("compliance_clauses") or []
    if clauses:
        lines.append("Compliance clauses:")
        for c in clauses[:20]:
            lines.append(f"- {c.get('clause', '')}")
    deadlines = extraction.get("deadlines") or []
    if deadlines:
        lines.append("Deadlines:")
        for d in deadlines[:10]:
            lines.append(f"- {d.get('name', '')}: {d.get('date', '')} (mandatory={d.get('mandatory', False)})")
    if extraction.get("submission_notes"):
        lines.append("Submission notes: " + "; ".join(str(n) for n in extraction["submission_notes"][:5]))
    return "\n".join(lines)


def rfp_extraction_to_requirements(
    extraction: dict,
    *,
    domain: str | None = None,
    project_type: str | None = None,
    client_input: str = "",
    compliance_matrix: dict | None = None,
    raw_text: str = "",
) -> dict:
    """Convert an RFP extraction dictionary + optional raw text into structured generator requirements."""
    from app.agents.rfp_extraction_agent import deterministic_extract_rfp

    effective_extraction = dict(extraction or {})
    if raw_text and raw_text.strip() and (
        not effective_extraction.get("key_requirements") or effective_extraction.get("_fallback")
    ):
        rescued = deterministic_extract_rfp(
            raw_text,
            fallback_title=str(effective_extraction.get("title") or "Untitled RFP").strip() or "Untitled RFP",
        )
        if not effective_extraction.get("key_requirements"):
            effective_extraction["key_requirements"] = rescued.get("key_requirements", [])
        if not effective_extraction.get("client_name"):
            effective_extraction["client_name"] = rescued.get("client_name", "")
        if not effective_extraction.get("deadlines"):
            effective_extraction["deadlines"] = rescued.get("deadlines", [])
        if not effective_extraction.get("compliance_clauses"):
            effective_extraction["compliance_clauses"] = rescued.get("compliance_clauses", [])
        if not effective_extraction.get("submission_notes"):
            effective_extraction["submission_notes"] = rescued.get("submission_notes", [])
        if rescued.get("title") and len(rescued["title"]) > len(str(effective_extraction.get("title") or "")):
            effective_extraction["title"] = rescued["title"]

    extraction = effective_extraction
    """Map stored RFP extraction JSON to RequirementAgent's canonical schema so
    generation skips a redundant LLM extraction pass."""
    reqs = extraction.get("key_requirements") or []
    core_features = [
        str(r.get("description", "")).strip()
        for r in reqs[:12]
        if isinstance(r, dict) and str(r.get("description", "")).strip()
    ]
    clauses = extraction.get("compliance_clauses") or []
    compliance_notes = [
        str(c.get("clause", "")).strip()
        for c in clauses[:10]
        if isinstance(c, dict) and str(c.get("clause", "")).strip()
    ]
    deadlines = extraction.get("deadlines") or []
    submission_notes = extraction.get("submission_notes") or []

    title = str(extraction.get("title") or "").strip() or "Software Proposal"
    client_name = str(extraction.get("client_name") or "").strip()

    desc_parts = [f"{title}."]
    if client_name:
        desc_parts.append(f"Prepared for {client_name}.")
    if core_features:
        desc_parts.append("Key RFP scope includes " + "; ".join(core_features[:5]) + ".")
    if compliance_notes:
        desc_parts.append("Compliance requirements: " + "; ".join(compliance_notes[:3]) + ".")
    if client_input and client_input.strip():
        lead = client_input.split("RFP CONTEXT (auto-extracted):")[0].strip()
        if lead:
            desc_parts.append(lead)
    description = " ".join(desc_parts).strip()

    # Keep thin-input enrichment skipped only when RFP actually gives substance;
    # fallback to raw client_input words if extraction has very few items.
    return {
        "project_name": title,
        "client_name": client_name,
        "domain": domain or "custom",
        "project_type": project_type or "web_app",
        "project_domain_description": description,
        "description": description,
        "core_features": core_features,
        "target_audience": client_name or "Enterprise stakeholders and end users",
        "timeline_constraint": "normal",
        "budget_range": "mid",
        "technical_context": "; ".join(compliance_notes),
        "additional_notes": "; ".join(str(n) for n in submission_notes[:5]),
        "deadlines": deadlines,
        "compliance_clauses": clauses,
        "submission_notes": submission_notes,
        "compliance_matrix": compliance_matrix or {},
    }


def extract_text_from_file(path: Path, ext: str) -> str:
    if ext == ".pdf":
        docs = load_pdf(str(path))
    elif ext == ".docx":
        docs = load_docx(str(path))
    else:
        docs = load_text_file(str(path))
    parts = []
    for d in docs:
        if hasattr(d, "page_content"):
            parts.append(d.page_content or "")
        elif isinstance(d, dict):
            parts.append(d.get("page_content", "") or "")
    return "\n\n".join(parts)


class RfpService:
    async def _collection(self):
        db = await get_database()
        return db.rfps

    async def create_rfp(
        self,
        org_id: str,
        project_id: str,
        upload: UploadFile,
        user_id: str,
    ) -> dict:
        path, ext = await upload_service.save(upload, org_id)
        try:
            text = extract_text_from_file(path, ext)
        except Exception as e:
            logger.error("RFP text extraction failed: %s", e, exc_info=True)
            raise ValueError(f"Could not extract text from file: {e}")

        text = text[:MAX_RFP_CHARS]
        if not text.strip():
            raise ValueError("No extractable text found in RFP file")

        fallback_title = (upload.filename or "Untitled RFP").rsplit(".", 1)[0]
        extraction = rfp_extraction_agent.extract(text, fallback_title=fallback_title)
        matrix = build_compliance_matrix(extraction)

        doc = {
            "_id": ObjectId(),
            "organization_id": org_id,
            "project_id": project_id,
            "filename": upload.filename or "",
            "content": text,
            "extraction": extraction,
            "compliance_matrix": matrix,
            "status": "extracted",
            "created_by": user_id,
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc),
        }
        await (await self._collection()).insert_one(doc)
        doc["_id"] = str(doc["_id"])
        logger.info("RFP stored: %s (project=%s)", doc["_id"], project_id)
        return doc

    def _public(self, doc: dict) -> dict:
        return {
            "_id": str(doc["_id"]),
            "project_id": doc.get("project_id"),
            "filename": doc.get("filename", ""),
            "status": doc.get("status", "extracted"),
            "extraction": doc.get("extraction", {}),
            "compliance_matrix": doc.get("compliance_matrix", {}),
            "created_by": doc.get("created_by"),
            "created_at": doc.get("created_at").isoformat() if doc.get("created_at") else None,
        }

    async def get_latest(self, org_id: str, project_id: str, *, include_content: bool = False) -> Optional[dict]:
        doc = await (await self._collection()).find_one(
            {"organization_id": org_id, "project_id": project_id},
            sort=[("created_at", -1)],
        )
        if not doc:
            return None
        public = self._public(doc)
        if include_content:
            public["raw_text"] = str(doc.get("content") or "")
        return public

    async def list_rfps(self, org_id: str, project_id: str) -> list[dict]:
        cursor = (await self._collection()).find(
            {"organization_id": org_id, "project_id": project_id}
        ).sort("created_at", -1)
        return [self._public(doc) async for doc in cursor]

    async def list_org_rfps(self, org_id: str, limit: int = 200) -> list[dict]:
        """Single-query org-wide RFP listing enriched with batch-fetched project metadata."""
        db = await get_database()
        capped = min(max(int(limit), 1), 500)
        docs = await (
            db.rfps.find({"organization_id": org_id})
            .sort("created_at", -1)
            .limit(capped)
            .to_list(capped)
        )
        if not docs:
            return []

        project_oids = []
        for d in docs:
            pid = d.get("project_id")
            if isinstance(pid, str) and ObjectId.is_valid(pid):
                project_oids.append(ObjectId(pid))

        projects_by_id: dict[str, dict] = {}
        if project_oids:
            p_cursor = db.projects.find(
                {"_id": {"$in": list(dict.fromkeys(project_oids))}, "organization_id": org_id},
                {"name": 1, "status": 1},
            )
            async for proj in p_cursor:
                projects_by_id[str(proj["_id"])] = proj

        items = []
        for doc in docs:
            item = self._public(doc)
            proj = projects_by_id.get(str(item.get("project_id") or ""))
            if proj:
                item["project_name"] = proj.get("name", "")
                item["project_status"] = proj.get("status", "draft")
            items.append(item)
        return items

    async def delete_rfp(self, org_id: str, project_id: str, rfp_id: str) -> bool:
        result = await (await self._collection()).delete_one(
            {"_id": ObjectId(rfp_id), "organization_id": org_id, "project_id": project_id}
        )
        return result.deleted_count > 0


rfp_service = RfpService()
