import logging
from typing import Optional
from uuid import uuid4

from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct, Filter

from app.config.settings import settings
from app.llm.embeddings import embedding_service
from app.rag.schemas import SearchResult, CollectionInfo

logger = logging.getLogger("proposalcraft.qdrant")

QDRANT_COLLECTIONS = {
    "proposal_examples": "Proposal examples for few-shot learning",
    "industry_knowledge": "Domain-specific compliance, trends, stakeholders",
    "technology_knowledge": "Tech stack patterns and best practices",
    "pricing_data": "Pricing benchmarks and rate cards",
    "case_studies": "Relevant case studies and success stories",
    "best_practices": "Development and project management best practices",
    "automation_patterns": "Automation and integration patterns",
    "compliance_standards": "Regulatory and compliance standards per industry",
    "past_proposals": "Org proposals auto-ingested after finalization (won/lost tracked)",
}


def scoped_collection_name(base: str, org_id: Optional[str]) -> str:
    """Namespace a collection by organization, derived server-side from the
    authenticated org_id — never from client-supplied input. With org_id=None
    the base name is returned unchanged (global built-in knowledge)."""
    if not org_id:
        return base
    prefix = f"org_{org_id}_"
    if base.startswith(prefix):
        return base
    return f"{prefix}{base}"


class QdrantService:
    def __init__(self):
        self._client: Optional[QdrantClient] = None
        self._initialized = False

    def _get_client(self) -> QdrantClient:
        if self._client is None:
            self._client = QdrantClient(
                url=settings.QDRANT_URL or None,
                api_key=settings.QDRANT_API_KEY or None,
                location=":memory:" if not settings.QDRANT_URL else None,
                prefer_grpc=False,
                check_compatibility=False,
            )
        return self._client

    def initialize(self) -> None:
        if self._initialized:
            return
        client = self._get_client()
        dims = embedding_service.dimensions
        existing = {c.name for c in client.get_collections().collections}
        for name in QDRANT_COLLECTIONS:
            if name not in existing:
                client.create_collection(
                    collection_name=name,
                    vectors_config=VectorParams(size=dims, distance=Distance.COSINE),
                )
                logger.info("Created Qdrant collection: %s (%dd)", name, dims)
        self._initialized = True

    def _ensure_collection(self, collection_name: str) -> None:
        client = self._get_client()
        existing = {c.name for c in client.get_collections().collections}
        if collection_name not in existing:
            client.create_collection(
                collection_name=collection_name,
                vectors_config=VectorParams(
                    size=embedding_service.dimensions,
                    distance=Distance.COSINE,
                ),
            )
            logger.info("Created Qdrant collection: %s", collection_name)

    def upsert(self, collection_name: str, points: list[PointStruct]) -> int:
        self._ensure_collection(collection_name)
        client = self._get_client()
        client.upsert(collection_name=collection_name, points=points)
        return len(points)

    def insert_document(
        self,
        collection_name: str,
        content: str,
        metadata: dict = None,
        org_id: Optional[str] = None,
    ) -> str:
        collection_name = scoped_collection_name(collection_name, org_id)
        point_id = str(uuid4())
        vector = embedding_service.embed_query(content)
        point = PointStruct(
            id=point_id,
            vector=vector,
            payload={"content": content, **(metadata or {})},
        )
        self.upsert(collection_name, [point])
        return point_id

    def search(
        self,
        query: str,
        collection_name: str = "industry_knowledge",
        top_k: int = 5,
        score_threshold: float = 0.0,
        payload_filter: Optional[Filter] = None,
        org_id: Optional[str] = None,
    ) -> list[SearchResult]:
        collection_name = scoped_collection_name(collection_name, org_id)
        client = self._get_client()
        existing = {c.name for c in client.get_collections().collections}
        if collection_name not in existing:
            return []
        vector = embedding_service.embed_query(query)
        hits = client.search(
            collection_name=collection_name,
            query_vector=vector,
            limit=top_k,
            score_threshold=score_threshold,
            query_filter=payload_filter,
        )
        return [
            SearchResult(
                content=h.payload.get("content", ""),
                score=h.score,
                metadata={k: v for k, v in h.payload.items() if k != "content"},
                collection_name=collection_name,
            )
            for h in hits
        ]

    def delete_document(
        self, collection_name: str, point_id: str, org_id: Optional[str] = None
    ) -> bool:
        collection_name = scoped_collection_name(collection_name, org_id)
        client = self._get_client()
        client.delete(collection_name=collection_name, points_selector=[point_id])
        return True

    def set_payload(
        self,
        collection_name: str,
        payload: dict,
        point_ids: list[str],
        org_id: Optional[str] = None,
    ) -> None:
        """Update the payload of existing points without re-embedding."""
        collection_name = scoped_collection_name(collection_name, org_id)
        client = self._get_client()
        client.set_payload(
            collection_name=collection_name,
            payload=payload,
            points=point_ids,
        )

    def get_collections(self, org_id: Optional[str] = None) -> list[CollectionInfo]:
        client = self._get_client()
        collections = client.get_collections().collections
        result = []
        prefix = f"org_{org_id}_" if org_id else ""
        for c in collections:
            name = c.name
            if prefix and not name.startswith(prefix):
                continue
            if prefix:
                name = name[len(prefix):]
            info = client.get_collection(c.name)
            result.append(CollectionInfo(
                name=name,
                vectors_count=info.vectors_count or 0,
                dimensions=info.config.params.vectors.size,
            ))
        return result

    def count_documents(
        self, collection_name: str, org_id: Optional[str] = None
    ) -> int:
        collection_name = scoped_collection_name(collection_name, org_id)
        client = self._get_client()
        info = client.get_collection(collection_name)
        return info.vectors_count or 0


