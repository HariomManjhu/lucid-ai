"""
jobs/nightly_analysis.py
-------------------------
Nightly background job to retrain models and pre-generate coaching cards.

Running this job nightly ensures:
1. When users wake up and open the app, their Coaching Card loads instantly
   (no 3-5s LLM generation wait).
2. ML models are retrained with the previous day's fresh logs.
3. We don't waste compute/tokens on inactive accounts (only process users
   active in the last 72 hours).

Run via cron / scheduler:
    python -m jobs.nightly_analysis
"""

import sys
import os
import time
import logging
from datetime import datetime, timedelta, timezone

# ── Ensure project root is on Python path ─────────────────────────────────────
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from database.connection import get_db
from models.user import User
from services.ml_service import get_or_train_model, is_ml_ready
from services.coaching_service import get_today_coaching_card


# ── Logger Setup ──────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
    ]
)
logger = logging.getLogger("nightly_analysis")


def run_nightly_job() -> dict:
    """
    Executes the nightly background job.

    Returns:
        Summary dict containing counts of processed, succeeded, and failed runs.
    """
    start_time = time.time()
    logger.info("Starting nightly analysis job...")

    summary = {
        "processed_users": 0,
        "ml_retrained": 0,
        "cards_pregenerated": 0,
        "failures": 0,
        "details": [],
    }

    # Fetch users active in the last 72 hours
    active_threshold = datetime.now(timezone.utc) - timedelta(hours=72)

    with get_db() as db:
        active_users = (
            db.query(User)
            .filter(User.last_active_at >= active_threshold)
            .all()
        )

        logger.info(f"Found {len(active_users)} active users to process.")

        for user in active_users:
            summary["processed_users"] += 1
            user_id = user.id
            username = user.username
            logger.info(f"Processing user: {username} ({user_id})")

            user_summary = {
                "user_id": str(user_id),
                "username": username,
                "ml_status": "skipped",
                "card_status": "skipped",
                "error": None,
            }

            try:
                # 1. Retrain model if ready and needed
                if is_ml_ready(db, user_id):
                    success, meta, error = get_or_train_model(db, user_id)
                    if success:
                        summary["ml_retrained"] += 1
                        user_summary["ml_status"] = "retrained"
                        logger.info(f"  -> ML model retrained successfully for {username}.")
                    else:
                        user_summary["ml_status"] = "failed"
                        user_summary["error"] = error
                        logger.warning(f"  -> ML training skipped/failed for {username}: {error}")
                else:
                    logger.info(f"  -> ML model not ready for {username} (insufficient data).")

                # 2. Pre-generate today's Coaching Card
                # force_refresh=True ensures we generate the card fresh for the morning
                get_today_coaching_card(db, user_id, force_refresh=True)
                summary["cards_pregenerated"] += 1
                user_summary["card_status"] = "generated"
                logger.info(f"  -> Coaching Card pre-generated successfully for {username}.")

            except Exception as exc:
                summary["failures"] += 1
                user_summary["card_status"] = "failed"
                user_summary["error"] = str(exc)
                logger.error(f"  -> Failed to process {username}: {exc}")

            summary["details"].append(user_summary)

    duration = round(time.time() - start_time, 2)
    logger.info(
        f"Nightly analysis job complete in {duration}s. "
        f"Processed: {summary['processed_users']}, "
        f"ML Retrained: {summary['ml_retrained']}, "
        f"Cards Generated: {summary['cards_pregenerated']}, "
        f"Failures: {summary['failures']}."
    )

    return summary


if __name__ == "__main__":
    run_nightly_job()
