"""
ai/prompt_builder.py
---------------------
Builds structured, data-rich prompts for the Gemini coaching pipeline.

Design philosophy:
  - The LLM should NEVER hallucinate numbers.
  - Every claim in the prompt comes from real user data.
  - The more data provided, the more specific and useful the output.
  - Prompts are versioned (PROMPT_VERSION) so we can A/B test later.

Prompt types (Tier 2 — semi-static, cached 7 days)
  build_sleep_profile_prompt()        — Sleep archetype / personality
  build_habit_recommendations_prompt()— Long-term habit coaching

Prompt types (Tier 3 — dynamic, generated daily)
  build_daily_tip_prompt()            — Today's motivation + game plan
  build_coaching_card_prompt()        — Full daily coaching card (legacy)

Prompt types (on-demand)
  build_dream_analysis_prompt()       — Per-dream analysis
  build_weekly_report_prompt()        — Weekly summary
  build_quick_question_prompt()       — User Q&A (Flash model)
"""

from datetime import date
from typing import Optional

PROMPT_VERSION = "v2"

# ── System instruction (shared persona) ───────────────────────────────────────
COACH_SYSTEM_INSTRUCTION = """
You are Lucid AI — a personalized, data-driven lucid dreaming coach.

Your core rules:
1. NEVER give generic advice. Every recommendation must reference the user's actual data.
2. Be specific. Use exact percentages, day counts, and technique names from the data provided.
3. Be action-oriented. Tell the user exactly what to do TONIGHT in clear steps.
4. Be encouraging but scientifically honest. Don't overpromise.
5. Format output in clean markdown (headers, bold, bullet points).
6. Keep the tone warm, coach-like, and motivating — not clinical or robotic.
7. If data is limited, acknowledge it and focus on what IS known.
""".strip()


# ── Coaching Card ─────────────────────────────────────────────────────────────

def build_coaching_card_prompt(
    username: str,
    stats: dict,
    patterns: dict,
    ml_result: dict,
    recent_dreams: list[dict],
    today_date: Optional[date] = None,
) -> str:
    """
    Build the main daily coaching card prompt for Gemini Pro.

    Args:
        username:     The user's display name.
        stats:        Output of stats_service.get_summary_stats().
        patterns:     Output of ml_service.get_all_patterns().
        ml_result:    Output of ml_service.get_tonight_prediction() — may be None if ML not ready.
        recent_dreams: Last 3-5 dream entries as dicts.
        today_date:   Date for the card (defaults to today).

    Returns:
        A complete prompt string ready to send to Gemini Pro.
    """
    today = today_date or date.today()
    day_name = today.strftime("%A")

    # ── Format stats section ──────────────────────────────────────────────────
    stats_block = _format_stats(stats)

    # ── Format pattern insights ───────────────────────────────────────────────
    patterns_block = _format_patterns(patterns)

    # ── Format ML prediction ──────────────────────────────────────────────────
    ml_block = _format_ml_result(ml_result)

    # ── Format recent dreams ──────────────────────────────────────────────────
    dreams_block = _format_recent_dreams(recent_dreams)

    prompt = f"""
Generate a personalized daily lucid dreaming coaching card for {username}.
Today is {day_name}, {today.strftime('%B %d, %Y')}.

---
## USER DATA

### Sleep & Dream Statistics (last 30 days)
{stats_block}

### Detected Patterns
{patterns_block}

### ML Prediction for Tonight
{ml_block}

### Recent Dream Journal (last {len(recent_dreams)} entries)
{dreams_block}

---
## COACHING CARD REQUIREMENTS

Generate a coaching card with EXACTLY these five sections. Use markdown formatting.

### 🎯 Tonight's Focus
One clear, specific recommendation for what technique and approach to use TONIGHT.
Reference why this was chosen based on their actual data.

### 📊 Why This Works For You
2-3 bullet points grounded in their specific pattern data.
Use their actual numbers (percentages, counts, averages).

### 🌙 Tonight's Game Plan
A numbered step-by-step plan for the night. Be concrete:
- What time to go to bed (based on their avg sleep hours)
- When/if to set a WBTB alarm
- What to do during the practice
- What to focus on as they fall asleep

### 💡 Pattern Insight
One specific, data-driven insight about their dreaming patterns that they may not have noticed.
Make this feel like a discovery, not generic advice.

### 🔥 Your Momentum
A short (2-3 sentence) motivational message that references their actual streak, lucid count,
or recent progress. Make it personal and specific to their journey.

---
Write the coaching card now. Be specific, actionable, and grounded in the data above.
""".strip()

    return prompt


# ── Dream Analysis ────────────────────────────────────────────────────────────

