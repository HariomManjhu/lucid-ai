"""
frontend/pages/8_Past_Days.py
------------------------------
Log sleep & dreams for a past date.

Identical form to Today's Log (2_Log_Sleep.py) but with a freely-editable
date picker so the user can fill in data they forgot to log.

At the bottom there is an "or import" shortcut linking to the CSV importer.
"""

import streamlit as st
import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from datetime import date, datetime, time, timezone, timedelta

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
st.set_page_config(page_title="Past Days · Lucid AI", layout="wide")

css_path = os.path.join(os.path.dirname(__file__), "..", "..", "assets", "style.css")
if os.path.exists(css_path):
    with open(css_path) as f:
        st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

user_id = require_auth()
render_topnav(active_page="Past Days")

# ── Header ────────────────────────────────────────────────────────────────────
st.markdown(
    """
    <div class="page-header">
        <div>
            <h1 class="page-title">Log a Past Night</h1>
            <p class="page-subtitle">Fill in data you forgot to log. Pick any previous date and record your sleep & dreams.</p>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# ── Date selector — past days only ────────────────────────────────────────────
entry_date = st.date_input(
    "Which night are you logging?",
    value=date.today() - timedelta(days=1),
    max_value=date.today() - timedelta(days=1),  # yesterday or earlier
    min_value=date.today() - timedelta(days=365),
    key="past_log_date",
)

with get_db() as db:
    existing_entry = get_sleep_entry_for_date(db, user_id, entry_date)

if existing_entry:
    st.info(
        f"Sleep already logged for **{entry_date}**. "
        "Submitting again will skip the sleep entry but add new dreams."
    )

st.markdown("<div class='section-gap'></div>", unsafe_allow_html=True)

# ── Technique descriptions ────────────────────────────────────────────────────
TECHNIQUE_INFO = {
    "MILD":  {"icon":"","name":"MILD","diff":"Beginner","desc":"Set a clear intention before sleep. Repeat: 'Next time I dream, I will know I'm dreaming.'"},
    "WILD":  {"icon":"","name":"WILD","diff":"Advanced","desc":"Stay conscious as your body falls asleep. Observe hypnagogic imagery until you enter a dream."},
    "FILD":  {"icon":"","name":"FILD","diff":"Intermediate","desc":"After waking, make tiny finger movements alternately. Do a reality check after 20–30 seconds."},
    "SSILD": {"icon":"","name":"SSILD","diff":"Beginner","desc":"Cycle through sight, sound, and touch senses for 20 seconds each, 4–6 times."},
    "WBTB":  {"icon":"","name":"WBTB","diff":"Beginner","desc":"Wake after 5-6 hours of sleep, stay up 20-60 min, then go back to sleep."},
    "DILD":  {"icon":"","name":"DILD","diff":"Natural","desc":"Become lucid spontaneously via a dream sign or your daytime reality check habit."},
    "DEILD": {"icon":"","name":"DEILD","diff":"Intermediate","desc":"Don't move when you wake from a dream — re-enter it consciously."},
    "NONE":  {"icon":"","name":"No technique","diff":"","desc":"Just sleeping naturally. Your baseline data still trains the model."},
}
COMMON_SIGNS = ["school","flying","falling","being chased","water","house","family member","car","work","animals","teeth","exam","childhood home","stranger","darkness"]

# ═════════════════════════════════════════════════════════════════════════════
# SLEEP SECTION
# ═════════════════════════════════════════════════════════════════════════════
st.markdown('<div class="log-section-header"><span>Sleep Session</span></div>', unsafe_allow_html=True)

col1, col2 = st.columns(2)
with col1:
    bedtime_input = st.time_input("Bedtime", value=time(23, 0), key="p_bedtime")
with col2:
    wake_time_input = st.time_input("Wake time", value=time(7, 0), key="p_wake_time")

sleep_quality = st.select_slider("Sleep quality", options=list(range(1, 11)), value=5,
    format_func=lambda x: f"{x}/10", key="p_sleep_quality")

col3, col4 = st.columns(2)
with col3:
    wbtb_used = st.checkbox("Used WBTB tonight", key="p_wbtb_used")
    wbtb_mins = st.number_input("WBTB duration (mins)", min_value=5, max_value=180, value=30, step=5, key="p_wbtb_mins") if wbtb_used else 0
with col4:
    nap_taken = st.checkbox("Took a nap that day", key="p_nap_taken")
    nap_mins = st.number_input("Nap duration (mins)", min_value=5, max_value=480, value=20, step=5, key="p_nap_mins") if nap_taken else 0

st.markdown("<div class='section-gap'></div>", unsafe_allow_html=True)

# ═════════════════════════════════════════════════════════════════════════════
# TECHNIQUE SECTION
# ═════════════════════════════════════════════════════════════════════════════
st.markdown('<div class="log-section-header"><span>Induction Technique</span></div>', unsafe_allow_html=True)

technique_options = [t.value for t in Technique]
technique_chosen = st.selectbox("Which technique did you use?", options=technique_options,
    index=technique_options.index("MILD"),
    format_func=lambda x: f"{x}", key="p_technique")

info = TECHNIQUE_INFO[technique_chosen]
with st.expander(f"What is {technique_chosen}?", expanded=False):
    st.markdown(f"**{info['name']}** — {info['diff']}\n\n{info['desc']}")

if technique_chosen != "NONE":
    col5, col6 = st.columns(2)
    with col5:
        technique_quality = st.select_slider("Execution quality", options=list(range(1, 11)), value=5,
            format_func=lambda x: f"{x}/10", key="p_tech_quality")
    with col6:
        technique_duration = st.number_input("Practice duration (mins)", min_value=0, max_value=240, value=20, step=5, key="p_tech_duration")
    technique_notes = st.text_area("Notes (optional)", max_chars=500, key="p_tech_notes", height=70)
else:
    technique_quality = technique_duration = None
    technique_notes = ""

st.markdown("<div class='section-gap'></div>", unsafe_allow_html=True)

# ═════════════════════════════════════════════════════════════════════════════
# HABITS
# ═════════════════════════════════════════════════════════════════════════════
with st.expander("Daily Habits & Reality Checks", expanded=False):
    col7, col8 = st.columns(2)
    with col7:
        caffeine = st.selectbox("Caffeine that day", options=[c.value for c in CaffeineLevel],
            format_func=lambda x:{"none":"None","low":"Low","medium":"Medium","high":"High"}[x], key="p_caffeine")
        alcohol  = st.checkbox("Consumed alcohol?", key="p_alcohol")
        exercise = st.checkbox("Exercised?", key="p_exercise")
    with col8:
        stress_level = st.select_slider("Stress level", options=list(range(1, 11)), value=5,
            format_func=lambda x: f"{x}/10", key="p_stress")
        screen_time = st.number_input("Screen time before bed (mins)", min_value=0, max_value=300, value=30, step=10, key="p_screen")
    meditation = st.checkbox("Meditated?", key="p_meditation")
    meditation_mins = st.number_input("Meditation duration (mins)", min_value=0, max_value=480, value=10, step=5, key="p_med_mins") if meditation else 0
    st.divider()
    col9, col10 = st.columns(2)
    with col9:
        rc_count = st.number_input("Reality checks done", min_value=0, max_value=50, value=0, step=1, key="p_rc_count")
    with col10:
        rc_method = st.selectbox("RC method", options=[r.value for r in RealityCheckMethod],
            format_func=lambda x:{"hand":"Hand","nose":"Nose","text":"Text","mirror":"Mirror","clock":"Clock","custom":"Custom"}.get(x,x),
            key="p_rc_method", disabled=(rc_count==0))

st.markdown("<div class='section-gap'></div>", unsafe_allow_html=True)

# ═════════════════════════════════════════════════════════════════════════════
# DREAM RECALLS
# ═════════════════════════════════════════════════════════════════════════════
st.markdown('<div class="log-section-header"><span>Dream Recalls</span></div>', unsafe_allow_html=True)
st.caption("How many dreams did you recall from that night?")

num_dreams = st.number_input("Number of dreams recalled", min_value=0, max_value=10, value=1, step=1, key="p_num_dreams")

dream_data = []
for i in range(num_dreams):
    st.markdown(f'<div class="dream-block-header"><span class="dream-number">Dream {i+1}</span></div>', unsafe_allow_html=True)

    with st.expander("Prompts to help recall more...", expanded=False):
        st.markdown("- *Where were you?*\n- *Who else was there?*\n- *What were you doing?*\n- *Any strange or impossible moments?*\n- *Colours, sounds, textures?*\n- *Any memorable dialogue?*\n- *What emotion did you wake with?*")

    journal_text = st.text_area("Describe the dream:", placeholder="Every detail counts — places, people, feelings, colours...", height=200, max_chars=10_000, key=f"p_jtext_{i}", label_visibility="collapsed")
    st.caption(f"{len(journal_text)}/10,000 chars")

    st.markdown(f'<div class="dream-subsection">Lucidity</div>', unsafe_allow_html=True)
    is_lucid = st.checkbox("I became lucid in this dream", key=f"p_lucid_{i}")
    if is_lucid:
        ca, cb, cc = st.columns(3)
        with ca: lucid_duration = st.number_input("Lucid duration (mins)", min_value=0, max_value=480, value=5, key=f"p_ldur_{i}")
        with cb: lucid_control  = st.select_slider("Control", options=list(range(1, 11)), value=5,
            format_func=lambda x: f"{x}/10", key=f"p_lctl_{i}")
        with cc: st.markdown("<br>", unsafe_allow_html=True); st.success("Lucid!")
    else:
        lucid_duration = lucid_control = None

    st.markdown(f'<div class="dream-subsection">Recall & Mood</div>', unsafe_allow_html=True)
    cd, ce = st.columns(2)
    with cd: recall_quality = st.select_slider("Recall quality", options=list(range(1, 11)), value=5,
        format_func=lambda x: f"{x}/10", key=f"p_recall_{i}")
    with ce: emotional_tone = st.selectbox("Emotional tone", options=[e.value for e in EmotionalTone],
        format_func=lambda x:{"positive":"Positive","neutral":"Neutral","anxious":"Anxious","fearful":"Fearful","exciting":"Exciting","sad":"Sad","mixed":"Mixed"}.get(x,x), key=f"p_tone_{i}")

    st.markdown(f'<div class="dream-subsection">Dream Signs</div>', unsafe_allow_html=True)
    sel_signs = st.multiselect("Known signs:", options=COMMON_SIGNS, key=f"p_signs_{i}")
    cust_raw  = st.text_input("Custom signs (comma-separated):", key=f"p_custom_{i}")
    all_signs = list(set(sel_signs + [s.strip() for s in cust_raw.split(",") if s.strip()]))
    if all_signs: st.caption(f"Logged: {', '.join(f'**{s}**' for s in all_signs)}")

    dream_data.append({"journal_text":journal_text.strip(),"is_lucid":is_lucid,"lucid_duration":lucid_duration,"lucid_control":lucid_control,"recall_quality":recall_quality,"emotional_tone":emotional_tone,"all_signs":all_signs})
    if i < num_dreams - 1: st.markdown('<div class="dream-separator"></div>', unsafe_allow_html=True)

st.markdown("<div class='section-gap'></div>", unsafe_allow_html=True)

# ═════════════════════════════════════════════════════════════════════════════
# SUBMIT
# ═════════════════════════════════════════════════════════════════════════════
col_sub, col_tip = st.columns([1, 2])
with col_sub:
    submitted = st.button("Save Past Night Log", use_container_width=True, type="primary", key="p_submit")
with col_tip:
    st.markdown("<div class='submit-tip'>All sleep, technique, habits & dreams saved together.</div>", unsafe_allow_html=True)

if submitted:
    bedtime_dt = datetime.combine(entry_date if bedtime_input >= time(12,0) else entry_date + timedelta(days=1), bedtime_input).replace(tzinfo=timezone.utc)
    wake_dt    = datetime.combine(entry_date + timedelta(days=1), wake_time_input).replace(tzinfo=timezone.utc)

    sleep_schema = SleepEntryCreate(entry_date=entry_date, bedtime=bedtime_dt, wake_time=wake_dt,
        sleep_quality=sleep_quality, wbtb_used=wbtb_used, wbtb_duration_mins=wbtb_mins if wbtb_used else None,
        nap_taken=nap_taken, nap_duration_mins=nap_mins if nap_taken else None)
    technique_schema = TechniqueLogCreate(technique_name=technique_chosen,
        execution_quality=technique_quality if technique_chosen!="NONE" else None,
        duration_mins=technique_duration if technique_chosen!="NONE" else None,
        notes=technique_notes.strip() or None)
    habit_schema = HabitLogCreate(entry_date=entry_date, caffeine_intake=caffeine,
        alcohol_consumed=alcohol, exercise_done=exercise, screen_time_before_bed_mins=screen_time,
        stress_level=stress_level, meditation_done=meditation, meditation_duration_mins=meditation_mins if meditation else None)
    rc_schema = RealityCheckLogCreate(entry_date=entry_date, checks_performed=rc_count, method_used=rc_method if rc_count>0 else None)
    valid_dreams = [d for d in dream_data if d["journal_text"] or d["is_lucid"]]

    with st.spinner("Saving past night log..."):
        try:
            with get_db() as db:
                sleep_entry = None
                if not existing_entry:
                    sleep_entry = create_sleep_entry(db, user_id, sleep_schema)
                    technique_schema.sleep_entry_id = sleep_entry.id
                    increment_streak(db, user_id)
                else:
                    sleep_entry = existing_entry
                if technique_chosen != "NONE": create_technique_log(db, user_id, technique_schema)
                upsert_habit_log(db, user_id, habit_schema)
                if rc_count > 0: upsert_reality_check_log(db, user_id, rc_schema)
                lucid_count = 0
                for d in valid_dreams:
                    create_dream_entry(db, user_id, DreamEntryCreate(
                        entry_date=entry_date, sleep_entry_id=sleep_entry.id if sleep_entry else None,
                        journal_text=d["journal_text"] or None, is_lucid=d["is_lucid"],
                        lucid_duration_mins=d["lucid_duration"], lucid_control_level=d["lucid_control"],
                        recall_quality=d["recall_quality"], emotional_tone=d["emotional_tone"],
                        dream_signs_noted=d["all_signs"] if d["all_signs"] else None))
                    if d["is_lucid"]: lucid_count += 1
            parts = [f"Sleep logged for {entry_date}"]
            if valid_dreams: parts.append(f"{len(valid_dreams)} dream(s)" + (f" — {lucid_count} lucid!" if lucid_count else ""))
            st.success(" · ".join(parts))
        except DuplicateEntryError as exc:
            st.warning(str(exc))
        except Exception as exc:
            import traceback; traceback.print_exc()
            st.error(f"Something went wrong: {exc}")

# ── Import shortcut ───────────────────────────────────────────────────────────
st.divider()
st.markdown(
    """
    <div style="text-align:center; padding:1rem 0;">
        <p style="color:var(--text-muted); font-size:0.9rem; margin-bottom:0.8rem;">
            Have a lot of past data? Use the bulk importer instead.
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)
st.page_link("pages/7_Import_Data.py", label="Import from CSV / bulk data →")
