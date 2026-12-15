import logging

from app.domain.events import (
    DomainEvent,
    EVENT_PROPOSAL_GENERATED,
    EVENT_PROPOSAL_FAILED,
    EVENT_PROPOSAL_STATUS_CHANGED,
    EVENT_PROPOSAL_OUTCOME_CHANGED,
    EVENT_PROPOSAL_COMMENT_ADDED,
    EVENT_PROPOSAL_SHARE_CREATED,
)
from app.notifications.service import notification_service
from app.notifications.schemas import (
    NotificationType,
    NotificationCategory,
    NOTIFICATION_CATEGORY_MAP,
)
from app.infrastructure.email.provider import email_provider
from app.infrastructure.email import templates as email_templates
from app.infrastructure.database.mongodb import get_database

logger = logging.getLogger("proposalcraft.notifications.handlers")


async def _get_org_admin_ids(org_id: str) -> list[str]:
    db = await get_database()
    cursor = db.users.find({"organization_id": org_id, "role": "admin", "status": "active"})
    return [str(doc["_id"]) async for doc in cursor]


async def _get_user_email(user_id: str) -> str:
    db = await get_database()
    doc = await db.users.find_one({"_id": __import__("bson").ObjectId(user_id)})
    return doc.get("email", "") if doc else ""


async def _send_notification_and_email(
    event: DomainEvent,
    ntype: str,
    user_id: str,
    data: dict,
    email_template_fn=None,
    email_recipient_user_id: str = None,
):
    notif_id = await notification_service.create(
        organization_id=event.organization_id,
        user_id=user_id,
        notification_type=ntype,
        data=data,
        proposal_id=event.resource_id if event.resource_type == "proposal" else None,
    )

    if email_template_fn and email_recipient_user_id:
        category = NOTIFICATION_CATEGORY_MAP.get(ntype, NotificationCategory.PROPOSAL)
        prefs = await notification_service.get_preferences(email_recipient_user_id)
        if notification_service.should_send_email(prefs, category):
            email = await _get_user_email(email_recipient_user_id)
            if email:
                subject, html = email_template_fn(**data)
                await email_provider.send(to=email, subject=subject, html=html)


async def handle_proposal_generated(event: DomainEvent) -> None:
    await _send_notification_and_email(
        event, NotificationType.PROPOSAL_GENERATED, event.user_id,
        {"name": event.payload.get("title", ""), "proposal_id": event.resource_id},
        email_template_fn=email_templates.proposal_generated_email,
        email_recipient_user_id=event.user_id,
    )


async def handle_proposal_failed(event: DomainEvent) -> None:
    await _send_notification_and_email(
        event, NotificationType.PROPOSAL_FAILED, event.user_id,
        {"name": event.payload.get("title", ""), "error": event.payload.get("error", ""), "proposal_id": event.resource_id},
        email_template_fn=email_templates.proposal_failed_email,
        email_recipient_user_id=event.user_id,
    )


async def handle_proposal_status_changed(event: DomainEvent) -> None:
    status = event.payload.get("status", "")
    ntype_map = {
        "review": NotificationType.PROPOSAL_READY_FOR_REVIEW,
        "approved": NotificationType.PROPOSAL_APPROVED,
        "sent": NotificationType.PROPOSAL_SENT,
    }
    ntype = ntype_map.get(status)
    if not ntype:
        return
    await notification_service.create(
        organization_id=event.organization_id,
        user_id=event.user_id,
        notification_type=ntype,
        data={"name": event.payload.get("title", ""), "proposal_id": event.resource_id},
    )


async def handle_proposal_outcome_changed(event: DomainEvent) -> None:
    outcome = event.payload.get("outcome", "")
    ntype = NotificationType.PROPOSAL_WON if outcome == "won" else NotificationType.PROPOSAL_LOST
    await notification_service.create(
        organization_id=event.organization_id,
        user_id=event.user_id,
        notification_type=ntype,
        data={"name": event.payload.get("title", ""), "proposal_id": event.resource_id},
    )


async def handle_proposal_comment_added(event: DomainEvent) -> None:
    db = await get_database()
    author_doc = await db.users.find_one({"_id": __import__("bson").ObjectId(event.user_id)})
    author_name = author_doc.get("name", "Someone") if author_doc else "Someone"

    oid = __import__("bson").ObjectId(event.resource_id)
    proposal_doc = await db.generated_proposals.find_one({"_id": oid})
    if not proposal_doc:
        proposal_doc = await db.proposals.find_one({"_id": oid})
    proposal_title = proposal_doc.get("title", "") if proposal_doc else ""
    proposal_owner = str(proposal_doc.get("user_id", "") or proposal_doc.get("created_by", "")) if proposal_doc else ""

    if proposal_owner and proposal_owner != event.user_id:
        await notification_service.create(
            organization_id=event.organization_id,
            user_id=proposal_owner,
            notification_type=NotificationType.COMMENT_ADDED,
            data={"name": proposal_title, "author": author_name, "proposal_id": event.resource_id},
            proposal_id=event.resource_id,
        )

        prefs = await notification_service.get_preferences(proposal_owner)
        if notification_service.should_send_email(prefs, NotificationCategory.COLLABORATION):
            email = await _get_user_email(proposal_owner)
            if email:
                subject, html = email_templates.comment_added_email(proposal_title, author_name)
                await email_provider.send(to=email, subject=subject, html=html)


async def handle_proposal_shared(event: DomainEvent) -> None:
    await notification_service.create(
        organization_id=event.organization_id,
        user_id=event.user_id,
        notification_type=NotificationType.PROPOSAL_SHARED,
        data={"name": event.payload.get("title", ""), "proposal_id": event.resource_id},
        proposal_id=event.resource_id,
    )


EVENT_HANDLERS = {
    EVENT_PROPOSAL_GENERATED: handle_proposal_generated,
    EVENT_PROPOSAL_FAILED: handle_proposal_failed,
    EVENT_PROPOSAL_STATUS_CHANGED: handle_proposal_status_changed,
    EVENT_PROPOSAL_OUTCOME_CHANGED: handle_proposal_outcome_changed,
    EVENT_PROPOSAL_COMMENT_ADDED: handle_proposal_comment_added,
    EVENT_PROPOSAL_SHARE_CREATED: handle_proposal_shared,
}


def register_notification_handlers(event_bus) -> None:
    for event_type, handler in EVENT_HANDLERS.items():
        async def _wrapper(evt: DomainEvent, _handler=handler):
            if evt.event_type in EVENT_HANDLERS:
                try:
                    await _handler(evt)
                except Exception as e:
                    logger.error("Notification handler failed for %s: %s", evt.event_type, e)
        event_bus.subscribe(_wrapper)