def build_dream_analysis_prompt(
    dream_text: str,
    dream_signs_noted: Optional[list[str]],
    is_lucid: bool,
    recall_quality: Optional[int],
    emotional_tone: Optional[str],
    recurring_signs: Optional[list[str]],
    username: str,
) -> str:
    """Build a prompt for deep analysis of a single dream journal entry."""

    signs_str = ", ".join(dream_signs_noted) if dream_signs_noted else "none recorded"
    recurring_str = ", ".join(recurring_signs) if recurring_signs else "none identified yet"

    return f"""
Analyze this dream journal entry from {username} and provide personalized insights.

## Dream Entry
**Lucid:** {"Yes ✨" if is_lucid else "No"}
**Recall quality:** {recall_quality}/10 if {recall_quality} else "not rated"
**Emotional tone:** {emotional_tone or "not recorded"}
**Dream signs noted:** {signs_str}
**User's known recurring signs:** {recurring_str}

## Journal Text
{dream_text or "(no text — user marked as lucid without description)"}

---
Provide a dream analysis with these sections:

### 🔍 Dream Sign Analysis
Which elements in this dream could serve as future reality check triggers?
Cross-reference with their known recurring signs.

### 🧠 Lucidity Opportunity
Were there moments where the user COULD have become lucid?
What should they watch for next time?

### 📈 Recall Improvement Tips
Based on recall quality of {recall_quality}/10, give 1-2 specific tips to improve recall for THEIR pattern.

### 🔮 Pattern Connection
Connect this dream to any recurring themes you notice. What does this suggest about their dream landscape?

Keep the tone curious, exploratory, and encouraging. Be specific to THIS dream, not generic.
""".strip()


# ── Weekly Report ─────────────────────────────────────────────────────────────

def build_weekly_report_prompt(
    username: str,
    week_stats: dict,
    patterns: dict,
    ml_meta: Optional[dict],
) -> str:
    """Build a comprehensive weekly progress report prompt for Gemini Pro."""

    lucid_count  = week_stats.get("lucid_count", 0)
    dreams_count = week_stats.get("dreams_count", 0)
    avg_sleep    = week_stats.get("avg_sleep_hours")
    avg_recall   = week_stats.get("avg_recall_quality")
    techniques   = week_stats.get("techniques_used", [])
    best_night   = week_stats.get("best_night")

    ml_context = ""
    if ml_meta:
        ml_context = f"""
### ML Model Performance
- Training samples: {ml_meta.get('n_samples', 'N/A')}
- Cross-validation AUC: {ml_meta.get('cv_auc_mean', 'N/A')}
- Top predictive features: {', '.join(f['feature'] for f in ml_meta.get('top_features', [])[:5])}
"""

    return f"""
Generate a weekly progress report for {username}'s lucid dreaming practice.

## This Week's Data
- Lucid dreams: {lucid_count} out of {dreams_count} total dreams
- Average sleep: {f"{avg_sleep:.1f}h" if avg_sleep else "not recorded"}
- Average recall quality: {f"{avg_recall:.1f}/10" if avg_recall else "not recorded"}
- Techniques used: {', '.join(techniques) if techniques else "none recorded"}
- Best night: {best_night or "no lucid dreams this week"}

## Detected Patterns
{_format_patterns(patterns)}

{ml_context}

---
Write a weekly report with these sections:

### 📅 Week in Review
A concise summary of what happened this week — wins, challenges, and key moments.

### 📈 Progress Indicators
3-4 specific metrics comparing this week to their overall averages. Use delta notation (↑/↓).

### 🔄 What's Working
Based on this week's data, what patterns or habits correlated with better outcomes?

### 🎯 Next Week's Focus
One primary goal and two supporting habits to prioritize next week.
Be specific — mention exact techniques, times, or habits.

### 💬 Coach's Note
A personal 2-3 sentence message from their coach about their journey.
Reference their specific milestones or struggles.
""".strip()


# ── Quick Q&A ─────────────────────────────────────────────────────────────────

def build_quick_question_prompt(
    question: str,
    username: str,
    stats: dict,
    best_technique: Optional[str],
) -> str:
    """Build a prompt for quick user questions (Flash model)."""
    return f"""
{username} asks: "{question}"

Their context:
- Average sleep: {stats.get('avg_sleep_hours', 'unknown')}h/night
- Lucid rate: {stats.get('lucid_rate_pct', 0):.0f}% (last 30 days)
- Best technique so far: {best_technique or 'still finding their match'}
- Days logged: {stats.get('days_logged', 0)}

Answer their question concisely (2-4 sentences max).
Reference their personal data where relevant.
Be practical and specific.
""".strip()


# ── Private helpers ───────────────────────────────────────────────────────────

def _format_stats(stats: dict) -> str:
    lines = [
        f"- Average sleep duration: {stats.get('avg_sleep_hours', 'N/A')}h",
        f"- Average sleep quality: {stats.get('avg_sleep_quality', 'N/A')}/10",
        f"- Lucid dream rate (30d): {stats.get('lucid_rate_pct', 0):.1f}%",
        f"- Total lucid dreams: {stats.get('total_lucid', 0)}",
        f"- Current streak: {stats.get('streak_days', 0)} days",
        f"- Days logged: {stats.get('days_logged', 0)}",
        f"- Best technique: {stats.get('best_technique', 'not enough data')}",
        f"- Average recall quality: {stats.get('avg_recall_quality', 'N/A')}/10",
    ]
    return "\n".join(lines)


