"""
frontend/pages/2_Log_Sleep.py
------------------------------
Unified Sleep & Dream Journal page.

Captures in one seamless flow:
  1. Sleep session (date, times, quality, WBTB, nap)
  2. Induction technique (with expandable description cards)
  3. Daily habits & reality checks
  4. Dream recalls — dynamic per-dream forms (narrative, lucidity, tone, signs)
"""

import streamlit as st
import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from datetime import date, datetime, time, timezone

from auth.middleware import require_auth
from database.connection import get_db
from services.entry_service import (
    create_sleep_entry, create_technique_log,
    upsert_habit_log, upsert_reality_check_log,
    create_dream_entry,
    get_sleep_entry_for_date, DuplicateEntryError,
)
from services.user_service import increment_streak
from schemas.sleep_schema import SleepEntryCreate
from schemas.dream_schema import TechniqueLogCreate, HabitLogCreate, RealityCheckLogCreate, DreamEntryCreate
from config.constants import Technique, CaffeineLevel, RealityCheckMethod, EmotionalTone
from frontend.components.topnav import render_topnav

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(page_title="Sleep & Dreams · Lucid AI", page_icon="🌙", layout="wide")

css_path = os.path.join(os.path.dirname(__file__), "..", "..", "assets", "style.css")
if os.path.exists(css_path):
    with open(css_path) as f:
        st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

# ── Auth guard ────────────────────────────────────────────────────────────────
user_id = require_auth()
render_topnav(active_page="Log Sleep")

