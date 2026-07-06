"""
database/seed.py
----------------
Populates the database with a demo user and 30 days of realistic sample data.
Run once after migrations:

    python -m database.seed

Why seed data?
- Allows immediate UI testing without manually logging data.
- Provides enough rows for the ML pipeline to train.
- Demonstrates the full data model in action.
"""

import random
import sys
import uuid
from datetime import date, datetime, timedelta, timezone

from database.connection import Base, SessionLocal, engine
from models import (
    CoachingCard, DreamEntry, HabitLog, RealityCheckLog,
    SleepEntry, TechniqueLog, User,
)
from config.constants import (
    CaffeineLevel, EmotionalTone, RealityCheckMethod, Technique,
)


# ── Demo user credentials (development only) ──────────────────────────────────
DEMO_EMAIL = "demo@lucidai.app"
DEMO_USERNAME = "demo_dreamer"
DEMO_PASSWORD_HASH = (
    # bcrypt hash of "demo1234" — pre-computed so seed doesn't need auth module
    "$2b$12$EixZaYVK1fsbw1ZfbX3OXePaWxn96p36WQoeG6Lruj3vjPGga31lW"
)


def _random_date_within(days_ago: int) -> date:
    offset = random.randint(0, days_ago)
    return date.today() - timedelta(days=offset)


def seed() -> None:
    print("🌱  Seeding database...")

    # Create all tables if they don't exist (idempotent)
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        # ── 1. Demo user ──────────────────────────────────────────────────────
        existing = db.query(User).filter_by(email=DEMO_EMAIL).first()
        if existing:
            print("   Demo user already exists. Skipping seed.")
            return

        user = User(
            email=DEMO_EMAIL,
            username=DEMO_USERNAME,
            password_hash=DEMO_PASSWORD_HASH,
            timezone="Asia/Kolkata",
            onboarding_completed=True,
            streak_count=7,
        )
        db.add(user)
        db.flush()  # Get user.id before referencing it below
        print(f"   ✅  Created demo user: {DEMO_EMAIL}")

        # ── 2. 30 days of sleep + dream + habit + technique data ──────────────
        techniques = [t.value for t in Technique if t != Technique.NONE]
        caffeine_levels = [c.value for c in CaffeineLevel]
        emotional_tones = [e.value for e in EmotionalTone]
        rc_methods = [r.value for r in RealityCheckMethod]
        dream_signs_pool = [
            "school", "flying", "being chased", "water", "house",
            "family", "car", "work", "animals", "falling",
        ]

        for days_ago in range(30, 0, -1):
            entry_date = date.today() - timedelta(days=days_ago)

            sleep_hours = round(random.uniform(5.5, 9.0), 1)
            wbtb_used = random.random() < 0.3
            is_lucid = (
                random.random() < 0.25  # ~25% lucid dream rate for demo
                if sleep_hours > 7 else random.random() < 0.1
            )

            # Sleep entry
            sleep = SleepEntry(
                user_id=user.id,
                entry_date=entry_date,
                sleep_duration_hours=sleep_hours,
                sleep_quality=random.randint(2, 5),
                wbtb_used=wbtb_used,
                wbtb_duration_mins=30 if wbtb_used else None,
                nap_taken=random.random() < 0.15,
                is_imported=False,
            )
            db.add(sleep)
            db.flush()

            # Dream entry
            signs = random.sample(dream_signs_pool, k=random.randint(0, 3))
            dream = DreamEntry(
                user_id=user.id,
                sleep_entry_id=sleep.id,
                entry_date=entry_date,
                journal_text=(
                    f"I dreamed about {', '.join(signs) or 'nothing memorable'}. "
                    f"The atmosphere was {'vivid' if is_lucid else 'hazy'}."
                    + (" I became lucid and flew!" if is_lucid else "")
                ),
                is_lucid=is_lucid,
                lucid_duration_mins=random.randint(5, 20) if is_lucid else None,
                lucid_control_level=random.randint(2, 5) if is_lucid else None,
                recall_quality=random.randint(2, 5),
                emotional_tone=random.choice(emotional_tones),
                dream_signs_noted=signs if signs else None,
                is_imported=False,
            )
            db.add(dream)

            # Technique log
            technique = TechniqueLog(
                user_id=user.id,
                sleep_entry_id=sleep.id,
                technique_name=random.choice(techniques),
                execution_quality=random.randint(1, 5),
                duration_mins=random.randint(10, 40),
            )
            db.add(technique)

            # Habit log
            habit = HabitLog(
                user_id=user.id,
                entry_date=entry_date,
                caffeine_intake=random.choice(caffeine_levels),
                alcohol_consumed=random.random() < 0.1,
                exercise_done=random.random() < 0.5,
                screen_time_before_bed_mins=random.randint(0, 120),
                stress_level=random.randint(1, 5),
                meditation_done=random.random() < 0.3,
                is_imported=False,
            )
            db.add(habit)

            # Reality check log
            rc = RealityCheckLog(
                user_id=user.id,
                entry_date=entry_date,
                checks_performed=random.randint(0, 10),
                method_used=random.choice(rc_methods),
            )
            db.add(rc)

        db.commit()
        print("   ✅  Seeded 30 days of demo data.")
        print("\n🎉  Seed complete!")
        print(f"   Login: {DEMO_EMAIL} / demo1234")

    except Exception as exc:
        db.rollback()
        print(f"   ❌  Seed failed: {exc}", file=sys.stderr)
        raise
    finally:
        db.close()


