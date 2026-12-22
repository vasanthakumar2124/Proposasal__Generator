import asyncio
import logging

from app.workers.celery_app import celery_app
from app.workers.worker_loop import run_async

logger = logging.getLogger("proposalcraft.workers.tasks")
_INLINE_TASKS: set[asyncio.Task] = set()


@celery_app.task(name="generate_proposal", bind=True, max_retries=1)
def generate_proposal_task(
    self,
    doc_id: str,
    client_input: str,
    org_id: str,
    user_id: str,
    domain: str | None = None,
    project_type: str | None = None,
    client_id: str | None = None,
    normalized_context: dict | None = None,
) -> dict:
    logger.info("Task started: proposal %s (user %s)", doc_id, user_id)
    try:
        return run_async(_generate(
            doc_id, client_input, org_id, user_id, domain, project_type, client_id, normalized_context
        ))
    except Exception as e:
        logger.error("Task failed for proposal %s: %s", doc_id, e, exc_info=True)
        if self.request.retries >= self.max_retries:
            import asyncio
            from app.infrastructure.database.mongodb import get_database
            try:
                loop = asyncio.new_event_loop()
                db = loop.run_until_complete(get_database())
                loop.run_until_complete(
                    db.generated_proposals.update_one(
                        {"_id": __import__("bson").ObjectId(doc_id)},
                        {"$set": {"status": "error", "error": str(e)}},
                    )
                )
                loop.close()
            except Exception as update_err:
                logger.error("Failed to mark proposal %s as error: %s", doc_id, update_err)
        raise self.retry(exc=e, countdown=30) from e


async def _generate(
    doc_id: str,
    client_input: str,
    org_id: str,
    user_id: str,
    domain: str | None,
    project_type: str | None,
    client_id: str | None = None,
    normalized_context: dict | None = None,
) -> dict:
    from app.infrastructure.database.mongodb import connect_to_mongodb, ensure_indexes
    from app.services.generated_proposal_service import GeneratedProposalService

    await connect_to_mongodb()
    await ensure_indexes()
    svc = GeneratedProposalService()
    return await svc.run_and_finalize(
        doc_id=doc_id,
        client_input=client_input,
        org_id=org_id,
        user_id=user_id,
        domain=domain,
        project_type=project_type,
        client_id=client_id,
        normalized_context=normalized_context,
    )


async def _run_inline_job(
    doc_id: str,
    client_input: str,
    org_id: str,
    user_id: str,
    domain: str | None,
    project_type: str | None,
    client_id: str | None,
    normalized_context: dict | None,
) -> None:
    """Execute proposal generation inside the API process when no separate worker runs."""
    from bson import ObjectId
    from app.infrastructure.database.mongodb import get_database
    from app.services.generated_proposal_service import GeneratedProposalService

    try:
        await GeneratedProposalService().run_and_finalize(
            doc_id=doc_id,
            client_input=client_input,
            org_id=org_id,
            user_id=user_id,
            domain=domain,
            project_type=project_type,
            client_id=client_id,
            normalized_context=normalized_context,
        )
    except Exception as exc:
        logger.error("Inline generation failed for %s: %s", doc_id, exc, exc_info=True)
        try:
            db = await get_database()
            await db.generated_proposals.update_one(
                {"_id": ObjectId(doc_id)},
                {"$set": {"status": "error", "error": str(exc)}},
            )
        except Exception as update_err:
            logger.error("Failed to mark inline proposal %s as error: %s", doc_id, update_err)


def schedule_inline_generation(
    doc_id: str,
    client_input: str,
    org_id: str,
    user_id: str,
    domain: str | None = None,
    project_type: str | None = None,
    client_id: str | None = None,
    normalized_context: dict | None = None,
) -> asyncio.Task:
    """Schedule proposal generation on the running asyncio loop for free-tier single-service deploys."""
    task = asyncio.create_task(
        _run_inline_job(
            doc_id,
            client_input,
            org_id,
            user_id,
            domain,
            project_type,
            client_id,
            normalized_context,
        )
    )
    _INLINE_TASKS.add(task)
    task.add_done_callback(_INLINE_TASKS.discard)
    return task
