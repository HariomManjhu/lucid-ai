"""
frontend/pages/7_Import_Data.py
---------------------------------
Post-onboarding bulk import page.

Three tabs:
  1. CSV Upload   — upload a filled CSV template
  2. Import History — view past import sessions
"""

import streamlit as st
import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

import io
import pandas as pd

from auth.middleware import require_auth
from database.connection import get_db
from services.import_service import import_from_csv
from services.entry_service import count_entries
from models.import_session import ImportSession
from utilities.csv_validator import generate_csv_template, validate_csv
from frontend.components.topnav import render_topnav
from config.settings import settings

# ── Page config ────────────────────────────────────────────────────────────────
st.set_page_config(page_title="Import Data · Lucid AI", layout="wide")

css_path = os.path.join(os.path.dirname(__file__), "..", "..", "assets", "style.css")
if os.path.exists(css_path):
    with open(css_path) as f:
        st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

user_id = require_auth()
render_topnav(active_page="Import Data")

st.title("Import Historical Data")
st.caption("Bulk-import past sleep and dream data to unlock AI coaching faster.")
st.divider()

tab_csv, tab_history = st.tabs(["Upload CSV", "Import History"])


# ══════════════════════════════════════════════════════════════════════════════
# Tab 1 — CSV Upload
# ══════════════════════════════════════════════════════════════════════════════
with tab_csv:

    # ── Template download ─────────────────────────────────────────────────────
    with st.expander("Download CSV Template", expanded=True):
        st.markdown(
            "Download this template, fill it in (Excel, Google Sheets, or any text editor), "
            "then upload it below."
        )

        col_req, col_opt = st.columns(2)
        with col_req:
            st.markdown("**Required columns:**")
            for col in ["date", "sleep_hours", "technique", "was_lucid", "recall_quality"]:
                st.markdown(f"- `{col}`")
        with col_opt:
            st.markdown("**Optional columns:**")
            for col in ["bedtime", "wake_time", "sleep_quality", "wbtb_used", "stress_level", "notes"]:
                st.markdown(f"- `{col}`")

        template_csv = generate_csv_template()
        st.download_button(
            label="Download Template (.csv)",
            data=template_csv,
            file_name="lucid_ai_import_template.csv",
            mime="text/csv",
            use_container_width=False,
        )

    st.divider()

    # ── File uploader ─────────────────────────────────────────────────────────
    st.markdown("### Upload Your Data")
    uploaded_file = st.file_uploader(
        "Choose a CSV file",
        type=["csv"],
        key="csv_uploader",
        help="Max file size: 5MB. Use the template above for the correct format.",
    )

    if uploaded_file is not None:
        try:
            raw_df = pd.read_csv(uploaded_file)
        except Exception as exc:
            st.error(f"Could not read file: {exc}")
            raw_df = None

        if raw_df is not None:
            st.success(f"File loaded — **{len(raw_df)} rows** detected.")

            # ── Preview ───────────────────────────────────────────────────────
            with st.expander("Preview first 5 rows"):
                st.dataframe(raw_df.head(), use_container_width=True, hide_index=True)

            # ── Validate ──────────────────────────────────────────────────────
            if st.button("Validate File", key="btn_validate"):
                with st.spinner("Validating..."):
                    valid_df, errors = validate_csv(raw_df)

                hard_errors = {
                    k: v for k, v in errors.items()
                    if any(not e.startswith("⚠️") for e in v)
                }
                warnings = {
                    k: v for k, v in errors.items()
                    if all(e.startswith("⚠️") for e in v)
                }

                col_v1, col_v2, col_v3 = st.columns(3)
                col_v1.metric("Rows to import",   len(valid_df))
                col_v2.metric("⚠️ Warnings",       len(warnings))
                col_v3.metric("❌ Errors (skipped)", len(hard_errors))

                if hard_errors:
                    with st.expander(f"❌ {len(hard_errors)} rows with errors (will be skipped)"):
                        for date_key, msgs in hard_errors.items():
                            for msg in [m for m in msgs if not m.startswith("⚠️")]:
                                st.error(f"**{date_key}**: {msg}")

                if warnings:
                    with st.expander(f"⚠️ {len(warnings)} rows with warnings (will be imported)"):
                        for date_key, msgs in warnings.items():
                            for msg in msgs:
                                st.warning(f"**{date_key}**: {msg}")

                if not valid_df.empty:
                    st.session_state["validated_df"] = valid_df
                    st.session_state["validated_errors"] = errors
                    st.session_state["validated_submitted"] = len(raw_df)
                    st.success(f"✅ Ready to import **{len(valid_df)} rows**.")

            # ── Import button ─────────────────────────────────────────────────
            if st.session_state.get("validated_df") is not None:
                st.divider()
                if st.button(
                    f"⬆️ Import {len(st.session_state['validated_df'])} Rows",
                    type="primary",
                    key="btn_import",
                ):
                    with st.spinner("Importing..."):
                        try:
                            with get_db() as db:
                                audit, errors = import_from_csv(db, user_id, raw_df)

                            st.success(
                                f"Import complete! "
                                f"**{audit.rows_accepted}** rows imported, "
                                f"**{audit.rows_rejected}** skipped."
                            )

                            # ML gate feedback
                            with get_db() as db:
                                total = count_entries(db, user_id)
                            if total >= settings.ml_min_entries_for_training:
                                st.info("AI coaching is now active — check your Dashboard!")
                            else:
                                remaining = settings.ml_min_entries_for_training - total
                                st.info(f"{remaining} more days needed to unlock AI coaching.")

                            # Clear validated state
                            for k in ["validated_df", "validated_errors", "validated_submitted"]:
                                st.session_state.pop(k, None)

                        except Exception as exc:
                            st.error(f"Import failed: {exc}")


# ══════════════════════════════════════════════════════════════════════════════
# Tab 2 — Import History
# ══════════════════════════════════════════════════════════════════════════════
with tab_history:
    with get_db() as db:
        sessions = (
            db.query(ImportSession)
            .filter(ImportSession.user_id == user_id)
            .order_by(ImportSession.created_at.desc())
            .limit(20)
            .all()
        )

    if not sessions:
        st.info("No imports yet. Upload a CSV or use the Backfill Wizard to get started.")
    else:
        st.markdown(f"Showing last **{len(sessions)}** import sessions.")
        st.divider()

        for s in sessions:
            status_icon = {"completed": "✅", "failed": "❌", "pending": "⏳"}.get(s.status, "❓")
            with st.container():
                col_a, col_b, col_c, col_d = st.columns([2, 1, 1, 1])
                col_a.markdown(
                    f"**{s.created_at.strftime('%b %d, %Y %H:%M')}** · "
                    f"`{s.import_method.upper()}`"
                )
                col_b.markdown(f"✅ {s.rows_accepted} accepted")
                col_c.markdown(f"❌ {s.rows_rejected} rejected")
                col_d.markdown(f"{status_icon} {s.status.title()}")

                if s.date_range_start and s.date_range_end:
                    st.caption(
                        f"Date range: {s.date_range_start} → {s.date_range_end}"
                    )
                st.divider()
