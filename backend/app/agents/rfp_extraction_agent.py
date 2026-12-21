"""Step 3: RFP extraction agent.

Parses an uploaded RFP document into structured requirements, compliance
clauses, and deadlines so the platform can build a compliance matrix and feed
the extracted requirements into generation.
"""

import logging

from app.agents.base import BaseAgent
from app.engines.constraint_parser import extract_constraints_from_text
from app.llm import llm_client
from app.llm.models import RFP_PROVIDER_CHAIN
from app.llm.prompts import RFP_SYSTEM_PROMPT, RFP_EXTRACTION_TEMPLATE

logger = logging.getLogger("proposalcraft.agents.rfp")


class RfpExtractionAgent(BaseAgent):
    name = "rfp_extraction_agent"

    def run(self, state: dict) -> dict:
        document = state.get("rfp_text", "") if isinstance(state, dict) else ""
        result = self.extract(document, fallback_title=state.get("rfp_title", "Untitled RFP") if isinstance(state, dict) else "Untitled RFP")
        return {**state, "rfp_extraction": result}

    def extract(self, document: str, fallback_title: str = "Untitled RFP") -> dict:
        if not document or not document.strip():
            return self._fallback(fallback_title)

        prompt = f"{RFP_SYSTEM_PROMPT}\n\n{RFP_EXTRACTION_TEMPLATE.format(document=document[:36000])}"
        try:
            result = self._llm_json(prompt, complexity="medium", max_tokens=6144, preferred_providers=RFP_PROVIDER_CHAIN)
        except Exception as e:
            logger.error("RFP extraction LLM call failed, using deterministic extraction: %s", e)
            return deterministic_extract_rfp(document, fallback_title)

        if "_parse_error" in result:
            logger.error("RFP extraction parse failed, using deterministic extraction: %s", result["_parse_error"])
            return deterministic_extract_rfp(document, fallback_title)

        deadlines = result.get("deadlines") or []
        parsed = extract_constraints_from_text(document, deadlines=deadlines)
        normalized = {
            "title": str(result.get("title") or fallback_title),
            "client_name": str(result.get("client_name") or ""),
            "deadlines": deadlines,
            "key_requirements": result.get("key_requirements") or [],
            "compliance_clauses": result.get("compliance_clauses") or [],
            "submission_notes": result.get("submission_notes") or [],
            "budget_amount": result.get("budget_amount") or parsed.get("budget_amount"),
            "budget_currency": result.get("budget_currency") or parsed.get("budget_currency"),
            "budget_range": parsed.get("budget_range"),
            "target_duration_weeks": result.get("target_duration_weeks") or parsed.get("target_duration_weeks"),
            "timeline_constraint": parsed.get("timeline_constraint"),
            "project_scale": parsed.get("project_scale"),
        }
        return normalized

    def _fallback(self, title: str) -> dict:
        return {
            "title": title,
            "client_name": "",
            "deadlines": [],
            "key_requirements": [],
            "compliance_clauses": [],
            "submission_notes": [],
            "_fallback": True,
        }


