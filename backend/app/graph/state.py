from typing import TypedDict, Optional, Any


class ProposalState(TypedDict):
    raw_client_input: str
    organization_id: Optional[str]
    client_id: Optional[str]
    # Phase 4: pre-extracted requirements + unified generation context from the
    # normalization layer. When present, the requirement node uses them instead
    # of re-extracting, so review-approved data stays authoritative.
    normalized_requirements: Optional[dict]
    normalized_context: Optional[dict]
    source_type: Optional[str]
    has_verified_case_studies: Optional[bool]
    requirements: Optional[dict]
    rag_context: Optional[dict]
    business_context: Optional[dict]
    company_profile: Optional[dict]
    proposal_draft: Optional[dict]
    review: Optional[dict]
    final_proposal: Optional[dict]
    rubric_result: Optional[dict]
    rubric_issues: Optional[list]
    rubric_retries: Optional[int]
    leak_block_markers: Optional[list]
    error: Optional[str]
