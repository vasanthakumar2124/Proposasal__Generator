import copy
import json
import logging

from app.engines.base_engine import BaseEngine
from app.llm.prompts import STACK_RATIONALE_SYSTEM_PROMPT, STACK_RATIONALE_TEMPLATE

logger = logging.getLogger("proposalcraft.engines.tech_stack")

STACK_TEMPLATES = {
    "web_app": {
        "frontend": [
            {"name": "React 19", "category": "Framework", "description": "Component-based UI library with hooks and server components"},
            {"name": "TypeScript", "category": "Language", "description": "Type-safe JavaScript superset"},
            {"name": "Tailwind CSS", "category": "Styling", "description": "Utility-first CSS framework"},
            {"name": "React Query", "category": "State Management", "description": "Server state synchronization and caching"},
        ],
        "backend": [
            {"name": "Python 3.12+", "category": "Language", "description": "High-level programming language"},
            {"name": "FastAPI", "category": "Framework", "description": "Async Python web framework with OpenAPI"},
            {"name": "Pydantic", "category": "Validation", "description": "Strict schema validation and serialization"},
        ],
        "database": [
            {"name": "PostgreSQL", "category": "Primary Database", "description": "ACID-compliant relational database"},
            {"name": "Redis", "category": "Cache & Broker", "description": "In-memory cache and real-time pub/sub"},
        ],
        "cloud": [
            {"name": "Docker", "category": "Containerization", "description": "Reproducible application containers"},
            {"name": "AWS / GCP / Azure", "category": "Cloud Provider", "description": "Managed cloud infrastructure"},
            {"name": "Cloudflare", "category": "CDN & Security", "description": "Edge caching, WAF, and DDoS protection"},
        ],
        "devops": [
            {"name": "GitHub Actions", "category": "CI/CD", "description": "Automated build, test, and deployment"},
            {"name": "Terraform", "category": "IaC", "description": "Infrastructure as Code"},
            {"name": "Prometheus + Grafana", "category": "Monitoring", "description": "Metrics collection and alerting"},
        ],
    },
    "mobile_app": {
        "frontend": [
            {"name": "React Native", "category": "Framework", "description": "Cross-platform mobile development"},
            {"name": "TypeScript", "category": "Language", "description": "Type-safe JavaScript"},
            {"name": "Expo", "category": "Toolchain", "description": "React Native toolchain and SDK"},
        ],
        "backend": [
            {"name": "Python 3.12+", "category": "Language", "description": "High-level programming language"},
            {"name": "FastAPI", "category": "Framework", "description": "Async Python REST API framework"},
            {"name": "Firebase", "category": "Backend Service", "description": "Auth, push notifications, mobile analytics"},
        ],
        "database": [
            {"name": "PostgreSQL", "category": "Primary Database", "description": "Relational database for structured data"},
            {"name": "Redis", "category": "Cache", "description": "Session management and caching"},
        ],
        "cloud": [
            {"name": "Docker", "category": "Containerization", "description": "Application containerization"},
            {"name": "AWS / GCP", "category": "Cloud Provider", "description": "Cloud infrastructure provider"},
        ],
        "devops": [
            {"name": "GitHub Actions", "category": "CI/CD", "description": "Automated build, test, and deployment"},
            {"name": "TestFlight / Play Console", "category": "Distribution", "description": "Mobile app distribution"},
        ],
    },
    "saas": {
        "frontend": [
            {"name": "React 19", "category": "Framework", "description": "Component-based UI library"},
            {"name": "TypeScript", "category": "Language", "description": "Type-safe JavaScript"},
            {"name": "Tailwind CSS", "category": "Styling", "description": "Utility-first CSS framework"},
            {"name": "Next.js", "category": "Meta-framework", "description": "SSR, SSG, and API routes"},
        ],
        "backend": [
            {"name": "Python 3.12+", "category": "Language", "description": "High-level programming language"},
            {"name": "FastAPI", "category": "Framework", "description": "Async Python REST API framework"},
            {"name": "Stripe", "category": "Payments", "description": "Subscription billing and payment processing"},
        ],
        "database": [
            {"name": "PostgreSQL", "category": "Primary Database", "description": "Multi-tenant relational database"},
            {"name": "Redis", "category": "Cache & Queue", "description": "In-memory cache and message broker"},
        ],
        "cloud": [
            {"name": "Docker", "category": "Containerization", "description": "Application containerization"},
            {"name": "Kubernetes", "category": "Orchestration", "description": "Container orchestration"},
            {"name": "AWS / GCP / Azure", "category": "Cloud Provider", "description": "Cloud infrastructure"},
        ],
        "devops": [
            {"name": "GitHub Actions", "category": "CI/CD", "description": "Automated build, test, and deployment"},
            {"name": "Datadog", "category": "Monitoring", "description": "Application performance monitoring"},
        ],
    },
    "ecommerce": {
        "frontend": [
            {"name": "React 19", "category": "Framework", "description": "Component-based UI library"},
            {"name": "TypeScript", "category": "Language", "description": "Type-safe JavaScript"},
            {"name": "Tailwind CSS", "category": "Styling", "description": "Utility-first CSS framework"},
        ],
        "backend": [
            {"name": "Python 3.12+", "category": "Language", "description": "High-level programming language"},
            {"name": "FastAPI", "category": "Framework", "description": "Async Python REST API framework"},
            {"name": "Stripe", "category": "Payments", "description": "Payment processing, subscriptions, payouts"},
        ],
        "database": [
            {"name": "PostgreSQL", "category": "Primary Database", "description": "Relational database for orders and inventory"},
            {"name": "Redis", "category": "Cache & Queue", "description": "Session caching and cart state"},
            {"name": "Elasticsearch", "category": "Search", "description": "Product search and faceted filtering"},
        ],
        "cloud": [
            {"name": "Docker", "category": "Containerization", "description": "Application containerization"},
            {"name": "AWS / GCP", "category": "Cloud Provider", "description": "Cloud infrastructure provider"},
            {"name": "Cloudflare", "category": "CDN & Security", "description": "Content delivery and DDoS protection"},
        ],
        "devops": [
            {"name": "GitHub Actions", "category": "CI/CD", "description": "Automated build, test, and deployment"},
            {"name": "Prometheus + Grafana", "category": "Monitoring", "description": "Metrics collection and visualization"},
        ],
    },
}

