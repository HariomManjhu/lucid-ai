"""
database/demo_seed.py
---------------------
Seeds the database with a Demo User and rich sample data for preview mode.
"""

import uuid
from datetime import date, datetime, timedelta

from sqlalchemy.orm import Session

from models.user import User
from models.sleep_entry import SleepEntry
from models.dream_entry import DreamEntry
from auth.password import get_password_hash

DEMO_USER_ID = uuid.UUID("00000000-0000-0000-0000-000000000000")

def ensure_demo_user_exists(db: Session) -> None:
    """Ensure the Demo User exists with populated sample data."""
    user = db.query(User).filter(User.id == DEMO_USER_ID).first()
    if user:
        return  # Already seeded
    
    # 1. Create Demo User
    demo_user = User(
        id=DEMO_USER_ID,
        username="guest_preview",
        password_hash=get_password_hash("demo_password_not_used"),
        display_name="Demo Explorer",
        bio="I am exploring Lucid AI in preview mode!",
        experience_level="Intermediate",
        lucid_goals="Have my first fully stable lucid dream and try flying.",
        streak_count=5,
    )
    db.add(demo_user)
    db.flush()

    # 2. Add Sleep Logs (last 7 days)
    today = date.today()
    qualities = [3, 4, 2, 4, 5, 3, 4]
    durations = [6.5, 7.5, 5.0, 8.0, 7.5, 6.0, 7.0]
    
    for i in range(7):
        log_date = today - timedelta(days=6-i)
        sleep_log = SleepEntry(
            user_id=DEMO_USER_ID,
            entry_date=log_date,
            bedtime=datetime.combine(log_date - timedelta(days=1), datetime.min.time()).replace(hour=23, minute=30),
            wake_time=datetime.combine(log_date, datetime.min.time()).replace(hour=int(23.5 + durations[i]) % 24, minute=30),
            sleep_duration_hours=durations[i],
            sleep_quality=qualities[i],
            wbtb_used=(i % 3 == 0),
            wbtb_duration_mins=20 if (i % 3 == 0) else None,
            nap_taken=False,
            is_imported=True
        )
        db.add(sleep_log)
    
    # 3. Add Dreams
    dream1 = DreamEntry(
        user_id=DEMO_USER_ID,
        entry_date=today - timedelta(days=1),
        journal_text="I was walking down a crowded street when I looked at my hands and realized I had 6 fingers. I instantly knew I was dreaming. I jumped up and started flying over the skyscrapers. The lights were incredibly vivid.",
        is_lucid=True,
        lucid_duration_mins=15,
        lucid_control_level=4,
        recall_quality=5,
        emotional_tone="Joyful",
        dream_signs_noted=["Six fingers", "Neon lights", "Flying"],
        is_imported=True
    )
    dream2 = DreamEntry(
        user_id=DEMO_USER_ID,
        entry_date=today - timedelta(days=3),
        journal_text="Wandering through a massive library that shifted layout every time I turned a corner. Couldn't find the exit.",
        is_lucid=False,
        lucid_duration_mins=None,
        lucid_control_level=1,
        recall_quality=3,
        emotional_tone="Anxious",
        dream_signs_noted=["Shifting architecture", "Library"],
        is_imported=True
    )
    dream3 = DreamEntry(
        user_id=DEMO_USER_ID,
        entry_date=today - timedelta(days=5),
        journal_text="I became lucid after doing a reality check in a mirror. I turned around and asked the nearest dream character what they represented. They smiled and told me I already knew the answer.",
        is_lucid=True,
        lucid_duration_mins=10,
        lucid_control_level=5,
        recall_quality=4,
        emotional_tone="Peaceful",
        dream_signs_noted=["Mirror", "Dream character"],
        is_imported=True
    )
    
    db.add_all([dream1, dream2, dream3])
    db.commit()
