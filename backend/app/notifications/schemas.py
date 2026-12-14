from datetime import datetime
from enum import Enum
from typing import Optional, Literal
from pydantic import BaseModel, Field


class NotificationCategory(str, Enum):
    PROPOSAL = "proposal"
    COLLABORATION = "collaboration"
    BILLING = "billing"
    ACCOUNT = "account"


class NotificationType(str, Enum):
    PROPOSAL_GENERATED = "proposal.generated"
    PROPOSAL_FAILED = "proposal.failed"
    PROPOSAL_READY_FOR_REVIEW = "proposal.ready_for_review"
    PROPOSAL_APPROVED = "proposal.approved"
    PROPOSAL_SENT = "proposal.sent"
    PROPOSAL_WON = "proposal.won"
    PROPOSAL_LOST = "proposal.lost"
    COMMENT_ADDED = "comment.added"
    PROPOSAL_SHARED = "proposal.shared"
    SUBSCRIPTION_ACTIVATED = "subscription.activated"
    SUBSCRIPTION_CHANGED = "subscription.changed"
    PAYMENT_SUCCESSFUL = "payment.successful"
    PAYMENT_FAILED = "payment.failed"
    SUBSCRIPTION_CANCELED = "subscription.canceled"
    PASSWORD_CHANGED = "password.changed"
    EMAIL_VERIFIED = "email.verified"


NOTIFICATION_CATEGORY_MAP: dict[str, NotificationCategory] = {
    NotificationType.PROPOSAL_GENERATED: NotificationCategory.PROPOSAL,
    NotificationType.PROPOSAL_FAILED: NotificationCategory.PROPOSAL,
    NotificationType.PROPOSAL_READY_FOR_REVIEW: NotificationCategory.PROPOSAL,
    NotificationType.PROPOSAL_APPROVED: NotificationCategory.PROPOSAL,
    NotificationType.PROPOSAL_SENT: NotificationCategory.PROPOSAL,
    NotificationType.PROPOSAL_WON: NotificationCategory.PROPOSAL,
    NotificationType.PROPOSAL_LOST: NotificationCategory.PROPOSAL,
    NotificationType.COMMENT_ADDED: NotificationCategory.COLLABORATION,
    NotificationType.PROPOSAL_SHARED: NotificationCategory.COLLABORATION,
    NotificationType.SUBSCRIPTION_ACTIVATED: NotificationCategory.BILLING,
    NotificationType.SUBSCRIPTION_CHANGED: NotificationCategory.BILLING,
    NotificationType.PAYMENT_SUCCESSFUL: NotificationCategory.BILLING,
    NotificationType.PAYMENT_FAILED: NotificationCategory.BILLING,
    NotificationType.SUBSCRIPTION_CANCELED: NotificationCategory.BILLING,
    NotificationType.PASSWORD_CHANGED: NotificationCategory.ACCOUNT,
    NotificationType.EMAIL_VERIFIED: NotificationCategory.ACCOUNT,
}


class NotificationResponse(BaseModel):
    id: str
    organization_id: str
    user_id: str
    type: str
    category: str
    title: str
    message: str
    data: dict = Field(default_factory=dict)
    read: bool = False
    read_at: Optional[datetime] = None
    created_at: datetime


class NotificationListResponse(BaseModel):
    items: list[NotificationResponse]
    total: int
    unread_count: int


class NotificationPreferences(BaseModel):
    proposal_in_app: bool = True
    proposal_email: bool = True
    collaboration_in_app: bool = True
    collaboration_email: bool = True
    billing_in_app: bool = True
    billing_email: bool = True
    account_in_app: bool = True
    account_email: bool = False


DEFAULT_PREFERENCES = NotificationPreferences()


def get_notification_title(ntype: str, data: dict) -> str:
    titles = {
        NotificationType.PROPOSAL_GENERATED: "Proposal Generated",
        NotificationType.PROPOSAL_FAILED: "Proposal Generation Failed",
        NotificationType.PROPOSAL_READY_FOR_REVIEW: "Proposal Ready for Review",
        NotificationType.PROPOSAL_APPROVED: "Proposal Approved",
        NotificationType.PROPOSAL_SENT: "Proposal Sent",
        NotificationType.PROPOSAL_WON: "Proposal Won",
        NotificationType.PROPOSAL_LOST: "Proposal Lost",
        NotificationType.COMMENT_ADDED: "New Comment",
        NotificationType.PROPOSAL_SHARED: "Proposal Shared",
        NotificationType.SUBSCRIPTION_ACTIVATED: "Subscription Activated",
        NotificationType.SUBSCRIPTION_CHANGED: "Subscription Changed",
        NotificationType.PAYMENT_SUCCESSFUL: "Payment Successful",
        NotificationType.PAYMENT_FAILED: "Payment Failed",
        NotificationType.SUBSCRIPTION_CANCELED: "Subscription Canceled",
        NotificationType.PASSWORD_CHANGED: "Password Changed",
        NotificationType.EMAIL_VERIFIED: "Email Verified",
    }
    return titles.get(ntype, ntype)


def get_notification_message(ntype: str, data: dict) -> str:
    name = data.get("name") or data.get("title") or ""
    plan = data.get("plan_id") or ""
    messages = {
        NotificationType.PROPOSAL_GENERATED: f"Your proposal \"{name}\" has been generated successfully." if name else "Your proposal has been generated successfully.",
        NotificationType.PROPOSAL_FAILED: f"Proposal generation for \"{name}\" failed." if name else "Proposal generation failed.",
        NotificationType.PROPOSAL_READY_FOR_REVIEW: f"\"{name}\" is ready for review." if name else "A proposal is ready for review.",
        NotificationType.PROPOSAL_APPROVED: f"\"{name}\" has been approved." if name else "A proposal has been approved.",
        NotificationType.PROPOSAL_SENT: f"\"{name}\" has been sent." if name else "A proposal has been sent.",
        NotificationType.PROPOSAL_WON: f"\"{name}\" has been marked as won!" if name else "A proposal has been marked as won!",
        NotificationType.PROPOSAL_LOST: f"\"{name}\" has been marked as lost." if name else "A proposal has been marked as lost.",
        NotificationType.COMMENT_ADDED: f"New comment on \"{name}\"." if name else "New comment on a proposal.",
        NotificationType.PROPOSAL_SHARED: f"\"{name}\" has been shared with you." if name else "A proposal has been shared.",
        NotificationType.SUBSCRIPTION_ACTIVATED: f"Your {plan} plan is now active." if plan else "Your subscription is now active.",
        NotificationType.SUBSCRIPTION_CHANGED: f"Your plan has been changed to {plan}." if plan else "Your plan has been changed.",
        NotificationType.PAYMENT_SUCCESSFUL: "Your payment was processed successfully.",
        NotificationType.PAYMENT_FAILED: "Your last payment failed. Please update your payment method.",
        NotificationType.SUBSCRIPTION_CANCELED: "Your subscription has been canceled.",
        NotificationType.PASSWORD_CHANGED: "Your password has been changed successfully.",
        NotificationType.EMAIL_VERIFIED: "Your email address has been verified.",
    }
    return messages.get(ntype, "")