# ── Header ────────────────────────────────────────────────────────────────────
st.markdown(
    """
    <div class="page-header">
        <div class="page-header-icon">🌙</div>
        <div>
            <h1 class="page-title">Sleep & Dream Log</h1>
            <p class="page-subtitle">Your nightly record — sleep, techniques, and everything you dreamed.</p>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# ── Date selector ─────────────────────────────────────────────────────────────
entry_date = st.date_input(
    "Which night are you logging?",
    value=date.today(),
    max_value=date.today(),
    key="log_date",
)

# ── Check if already logged ───────────────────────────────────────────────────
with get_db() as db:
    existing_entry = get_sleep_entry_for_date(db, user_id, entry_date)

if existing_entry:
    st.info(
        f"✅ Sleep already logged for **{entry_date}**. "
        "Submitting again will skip the sleep entry but update habits and add new dreams.",
        icon="ℹ️",
    )

st.markdown("<div class='section-gap'></div>", unsafe_allow_html=True)

# ═══════════════════════════════════════════════════════════════════════════════
# SECTION 1 — Sleep Session
# ═══════════════════════════════════════════════════════════════════════════════
st.markdown(
    """<div class="log-section-header">
        <span class="log-section-icon">🛏️</span>
        <span>Sleep Session</span>
    </div>""",
    unsafe_allow_html=True,
)

with st.container():
    col1, col2 = st.columns(2)
    with col1:
        bedtime_input = st.time_input("🌙 Bedtime", value=time(23, 0), key="bedtime")
    with col2:
        wake_time_input = st.time_input("☀️ Wake time", value=time(7, 0), key="wake_time")

    # Auto-calculated duration display
    try:
        bed_dt = datetime.combine(date.today(), bedtime_input)
        wake_dt_calc = datetime.combine(date.today(), wake_time_input)
        if wake_dt_calc <= bed_dt:
            wake_dt_calc = datetime.combine(
                date.today().replace(day=date.today().day + 1), wake_time_input
            )
        diff = wake_dt_calc - bed_dt
        hrs = diff.seconds // 3600
        mins = (diff.seconds % 3600) // 60
        st.markdown(
            f"<div class='sleep-duration-badge'>⏱️ {hrs}h {mins}m in bed</div>",
            unsafe_allow_html=True,
        )
    except Exception:
        pass

    sleep_quality = st.select_slider(
        "Sleep quality",
        options=list(range(1, 11)),
        value=5,
        format_func=lambda x: f"{x}/10",
        key="sleep_quality",
    )

    col3, col4 = st.columns(2)
    with col3:
        st.markdown("<div class='toggle-label'>🔄 WBTB (Wake Back to Bed)</div>", unsafe_allow_html=True)
        wbtb_used = st.checkbox("I used WBTB tonight", key="wbtb_used")
        if wbtb_used:
            wbtb_mins = st.number_input(
                "WBTB awake duration (mins)", min_value=5, max_value=180,
                value=30, step=5, key="wbtb_mins",
            )
        else:
            wbtb_mins = 0
    with col4:
        st.markdown("<div class='toggle-label'>😴 Nap</div>", unsafe_allow_html=True)
        nap_taken = st.checkbox("I took a nap today", key="nap_taken")
        if nap_taken:
            nap_mins = st.number_input(
                "Nap duration (mins)", min_value=5, max_value=480,
                value=20, step=5, key="nap_mins",
            )
        else:
            nap_mins = 0

st.markdown("<div class='section-gap'></div>", unsafe_allow_html=True)

# ═══════════════════════════════════════════════════════════════════════════════
# SECTION 2 — Induction Technique with expandable descriptions
# ═══════════════════════════════════════════════════════════════════════════════
st.markdown(
    """<div class="log-section-header">
        <span class="log-section-icon">🧘</span>
        <span>Induction Technique</span>
    </div>""",
    unsafe_allow_html=True,
)

TECHNIQUE_INFO = {
    "MILD": {
        "icon": "💭",
        "name": "MILD — Mnemonic Induction",
        "desc": (
            "Set a clear intention to remember you're dreaming. "
            "As you fall asleep, vividly replay a recent dream and insert a moment where you realize "
            "it's a dream. Repeat the mantra *'Next time I'm dreaming, I will know I'm dreaming'* "
            "until you drift off. Best combined with WBTB for highest success rate."
        ),
        "difficulty": "⭐⭐ Beginner friendly",
    },
    "WILD": {
        "icon": "🌀",
        "name": "WILD — Wake-Initiated Lucid Dream",
        "desc": (
            "Maintain consciousness as your body falls asleep. Lie still, observe hypnagogic imagery "
            "(flashing lights, sounds), and let yourself slip into a dream while staying aware. "
            "This technique can cause sleep paralysis — normal and not dangerous."
        ),
        "difficulty": "⭐⭐⭐⭐ Advanced",
    },
    "FILD": {
        "icon": "🖐️",
        "name": "FILD — Finger-Induced Lucid Dream",
        "desc": (
            "Immediately after waking at night, make tiny, almost imperceptible alternating movements "
            "of your index and middle finger (as if playing piano softly). Do a reality check "
            "after 20–30 seconds — you may already be in a dream."
        ),
        "difficulty": "⭐⭐⭐ Intermediate",
    },
    "SSILD": {
        "icon": "👁️",
        "name": "SSILD — Senses Initiated Lucid Dream",
        "desc": (
            "After waking in the night, cycle through your senses: focus on what you see (darkness), "
            "then what you hear, then physical sensations — each for about 20 seconds. "
            "Repeat 4–6 cycles without trying to fall asleep, then let sleep take you naturally."
        ),
        "difficulty": "⭐⭐ Beginner friendly",
    },
    "WBTB": {
        "icon": "⏰",
        "name": "WBTB — Wake Back To Bed",
        "desc": (
            "Set an alarm for 5–6 hours after sleep. Wake up for 20–60 minutes, "
            "read about lucid dreaming or visualize, then go back to sleep. "
            "During this window REM sleep is richest, dramatically increasing lucid dream probability."
        ),
        "difficulty": "⭐⭐ Beginner friendly",
    },
    "DILD": {
        "icon": "✨",
        "name": "DILD — Dream-Initiated Lucid Dream",
        "desc": (
            "No deliberate technique — you become lucid spontaneously within a dream, "
            "usually triggered by a dream sign (something bizarre) or a habit of daytime reality checks. "
            "Focus on improving your reality check habit throughout the day."
        ),
        "difficulty": "⭐ Natural",
    },
    "DEILD": {
        "icon": "🔁",
        "name": "DEILD — Dream Exit-Induced",
        "desc": (
            "When you wake from a dream, do NOT move at all. "
            "Keep your eyes closed and immediately try to re-enter the previous dream consciously. "
            "With practice you can chain multiple lucid dreams in a single night."
        ),
        "difficulty": "⭐⭐⭐ Intermediate",
    },
    "NONE": {
        "icon": "💤",
        "name": "No technique tonight",
        "desc": "Just sleeping naturally — that's fine! Your baseline data still trains the model.",
        "difficulty": "",
    },
}

technique_options = [t.value for t in Technique]
technique_chosen = st.selectbox(
    "Which technique did you use?",
    options=technique_options,
    index=technique_options.index("MILD"),
    format_func=lambda x: f"{TECHNIQUE_INFO[x]['icon']}  {x}",
    key="technique",
)

# Expandable technique info card
info = TECHNIQUE_INFO[technique_chosen]
with st.expander(f"📖 What is {technique_chosen}? (click to learn)", expanded=False):
    st.markdown(
        f"""
        <div class="technique-card">
            <div class="technique-card-header">
                <span class="technique-card-icon">{info['icon']}</span>
                <div>
                    <div class="technique-card-name">{info['name']}</div>
                    <div class="technique-card-diff">{info['difficulty']}</div>
                </div>
            </div>
            <p class="technique-card-desc">{info['desc']}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

if technique_chosen != "NONE":
    col5, col6 = st.columns(2)
    with col5:
        technique_quality = st.select_slider(
            "Execution quality",
            options=list(range(1, 11)),
            value=5,
            format_func=lambda x: f"{x}/10",
            key="technique_quality",
        )
    with col6:
        technique_duration = st.number_input(
            "Practice duration (mins)", min_value=0, max_value=240,
            value=20, step=5, key="technique_duration",
        )
    technique_notes = st.text_area(
        "Notes (optional)", placeholder="Anything specific about your practice tonight...",
        max_chars=500, key="technique_notes", height=80,
    )
else:
    technique_quality = None
    technique_duration = None
    technique_notes = ""

st.markdown("<div class='section-gap'></div>", unsafe_allow_html=True)

# ═══════════════════════════════════════════════════════════════════════════════
# SECTION 3 — Habits & Reality Checks (collapsible)
# ═══════════════════════════════════════════════════════════════════════════════
with st.expander("🌿 Daily Habits & Reality Checks", expanded=False):
    col7, col8 = st.columns(2)
    with col7:
        caffeine = st.selectbox(
            "Caffeine intake today",
            options=[c.value for c in CaffeineLevel],
            format_func=lambda x: {
                "none": "☕ None", "low": "☕ Low (1 cup)",
                "medium": "☕☕ Medium", "high": "☕☕☕ High (3+)",
            }[x],
            key="caffeine",
        )
        alcohol = st.checkbox("Consumed alcohol?", key="alcohol")
        exercise = st.checkbox("Exercised today?", key="exercise")
    with col8:
        stress_level = st.select_slider(
            "Stress level",
            options=list(range(1, 11)),
            value=5,
            format_func=lambda x: f"{x}/10",
            key="stress_level",
        )
        screen_time = st.number_input(
            "Screen time before bed (mins)", min_value=0, max_value=300,
            value=30, step=10, key="screen_time",
        )

    meditation = st.checkbox("Meditated today?", key="meditation")
    if meditation:
        meditation_mins = st.number_input(
            "Meditation duration (mins)", min_value=0, max_value=480,
            value=10, step=5, key="meditation_mins",
        )
    else:
        meditation_mins = 0

    st.divider()

    col9, col10 = st.columns(2)
    with col9:
        rc_count = st.number_input(
            "Reality checks done today", min_value=0, max_value=50,
            value=0, step=1, key="rc_count",
        )
    with col10:
        rc_method = st.selectbox(
            "Primary RC method",
            options=[r.value for r in RealityCheckMethod],
            format_func=lambda x: {
                "hand": "✋ Hand check", "nose": "👃 Nose pinch",
                "text": "📝 Read text", "mirror": "🪞 Mirror",
                "clock": "🕐 Check clock", "custom": "🔧 Custom",
            }.get(x, x),
            key="rc_method",
            disabled=(rc_count == 0),
        )

st.markdown("<div class='section-gap'></div>", unsafe_allow_html=True)

# ═══════════════════════════════════════════════════════════════════════════════
# SECTION 4 — Dream Recalls
# ═══════════════════════════════════════════════════════════════════════════════
st.markdown(
    """<div class="log-section-header">
        <span class="log-section-icon">💭</span>
        <span>Dream Recalls</span>
    </div>""",
    unsafe_allow_html=True,
)
st.caption("How many dreams did you recall from last night?")

num_dreams = st.number_input(
    "Number of dreams recalled",
    min_value=0, max_value=10, value=1, step=1,
    key="num_dreams_input",
)

COMMON_SIGNS = [
    "school", "flying", "falling", "being chased", "water", "house",
    "family member", "car", "work", "animals", "teeth", "exam",
    "childhood home", "stranger", "darkness", "running", "fire",
]

dream_data = []

for i in range(num_dreams):
    st.markdown(
        f"""<div class="dream-block-header">
            <span class="dream-number">Dream {i + 1}</span>
        </div>""",
        unsafe_allow_html=True,
    )

    # ── Narrative ─────────────────────────────────────────────────────────────
    st.markdown(
        "<div class='dream-prompt'>✍️ Describe everything you remember — people, places, feelings, events, colours, even tiny fragments:</div>",
        unsafe_allow_html=True,
    )
    journal_text = st.text_area(
        label=f"Dream {i+1} narrative",
        label_visibility="collapsed",
        placeholder=(
            "Start with where you were, who else was there, what happened... "
            "The more detail you write, the better your AI coach understands your patterns. "
            "Even small things like the colour of a door or a feeling of falling matter."
        ),
        height=220,
        max_chars=10_000,
        key=f"journal_text_{i}",
    )
    char_count = len(journal_text)
    st.caption(f"{char_count}/10,000 chars · {max(0, 50 - char_count)} more for deeper AI analysis")

    # ── More detail prompts ────────────────────────────────────────────────────
    with st.expander("Not sure what to write? See prompts to recall more...", expanded=False):
        st.markdown(
            """
            **Try answering these to unlock more memories:**
            - Where were you? Indoors or outdoors? Familiar place or somewhere new?
            - Who else was in the dream? Known or unknown people?
            - What were you doing / trying to do?
            - Was there a moment anything felt "off" or strange?
            - What colours, sounds, or textures stood out?
            - Did anyone say anything memorable?
            - How did the dream end or transition?
            - What emotion did you wake up with?
            """
        )

    # ── Lucidity ──────────────────────────────────────────────────────────────
    st.markdown(f"<div class='dream-subsection'>Lucidity</div>", unsafe_allow_html=True)
    is_lucid = st.checkbox("I became aware I was dreaming in this dream", key=f"is_lucid_{i}")

    if is_lucid:
        col_a, col_b, col_c = st.columns(3)
        with col_a:
            lucid_duration = st.number_input(
                "Lucid duration (mins)", min_value=0, max_value=480, value=5, step=1,
                key=f"lucid_duration_{i}",
            )
        with col_b:
            lucid_control = st.select_slider(
                "Dream control",
                options=list(range(1, 11)), value=5,
                format_func=lambda x: f"{x}/10",
                key=f"lucid_control_{i}",
            )
        with col_c:
            st.markdown("<br>", unsafe_allow_html=True)
            st.success("Lucid dream!")
    else:
        lucid_duration = None
        lucid_control = None

    # ── Recall & Mood ─────────────────────────────────────────────────────────
    st.markdown("<div class='dream-subsection'>Recall & Mood</div>", unsafe_allow_html=True)
    col_d, col_e = st.columns(2)
    with col_d:
        recall_quality = st.select_slider(
            "How well do you recall this dream?",
            options=list(range(1, 11)), value=5,
            format_func=lambda x: f"{x}/10",
            key=f"recall_quality_{i}",
        )
    with col_e:
        emotional_tone = st.selectbox(
            "Emotional tone",
            options=[e.value for e in EmotionalTone],
            format_func=lambda x: {
                "positive": "Positive", "neutral": "Neutral",
                "anxious": "Anxious", "fearful": "Fearful",
                "exciting": "Exciting", "sad": "Sad", "mixed": "Mixed",
            }.get(x, x),
            key=f"emotional_tone_{i}",
        )

    # ── Dream Signs ───────────────────────────────────────────────────────────
    st.markdown("<div class='dream-subsection'>Dream Signs</div>", unsafe_allow_html=True)
    st.caption("Tag recurring symbols or themes — these train your personal reality-check triggers.")
    selected_signs = st.multiselect(
        "Common signs:",
        options=COMMON_SIGNS,
        key=f"dream_signs_common_{i}",
    )
    custom_signs_raw = st.text_input(
        "Custom signs (comma-separated):",
        placeholder="e.g., red door, old library, my old friend",
        key=f"dream_signs_custom_{i}",
    )
    custom_signs = [s.strip() for s in custom_signs_raw.split(",") if s.strip()]
    all_signs = list(set(selected_signs + custom_signs))
    if all_signs:
        st.caption(f"Logged signs: {', '.join(f'**{s}**' for s in all_signs)}")

    dream_data.append({
        "journal_text": journal_text.strip(),
        "is_lucid": is_lucid,
        "lucid_duration": lucid_duration,
        "lucid_control": lucid_control,
        "recall_quality": recall_quality,
        "emotional_tone": emotional_tone,
        "all_signs": all_signs,
    })

    if i < num_dreams - 1:
        st.markdown("<div class='dream-separator'></div>", unsafe_allow_html=True)

st.markdown("<div class='section-gap'></div>", unsafe_allow_html=True)

# ═══════════════════════════════════════════════════════════════════════════════
# Submit
# ═══════════════════════════════════════════════════════════════════════════════
col_submit, col_tip = st.columns([1, 2])
with col_submit:
    submitted = st.button(
        "Save Complete Night Log",
        use_container_width=True,
        type="primary",
        key="submit_log",
    )
with col_tip:
    st.markdown(
        "<div class='submit-tip'>Everything is saved at once — sleep session, technique, habits, and all dreams.</div>",
        unsafe_allow_html=True,
    )

if submitted:
    today = date.today()
    bedtime_dt = datetime.combine(
        entry_date if bedtime_input >= time(12, 0) else today,
        bedtime_input,
    ).replace(tzinfo=timezone.utc)
    wake_dt = datetime.combine(today, wake_time_input).replace(tzinfo=timezone.utc)

    sleep_schema = SleepEntryCreate(
        entry_date=entry_date,
        bedtime=bedtime_dt,
        wake_time=wake_dt,
        sleep_quality=sleep_quality,
        wbtb_used=wbtb_used,
        wbtb_duration_mins=wbtb_mins if wbtb_used else None,
        nap_taken=nap_taken,
        nap_duration_mins=nap_mins if nap_taken else None,
    )
    technique_schema = TechniqueLogCreate(
        technique_name=technique_chosen,
        execution_quality=technique_quality if technique_chosen != "NONE" else None,
        duration_mins=technique_duration if technique_chosen != "NONE" else None,
        notes=technique_notes.strip() or None,
    )
    habit_schema = HabitLogCreate(
        entry_date=entry_date,
        caffeine_intake=caffeine,
        alcohol_consumed=alcohol,
        exercise_done=exercise,
        screen_time_before_bed_mins=screen_time,
        stress_level=stress_level,
        meditation_done=meditation,
        meditation_duration_mins=meditation_mins if meditation else None,
    )
    rc_schema = RealityCheckLogCreate(
        entry_date=entry_date,
        checks_performed=rc_count,
        method_used=rc_method if rc_count > 0 else None,
    )

    valid_dreams = [
        d for d in dream_data if d["journal_text"] or d["is_lucid"]
    ]

    with st.spinner("Saving your complete night log..."):
        try:
            with get_db() as db:
                sleep_entry = None
                if not existing_entry:
                    sleep_entry = create_sleep_entry(db, user_id, sleep_schema)
                    technique_schema.sleep_entry_id = sleep_entry.id
                    increment_streak(db, user_id)
                    st.session_state["streak_count"] = st.session_state.get("streak_count", 0) + 1
                else:
                    sleep_entry = existing_entry

                if technique_chosen != "NONE":
                    create_technique_log(db, user_id, technique_schema)

                upsert_habit_log(db, user_id, habit_schema)

                if rc_count > 0:
                    upsert_reality_check_log(db, user_id, rc_schema)

                lucid_count = 0
                for d in valid_dreams:
                    dream_schema = DreamEntryCreate(
                        entry_date=entry_date,
                        sleep_entry_id=sleep_entry.id if sleep_entry else None,
                        journal_text=d["journal_text"] or None,
                        is_lucid=d["is_lucid"],
                        lucid_duration_mins=d["lucid_duration"],
                        lucid_control_level=d["lucid_control"],
                        recall_quality=d["recall_quality"],
                        emotional_tone=d["emotional_tone"],
                        dream_signs_noted=d["all_signs"] if d["all_signs"] else None,
                    )
                    create_dream_entry(db, user_id, dream_schema)
                    if d["is_lucid"]:
                        lucid_count += 1

            summary_parts = ["Sleep logged"]
            if valid_dreams:
                dream_msg = f"{len(valid_dreams)} dream(s) saved"
                if lucid_count:
                    dream_msg += f" — {lucid_count} lucid!"
                summary_parts.append(dream_msg)

            st.success(" · ".join(summary_parts))
            if lucid_count:
                st.balloons()

        except DuplicateEntryError as exc:
            st.warning(str(exc))
        except Exception as exc:
            import traceback; traceback.print_exc()
            st.error(f"Something went wrong: {exc}")