qdrant_service = QdrantService()

RAG_GLOBAL_MIN_SCORE = 0.42
RAG_ORG_MIN_SCORE = 0.25

_DOMAIN_SYNONYMS = {
    "education": {"education", "edtech", "learning", "student", "school", "university"},
    "edtech": {"edtech", "education", "learning", "student"},
    "finance": {"finance", "fintech", "banking", "payment", "accounting"},
    "fintech": {"fintech", "finance", "banking", "payment"},
    "healthcare": {"healthcare", "health", "medical", "clinical", "hospital", "ehr", "emr"},
    "government": {"government", "gov", "civic", "municipal", "public", "traffic", "transit", "smart_city", "smart city", "mobility"},
    "traffic": {"traffic", "mobility", "transit", "iot", "smart_city", "government", "telemetry", "sensor"},
    "logistics": {"logistics", "supply_chain", "supply chain", "fleet", "warehouse", "shipping"},
    "erp": {"erp", "enterprise", "inventory", "procurement", "accounting"},
    "crm": {"crm", "sales", "customer", "saas"},
    "saas": {"saas", "b2b", "cloud", "crm"},
    "ecommerce": {"ecommerce", "retail", "store", "commerce"},
    "retail": {"retail", "ecommerce", "store", "pos"},
}

_OFF_DOMAIN_COMPLIANCE_TERMS = {
    "ferpa": {"education", "edtech", "student", "school", "university"},
    "coppa": {"education", "edtech", "student", "child"},
    "pci dss": {"fintech", "finance", "payment", "card", "ecommerce", "retail", "checkout"},
    "hipaa": {"healthcare", "health", "patient", "clinical", "medical", "hospital", "ehr"},
    "snowflake": {"snowflake", "data warehouse", "bigquery", "dbt", "etl"},
}


def has_off_domain_jargon(text: str, domain: str = "", description: str = "") -> bool:
    """Return True when text contains vertical compliance/tech jargon unrelated to this RFP."""
    lower = (text or "").lower()
    ctx = f"{domain} {description}".lower()
    for term, allowed_cues in _OFF_DOMAIN_COMPLIANCE_TERMS.items():
        if term in lower and not any(cue in ctx for cue in allowed_cues):
            return True
    return False


def is_domain_compatible(
    metadata: dict,
    content: str,
    domain: str,
    description: str,
    project_type: str = "",
    strict_industry: bool = True,
) -> bool:
    """Block cross-domain knowledge chunks (e.g., EdTech FERPA or Snowflake in a traffic RFP)."""
    domain_norm = (domain or "").strip().lower()
    desc_lower = (description or "").lower()
    ptype_lower = (project_type or "").lower()
    target_domains = _DOMAIN_SYNONYMS.get(domain_norm, {domain_norm}) if domain_norm and domain_norm != "custom" else set()

    if has_off_domain_jargon(content, domain=domain_norm, description=desc_lower):
        return False

    chunk_industry = str((metadata or {}).get("industry") or "").strip().lower()
    if chunk_industry:
        allowed_for_chunk = _DOMAIN_SYNONYMS.get(chunk_industry, {chunk_industry})
        matches_domain = bool(target_domains & allowed_for_chunk) or chunk_industry in desc_lower
        if not matches_domain and (strict_industry or target_domains):
            return False

    stack_tag = str((metadata or {}).get("stack") or "").strip().lower()
    if stack_tag == "data":
        if not any(k in desc_lower for k in ("snowflake", "bigquery", "warehouse", "etl", "dbt", "airflow", "data pipeline")):
            return False
    elif stack_tag == "ai":
        if not any(k in desc_lower for k in ("ai", "ml", "llm", "rag", "embeddings", "chatbot", "nlp", "machine learning", "computer vision", "anpr")):
            return False
    elif stack_tag == "mobile":
        if "mobile" not in ptype_lower and not any(k in desc_lower for k in ("mobile", "ios", "android")):
            return False

    return True