def seed_user_data(db: SessionLocal, user_id: uuid.UUID) -> None:
    """Helper to seed 30 days of realistic dream logs for any user from settings sandbox."""
    techniques = [t.value for t in Technique if t != Technique.NONE]
    caffeine_levels = [c.value for c in CaffeineLevel]
    emotional_tones = [e.value for e in EmotionalTone]
    rc_methods = [r.value for r in RealityCheckMethod]
    dream_signs_pool = [
        "school", "flying", "being chased", "water", "house",
        "family", "car", "work", "animals", "falling",
    ]

    for days_ago in range(30, 0, -1):
        entry_date = date.today() - timedelta(days=days_ago)

        # Check duplicate
        existing = db.query(SleepEntry).filter_by(user_id=user_id, entry_date=entry_date).first()
        if existing:
            continue

        sleep_hours = round(random.uniform(5.5, 9.0), 1)
        wbtb_used = random.random() < 0.3
        is_lucid = (
            random.random() < 0.25
            if sleep_hours > 7 else random.random() < 0.1
        )

        sleep = SleepEntry(
            user_id=user_id,
            entry_date=entry_date,
            sleep_duration_hours=sleep_hours,
            sleep_quality=random.randint(2, 5),
            wbtb_used=wbtb_used,
            wbtb_duration_mins=30 if wbtb_used else None,
            nap_taken=random.random() < 0.15,
            is_imported=False,
        )
        db.add(sleep)
        db.flush()

        signs = random.sample(dream_signs_pool, k=random.randint(0, 3))
        dream = DreamEntry(
            user_id=user_id,
            sleep_entry_id=sleep.id,
            entry_date=entry_date,
            journal_text=(
                f"I dreamed about {', '.join(signs) or 'nothing memorable'}. "
                f"The atmosphere was {'vivid' if is_lucid else 'hazy'}."
                + (" I became lucid and flew!" if is_lucid else "")
            ),
            is_lucid=is_lucid,
            lucid_duration_mins=random.randint(5, 20) if is_lucid else None,
            lucid_control_level=random.randint(2, 5) if is_lucid else None,
            recall_quality=random.randint(2, 5),
            emotional_tone=random.choice(emotional_tones),
            dream_signs_noted=signs if signs else None,
            is_imported=False,
        )
        db.add(dream)

        technique = TechniqueLog(
            user_id=user_id,
            sleep_entry_id=sleep.id,
            technique_name=random.choice(techniques),
            execution_quality=random.randint(1, 5),
            duration_mins=random.randint(10, 40),
        )
        db.add(technique)

        habit = HabitLog(
            user_id=user_id,
            entry_date=entry_date,
            caffeine_intake=random.choice(caffeine_levels),
            alcohol_consumed=random.random() < 0.1,
            exercise_done=random.random() < 0.5,
            screen_time_before_bed_mins=random.randint(0, 120),
            stress_level=random.randint(1, 5),
            meditation_done=random.random() < 0.3,
            is_imported=False,
        )
        db.add(habit)

        rc = RealityCheckLog(
            user_id=user_id,
            entry_date=entry_date,
            checks_performed=random.randint(0, 10),
            method_used=random.choice(rc_methods),
        )
        db.add(rc)

    db.commit()


if __name__ == "__main__":
    seed()