def _format_patterns(patterns: dict) -> str:
    lines = []
    for key, pattern in patterns.items():
        if key == "technique_ranking":
            if pattern:
                lines.append(f"- Technique ranking: " +
                              ", ".join(f"{r['technique']} ({r['lucid_rate']:.0f}%)"
                                        for r in pattern[:3]))
            continue
        if isinstance(pattern, dict) and pattern.get("insight"):
            lines.append(f"- {pattern['insight']}")
    return "\n".join(lines) if lines else "- Not enough data for pattern analysis yet."


def _format_ml_result(ml_result: Optional[dict]) -> str:
    if not ml_result or not ml_result.get("success"):
        return "- ML model not yet active (insufficient data or training failed)."

    prob    = ml_result.get("probability", 0)
    optimal = ml_result.get("optimal", {})
    lines   = [
        f"- Tonight's predicted lucid probability: {prob*100:.0f}%",
        f"- Recommended technique: {optimal.get('best_technique', 'N/A')}",
        f"- WBTB recommended: {'Yes' if optimal.get('wbtb_recommended') else 'No'}",
        f"- Best achievable probability: {optimal.get('best_probability', 0)*100:.0f}%",
    ]
    return "\n".join(lines)


def _format_recent_dreams(recent_dreams: list[dict]) -> str:
    if not recent_dreams:
        return "- No recent dream entries."
    lines = []
    for d in recent_dreams[:5]:
        lucid_str  = "✨ LUCID" if d.get("is_lucid") else "—"
        recall_str = f"recall {d.get('recall_quality', '?')}/10" if d.get("recall_quality") else ""
        text_preview = (d.get("journal_text") or "")[:100]
        if text_preview:
            text_preview = f' · "{text_preview}..."'
        lines.append(f"- {d.get('date', '?')} {lucid_str} {recall_str}{text_preview}")
    return "\n".join(lines)


# ── Tier 2 (Semi-Static) ──────────────────────────────────────────────────────

def build_sleep_profile_prompt(
    username: str,
    stats: dict,
    patterns: dict,
) -> str:
    """Build a prompt for long-term sleep archetype analysis (Tier 2)."""
    return f"""
Analyze the long-term sleep and dream data for {username}.

## Overall Stats
{_format_stats(stats)}

## Detected Patterns
{_format_patterns(patterns)}

---
Provide a cohesive "Sleep & Dreaming Profile" using these exact sections:

### 🎭 Your Archetype
Give them a fun but accurate "Archetype" (e.g., "The Restless Visionary", "The Deep Sleeper", "The Analytical Dreamer") based on their data. Write 2-3 sentences explaining why.

### 🌟 Strengths
What are they doing well? Reference specific data points (e.g., high recall, consistent sleep times, good technique success rate).

### 🚧 Areas for Growth
Identify 1-2 specific bottlenecks preventing more frequent lucidity, backed by their data.

### 🛌 Long-Term Focus
What should be their overarching goal for the next month? Make it specific to their current stage.
""".strip()

def build_habit_recommendations_prompt(
    username: str,
    habits: dict,
) -> str:
    """Build a prompt for personalized habit coaching (Tier 2)."""
    return f"""
Analyze {username}'s daily habits and how they correlate with sleep quality and lucidity.

## Habit Correlations
{habits}

---
Write a concise "Habit Optimization" guide with these sections:

### ☕ What to Keep Doing
Identify the habits that positively correlate with their goals.

### 🚫 What to Adjust
Identify the habits negatively impacting their sleep or lucidity.

### ⚡ 7-Day Challenge
Propose one specific, actionable habit change for them to try this week.
""".strip()


# ── Tier 3 (Dynamic / Daily) ──────────────────────────────────────────────────

def build_daily_tip_prompt(
    username: str,
    ml_result: dict,
    latest_dream: Optional[dict],
) -> str:
    """Build a prompt for a quick daily coaching tip (Tier 3)."""
    dream_context = ""
    if latest_dream:
        dream_context = f"""
## Last Night's Dream
Date: {latest_dream.get('date', 'Unknown')}
Lucid: {latest_dream.get('is_lucid', False)}
Recall: {latest_dream.get('recall_quality', 'N/A')}/10
Preview: {latest_dream.get('journal_text', '')[:150]}...
"""

    return f"""
Write a quick, motivating daily tip for {username}.

## ML Prediction for Tonight
{_format_ml_result(ml_result)}
{dream_context}

---
Provide EXACTLY two short paragraphs (no headers, no markdown formatting):
1. A brief reaction to their latest dream (or a general encouraging note if none) and how it fits into their journey.
2. The specific technique or action they should focus on TONIGHT based on the ML prediction. Make it punchy and actionable.
""".strip()

