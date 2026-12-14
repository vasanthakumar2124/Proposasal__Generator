import logging
from datetime import datetime, timezone
from typing import Optional

import stripe
from bson import ObjectId

from app.config.settings import settings
from app.billing.schemas import PLANS, SubscriptionPlan, CheckoutResponse, SubscriptionResponse
from app.infrastructure.database.mongodb import get_database

logger = logging.getLogger("proposalcraft.billing")

stripe.api_key = settings.STRIPE_SECRET_KEY


def _build_price_map() -> dict[str, dict[str, str]]:
    return {
        "free": {"month": "", "year": ""},
        "starter": {
            "month": settings.STRIPE_PRICE_STARTER_MONTHLY,
            "year": settings.STRIPE_PRICE_STARTER_YEARLY,
        },
        "professional": {
            "month": settings.STRIPE_PRICE_PROFESSIONAL_MONTHLY,
            "year": settings.STRIPE_PRICE_PROFESSIONAL_YEARLY,
        },
        "enterprise": {
            "month": settings.STRIPE_PRICE_ENTERPRISE_MONTHLY,
            "year": settings.STRIPE_PRICE_ENTERPRISE_YEARLY,
        },
    }


class StripeService:
    def __init__(self):
        self._price_map = _build_price_map()

    async def _sub_collection(self):
        db = await get_database()
        return db.subscriptions

    async def _events_collection(self):
        db = await get_database()
        return db.billing_events

    async def _org_collection(self):
        db = await get_database()
        return db.organizations

    async def _ensure_indexes(self):
        db = await get_database()
        await db.subscriptions.create_index("organization_id")
        await db.subscriptions.create_index([("organization_id", 1), ("status", 1)])
        await db.subscriptions.create_index("stripe_subscription_id", sparse=True)
        await db.subscriptions.create_index("stripe_customer_id", sparse=True)
        await db.billing_events.create_index("stripe_event_id", unique=True)
        await db.billing_events.create_index([("processed_at", -1)])

    async def _is_event_processed(self, event_id: str) -> bool:
        events = await self._events_collection()
        return await events.find_one({"stripe_event_id": event_id}) is not None

    async def _record_event(self, event_id: str, event_type: str) -> None:
        events = await self._events_collection()
        try:
            await events.insert_one({
                "stripe_event_id": event_id,
                "event_type": event_type,
                "processed_at": datetime.now(timezone.utc),
            })
        except Exception:
            pass

    async def _get_stripe_customer_id(self, org_id: str) -> Optional[str]:
        subs = await self._sub_collection()
        sub = await subs.find_one(
            {"organization_id": org_id},
            sort=[("created_at", -1)],
        )
        if sub and sub.get("stripe_customer_id"):
            return sub["stripe_customer_id"]
        return None

    async def _get_or_create_customer(self, org_id: str, org_name: str, email: str) -> str:
        existing = await self._get_stripe_customer_id(org_id)
        if existing:
            return existing
        customer = stripe.Customer.create(
            name=org_name,
            email=email,
            metadata={"organization_id": org_id},
        )
        return customer.id

    async def create_checkout_session(
        self, plan_id: str, interval: str, org_id: str, return_url: str
    ) -> CheckoutResponse:
        if plan_id == "free":
            await self._activate_free_plan(org_id)
            return CheckoutResponse(url=return_url, session_id="free")

        price_id = self._price_map.get(plan_id, {}).get(interval, "")
        if not price_id:
            raise ValueError(f"Stripe price not configured for plan '{plan_id}' interval '{interval}'. Set STRIPE_PRICE_{plan_id.upper()}_{interval.upper()} in .env.")

        orgs = await self._org_collection()
        org = await orgs.find_one({"_id": ObjectId(org_id)})
        org_name = org.get("name", "Organization") if org else "Organization"
        org_email = org.get("billing_email", "") if org else ""

        customer_id = await self._get_or_create_customer(org_id, org_name, org_email)

        session = stripe.checkout.Session.create(
            mode="subscription",
            customer=customer_id,
            line_items=[{"price": price_id, "quantity": 1}],
            metadata={"org_id": org_id, "plan_id": plan_id},
            success_url=settings.BILLING_SUCCESS_URL,
            cancel_url=settings.BILLING_CANCEL_URL,
            client_reference_id=org_id,
        )
        return CheckoutResponse(url=session.url, session_id=session.id)

    async def handle_webhook(self, payload: bytes, sig_header: str) -> None:
        try:
            event = stripe.Webhook.construct_event(payload, sig_header, settings.STRIPE_WEBHOOK_SECRET)
        except (ValueError, stripe.error.SignatureVerificationError) as e:
            logger.error("Webhook verification failed: %s", e)
            raise

        if await self._is_event_processed(event.id):
            logger.debug("Duplicate webhook event ignored: %s", event.id)
            return

        handler = {
            "checkout.session.completed": self._handle_checkout_completed,
            "customer.subscription.created": self._handle_subscription_created,
            "customer.subscription.updated": self._handle_subscription_updated,
            "customer.subscription.deleted": self._handle_subscription_deleted,
            "invoice.paid": self._handle_invoice_paid,
            "invoice.payment_failed": self._handle_invoice_payment_failed,
        }.get(event.type)

        if handler:
            await handler(event.data.object)

        await self._record_event(event.id, event.type)

    async def get_subscription(self, org_id: str) -> Optional[SubscriptionResponse]:
        subs = await self._sub_collection()
        sub = await subs.find_one(
            {"organization_id": org_id, "status": {"$in": ["active", "past_due", "trialing"]}},
            sort=[("current_period_end", -1)],
        )
        if not sub:
            return None
        plan = next((p for p in PLANS if p["id"] == sub.get("plan_id")), None)
        return SubscriptionResponse(
            id=str(sub["_id"]),
            organization_id=sub["organization_id"],
            plan_id=sub["plan_id"],
            status=sub["status"],
            current_period_start=sub["current_period_start"],
            current_period_end=sub["current_period_end"],
            stripe_subscription_id=sub.get("stripe_subscription_id", ""),
            cancel_at_period_end=sub.get("cancel_at_period_end", False),
            plan=SubscriptionPlan(**plan) if plan else None,
        )

    async def cancel_subscription(self, org_id: str) -> bool:
        subs = await self._sub_collection()
        sub = await subs.find_one({"organization_id": org_id, "status": "active"})
        if not sub or not sub.get("stripe_subscription_id"):
            return False
        try:
            stripe.Subscription.modify(sub["stripe_subscription_id"], cancel_at_period_end=True)
            await subs.update_one(
                {"_id": sub["_id"]}, {"$set": {"cancel_at_period_end": True}}
            )
            return True
        except stripe.error.StripeError as e:
            logger.error("Cancel failed: %s", e)
            return False

    async def change_plan(self, org_id: str, new_plan_id: str, interval: str = "month") -> Optional[CheckoutResponse]:
        subs = await self._sub_collection()
        sub = await subs.find_one({"organization_id": org_id, "status": "active"})
        if not sub or not sub.get("stripe_subscription_id"):
            return await self.create_checkout_session(new_plan_id, interval, org_id, settings.BILLING_SUCCESS_URL)

        new_price_id = self._price_map.get(new_plan_id, {}).get(interval, "")
        if not new_price_id:
            raise ValueError(f"Stripe price not configured for plan '{new_plan_id}' interval '{interval}'.")

        try:
            stripe.Subscription.modify(
                sub["stripe_subscription_id"],
                items=[{
                    "id": sub.get("stripe_item_id", ""),
                    "price": new_price_id,
                }],
                proration_behavior="create_prorations",
            )
            await subs.update_one(
                {"_id": sub["_id"]},
                {"$set": {"plan_id": new_plan_id, "pending_plan": new_plan_id}},
            )
            return None
        except stripe.error.StripeError as e:
            logger.error("Plan change failed: %s", e)
            raise ValueError(str(e))

    async def create_billing_portal(self, org_id: str, return_url: str) -> str:
        customer_id = await self._get_stripe_customer_id(org_id)
        if not customer_id:
            raise ValueError("No Stripe customer found. Subscribe to a plan first.")
        session = stripe.billing_portal.Session.create(
            customer=customer_id,
            return_url=return_url,
        )
        return session.url

    async def get_publishable_key(self) -> str:
        return settings.STRIPE_PUBLISHABLE_KEY

    async def _activate_free_plan(self, org_id: str) -> None:
        now = datetime.now(timezone.utc)
        subs = await self._sub_collection()
        await subs.update_one(
            {"organization_id": org_id, "plan_id": "free"},
            {"$set": {
                "plan_id": "free", "status": "active",
                "current_period_start": now, "current_period_end": now,
                "stripe_subscription_id": "", "stripe_customer_id": "",
            }},
            upsert=True,
        )
        await self._sync_org_plan(org_id, "free")

    async def _sync_org_plan(self, org_id: str, plan_id: str) -> None:
        try:
            orgs = await self._org_collection()
            await orgs.update_one(
                {"_id": ObjectId(org_id)},
                {"$set": {"plan": plan_id, "updated_at": datetime.now(timezone.utc)}},
            )
        except Exception as e:
            logger.warning("Failed to sync org plan for %s: %s", org_id, e)

    async def _handle_checkout_completed(self, session: stripe.checkout.Session) -> None:
        org_id = session.metadata.get("org_id")
        plan_id = session.metadata.get("plan_id")
        sub_id = session.get("subscription")
        customer_id = session.get("customer")
        if not org_id:
            return
        if sub_id:
            sub = stripe.Subscription.retrieve(sub_id)
            now = datetime.now(timezone.utc)
            subs = await self._sub_collection()
            await subs.update_one(
                {"organization_id": org_id},
                {"$set": {
                    "plan_id": plan_id,
                    "status": sub.status,
                    "current_period_start": datetime.fromtimestamp(sub.current_period_start, tz=timezone.utc),
                    "current_period_end": datetime.fromtimestamp(sub.current_period_end, tz=timezone.utc),
                    "stripe_subscription_id": sub_id,
                    "stripe_customer_id": customer_id,
                    "stripe_item_id": sub.items.data[0].id if sub.items.data else "",
                    "cancel_at_period_end": sub.cancel_at_period_end,
                }},
                upsert=True,
            )
            await self._sync_org_plan(org_id, plan_id)
            await self._notify_billing(org_id, "subscription.activated", {"plan_id": plan_id})
            logger.info("Subscription activated for org %s: %s", org_id, plan_id)

    async def _handle_subscription_created(self, sub: stripe.Subscription) -> None:
        org_id = sub.metadata.get("org_id")
        if not org_id:
            return
        subs = await self._sub_collection()
        await subs.update_one(
            {"stripe_subscription_id": sub.id},
            {"$set": {
                "status": sub.status,
                "cancel_at_period_end": sub.cancel_at_period_end,
                "current_period_end": datetime.fromtimestamp(sub.current_period_end, tz=timezone.utc),
            }},
        )

    async def _handle_invoice_paid(self, invoice: stripe.Invoice) -> None:
        sub_id = invoice.get("subscription")
        if sub_id:
            try:
                sub = stripe.Subscription.retrieve(sub_id)
                org_id = sub.metadata.get("org_id")
                if org_id:
                    subs = await self._sub_collection()
                    await subs.update_one(
                        {"organization_id": org_id},
                        {"$set": {
                            "status": sub.status,
                            "current_period_start": datetime.fromtimestamp(sub.current_period_start, tz=timezone.utc),
                            "current_period_end": datetime.fromtimestamp(sub.current_period_end, tz=timezone.utc),
                        }},
                    )
            except stripe.error.StripeError:
                pass

    async def _handle_subscription_updated(self, sub: stripe.Subscription) -> None:
        org_id = sub.metadata.get("org_id")
        if org_id:
            subs = await self._sub_collection()
            await subs.update_one(
                {"organization_id": org_id},
                {"$set": {
                    "status": sub.status,
                    "cancel_at_period_end": sub.cancel_at_period_end,
                    "current_period_end": datetime.fromtimestamp(sub.current_period_end, tz=timezone.utc),
                }},
            )

    async def _handle_subscription_deleted(self, sub: stripe.Subscription) -> None:
        org_id = sub.metadata.get("org_id")
        if org_id:
            subs = await self._sub_collection()
            await subs.update_one(
                {"organization_id": org_id},
                {"$set": {"status": "canceled"}},
            )
            await self._sync_org_plan(org_id, "free")
            await self._notify_billing(org_id, "subscription.canceled", {})

    async def _handle_invoice_payment_failed(self, invoice: stripe.Invoice) -> None:
        sub_id = invoice.get("subscription")
        if sub_id:
            try:
                sub = stripe.Subscription.retrieve(sub_id)
                org_id = sub.metadata.get("org_id")
                if org_id:
                    subs = await self._sub_collection()
                    await subs.update_one(
                        {"organization_id": org_id},
                        {"$set": {"status": "past_due"}},
                    )
                    await self._notify_billing(org_id, "payment.failed", {})
                    logger.warning("Payment failed for org %s, subscription marked past_due", org_id)
            except stripe.error.StripeError:
                pass

    async def _notify_billing(self, org_id: str, ntype: str, data: dict) -> None:
        try:
            from app.notifications.service import notification_service
            from app.infrastructure.email.provider import email_provider
            from app.infrastructure.email import templates as email_templates
            from app.notifications.schemas import NOTIFICATION_CATEGORY_MAP, NotificationCategory
            db = await get_database()
            cursor = db.users.find({"organization_id": org_id, "role": "admin", "status": "active"})
            async for user_doc in cursor:
                user_id = str(user_doc["_id"])
                await notification_service.create(
                    organization_id=org_id,
                    user_id=user_id,
                    notification_type=ntype,
                    data=data,
                )
                prefs = await notification_service.get_preferences(user_id)
                if notification_service.should_send_email(prefs, NotificationCategory.BILLING):
                    email = user_doc.get("email", "")
                    if email:
                        if ntype == "payment.failed":
                            subject, html = email_templates.payment_failed_email()
                            await email_provider.send(to=email, subject=subject, html=html)
                        elif ntype == "subscription.activated":
                            plan_name = data.get("plan_id", "")
                            subject, html = email_templates.subscription_changed_email(plan_name)
                            await email_provider.send(to=email, subject=subject, html=html)
        except Exception as e:
            logger.warning("Failed to send billing notification for org %s: %s", org_id, e)


stripe_service = StripeService()
