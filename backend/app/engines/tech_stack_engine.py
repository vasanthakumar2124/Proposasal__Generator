import copy
import json
import logging
import re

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


def _remove_by_prefix(bucket: list[dict], prefixes: tuple[str, ...]) -> None:
    bucket[:] = [
        item for item in bucket
        if not any(str(item.get("name", "")).lower().startswith(p) for p in prefixes)
    ]


def _has_token(signals: str, tokens: tuple[str, ...]) -> bool:
    """Word-boundary token/phrase check so 'streamlined' never matches 'stream' and 'electronic' never matches 'nic'."""
    text = str(signals or "")
    for tok in tokens:
        cleaned = str(tok or "").strip()
        if not cleaned:
            continue
        pattern = r"\s+".join(re.escape(part) for part in cleaned.split())
        if re.search(rf"(?<![a-z0-9]){pattern}(?![a-z0-9])", text, re.I):
            return True
    return False


class TechStackEngine(BaseEngine):
    name = "tech_stack"

    def __init__(self, llm=None):
        self.llm = llm

    def run(self, context: dict) -> dict:
        project_type = self._resolve_project_type(context.get("project_type", "web_app"))
        template = copy.deepcopy(STACK_TEMPLATES.get(project_type, STACK_TEMPLATES["web_app"]))
        signals = self._collect_signals(context)
        budget_amt = context.get("budget_amount")
        currency = str(context.get("currency") or context.get("budget_currency") or "INR").upper()
        project_scale = str(context.get("project_scale") or "").strip().lower()
        budget_range = str(context.get("budget_range") or "").strip().lower()
        is_lean = (
            project_scale == "lean"
            or (budget_range == "low" and not budget_amt)
            or (
                budget_amt is not None
                and ((currency == "INR" and int(budget_amt) <= 600_000) or (currency == "USD" and int(budget_amt) <= 12_000))
            )
        )

        mandate_flags = self._apply_rfp_mandates(template, signals, project_type)
        overlay_flags = self._apply_domain_overlays(template, signals, is_lean=is_lean)
        self._apply_scale_simplification(template, signals, project_type=project_type, is_lean=is_lean)
        flags = {**mandate_flags, **overlay_flags}

        flat_stack = [item for items in template.values() for item in items]
        alignment = self._build_alignment(template, flags, context, is_lean=is_lean)
        rationale = self._rationale(context, template, flat_stack)

        complexity = str((context.get("industry_data") or {}).get("complexity", "medium")).lower()
        arch_pattern, api_style, deploy_strategy = self._describe_architecture(flags, complexity, is_lean=is_lean)

        return {
            "technology_stack": template,
            "full_stack": flat_stack,
            "alignment": alignment,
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
            str(context.get("title") or ""),
            str(context.get("domain") or ""),
            str(context.get("project_type") or ""),
            str(context.get("client_input") or ""),
            str(context.get("description") or ""),
            str(context.get("project_domain_description") or ""),
            str(context.get("currency") or ""),
        ]
        for feat in context.get("core_features") or []:
            parts.append(feat.get("name", "") if isinstance(feat, dict) else str(feat))
        for mod in (context.get("module_data") or {}).get("modules") or []:
            if isinstance(mod, dict):
                parts.append(str(mod.get("name") or ""))
                parts.append(str(mod.get("description") or ""))
        for req in context.get("key_requirements") or context.get("requirements_detail") or []:
            if isinstance(req, dict):
                parts.append(str(req.get("description") or req.get("title") or ""))
            else:
                parts.append(str(req))
        ind = context.get("industry_data") or {}
        parts.append(str(ind.get("industry") or ""))
        parts.extend(str(c) for c in (ind.get("compliance_requirements") or []))
        return " ".join(parts).lower()

    @staticmethod
    def _apply_rfp_mandates(template: dict, signals: str, project_type: str) -> dict[str, bool]:
        """Adapt core layers directly to RFP-mandated or scored technologies & hosting rules."""
        frontend = template.setdefault("frontend", [])
        backend = template.setdefault("backend", [])
        database = template.setdefault("database", [])
        cloud = template.setdefault("cloud", [])

        has_java = _has_token(signals, ("java", "java/", "spring boot", "j2ee", "spring framework"))
        has_python = _has_token(signals, ("python", "fastapi", "django"))
        has_dotnet = _has_token(signals, (".net", "asp.net", "c#"))
        has_node = _has_token(signals, ("node.js", "nodejs", "nestjs", "express.js"))
        has_angular = _has_token(signals, ("angular",))
        has_vue = _has_token(signals, ("vue", "vue.js", "vuejs", "nuxt"))
        has_flutter = _has_token(signals, ("flutter",))
        has_mobile_field = _has_token(
            signals,
            ("android", "ios", "patrol vehicle", "responder app", "mobile app", "field app", "driver app"),
        )
        has_postgis = _has_token(
            signals,
            ("postgis", "gis", "geospatial", "spatial", "road segment"),
        )
        has_kafka = _has_token(signals, ("kafka", "apache kafka"))
        has_map_api = _has_token(
            signals,
            ("google maps", "tomtom", "here maps", "mapmyindia", "mappls", "distance matrix", "openstreetmap", "leaflet", "mapbox"),
        )
        has_onprem_sovereign = _has_token(
            signals,
            ("on-prem", "on-premise", "on premise", "meghraj", "nic", "nic cloud", "state data centre", "state data center", "sdc", "police", "govt", "government"),
        ) and not _has_token(signals, ("aws", "amazon web services", "azure", "gcp", "google cloud"))
        has_indian_pay = _has_token(signals, ("inr", "rupee", "rupees", "₹", "rs", "upi", "razorpay", "payu", "cashfree"))

        if has_java:
            if not has_python:
                _remove_by_prefix(backend, ("python", "fastapi", "pydantic"))
            backend.insert(0, {
                "name": "Java (Spring Boot)",
                "category": "Transactional Core API",
                "description": "RFP-aligned enterprise JVM services with RBAC and strict transactional integrity",
            })
        if has_dotnet:
            if not has_python and not has_java:
                _remove_by_prefix(backend, ("python", "fastapi", "pydantic"))
            backend.insert(0, {
                "name": "ASP.NET Core (C#)",
                "category": "Enterprise API",
                "description": "RFP-specified .NET services and enterprise authentication integration",
            })
        if has_node:
            if not has_python and not has_java and not has_dotnet:
                _remove_by_prefix(backend, ("python", "fastapi", "pydantic"))
            backend.insert(0, {
                "name": "Node.js (NestJS)",
                "category": "API Services",
                "description": "TypeScript server runtime aligned to RFP backend standards",
            })
        if has_kafka:
            _add_unique(backend, {
                "name": "Apache Kafka",
                "category": "Event Streaming",
                "description": "High-throughput partitioned event bus for real-time telemetry streams",
            })

        if has_angular and project_type != "mobile_app":
            _remove_by_prefix(frontend, ("react 19", "next.js"))
            frontend.insert(0, {
                "name": "Angular",
                "category": "Framework",
                "description": "Enterprise TypeScript SPA framework aligned with RFP frontend standards",
            })
        elif has_vue and project_type != "mobile_app":
            _remove_by_prefix(frontend, ("react 19", "next.js"))
            frontend.insert(0, {
                "name": "Vue.js",
                "category": "Framework",
                "description": "Progressive reactive UI framework requested by RFP specifications",
            })

        if has_flutter or has_mobile_field:
            mobile_bucket = template.setdefault("mobile", [])
            if has_flutter:
                _add_unique(mobile_bucket, {
                    "name": "Flutter",
                    "category": "Cross-Platform Mobile",
                    "description": "Offline-capable Android/iOS field and responder application",
                })
            else:
                _add_unique(mobile_bucket, {
                    "name": "Android (Kotlin) / React Native",
                    "category": "Field Responder App",
                    "description": "GPS dispatch, offline queuing, and on-site incident confirmation app",
                })

        if has_postgis:
            for item in database:
                if item.get("name") == "PostgreSQL":
                    item["name"] = "PostgreSQL + PostGIS"
                    item["category"] = "Spatial & Relational DB"
                    item["description"] = "ACID relational store with geospatial road-segment and junction indexing"

        if _has_token(signals, ("mysql", "mariadb")):
            _add_unique(database, {
                "name": "MySQL / MariaDB",
                "category": "Relational Store",
                "description": "RFP-specified relational persistence engine",
            })
        if _has_token(signals, ("mongodb", "mongo")):
            _add_unique(database, {
                "name": "MongoDB",
                "category": "Document Store",
                "description": "Flexible JSON document store for semi-structured records",
            })

        if has_map_api:
            integrations = template.setdefault("integrations", [])
            _add_unique(integrations, {
                "name": "Adaptive Map & Traffic API Adapter (Google Maps / Mappls / TomTom)",
                "category": "Geospatial Telemetry",
                "description": "Tiered corridor polling with quota governance and fallback routing",
            })

        if has_onprem_sovereign:
            _remove_by_prefix(cloud, ("aws", "cloudflare"))
            _add_unique(cloud, {
                "name": "NIC MeghRaj / State Data Centre / On-Premise",
                "category": "Sovereign Hosting",
                "description": "Indian data-residency compliant deployment with air-gapped or VPC isolation",
            })
            _add_unique(cloud, {
                "name": "Nginx / HAProxy WAF",
                "category": "Edge & TLS Security",
                "description": "On-premise reverse proxy, TLS 1.3 termination, and rate limiting",
            })
        elif _has_token(signals, ("aws", "amazon web services")):
            for item in cloud:
                if "AWS" in str(item.get("name", "")):
                    item["name"] = "Amazon Web Services (AWS India / Mumbai)"
        elif _has_token(signals, ("azure",)):
            for item in cloud:
                if "Azure" in str(item.get("name", "")):
                    item["name"] = "Microsoft Azure (Central India)"

        if has_indian_pay and project_type in ("saas", "ecommerce"):
            for item in backend:
                if item.get("name") == "Stripe":
                    item["name"] = "Razorpay / UPI"
                    item["description"] = "INR payment gateway with UPI, NetBanking, and GST invoicing"

        return {
            "java": has_java,
            "dotnet": has_dotnet,
            "node": has_node,
            "onprem_sovereign": has_onprem_sovereign,
            "map_api": has_map_api,
            "mobile_field": has_flutter or has_mobile_field,
        }

    @staticmethod
    def _build_alignment(template: dict, flags: dict[str, bool], context: dict, *, is_lean: bool = False) -> dict[str, str]:
        raw_domain = str(context.get("domain") or "").strip().lower()
        if raw_domain in ("", "custom", "other", "web", "web_app"):
            domain_phrase = "application"
            ops_phrase = "core business"
        else:
            domain_clean = raw_domain.replace("_", " ")
            domain_phrase = domain_clean
            ops_phrase = domain_clean
        has_redis = any("redis" in str(i.get("name", "")).lower() for i in (template.get("database") or []))
        mapping = {
            "frontend": (
                "Delivers responsive, role-scoped command dashboards"
                if (flags.get("realtime") or flags.get("map_api") or not is_lean)
                else f"Delivers responsive, role-scoped web workflows tailored for {domain_phrase} journeys"
            ) + (
                " with live geospatial map overlays" if flags.get("realtime") or flags.get("map_api") else ""
            ),
            "backend": (
                "Polyglot core aligned to technical language/throughput requirements"
                if flags.get("java") or flags.get("dotnet") or flags.get("node")
                else f"Async API & workflow orchestration tailored for {ops_phrase} operations"
            ),
            "database": (
                "Indexed geospatial & partitioned telemetry persistence for high-volume time-series queries"
                if flags.get("realtime")
                else (
                    "ACID-compliant primary store with low-latency caching"
                    if has_redis
                    else "ACID-compliant relational persistence for structured operational records"
                )
            ),
            "mobile": "Enables field teams with GPS updates and offline resilience",
            "integrations": "Controls external map/telemetry API spend via tiered adaptive polling and failover",
            "ai_ml": "Powers domain-specific vision analytics or retrieval workflows without bloat",
            "cloud": (
                "Meets government/data-residency hosting & on-premise security mandates"
                if flags.get("onprem_sovereign")
                else (
                    "Managed web & database hosting suited for rapid lean delivery"
                    if is_lean
                    else "Containerized high-availability deployment with horizontal scaling"
                )
            ),
            "devops": "Automates CI/CD quality gates and release verification",
        }
        return {
            layer: mapping[layer]
            for layer, items in template.items()
            if items and layer in mapping
        }

    @staticmethod
    def _apply_scale_simplification(
        template: dict,
        signals: str,
        *,
        project_type: str,
        is_lean: bool,
    ) -> None:
        has_inr = _has_token(signals, ("inr", "rupee", "rupees", "₹", "rs", "upi", "razorpay", "payu", "cashfree"))
        has_ordering = _has_token(signals, ("order", "ordering", "checkout", "payment", "payments", "collection", "cart", "booking"))
        if has_inr and has_ordering:
            backend = template.setdefault("backend", [])
            _remove_by_prefix(backend, ("stripe",))
            if project_type in ("saas", "ecommerce", "web_app") and not any(
                "razorpay" in str(i.get("name", "")).lower() for i in backend
            ):
                _add_unique(backend, {
                    "name": "Razorpay / UPI",
                    "category": "Payments",
                    "description": "Indian UPI, card, and NetBanking payment gateway with webhook verification",
                })

        if not is_lean:
            return

        cloud = template.setdefault("cloud", [])
        if not _has_token(signals, ("aws", "amazon web services", "azure", "gcp", "google cloud", "meghraj", "on-prem", "on-premise")):
            _remove_by_prefix(cloud, ("aws /", "docker", "cloudflare"))
            cloud.insert(0, {
                "name": "Managed Cloud Hosting (Render / Railway / VPS)",
                "category": "Hosting",
                "description": "Zero-ops managed container & PostgreSQL hosting suited for lean budgets",
            })

        devops = template.setdefault("devops", [])
        if not _has_token(signals, ("terraform",)):
            _remove_by_prefix(devops, ("terraform",))
        if not _has_token(signals, ("prometheus", "grafana")):
            _remove_by_prefix(devops, ("prometheus",))
            _add_unique(devops, {
                "name": "Uptime & Error Monitoring",
                "category": "Observability",
                "description": "Lightweight health checks and crash alerts without heavy infra overhead",
            })

        database = template.setdefault("database", [])
        if not _has_token(signals, ("elasticsearch",)):
            _remove_by_prefix(database, ("elasticsearch",))
        if project_type == "web_app" and not _has_token(
            signals, ("redis", "cache", "caching", "pub/sub", "queue", "celery", "websocket", "websockets")
        ):
            _remove_by_prefix(database, ("redis",))

    @staticmethod
    def _apply_domain_overlays(template: dict, signals: str, *, is_lean: bool = False) -> dict[str, bool]:
        strict_telemetry_kw = (
            "traffic", "telemetry", "sensor", "sensors", "iot", "mqtt", "corridor",
            "gps", "live monitor", "stream", "streaming", "streams",
        )
        has_realtime = _has_token(signals, strict_telemetry_kw) or (
            not is_lean and _has_token(signals, ("real-time", "realtime", "websocket", "websockets"))
        )
        has_vision = _has_token(signals, ("camera", "cameras", "cctv", "anpr", "video", "computer vision", "ocr", "object detection"))
        has_genai = _has_token(signals, ("llm", "rag", "chatbot", "generative ai", "copilot", "nlp", "embeddings", "semantic search", "ai agent"))
        has_clinical_interop = _has_token(signals, ("hl7", "fhir", "edi", "ehr", "emr"))
        has_healthcare = _has_token(signals, ("healthcare", "patient", "ehr", "emr", "fhir", "hl7", "hipaa", "clinical"))
        has_erp_finance = (not is_lean) and _has_token(
            signals, ("erp", "accounting", "ledger", "payroll", "inventory", "invoice", "crm", "procurement")
        )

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

        if has_clinical_interop:
            _add_unique(
                template.setdefault("backend", []),
                {"name": "HL7 FHIR R4 API", "category": "Interoperability", "description": "Standards-based clinical data exchange"},
            )
        if has_healthcare and (not is_lean or _has_token(signals, ("hipaa", "kms", "audit vault"))):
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
    def _describe_architecture(flags: dict[str, bool], complexity: str, *, is_lean: bool = False) -> tuple[str, str, str]:
        if flags["realtime"]:
            arch = "Event-Driven Clean Architecture with Time-Series & Streaming Pipelines"
            api = "RESTful OpenAPI + WebSocket / MQTT Real-Time Telemetry"
        elif flags["healthcare"]:
            arch = "HIPAA-Aligned Modular Clean Architecture with Strict Audit Isolation"
            api = "RESTful OpenAPI + HL7 FHIR Clinical Endpoints"
        elif complexity in ("high", "very_high") and not is_lean:
            arch = "Clean Architecture with Domain-Driven Modular Services"
            api = "RESTful OpenAPI with Role-Based Access Control"
        else:
            arch = "Modular Clean Architecture with Domain Separation"
            api = "RESTful OpenAPI with Role-Based Access Control"

        if is_lean:
            deploy = "Managed Cloud Web & Database Deployment with Automated CI/CD"
        elif complexity in ("high", "very_high"):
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
