from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass
class DomainEvent:
    event_type: str
    organization_id: str
    user_id: str
    resource_type: str
    resource_id: str
    payload: dict = field(default_factory=dict)
    occurred_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


EVENT_USER_REGISTERED = "user.registered"

EVENT_CLIENT_CREATED = "client.created"

EVENT_PROJECT_CREATED = "project.created"

EVENT_WORKSPACE_CREATED = "workspace.created"

EVENT_PROPOSAL_CREATED = "proposal.created"
EVENT_PROPOSAL_GENERATED = "proposal.generated"
EVENT_PROPOSAL_FAILED = "proposal.failed"
EVENT_PROPOSAL_STATUS_CHANGED = "proposal.status_changed"
EVENT_PROPOSAL_VERSION_CREATED = "proposal.version_created"
EVENT_PROPOSAL_OUTCOME_CHANGED = "proposal.outcome_changed"
EVENT_PROPOSAL_COMMENT_ADDED = "proposal.comment_added"
EVENT_PROPOSAL_SHARE_CREATED = "proposal.share_created"

EVENT_COMPANY_PROFILE_CREATED = "company_profile.created"
EVENT_COMPANY_PROFILE_UPDATED = "company_profile.updated"

EVENT_TEMPLATE_CREATED = "template.created"
EVENT_TEMPLATE_UPDATED = "template.updated"
EVENT_TEMPLATE_DELETED = "template.deleted"
EVENT_TEMPLATE_DEFAULT_CHANGED = "template.default_changed"