def deterministic_extract_rfp(document: str, fallback_title: str = "Untitled RFP") -> dict:
    """Extract structured tender requirements without an LLM when extraction fails or was saved as fallback."""
    import re

    text = (document or "").strip()
    if not text:
        return {
            "title": fallback_title,
            "client_name": "",
            "deadlines": [],
            "key_requirements": [],
            "compliance_clauses": [],
            "submission_notes": [],
            "_fallback": True,
        }

    # Scan broadly (multi-page PDFs often place technical specs on pages 10-30).
    scan_text = text[:85000]
    raw_lines = [re.sub(r"\s+", " ", ln).strip() for ln in scan_text.splitlines()]
    clean_lines = [
        ln for ln in raw_lines
        if ln
        and not re.match(r"^(?:page\s*\d+(?:\s*of\s*\d+)?|\d{1,3})$", ln, re.I)
        and not re.match(r"^signature of tenderer", ln, re.I)
        and not re.match(r"^with date and seal\.?$", ln, re.I)
        and not re.match(r"^TENDER No\s*:", ln, re.I)
    ]

    # Reconstruct broken wrapped lines into coherent statements before filtering.
    merged_lines: list[str] = []
    for ln in clean_lines:
        if (
            merged_lines
            and len(merged_lines[-1]) < 160
            and not re.search(r"[.!?]$", merged_lines[-1])
            and not re.match(r"^(?:\d+(?:\.\d+)*[.)]|[(]?[a-z][.)]|[-•*▪●]|SL\.\s*No)", ln, re.I)
            and ln[0].islower()
        ):
            merged_lines[-1] = f"{merged_lines[-1]} {ln}".strip()
        else:
            merged_lines.append(ln)
    lines = merged_lines

    client_name = ""
    preferred_client_re = re.compile(
        r"(?:chennai traffic police|traffic police|police department|municipal corporation|"
        r"smart city|ministry of|department of|directorate of|authority|commission|board)",
        re.I,
    )
    for ln in lines[:60]:
        m_explicit = re.match(r"^(?:client|issued by|authority|department|organization)\s*[:\-]\s*(.+)$", ln, re.I)
        if m_explicit and len(m_explicit.group(1).strip()) >= 4:
            client_name = m_explicit.group(1).strip()[:120]
            break
    if not client_name:
        # Prefer specific organization lines like "Addl. Commissioner of Police, Traffic, Chennai"
        for ln in lines[:60]:
            if 8 <= len(ln) <= 110 and re.search(r"(?:traffic police|commissioner of police)", ln, re.I):
                client_name = re.sub(r"^o/o\s+the\s+", "", ln, flags=re.I).strip()[:120]
                break
    if not client_name:
        for ln in lines[:60]:
            if 6 <= len(ln) <= 110 and preferred_client_re.search(ln):
                client_name = ln[:120]
                break

    title = ""
    for ln in lines[:45]:
        m_title = re.match(
            r"^(?:\d+\s+)?(?:name of (?:the )?(?:item|work)|subject|tender title|project title|title)\s*[:\-]?\s+(.+)$",
            ln,
            re.I,
        )
        if m_title and len(m_title.group(1).strip()) >= 10:
            title = m_title.group(1).strip().rstrip(".")[:140]
            break
    if not title:
        for ln in lines[:35]:
            if 18 <= len(ln) <= 140 and any(
                w in ln.lower() for w in ("maintenance", "live traffic", "system", "platform", "application", "monitor", "rfp")
            ) and not ln.lower().startswith("tender no"):
                title = ln.rstrip(".")
                break
    if not title:
        title = fallback_title

    deadlines = []
    date_re = re.compile(r"(\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4}|[A-Za-z]{3,9}\s+\d{1,2},?\s+\d{4})")
    for ln in lines[:140]:
        if re.search(r"(?:due date|last date|closing date|submission|bid opening|deadline)", ln, re.I):
            dm = date_re.search(ln)
            if dm and len(deadlines) < 4:
                deadlines.append({"name": re.sub(r"^\d+\s+", "", ln)[:80], "date": dm.group(1), "mandatory": True})

    # Explicitly separate tender-bidding mechanics (go to compliance_clauses/notes)
    # from technical/functional application scope (go to key_requirements).
    bidding_noise_re = re.compile(
        r"\b(?:earnest money|emd\b|banker.?s cheque|demand draft|tntenders|tender document|"
        r"superscripted|sealed properly|two bid system|bid validity|enclosed|pan/tan|gst|"
        r"annual turnover|schedule[- ]*(?:i|ii|iii|vi|vii|viii|ix)\b|gazette|undertaking|"
        r"cost of the tender|forfeited|summary rejection|yes\s*/\s*no|certificate of origin)\b",
        re.I,
    )
    scope_re = re.compile(
        r"\b(?:live traffic|real[- ]?time|traffic monitoring|congestion|map view|google api|"
        r"geolocation|gps|notification|alert|crash|unresponsive|database|historical data|"
        r"security breach|unauthorized access|officer log|audit|uptime|sla|maintenance of software|"
        r"cctv|anpr|camera|corridor|command center|sensor|latency|backup|recovery|portal|"
        r"dashboard|analytics|integration|reporting|minor error|major error|penalty.*delay)\b",
        re.I,
    )
    bullet_re = re.compile(r"^(?:\d+(?:\.\d+)*[.)]|[(]?[a-z][.)]|[-•*▪●])\s+")

    def _infer_category(s: str) -> str:
        low = s.lower()
        if any(k in low for k in ("security", "auth", "encrypt", "role", "audit", "unauthorized", "privacy", "ssl")):
            return "security"
        if any(k in low for k in ("api", "google", "maps", "integrat", "feed", "camera", "sensor", "gps", "geolocation")):
            return "integration"
        if any(k in low for k in ("uptime", "sla", "latency", "crash", "timeout", "24 hours", "performance", "concurrent", "penalty")):
            return "performance"
        if any(k in low for k in ("server", "cloud", "backup", "network", "hosting", "database", "storage", "corruption")):
            return "infrastructure"
        return "functional"

    key_requirements = []
    seen_prefix: set[str] = set()
    for ln in lines:
        cleaned = bullet_re.sub("", ln).strip()
        if not (28 <= len(cleaned) <= 260):
            continue
        if bidding_noise_re.search(cleaned):
            continue
        if not scope_re.search(cleaned):
            continue
        sig = cleaned[:48].lower()
        if sig in seen_prefix:
            continue
        seen_prefix.add(sig)
        key_requirements.append({
            "id": f"REQ-{len(key_requirements) + 1}",
            "category": _infer_category(cleaned),
            "description": cleaned,
            "mandatory": bool(re.search(r"\b(?:shall|must|mandatory|required|24 hours|critical|major)\b", cleaned, re.I)),
        })
        if len(key_requirements) >= 12:
            break

    if len(key_requirements) < 4:
        for chunk in re.split(r"(?<=[.;])\s+", " ".join(lines[:350])):
            chunk = chunk.strip()
            if not (45 <= len(chunk) <= 240):
                continue
            if bidding_noise_re.search(chunk):
                continue
            sig = chunk[:48].lower()
            if sig in seen_prefix:
                continue
            seen_prefix.add(sig)
            key_requirements.append({
                "id": f"REQ-{len(key_requirements) + 1}",
                "category": _infer_category(chunk),
                "description": chunk,
                "mandatory": True,
            })
            if len(key_requirements) >= 8:
                break

    compliance_clauses = []
    seen_comp: set[str] = set()
    comp_re = re.compile(
        r"\b(?:emd|earnest money|certificate of origin|24 hours|penalty|warranty|eligibility|"
        r"turnover|compliance|cert-in|gdpr|dpdp|tender fee|security deposit|manufacturer)\b",
        re.I,
    )
    # Build coherent sentence-level compliance clauses rather than truncated lines
    joined_body = " ".join(lines)
    for sent in re.split(r"(?<=[.;])\s+", joined_body):
        sent = re.sub(r"\s+", " ", sent).strip()
        if not (35 <= len(sent) <= 220):
            continue
        if not comp_re.search(sent):
            continue
        # Skip raw undertaking form fill-in blanks like "I, ___ of ___"
        if "___" in sent or re.search(r"\bI,\s+of\s+hereby\b", sent, re.I):
            continue
        sig = sent[:48].lower()
        if sig in seen_comp:
            continue
        seen_comp.add(sig)
        compliance_clauses.append({
            "id": f"CLAUSE-{len(compliance_clauses) + 1}",
            "clause": sent,
            "source_section": "Extracted Tender Clause",
        })
        if len(compliance_clauses) >= 6:
            break

    submission_notes = []
    note_re = re.compile(r"\b(?:rs\.?|inr|₹|lakh|crore|months?|years?|tntenders|two bid)\b", re.I)
    for sent in re.split(r"(?<=[.;])\s+", " ".join(lines[:140])):
        sent = sent.strip()
        if 25 <= len(sent) <= 180 and note_re.search(sent) and "___" not in sent and sent[:40].lower() not in seen_comp:
            submission_notes.append(sent)
            seen_comp.add(sent[:40].lower())
            if len(submission_notes) >= 5:
                break

    parsed = extract_constraints_from_text(text, deadlines=deadlines)
    return {
        "title": title,
        "client_name": client_name,
        "deadlines": deadlines,
        "key_requirements": key_requirements,
        "compliance_clauses": compliance_clauses,
        "submission_notes": submission_notes,
        "budget_amount": parsed.get("budget_amount"),
        "budget_currency": parsed.get("budget_currency"),
        "budget_range": parsed.get("budget_range"),
        "target_duration_weeks": parsed.get("target_duration_weeks"),
        "timeline_constraint": parsed.get("timeline_constraint"),
        "project_scale": parsed.get("project_scale"),
        "_fallback": True,
        "_rescue_mode": "deterministic",
    }


rfp_extraction_agent = RfpExtractionAgent(llm_client)
