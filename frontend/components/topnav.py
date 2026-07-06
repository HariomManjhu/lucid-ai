"""
frontend/components/topnav.py
------------------------------
Horizontal sticky top navigation bar rendered on every protected page.

Usage:
    from frontend.components.topnav import render_topnav
    render_topnav(active_page="Dashboard")
"""

import streamlit as st
from auth.session_store import clear_auth_token


_LOG_PAGES     = {"log sleep", "past days"}
_ANALYZE_PAGES = {"analytics", "coaching card"}
_HISTORY_PAGES = {"dream journal", "import data"}


def _a(page: str, target: str) -> str:
    return "active" if page.lower() == target.lower() else ""

def _g(page: str, group: set) -> str:
    return "active" if page.lower() in group else ""


def handle_logout_if_needed():
    if st.query_params.get("action") == "logout":
        del st.query_params["action"]
        clear_auth_token()
        for key in list(st.session_state.keys()):
            if "auth_cookie" not in key:
                try:
                    del st.session_state[key]
                except:
                    pass

def render_topnav(active_page: str = "") -> None:
    # Logout is handled early in app.py or middleware, but we'll also check here just in case.
    handle_logout_if_needed()

    username = st.session_state.get("username", "Profile")
    display  = (username[:11] + "…") if len(username) > 11 else username

    ah = _a(active_page, "home")
    ad = _a(active_page, "dashboard")
    al = _g(active_page, _LOG_PAGES)
    an = _g(active_page, _ANALYZE_PAGES)
    ai = _g(active_page, _HISTORY_PAGES)
    ap = _a(active_page, "profile")

    # IMPORTANT: NO leading whitespace on any line — Markdown treats 4-space
    # indented lines as code blocks, which is what was showing raw HTML.
    js = f"""<script>
try {{
    var script = window.parent.document.createElement('script');
    script.innerHTML = `
        if (!window.lucidThemeInitialized) {{
            window.lucidThemeInitialized = true;
            window.document.body.addEventListener('click', function(e) {{
                var btn = e.target.closest('#lucid-theme-btn');
                if (btn) {{
                    var doc = window.document.documentElement;
                    var cur = doc.getAttribute('data-theme') || 'dark';
                    var next = cur === 'dark' ? 'light' : 'dark';
                    doc.setAttribute('data-theme', next);
                    try {{ window.localStorage.setItem('lucidai_theme', next); }} catch(err) {{}}
                    var icon = btn.querySelector('#lucid-theme-icon');
                    if (next === 'light') {{
                        btn.innerHTML = '<span id="lucid-theme-icon">&#9788;</span> Light';
                    }} else {{
                        btn.innerHTML = '<span id="lucid-theme-icon">&#9790;</span> Dark';
                    }}
                }}
            }});
        }}
        setTimeout(() => {{
            var t = 'dark';
            try {{ t = window.localStorage.getItem('lucidai_theme') || 'dark'; }} catch(err) {{}}
            window.document.documentElement.setAttribute('data-theme', t);
            var b = window.document.getElementById('lucid-theme-btn');
            if (b) {{
                if (t === 'light') {{
                    b.innerHTML = '<span id="lucid-theme-icon">&#9788;</span> Light';
                }} else {{
                    b.innerHTML = '<span id="lucid-theme-icon">&#9790;</span> Dark';
                }}
            }}
        }}, 50);
    `;
    window.parent.document.head.appendChild(script);
}} catch(e) {{
    console.error("Lucid AI Theme Injection Error:", e);
}}
</script>"""

    # ── Render right side based on auth ──────────────────────────────────────
    is_logged_in = st.session_state.get("is_logged_in", False)
    if is_logged_in:
        right_side = f"""<a href="/Profile" target="_self" class="lucid-action-btn lucid-btn-profile {ap}" title="Your Profile">{display}</a>
<a href="/?action=logout" target="_self" class="lucid-action-btn lucid-btn-logout" title="Log out">Logout</a>"""
    else:
        right_side = f"""<a href="/#get-started" target="_self" class="lucid-action-btn lucid-btn-profile" title="Log In or Create Account">Log In</a>"""

    nav = f"""<nav class="lucid-topnav" id="lucid-topnav">
<a href="/" target="_self" class="lucid-brand" title="Home">
<span class="lucid-brand-icon">✦</span>
<span class="lucid-brand-text">Lucid AI</span>
</a>
<div class="lucid-nav-center">
<a href="/" target="_self" class="lucid-pill {ah}">Home</a>
<a href="/Dashboard" target="_self" class="lucid-pill {ad}">Dashboard</a>
<div class="lucid-drop-wrap">
<button class="lucid-pill lucid-drop-btn {al}">Log ▾</button>
<div class="lucid-drop-menu">
<a href="/Log_Sleep" target="_self" class="lucid-drop-item">Today's Log</a>
<a href="/Past_Days" target="_self" class="lucid-drop-item">Past Days</a>
</div>
</div>
<div class="lucid-drop-wrap">
<button class="lucid-pill lucid-drop-btn {an}">Analyze ▾</button>
<div class="lucid-drop-menu">
<a href="/Analytics" target="_self" class="lucid-drop-item">Analytics</a>
<a href="/Coaching_Card" target="_self" class="lucid-drop-item">Coaching Card</a>
</div>
</div>
<div class="lucid-drop-wrap">
<button class="lucid-pill lucid-drop-btn {ai}">History ▾</button>
<div class="lucid-drop-menu">
<a href="/Dream_Journal" target="_self" class="lucid-drop-item">Dream Journal</a>
<a href="/Import_Data" target="_self" class="lucid-drop-item">Import Data</a>
</div>
</div>
</div>
<div class="lucid-nav-right">
{right_side}
<button class="lucid-theme-btn" id="lucid-theme-btn" title="Toggle dark/light"><span id="lucid-theme-icon">&#9790;</span> Dark</button>
</div>
</nav>
"""

    # Render navbar with JS hack
    st.markdown(nav, unsafe_allow_html=True)
    import streamlit.components.v1 as components
    components.html(js, height=0, width=0)