STACK_TEMPLATE_ALIASES = {
    "saas_platform": "saas",
    "web": "web_app",
    "webapp": "web_app",
    "mobile": "mobile_app",
}


def _add_unique(bucket: list[dict], item: dict) -> None:
    existing = {str(x.get("name", "")).lower() for x in bucket if isinstance(x, dict)}
    if item["name"].lower() not in existing:
        bucket.append(item)


class TechStackEngine(BaseEngine):
    name = "tech_stack"

    def __init__(self, llm=None):
        self.llm = llm

    def run(self, context: dict) -> dict:
        project_type = self._resolve_project_type(context.get("project_type", "web_app"))
        template = copy.deepcopy(STACK_TEMPLATES.get(project_type, STACK_TEMPLATES["web_app"]))
        signals = self._collect_signals(context)
        flags = self._apply_domain_overlays(template, signals)

        flat_stack = [item for items in template.values() for item in items]
        rationale = self._rationale(context, template, flat_stack)

        complexity = str((context.get("industry_data") or {}).get("complexity", "medium")).lower()
        arch_pattern, api_style, deploy_strategy = self._describe_architecture(flags, complexity)

        return {
            "technology_stack": template,
            "full_stack": flat_stack,
            "rationale": rationale,
            "architecture_pattern": arch_pattern,
            "api_style": api_style,
            "deployment_strategy": deploy_strategy,
        }

    @staticmethod
    def _resolve_project_type(raw: str) -> str:
        normalized = STACK_TEMPLATE_ALIASES.get((raw or "").lower().strip(), (raw or "").lower().strip())
        return normalized if normalized in STACK_TEMPLATES else "web_app"

    @staticmethod
    def _collect_signals(context: dict) -> str:
        parts = [
            str(context.get("domain") or ""),
            str(context.get("project_type") or ""),
            str(context.get("description") or ""),
            str(context.get("project_domain_description") or ""),
        ]
        for feat in context.get("core_features") or []:
            parts.append(feat.get("name", "") if isinstance(feat, dict) else str(feat))
        for mod in (context.get("module_data") or {}).get("modules") or []:
            if isinstance(mod, dict):
                parts.append(str(mod.get("name") or ""))
                parts.append(str(mod.get("description") or ""))
        ind = context.get("industry_data") or {}
        parts.append(str(ind.get("industry") or ""))
        parts.extend(str(c) for c in (ind.get("compliance_requirements") or []))
        return " ".join(parts).lower()

    @staticmethod
    def _apply_domain_overlays(template: dict, signals: str) -> dict[str, bool]:
        has_realtime = any(
            k in signals
            for k in ("traffic", "telemetry", "sensor", "iot", "real-time", "realtime", "mqtt", "websocket", "corridor", "gps", "live monitor", "stream")
        )
        has_vision = any(k in signals for k in ("camera", "cctv", "anpr", "video", "computer vision", "ocr", "object detection"))
        has_genai = any(k in signals for k in ("llm", "rag", "chatbot", "generative ai", "copilot", "nlp", "embeddings", "semantic search", "agent"))
        has_healthcare = any(k in signals for k in ("healthcare", "patient", "ehr", "emr", "fhir", "hl7", "hipaa", "clinical"))
        has_erp_finance = any(k in signals for k in ("erp", "accounting", "ledger", "payroll", "inventory", "invoice", "crm", "procurement"))

        if has_realtime:
            _add_unique(
                template.setdefault("frontend", []),
                {"name": "Leaflet / Mapbox GL", "category": "Geospatial UI", "description": "Live map visualization and spatial overlays"},
            )
            _add_unique(
                template.setdefault("backend", []),
                {"name": "WebSockets / MQTT Broker", "category": "Streaming", "description": "Low-latency telemetry ingestion and live push events"},
            )
            _add_unique(
                template.setdefault("database", []),
                {"name": "TimescaleDB / PostGIS", "category": "Time-Series & GIS", "description": "High-volume sensor time-series and spatial queries"},
            )

        if has_vision or has_genai:
            ai_layer = template.setdefault("ai_ml", [])
            if has_vision:
                _add_unique(ai_layer, {"name": "OpenCV / ONNX Vision", "category": "Computer Vision", "description": "Real-time camera frame and ANPR/object analytics"})
            if has_genai:
                _add_unique(ai_layer, {"name": "Gemini / OpenAI / Groq", "category": "LLM Inference", "description": "Structured natural-language synthesis and assistants"})
                _add_unique(ai_layer, {"name": "FastEmbed", "category": "Embeddings", "description": "Lightweight ONNX text embeddings"})
                _add_unique(
                    template.setdefault("database", []),
                    {"name": "Qdrant", "category": "Vector Search", "description": "Semantic retrieval for AI workflows"},
                )

        if has_healthcare:
            _add_unique(
                template.setdefault("backend", []),
                {"name": "HL7 FHIR R4 API", "category": "Interoperability", "description": "Standards-based clinical data exchange"},
            )
            _add_unique(
                template.setdefault("cloud", []),
                {"name": "Encrypted KMS & Audit Vault", "category": "Compliance", "description": "HIPAA-aligned encryption and immutable PHI audit trail"},
            )

        if has_erp_finance:
            _add_unique(
                template.setdefault("backend", []),
                {"name": "Celery", "category": "Async Workers", "description": "Scheduled billing runs, batch imports, and report generation"},
            )
            _add_unique(
                template.setdefault("database", []),
                {"name": "S3 / MinIO Object Store", "category": "Document Archive", "description": "Versioned storage for invoices and statements"},
            )

        return {
            "realtime": has_realtime,
            "vision": has_vision,
            "genai": has_genai,
            "healthcare": has_healthcare,
            "erp_finance": has_erp_finance,
        }

    @staticmethod
    def _describe_architecture(flags: dict[str, bool], complexity: str) -> tuple[str, str, str]:
        if flags["realtime"]:
            arch = "Event-Driven Clean Architecture with Time-Series & Streaming Pipelines"
            api = "RESTful OpenAPI + WebSocket / MQTT Real-Time Telemetry"
        elif flags["healthcare"]:
            arch = "HIPAA-Aligned Modular Clean Architecture with Strict Audit Isolation"
            api = "RESTful OpenAPI + HL7 FHIR Clinical Endpoints"
        elif complexity in ("high", "very_high"):
            arch = "Clean Architecture with Domain-Driven Modular Services"
            api = "RESTful OpenAPI with Role-Based Access Control"
        else:
            arch = "Modular Clean Architecture with Domain Separation"
            api = "RESTful OpenAPI with Role-Based Access Control"

        if complexity in ("high", "very_high"):
            deploy = "High-Availability Containerized Cluster with Automated CI/CD"
        else:
            deploy = "Containerized Cloud Deployment (Docker + Automated CI/CD)"

        return arch, api, deploy

    def _rationale(self, context: dict, template: dict, flat_stack: list) -> str:
        fallback = self._fallback_rationale(context, template)
        if self.llm is None:
            return fallback

        description = (context.get("description") or "").strip()
        if not description:
            return fallback

        try:
            stack_json = json.dumps({
                layer: [item.get("name") for item in items if isinstance(item, dict)]
                for layer, items in template.items()
            })
            prompt = f"{STACK_RATIONALE_SYSTEM_PROMPT}\n\n{STACK_RATIONALE_TEMPLATE.format(
                domain=context.get("domain", "custom"),
                project_type=context.get("project_type", "web_app"),
                description=description[:2000],
                stack_json=stack_json,
            )}"
            result = self.llm.generate_json(prompt, complexity="simple", max_tokens=512)
            if "_parse_error" not in result and str(result.get("rationale", "")).strip():
                return str(result["rationale"]).strip()
        except Exception as e:
            logger.warning("Tech stack rationale LLM call failed (%s), using fallback", e)
        return fallback

    @staticmethod
    def _fallback_rationale(context: dict, template: dict) -> str:
        layers = [
            item.get("name")
            for items in template.values()
            for item in items
            if isinstance(item, dict)
        ]
        key_names = [n for n in layers if n][:5]
        domain = str(context.get("domain") or context.get("project_type") or "web_app").replace("_", " ")
        return (
            f"This stack is tailored to the project's {domain} requirements, "
            f"combining {', '.join(key_names)} to deliver the requested capabilities "
            "with a practical balance of reliability, security, and long-term maintainability."
        )
