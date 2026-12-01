"""TG Server 1.8 - 1.21 — official Eaglercraft community website (Streamlit).

Run with:  streamlit run app.py
"""

import base64
import hashlib
import hmac
import html
import json
import os
import re
import secrets
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from string import Template

import streamlit as st

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
# Only these accounts are admins: they can edit everything on the website.
ADMINS = ["TaranTHEPRO", "Shriram22", "Shriram222", "CHONGYUN"]
ADMINS_LOWER = {a.lower() for a in ADMINS}

# Player ranks for the Active Players tab, in display order.
RANKS = ["Owner", "Moderator", "VIP", "Default", "Banned", "Not Member"]
RANK_COLORS = {
    "Owner": "#d93025",
    "Moderator": "#1a73e8",
    "VIP": "#e37400",
    "Default": "#5f6368",
    "Banned": "#3c4043",
    "Not Member": "#9aa0a6",
}
# Website accounts whose player name has one of these ranks may add tabs.
MOD_RANKS = {"Owner", "Moderator"}

# ---------------------------------------------------------------------------
# Profile heads
# ---------------------------------------------------------------------------
# Heads users can pick ("" = the skin of the Minecraft account with their name).
# Mob heads are loaded from mc-heads.net; each one was checked to show the right mob.
HEAD_CHOICES = [
    ("", "My skin"),
    ("MHF_Creeper", "Creeper"), ("MHF_Zombie", "Zombie"), ("MHF_Skeleton", "Skeleton"),
    ("MHF_WSkeleton", "Wither Skeleton"), ("MHF_Enderman", "Enderman"), ("MHF_Spider", "Spider"),
    ("MHF_CaveSpider", "Cave Spider"), ("MHF_Slime", "Slime"), ("MHF_LavaSlime", "Magma Cube"),
    ("MHF_Ghast", "Ghast"), ("MHF_Witch", "Witch"), ("MHF_Villager", "Villager"),
    ("MHF_Evoker", "Evoker"), ("MHF_Vindicator", "Vindicator"), ("MHF_Golem", "Iron Golem"),
    ("MHF_PigZombie", "Zombie Pigman"), ("MHF_Piglin", "Piglin"), ("MHF_Husk", "Husk"),
    ("MHF_Drowned", "Drowned"), ("MHF_Guardian", "Guardian"), ("MHF_Cow", "Cow"),
    ("MHF_MushroomCow", "Mooshroom"), ("MHF_Chicken", "Chicken"), ("MHF_Sheep", "Sheep"),
    ("MHF_Squid", "Squid"), ("MHF_Wolf", "Wolf"), ("MHF_Fox", "Fox"),
    ("MHF_Bee", "Bee"), ("MHF_Panda", "Panda"), ("MHF_Parrot", "Parrot"),
]
HEAD_KEYS = {k for k, _ in HEAD_CHOICES}


def _admin_code() -> str:
    """Code required to register one of the admin usernames.

    It is never stored in this file. Set it in .streamlit/secrets.toml
    (ADMIN_SIGNUP_CODE = "...") or as an ADMIN_SIGNUP_CODE environment variable.
    If it isn't set, staff sign-up is disabled.
    """
    try:
        code = st.secrets["ADMIN_SIGNUP_CODE"]
    except Exception:
        code = os.environ.get("ADMIN_SIGNUP_CODE", "")
    return str(code).strip()


DB_PATH = Path(__file__).with_name("tg_server.db")

# Browser-tab icon: a 32x32 Creeper head PNG, built into the code so it never
# depends on another website loading.
CREEPER_ICON_PNG = (
    "iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAIAAAD8GO2jAAABUklEQVR42mNcenY+Awzk3SmAsy25jODsQJEYONuU2xTO3sy1CM7+8eEX"
    "nH3hyB04m4mBxmDoW8CoOVkNzjEzMoazH326C2frCunD2fdOPIazVbxF4eyvD37A2blitaNxQDxgkTMSgHMO9O+DsyVZpOBs1Xp1OPsl+0c4e13R"
    "bjhbiksSzuZq4RqNAxLigJWNHc75/4sRzj6x5jycrV+uAmd/kHqCyCubXsDZP63+wNlzPnWPxgEJcWDL7opI+5mItK/faQ5nd1S0IQqvvwg3Hb50"
    "AM5u3dUKZz9jejoaByTEgTSDBCLtPzgDZy9ZuBjOfrLxDVbNMZwRcLZHky2cHfE7bTQOSKkPBBThHDEuRHysX7GJoOaHqxFl0Y/033D2pDuTRuOA"
    "hDhY+nUWnCNtKw1ni1uJwNk1MxBtVul/iLohvyYPzr5z6TmiHeWoMBoHxAMALXxWZ55o4PoAAAAASUVORK5CYII="
)
CHAT_LIMIT = 200
CHAT_REFRESH_SECONDS = 2
PRESENCE_REFRESH_SECONDS = 10   # how often each open tab checks in
ONLINE_WINDOW_SECONDS = 30      # counted as online if seen within this time
MAX_MESSAGE_LEN = 500

# Every piece of site text and design. Admins can change all of it.
DEFAULT_SETTINGS = {
    # Header
    "site_title": "TG Server",
    "pill_text": "Eaglercraft · 1.8 – 1.21",
    "subtitle": "",
    # Server info box
    "info_heading": "Server Info",
    "server_ip": "",
    "platform": "Eaglercraft",
    "versions": "1.8 – 1.21",
    "discord": "",
    "show_info_box": "1",
    # Staff box
    "staff_heading": "Staff Team",
    "staff_list": "TaranTHEPRO",
    "show_staff_box": "1",
    # Misc text
    "empty_text": "Nothing here yet.",
    "chat_login_text": "Log in or create an account in the sidebar to join the chat.",
    "footer_text": "© 2026 TG Server · Eaglercraft 1.8 – 1.21",
    "disclaimer": "Not an official Minecraft product. Not approved by or associated with Mojang or Microsoft.",
    "show_section_titles": "1",
    # Design
    "title_size": "64",
    "title_color": "#ffffff",
    "header_color": "#1f3a5f",
    "accent_color": "#1a73e8",
    "heading_color": "#1f3a5f",
    "text_color": "#202124",
    "page_color": "#ffffff",
    "background_color": "#eef1f5",
    "text_size": "15",
}
COLOR_KEYS = ["title_color", "header_color", "accent_color", "heading_color",
              "text_color", "page_color", "background_color"]

# Built-in tabs: (name, kind). kind decides how the tab is rendered.
BUILTIN_TABS = [
    ("Home", "home"),
    ("Updates", "updates"),
    ("Chat", "chat"),
    ("Rules", "page"),
    ("Active Players", "players"),
    ("Voting", "voting"),
]

# Vote weight per player rank in normal votes. Admin accounts count as 2.
# Ranks not listed here (Banned, Not Member, or not on the player list) can't vote.
VOTE_WEIGHTS = {"Owner": 2.0, "Moderator": 2.0, "VIP": 1.5, "Default": 1.0}
ADMIN_VOTE_WEIGHT = 2.0


# ---------------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------------
def db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=10, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def init_db() -> None:
    with db() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                username   TEXT PRIMARY KEY COLLATE NOCASE,
                pw_hash    TEXT NOT NULL,
                salt       TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS tabs (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                name       TEXT NOT NULL,
                kind       TEXT NOT NULL,          -- home | updates | chat | page | players
                builtin    INTEGER NOT NULL DEFAULT 0,
                position   INTEGER NOT NULL,
                content    TEXT NOT NULL DEFAULT '',
                updated_by TEXT,
                updated_at TEXT
            );
            CREATE TABLE IF NOT EXISTS settings (
                key   TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS updates (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                title      TEXT NOT NULL,
                body       TEXT NOT NULL,
                author     TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS chat (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                username   TEXT NOT NULL,
                message    TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS players (
                name       TEXT PRIMARY KEY COLLATE NOCASE,
                rank       TEXT NOT NULL,
                updated_by TEXT,
                updated_at TEXT
            );
            CREATE TABLE IF NOT EXISTS polls (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                question   TEXT NOT NULL,
                options    TEXT NOT NULL,          -- JSON list of strings
                staff_only INTEGER NOT NULL DEFAULT 0,
                closed     INTEGER NOT NULL DEFAULT 0,
                created_by TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS votes (
                poll_id    INTEGER NOT NULL,
                username   TEXT NOT NULL COLLATE NOCASE,
                option_idx INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                PRIMARY KEY (poll_id, username)
            );
            CREATE TABLE IF NOT EXISTS presence (
                session_id TEXT PRIMARY KEY,       -- one row per open browser tab
                username   TEXT,                   -- NULL for visitors who aren't logged in
                last_seen  TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
            """
        )
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(tabs)")}
        if "created_by" not in cols:
            conn.execute("ALTER TABLE tabs ADD COLUMN created_by TEXT")
        user_cols = {r["name"] for r in conn.execute("PRAGMA table_info(users)")}
        if "avatar" not in user_cols:
            conn.execute("ALTER TABLE users ADD COLUMN avatar TEXT NOT NULL DEFAULT ''")
        chat_cols = {r["name"] for r in conn.execute("PRAGMA table_info(chat)")}
        if "channel" not in chat_cols:
            conn.execute("ALTER TABLE chat ADD COLUMN channel TEXT NOT NULL DEFAULT 'server'")
        # The old "Server Chat" tab becomes "Chat" (it now holds both chats).
        if not conn.execute("SELECT 1 FROM meta WHERE key = 'chat_tab_rename'").fetchone():
            conn.execute("UPDATE tabs SET name = 'Chat' WHERE builtin = 1 AND kind = 'chat' AND name = 'Server Chat'")
            conn.execute("INSERT INTO meta(key, value) VALUES ('chat_tab_rename', ?)", (now_iso(),))

        # Add any built-in tab that is missing (also upgrades older databases).
        for name, kind in BUILTIN_TABS:
            if not conn.execute("SELECT 1 FROM tabs WHERE builtin = 1 AND kind = ?", (kind,)).fetchone():
                pos = conn.execute("SELECT COALESCE(MAX(position), -1) + 1 FROM tabs").fetchone()[0]
                conn.execute("INSERT INTO tabs(name, kind, builtin, position) VALUES (?,?,1,?)",
                             (name, kind, pos))

        for key, value in DEFAULT_SETTINGS.items():
            conn.execute("INSERT OR IGNORE INTO settings(key, value) VALUES (?,?)", (key, value))
        # Remove the stored word list from the old swear filter.
        conn.execute("DELETE FROM settings WHERE key IN ('chat_filter', 'blocked_words')")

        # One-time clean-up of the starter text from an older version.
        if not conn.execute("SELECT 1 FROM meta WHERE key = 'v3_cleanup'").fetchone():
            conn.execute("DELETE FROM updates WHERE author = 'TG Server Team'")
            conn.execute("INSERT INTO meta(key, value) VALUES ('v3_cleanup', ?)", (now_iso(),))


def fmt_time(iso: str | None) -> str:
    try:
        return datetime.fromisoformat(iso).astimezone().strftime("%b %d, %Y · %I:%M %p")
    except Exception:
        return iso or ""


def fmt_clock(iso: str) -> str:
    try:
        dt = datetime.fromisoformat(iso).astimezone()
        if dt.date() == datetime.now().astimezone().date():
            return dt.strftime("%I:%M %p")
        return dt.strftime("%b %d, %I:%M %p")
    except Exception:
        return iso


def esc(text: str) -> str:
    return html.escape(text or "")


# ---------------------------------------------------------------------------
# Settings, tabs, players
# ---------------------------------------------------------------------------
def get_settings() -> dict:
    with db() as conn:
        rows = conn.execute("SELECT key, value FROM settings").fetchall()
    s = {**DEFAULT_SETTINGS, **{r["key"]: r["value"] for r in rows}}
    # Sanitise anything that ends up inside CSS.
    for k in COLOR_KEYS:
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", s[k]):
            s[k] = DEFAULT_SETTINGS[k]
    for k, lo, hi in (("title_size", 28, 120), ("text_size", 11, 24)):
        try:
            s[k] = str(min(hi, max(lo, int(s[k]))))
        except ValueError:
            s[k] = DEFAULT_SETTINGS[k]
    return s


def save_settings(values: dict) -> None:
    with db() as conn:
        for k, v in values.items():
            conn.execute("INSERT OR REPLACE INTO settings(key, value) VALUES (?,?)", (k, str(v)))


def get_tabs() -> list[sqlite3.Row]:
    with db() as conn:
        return conn.execute("SELECT * FROM tabs ORDER BY position, id").fetchall()


def get_players() -> list[sqlite3.Row]:
    order = " ".join(f"WHEN '{r}' THEN {i}" for i, r in enumerate(RANKS))
    with db() as conn:
        return conn.execute(
            f"SELECT * FROM players ORDER BY CASE rank {order} ELSE 99 END, name COLLATE NOCASE"
        ).fetchall()


def player_rank(name: str | None) -> str | None:
    if not name:
        return None
    with db() as conn:
        row = conn.execute("SELECT rank FROM players WHERE name = ?", (name,)).fetchone()
    return row["rank"] if row else None


# ---------------------------------------------------------------------------
# Accounts & permissions
# ---------------------------------------------------------------------------
def hash_pw(password: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 200_000).hex()


def register(username: str, password: str, admin_code: str) -> str | None:
    """Returns an error message, or None on success."""
    username = username.strip()
    if not (3 <= len(username) <= 16) or not username.replace("_", "").isalnum():
        return "Username must be 3–16 characters: letters, numbers or underscores."
    if len(password) < 6:
        return "Password must be at least 6 characters."
    if username.lower() in ADMINS_LOWER:
        expected = _admin_code()
        if not expected:
            return "Staff sign-up is turned off: no staff code has been set up on the server."
        if not hmac.compare_digest(admin_code.strip(), expected):
            return "That username is reserved for staff. Enter the correct staff code."
        username = next(a for a in ADMINS if a.lower() == username.lower())
    salt = secrets.token_hex(16)
    try:
        with db() as conn:
            conn.execute(
                "INSERT INTO users(username, pw_hash, salt, created_at) VALUES (?,?,?,?)",
                (username, hash_pw(password, salt), salt, now_iso()),
            )
    except sqlite3.IntegrityError:
        return "That username is already taken."
    return None


def login(username: str, password: str) -> str | None:
    with db() as conn:
        row = conn.execute(
            "SELECT username, pw_hash, salt FROM users WHERE username = ?", (username.strip(),)
        ).fetchone()
    if row and hmac.compare_digest(row["pw_hash"], hash_pw(password, row["salt"])):
        return row["username"]
    return None


def current_user() -> str | None:
    return st.session_state.get("user")


def is_admin(user: str | None = None) -> bool:
    user = user if user is not None else current_user()
    return bool(user) and user in ADMINS


def is_mod(user: str | None = None) -> bool:
    """Admins, plus accounts whose player name is ranked Owner/Moderator."""
    user = user if user is not None else current_user()
    return is_admin(user) or player_rank(user) in MOD_RANKS


def can_edit_tab(tab: sqlite3.Row) -> bool:
    return is_admin() or (is_mod() and not tab["builtin"])


# ---------------------------------------------------------------------------
# Styling (values come from the admin-editable settings)
# ---------------------------------------------------------------------------
CSS = Template("""
<style>
html, body, .stApp, .stMarkdown, p, li, td, th, label, input, textarea, button {
    font-family: Arial, Helvetica, sans-serif !important;
}
.stApp { background: $background_color; }
#MainMenu, footer, [data-testid="stDecoration"] { visibility: hidden; }

/* The page */
.block-container {
    max-width: 980px !important;
    background: $page_color;
    margin: 28px auto 40px !important;
    padding: 0 64px 40px !important;
    border: 1px solid #dadce0;
    box-shadow: 0 1px 3px rgba(60,64,67,.15), 0 6px 18px rgba(60,64,67,.10);
}

/* Title header band */
.tg-header {
    margin: 0 -64px 8px;
    padding: 56px 64px 44px;
    background: $header_color;
    border-bottom: 5px solid $accent_color;
    text-align: center;
}
.tg-title {
    font-size: ${title_size}px; font-weight: 800; color: $title_color;
    line-height: 1.05; letter-spacing: -0.5px; margin: 0;
}
.tg-pill {
    display: inline-block; margin-top: 16px; padding: 6px 16px;
    border: 1.5px solid $title_color; color: $title_color; opacity: .9;
    font-size: 12px; font-weight: 700; letter-spacing: 3px; text-transform: uppercase;
}
.tg-subtitle { color: $title_color; opacity: .85; font-size: 17px; margin: 16px 0 0; }

@media (max-width: 760px) {
    .block-container { padding: 0 18px 28px !important; margin: 0 !important; }
    .tg-header { margin: 0 -18px 8px; padding: 36px 18px 28px; }
    .tg-title { font-size: calc(${title_size}px * .6); }
}

/* Body text */
.stMarkdown p, .stMarkdown li { font-size: ${text_size}px; line-height: 1.65; color: $text_color; }
.stMarkdown h1, .stMarkdown h2, .stMarkdown h3, .stMarkdown h4 { color: $heading_color !important; }
.stMarkdown hr { border-color: #dadce0; }

.tg-section-title {
    font-size: 24px; font-weight: 700; color: $heading_color;
    margin: 10px 0 16px; padding-bottom: 8px; border-bottom: 2px solid $accent_color;
}

/* Side boxes formatted like doc tables */
.tg-card { border: 1px solid #dadce0; margin-bottom: 16px; background: $page_color; padding-bottom: 6px; }
.tg-card h4 {
    margin: 0; padding: 9px 12px; background: #f8f9fa; border-bottom: 1px solid #dadce0;
    font-size: 12px; font-weight: 700; color: $heading_color; letter-spacing: .6px; text-transform: uppercase;
}
.tg-card > *:not(h4) { margin-left: 12px !important; margin-right: 12px !important; }
.tg-row { display: flex; justify-content: space-between; padding: 8px 0;
          border-bottom: 1px solid #f1f3f4; font-size: 13.5px; gap: 10px; }
.tg-row:last-child { border-bottom: none; }
.tg-row .k { color: #5f6368; }
.tg-row .val { color: $text_color; text-align: right; word-break: break-all; }
.tg-staff { display: flex; align-items: center; gap: 10px; padding: 7px 0; font-size: 13.5px; }
.tg-staff img { width: 22px; height: 22px; image-rendering: pixelated; }
.tg-staff .n { color: $text_color; }
.tg-dot { width: 8px; height: 8px; border-radius: 50%; background: #1e8e3e; flex: none; }

.tg-badge {
    display: inline-block; padding: 0 6px; border: 1px solid $accent_color;
    font-size: 10px; font-weight: 700; color: $accent_color; margin-left: 6px;
    vertical-align: middle; letter-spacing: .5px; border-radius: 2px; text-transform: uppercase;
}
.tg-meta { font-size: 12px; color: #5f6368; }
.tg-empty { color: #9aa0a6; font-style: italic; padding: 3rem 0; text-align: center; }
.tg-footer {
    margin-top: 48px; padding-top: 14px; border-top: 1px solid #dadce0;
    text-align: center; font-size: 11px; color: #80868b; line-height: 1.6;
}

/* Active players table */
.tg-players { width: 100%; border-collapse: collapse; font-size: 14px; }
.tg-players th {
    text-align: left; background: #f8f9fa; color: $heading_color; font-size: 12px;
    text-transform: uppercase; letter-spacing: .6px; padding: 9px 12px; border: 1px solid #dadce0;
}
.tg-players td { padding: 8px 12px; border: 1px solid #dadce0; color: $text_color; vertical-align: middle; }
.tg-players td img { width: 22px; height: 22px; image-rendering: pixelated; vertical-align: middle; margin-right: 10px; }
.tg-rank {
    display: inline-block; padding: 2px 10px; border-radius: 2px; color: #fff;
    font-size: 11px; font-weight: 700; letter-spacing: .6px; text-transform: uppercase;
}
.tg-banned { text-decoration: line-through; color: #9aa0a6 !important; }
.tg-counts { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 14px; }
.tg-counts span { font-size: 12.5px; border: 1px solid #dadce0; padding: 4px 10px; color: $text_color; }

/* Voting */
.tg-poll-tag {
    display: inline-block; font-size: 10px; font-weight: 700; letter-spacing: 1px;
    text-transform: uppercase; padding: 2px 8px; margin-right: 6px; border: 1px solid #dadce0; color: #5f6368;
}
.tg-poll-tag.staff { border-color: $accent_color; color: $accent_color; }
.tg-poll-tag.closed { background: #3c4043; border-color: #3c4043; color: #fff; }
.tg-bar-row { margin: 10px 0; }
.tg-bar-label { display: flex; justify-content: space-between; font-size: 13.5px; color: $text_color; margin-bottom: 4px; }
.tg-bar-label .mine { font-weight: 700; }
.tg-bar { height: 10px; background: #f1f3f4; border: 1px solid #e0e3e7; }
.tg-bar > div { height: 100%; background: $accent_color; }
.tg-bar.win > div { background: $heading_color; }

/* Tabs */
.stTabs [data-baseweb="tab-list"] { gap: 28px; border-bottom: 1px solid #dadce0; flex-wrap: wrap; }
.stTabs [data-baseweb="tab"] { padding: 14px 2px; font-size: 15px; color: #5f6368; background: none; }
.stTabs [aria-selected="true"] { color: $accent_color !important; font-weight: 700; }
.stTabs [data-baseweb="tab-highlight"] { background-color: $accent_color !important; }

[data-testid="stVerticalBlockBorderWrapper"] { border-radius: 0 !important; border-color: #dadce0 !important; }
section[data-testid="stSidebar"] { background: #f8f9fa; border-right: 1px solid #dadce0; }
</style>
""")


def rank_badge(rank: str) -> str:
    color = RANK_COLORS.get(rank, "#5f6368")
    return f'<span class="tg-rank" style="background:{color}">{esc(rank)}</span>'


def badge_html(user: str) -> str:
    if is_admin(user):
        return '<span class="tg-badge">Staff</span>'
    rank = player_rank(user)
    if rank in ("Owner", "Moderator", "VIP"):
        color = RANK_COLORS[rank]
        return f'<span class="tg-badge" style="border-color:{color};color:{color}">{esc(rank)}</span>'
    return ""


@st.cache_data(ttl=5, show_spinner=False)
def avatar_choices() -> dict[str, str]:
    """username (lower-case) -> chosen head key, for accounts that picked one."""
    with db() as conn:
        rows = conn.execute("SELECT username, avatar FROM users WHERE avatar != ''").fetchall()
    return {r["username"].lower(): r["avatar"] for r in rows if r["avatar"] in HEAD_KEYS}


def head_src(key: str, size: int = 32) -> str:
    """Image URL for a mob head key, or for a player's own skin when given their name."""
    return f"https://mc-heads.net/avatar/{key}/{size}"


def avatar_url(name: str, size: int = 32) -> str:
    """Image URL for a username's chosen head."""
    return head_src(avatar_choices().get(name.lower()) or name, size)


def set_avatar(user: str, key: str) -> None:
    if key in HEAD_KEYS:
        with db() as conn:
            conn.execute("UPDATE users SET avatar = ? WHERE username = ?", (key, user))
        avatar_choices.clear()


@st.dialog("Choose your head", width="large")
def head_picker() -> None:
    user = current_user()
    if not user:
        return
    current = avatar_choices().get(user.lower(), "")
    st.caption("Pick the head shown next to your name in chat and around the website.")
    per_row = 6
    for start in range(0, len(HEAD_CHOICES), per_row):
        cols = st.columns(per_row)
        for col, (key, label) in zip(cols, HEAD_CHOICES[start:start + per_row]):
            with col:
                st.markdown(
                    f'<div style="text-align:center"><img src="{head_src(key or user, 64)}" width="56" '
                    f'height="56" style="image-rendering:pixelated" alt=""></div>',
                    unsafe_allow_html=True,
                )
                chosen = key == current
                if st.button(label, key=f"head_{key or 'own'}", icon=":material/check:" if chosen else None,
                             use_container_width=True, type="primary" if chosen else "secondary"):
                    set_avatar(user, key)
                    st.rerun()


# ---------------------------------------------------------------------------
# Header & footer
# ---------------------------------------------------------------------------
def header(s: dict) -> None:
    pill = f'<div class="tg-pill">{esc(s["pill_text"])}</div>' if s["pill_text"].strip() else ""
    subtitle = f'<p class="tg-subtitle">{esc(s["subtitle"])}</p>' if s["subtitle"].strip() else ""
    st.markdown(
        f'<div class="tg-header"><div class="tg-title">{esc(s["site_title"])}</div>{pill}{subtitle}</div>',
        unsafe_allow_html=True,
    )


def footer(s: dict) -> None:
    lines = [esc(x) for x in (s["footer_text"], s["disclaimer"]) if x.strip()]
    if lines:
        st.markdown(f'<div class="tg-footer">{"<br>".join(lines)}</div>', unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Sidebar: account + staff panel
# ---------------------------------------------------------------------------
def sidebar_account() -> None:
    st.subheader("Account", anchor=False)
    user = current_user()
    if user:
        st.markdown(
            f'<div class="tg-staff"><img src="{avatar_url(user)}">'
            f'<span class="n"><b>{esc(user)}</b></span>{badge_html(user)}</div>',
            unsafe_allow_html=True,
        )
        if is_admin():
            st.caption("Admin — you can edit everything on the website.")
        elif is_mod():
            st.caption("Moderator — you can add and edit your own tabs.")
        else:
            st.caption("Member account — you can chat in Server Chat.")
        if st.button("Change head", icon=":material/face:", use_container_width=True):
            head_picker()
        if st.button("Log out", use_container_width=True):
            st.session_state.pop("user", None)
            st.rerun()
        return

    tab_login, tab_signup = st.tabs(["Log in", "Sign up"])
    with tab_login:
        with st.form("login_form"):
            u = st.text_input("Username")
            p = st.text_input("Password", type="password")
            if st.form_submit_button("Log in", use_container_width=True, type="primary"):
                name = login(u, p)
                if name:
                    st.session_state["user"] = name
                    st.rerun()
                else:
                    st.error("Wrong username or password.")
    with tab_signup:
        with st.form("signup_form"):
            u = st.text_input("Choose a username")
            p = st.text_input("Choose a password", type="password")
            p2 = st.text_input("Confirm password", type="password")
            code = st.text_input("Staff code (staff only)", type="password",
                                 help="Only needed for staff accounts.")
            if st.form_submit_button("Create account", use_container_width=True, type="primary"):
                if p != p2:
                    st.error("Passwords don't match.")
                else:
                    err = register(u, p, code)
                    if err:
                        st.error(err)
                    else:
                        st.session_state["user"] = login(u, p)
                        st.rerun()


def manage_tabs_panel() -> None:
    with st.expander("Manage tabs", icon=":material/tab:", expanded=not is_admin()):
        with st.form("add_tab", clear_on_submit=True):
            name = st.text_input("New tab name", max_chars=30)
            if st.form_submit_button("Add tab", use_container_width=True, type="primary"):
                if name.strip():
                    with db() as conn:
                        pos = conn.execute("SELECT COALESCE(MAX(position), 0) + 1 FROM tabs").fetchone()[0]
                        conn.execute(
                            "INSERT INTO tabs(name, kind, builtin, position, created_by) VALUES (?, 'page', 0, ?, ?)",
                            (name.strip(), pos, current_user()),
                        )
                    st.rerun()
                else:
                    st.warning("Enter a tab name.")

        all_tabs = get_tabs()
        editable = [t for t in all_tabs if can_edit_tab(t)]
        if not editable:
            st.caption("Tabs you add will appear here.")
            return
        by_id = {t["id"]: t for t in editable}
        st.markdown("**Edit an existing tab**")
        sel_id = st.selectbox("Tab", list(by_id), format_func=lambda i: by_id[i]["name"],
                              label_visibility="collapsed")
        sel = by_id[sel_id]
        new_name = st.text_input("Tab name", value=sel["name"], key=f"rename_{sel['id']}", max_chars=30)
        c1, c2 = st.columns(2)
        if c1.button("Save name", use_container_width=True, key="tab_save"):
            if new_name.strip():
                with db() as conn:
                    conn.execute("UPDATE tabs SET name = ? WHERE id = ?", (new_name.strip(), sel["id"]))
                st.rerun()
        if c2.button("Delete tab", use_container_width=True, key="tab_del",
                     disabled=bool(sel["builtin"]),
                     help="Built-in tabs can be renamed and moved but not deleted."):
            with db() as conn:
                conn.execute("DELETE FROM tabs WHERE id = ?", (sel["id"],))
            st.rerun()

        c3, c4 = st.columns(2)
        order = [t["id"] for t in all_tabs]
        idx = order.index(sel["id"])
        for col, label, icon, offset in ((c3, "Move left", ":material/arrow_back:", -1),
                                         (c4, "Move right", ":material/arrow_forward:", 1)):
            j = idx + offset
            if col.button(label, icon=icon, use_container_width=True, key=f"mv{offset}",
                          disabled=not 0 <= j < len(order)):
                order[idx], order[j] = order[j], order[idx]
                with db() as conn:
                    for pos, tid in enumerate(order):
                        conn.execute("UPDATE tabs SET position = ? WHERE id = ?", (pos, tid))
                st.rerun()


def admin_panels(s: dict) -> None:
    # --- Header & footer text ------------------------------------------------
    with st.expander("Site text", icon=":material/text_fields:"):
        with st.form("site_text"):
            st.markdown("**Header**")
            site_title = st.text_input("Site title", value=s["site_title"], max_chars=60)
            pill_text = st.text_input("Tag under the title", value=s["pill_text"], max_chars=60)
            subtitle = st.text_input("Subtitle", value=s["subtitle"], max_chars=160)
            st.markdown("**Footer**")
            footer_text = st.text_input("Footer line", value=s["footer_text"])
            disclaimer = st.text_area("Disclaimer", value=s["disclaimer"], height=80)
            st.markdown("**Other text**")
            empty_text = st.text_input("Text shown on empty tabs", value=s["empty_text"])
            chat_login_text = st.text_input("Chat sign-in message", value=s["chat_login_text"])
            show_titles = st.checkbox("Show a heading at the top of each tab",
                                      value=s["show_section_titles"] == "1")
            if st.form_submit_button("Save text", use_container_width=True, type="primary"):
                save_settings({
                    "site_title": site_title.strip() or DEFAULT_SETTINGS["site_title"],
                    "pill_text": pill_text.strip(), "subtitle": subtitle.strip(),
                    "footer_text": footer_text.strip(), "disclaimer": disclaimer.strip(),
                    "empty_text": empty_text.strip(), "chat_login_text": chat_login_text.strip(),
                    "show_section_titles": "1" if show_titles else "0",
                })
                st.rerun()

    # --- Home side boxes -----------------------------------------------------
    with st.expander("Home boxes", icon=":material/dashboard:"):
        with st.form("home_boxes"):
            st.markdown("**Server info box**")
            show_info = st.checkbox("Show server info box", value=s["show_info_box"] == "1")
            info_heading = st.text_input("Box heading", value=s["info_heading"], key="ih")
            ip = st.text_input("Server address", value=s["server_ip"])
            platform = st.text_input("Platform", value=s["platform"])
            versions = st.text_input("Versions", value=s["versions"])
            discord = st.text_input("Discord invite link", value=s["discord"])
            st.markdown("**Staff box**")
            show_staff = st.checkbox("Show staff box", value=s["show_staff_box"] == "1")
            staff_heading = st.text_input("Box heading", value=s["staff_heading"], key="sh")
            staff_list = st.text_area("Names shown (one per line)",
                                      value="\n".join(_staff_names(s)), height=110)
            if st.form_submit_button("Save boxes", use_container_width=True, type="primary"):
                names = [n.strip() for n in re.split(r"[\n,]", staff_list) if n.strip()]
                save_settings({
                    "show_info_box": "1" if show_info else "0", "info_heading": info_heading.strip(),
                    "server_ip": ip.strip(), "platform": platform.strip(), "versions": versions.strip(),
                    "discord": discord.strip(),
                    "show_staff_box": "1" if show_staff else "0", "staff_heading": staff_heading.strip(),
                    "staff_list": "\n".join(names),
                })
                st.rerun()

    # --- Design ----------------------------------------------------------------
    with st.expander("Site design", icon=":material/palette:"):
        with st.form("design"):
            title_size = st.slider("Title size (px)", 28, 120, int(s["title_size"]))
            text_size = st.slider("Text size (px)", 11, 24, int(s["text_size"]))
            a, b = st.columns(2)
            colors = {
                "title_color": a.color_picker("Title", s["title_color"]),
                "header_color": b.color_picker("Header", s["header_color"]),
                "accent_color": a.color_picker("Accent", s["accent_color"]),
                "heading_color": b.color_picker("Headings", s["heading_color"]),
                "text_color": a.color_picker("Text", s["text_color"]),
                "page_color": b.color_picker("Page", s["page_color"]),
                "background_color": a.color_picker("Background", s["background_color"]),
            }
            if st.form_submit_button("Apply design", use_container_width=True, type="primary"):
                save_settings({"title_size": title_size, "text_size": text_size, **colors})
                st.rerun()
        if st.button("Reset design to preset", use_container_width=True):
            save_settings({k: DEFAULT_SETTINGS[k] for k in ("title_size", "text_size", *COLOR_KEYS)})
            st.rerun()


def _staff_names(s: dict) -> list[str]:
    return [n.strip() for n in re.split(r"[\n,]", s["staff_list"]) if n.strip()]


# ---------------------------------------------------------------------------
# Tab content
# ---------------------------------------------------------------------------
def page_content(tab: sqlite3.Row, s: dict) -> None:
    """Free-form editable content for a tab."""
    content = tab["content"]
    if content.strip():
        st.markdown(content)
        if tab["updated_by"]:
            st.markdown(
                f'<div class="tg-meta">Last edited by {esc(tab["updated_by"])} · {fmt_time(tab["updated_at"])}</div>',
                unsafe_allow_html=True,
            )
    elif s["empty_text"].strip():
        st.markdown(f'<div class="tg-empty">{esc(s["empty_text"])}</div>', unsafe_allow_html=True)

    if can_edit_tab(tab):
        with st.expander(f"Edit {tab['name']}", icon=":material/edit:"):
            with st.form(f"edit_tab_{tab['id']}"):
                new = st.text_area(
                    "Content", value=content, height=320,
                    help="Markdown: # Heading, ## Subheading, **bold**, *italic*, - list item, [link](https://...)",
                )
                if st.form_submit_button("Save", type="primary"):
                    with db() as conn:
                        conn.execute(
                            "UPDATE tabs SET content = ?, updated_by = ?, updated_at = ? WHERE id = ?",
                            (new, current_user(), now_iso(), tab["id"]),
                        )
                    st.toast("Saved.")
                    st.rerun()


def tab_home(tab: sqlite3.Row, s: dict) -> None:
    show_info, show_staff = s["show_info_box"] == "1", s["show_staff_box"] == "1"
    if not (show_info or show_staff):
        page_content(tab, s)
        return
    main_col, side_col = st.columns([2, 1], gap="large")
    with main_col:
        page_content(tab, s)
    with side_col:
        if show_info:
            discord = s["discord"]
            discord_val = (
                f'<a href="{esc(discord)}" target="_blank">Join</a>'
                if discord.startswith(("http://", "https://")) else esc(discord) or "—"
            )
            rows = [("Address", esc(s["server_ip"]) or "—"), ("Platform", esc(s["platform"]) or "—"),
                    ("Versions", esc(s["versions"]) or "—"), ("Discord", discord_val)]
            body = "".join(f'<div class="tg-row"><span class="k">{k}</span><span class="val">{v}</span></div>'
                           for k, v in rows)
            st.markdown(f'<div class="tg-card"><h4>{esc(s["info_heading"])}</h4>{body}</div>',
                        unsafe_allow_html=True)
        if show_staff:
            staff_rows = "".join(
                f'<div class="tg-staff"><img src="{avatar_url(esc(a))}" alt=""><span class="n">{esc(a)}</span></div>'
                for a in _staff_names(s)
            ) or '<div class="tg-row"><span class="k">—</span></div>'
            st.markdown(f'<div class="tg-card"><h4>{esc(s["staff_heading"])}</h4>{staff_rows}</div>',
                        unsafe_allow_html=True)


def tab_updates(tab: sqlite3.Row, s: dict) -> None:
    if is_admin():
        with st.expander("Post a new update", icon=":material/add:"):
            with st.form("new_update", clear_on_submit=True):
                title = st.text_input("Title")
                body = st.text_area("Details", height=180)
                if st.form_submit_button("Publish", type="primary"):
                    if title.strip() and body.strip():
                        with db() as conn:
                            conn.execute(
                                "INSERT INTO updates(title, body, author, created_at) VALUES (?,?,?,?)",
                                (title.strip(), body.strip(), current_user(), now_iso()),
                            )
                        st.toast("Update published.")
                        st.rerun()
                    else:
                        st.warning("Title and details are both required.")

    with db() as conn:
        posts = conn.execute("SELECT * FROM updates ORDER BY id DESC").fetchall()

    if not posts:
        if s["empty_text"].strip():
            st.markdown(f'<div class="tg-empty">{esc(s["empty_text"])}</div>', unsafe_allow_html=True)
        return

    for post in posts:
        with st.container(border=True):
            st.subheader(post["title"], anchor=False)
            st.markdown(
                f'<div class="tg-meta">Posted by {esc(post["author"])} · {fmt_time(post["created_at"])}</div>',
                unsafe_allow_html=True,
            )
            st.markdown(post["body"])
            if is_admin():
                c1, c2, _ = st.columns([1, 1, 4])
                with c1.popover("Edit", use_container_width=True):
                    with st.form(f"edit_update_{post['id']}"):
                        t = st.text_input("Title", value=post["title"])
                        a = st.text_input("Posted by", value=post["author"])
                        b = st.text_area("Details", value=post["body"], height=160)
                        if st.form_submit_button("Save", type="primary"):
                            with db() as conn:
                                conn.execute(
                                    "UPDATE updates SET title = ?, author = ?, body = ? WHERE id = ?",
                                    (t.strip(), a.strip(), b.strip(), post["id"]),
                                )
                            st.rerun()
                if c2.button("Delete", key=f"del_update_{post['id']}", use_container_width=True):
                    with db() as conn:
                        conn.execute("DELETE FROM updates WHERE id = ?", (post["id"],))
                    st.rerun()


def tab_players(tab: sqlite3.Row, s: dict) -> None:
    players = get_players()

    if is_admin():
        with st.expander("Add or update a player", icon=":material/person_add:", expanded=not players):
            with st.form("player_form", clear_on_submit=True):
                c1, c2 = st.columns([3, 2])
                name = c1.text_input("Player name", max_chars=32)
                rank = c2.selectbox("Rank", RANKS, index=RANKS.index("Default"))
                if st.form_submit_button("Save player", type="primary"):
                    if name.strip():
                        with db() as conn:
                            conn.execute(
                                "INSERT INTO players(name, rank, updated_by, updated_at) VALUES (?,?,?,?) "
                                "ON CONFLICT(name) DO UPDATE SET rank = excluded.rank, "
                                "updated_by = excluded.updated_by, updated_at = excluded.updated_at",
                                (name.strip(), rank, current_user(), now_iso()),
                            )
                        st.toast(f"{name.strip()} set to {rank}.")
                        st.rerun()
                    else:
                        st.warning("Enter a player name.")

    if not players:
        if s["empty_text"].strip():
            st.markdown(f'<div class="tg-empty">{esc(s["empty_text"])}</div>', unsafe_allow_html=True)
        return

    counts = {r: sum(p["rank"] == r for p in players) for r in RANKS}
    st.markdown(
        '<div class="tg-counts">'
        + "".join(f"<span>{rank_badge(r)}&nbsp; {c}</span>" for r, c in counts.items() if c)
        + f"<span><b>Total</b>&nbsp; {len(players)}</span></div>",
        unsafe_allow_html=True,
    )

    query = st.text_input("Search players", placeholder="Search players…", label_visibility="collapsed")
    shown = [p for p in players if query.strip().lower() in p["name"].lower()]

    rows = "".join(
        f'<tr><td class="{"tg-banned" if p["rank"] == "Banned" else ""}">'
        f'<img src="{avatar_url(esc(p["name"]))}" alt="">{esc(p["name"])}</td>'
        f'<td>{rank_badge(p["rank"])}</td></tr>'
        for p in shown
    ) or '<tr><td colspan="2" class="tg-meta">No players match your search.</td></tr>'
    st.markdown(
        f'<table class="tg-players"><tr><th>Player</th><th style="width:180px">Rank</th></tr>{rows}</table>',
        unsafe_allow_html=True,
    )

    if is_admin():
        st.write("")
        with st.expander("Change or remove a player", icon=":material/manage_accounts:"):
            names = [p["name"] for p in players]
            pick = st.selectbox("Player", names, key="pl_pick")
            current = next(p["rank"] for p in players if p["name"] == pick)
            new_rank = st.selectbox("New rank", RANKS, index=RANKS.index(current) if current in RANKS else 3,
                                    key=f"pl_rank_{pick}")
            c1, c2 = st.columns(2)
            if c1.button("Save rank", use_container_width=True, type="primary"):
                with db() as conn:
                    conn.execute("UPDATE players SET rank = ?, updated_by = ?, updated_at = ? WHERE name = ?",
                                 (new_rank, current_user(), now_iso(), pick))
                st.rerun()
            if c2.button("Remove player", use_container_width=True):
                with db() as conn:
                    conn.execute("DELETE FROM players WHERE name = ?", (pick,))
                st.rerun()


def vote_weight(user: str | None, staff_only: bool) -> float:
    """How much one vote from this account counts (0 = can't vote)."""
    if not user:
        return 0.0
    if staff_only:
        return 1.0 if is_mod(user) else 0.0
    if is_admin(user):
        return ADMIN_VOTE_WEIGHT
    return VOTE_WEIGHTS.get(player_rank(user), 0.0)


def fmt_num(x: float) -> str:
    return f"{x:g}"


def poll_card(poll: sqlite3.Row) -> None:
    user = current_user()
    options = json.loads(poll["options"])
    staff_only, closed = bool(poll["staff_only"]), bool(poll["closed"])

    with db() as conn:
        votes = conn.execute("SELECT username, option_idx FROM votes WHERE poll_id = ?",
                             (poll["id"],)).fetchall()
    # Weights use each voter's *current* rank, so rank changes apply immediately.
    totals = [0.0] * len(options)
    counted = 0
    my_choice = None
    for v in votes:
        if user and v["username"].lower() == user.lower():
            my_choice = v["option_idx"]
        w = vote_weight(v["username"], staff_only)
        if w and 0 <= v["option_idx"] < len(options):
            totals[v["option_idx"]] += w
            counted += 1
    grand = sum(totals)
    best = max(totals) if grand else None

    with st.container(border=True):
        tags = []
        if staff_only:
            tags.append('<span class="tg-poll-tag staff">Staff vote only</span>')
        tags.append('<span class="tg-poll-tag closed">Closed</span>' if closed
                    else '<span class="tg-poll-tag">Open</span>')
        st.markdown("".join(tags), unsafe_allow_html=True)
        st.subheader(poll["question"], anchor=False)
        st.markdown(
            f'<div class="tg-meta">Started by {esc(poll["created_by"])} · {fmt_time(poll["created_at"])} · '
            f'{counted} voter{"s" if counted != 1 else ""} · {fmt_num(grand)} total vote weight</div>',
            unsafe_allow_html=True,
        )

        # Results
        bars = ""
        for i, (opt, t) in enumerate(zip(options, totals)):
            pct = (t / grand * 100) if grand else 0
            mine = " (your vote)" if i == my_choice else ""
            win = " win" if closed and best and t == best else ""
            bars += (
                f'<div class="tg-bar-row"><div class="tg-bar-label">'
                f'<span class="{"mine" if mine else ""}">{esc(opt)}{mine}</span>'
                f'<span>{fmt_num(t)} ({pct:.0f}%)</span></div>'
                f'<div class="tg-bar{win}"><div style="width:{pct:.1f}%"></div></div></div>'
            )
        st.markdown(bars, unsafe_allow_html=True)

        # Voting form
        if not closed:
            weight = vote_weight(user, staff_only)
            if not user:
                st.caption("Log in to vote.")
            elif weight == 0:
                st.caption("Only staff can vote on this." if staff_only else
                           "You can't vote: your rank has no votes. Ask staff to add you on Active Players.")
            else:
                with st.form(f"vote_{poll['id']}"):
                    choice = st.radio(
                        "Your choice", range(len(options)), format_func=lambda i: options[i],
                        index=my_choice if my_choice is not None and my_choice < len(options) else None,
                    )
                    label = "Change vote" if my_choice is not None else "Vote"
                    if st.form_submit_button(f"{label} (counts as {fmt_num(weight)})", type="primary"):
                        if choice is None:
                            st.warning("Pick an option first.")
                        else:
                            with db() as conn:
                                conn.execute(
                                    "INSERT INTO votes(poll_id, username, option_idx, created_at) VALUES (?,?,?,?) "
                                    "ON CONFLICT(poll_id, username) DO UPDATE SET option_idx = excluded.option_idx, "
                                    "created_at = excluded.created_at",
                                    (poll["id"], user, choice, now_iso()),
                                )
                            st.rerun()

        # Staff controls
        if is_mod():
            c1, c2, c3 = st.columns([1, 1, 2])
            if c1.button("Reopen" if closed else "Close vote", key=f"close_{poll['id']}",
                         use_container_width=True):
                with db() as conn:
                    conn.execute("UPDATE polls SET closed = ? WHERE id = ?", (0 if closed else 1, poll["id"]))
                st.rerun()
            if c2.button("Delete", key=f"del_poll_{poll['id']}", use_container_width=True):
                with db() as conn:
                    conn.execute("DELETE FROM votes WHERE poll_id = ?", (poll["id"],))
                    conn.execute("DELETE FROM polls WHERE id = ?", (poll["id"],))
                st.rerun()
            with c3.popover("Who voted", use_container_width=True):
                if not votes:
                    st.caption("No votes yet.")
                for v in votes:
                    w = vote_weight(v["username"], staff_only)
                    opt = options[v["option_idx"]] if 0 <= v["option_idx"] < len(options) else "?"
                    st.markdown(f"**{esc(v['username'])}**: {esc(opt)} · weight {fmt_num(w)}")


def tab_voting(tab: sqlite3.Row, s: dict) -> None:
    if is_mod():
        with st.expander("Start a new vote", icon=":material/how_to_vote:"):
            with st.form("new_poll", clear_on_submit=True):
                question = st.text_input("Question", max_chars=200)
                opts = st.text_area("Options (one per line, 2–10)", height=130)
                staff_only = st.checkbox("Staff vote only (each staff member gets 1 vote)")
                if st.form_submit_button("Start vote", type="primary"):
                    options = [o.strip() for o in opts.splitlines() if o.strip()]
                    if not question.strip():
                        st.warning("Enter a question.")
                    elif not 2 <= len(options) <= 10:
                        st.warning("Enter between 2 and 10 options.")
                    else:
                        with db() as conn:
                            conn.execute(
                                "INSERT INTO polls(question, options, staff_only, created_by, created_at) "
                                "VALUES (?,?,?,?,?)",
                                (question.strip(), json.dumps(options), int(staff_only), current_user(), now_iso()),
                            )
                        st.rerun()

    user = current_user()
    if user:
        w, sw = vote_weight(user, False), vote_weight(user, True)
        parts = [f"Your vote counts as <b>{fmt_num(w)}</b>" if w else "You can't vote in normal votes"]
        if sw:
            parts.append("you also vote in staff-only votes")
        st.markdown(f'<div class="tg-meta" style="margin-bottom:10px">{" · ".join(parts)}.</div>',
                    unsafe_allow_html=True)

    with db() as conn:
        polls = conn.execute("SELECT * FROM polls ORDER BY closed, id DESC").fetchall()
    if not polls:
        if s["empty_text"].strip():
            st.markdown(f'<div class="tg-empty">{esc(s["empty_text"])}</div>', unsafe_allow_html=True)
        return
    for poll in polls:
        poll_card(poll)


# ---------------------------------------------------------------------------
# Who's online
# ---------------------------------------------------------------------------
@st.fragment(run_every=PRESENCE_REFRESH_SECONDS)
def online_panel() -> None:
    """Record that this browser tab is open, then list everyone currently online."""
    sid = st.session_state.setdefault("presence_id", secrets.token_hex(12))
    now = datetime.now(timezone.utc)
    cutoff = (now.timestamp() - ONLINE_WINDOW_SECONDS)
    with db() as conn:
        conn.execute(
            "INSERT INTO presence(session_id, username, last_seen) VALUES (?,?,?) "
            "ON CONFLICT(session_id) DO UPDATE SET username = excluded.username, last_seen = excluded.last_seen",
            (sid, current_user(), now.isoformat(timespec="seconds")),
        )
        # Forget tabs that closed more than a day ago.
        conn.execute("DELETE FROM presence WHERE last_seen < ?",
                     (datetime.fromtimestamp(now.timestamp() - 86400, timezone.utc).isoformat(timespec="seconds"),))
        rows = conn.execute("SELECT username, last_seen FROM presence").fetchall()

    online = [r for r in rows if datetime.fromisoformat(r["last_seen"]).timestamp() >= cutoff]
    # A person with several tabs open is only listed once.
    names = sorted({r["username"] for r in online if r["username"]}, key=str.lower)
    guests = sum(1 for r in online if not r["username"])

    st.subheader(f"Online now · {len(names) + guests}", anchor=False)
    people = "".join(
        f'<div class="tg-staff"><span class="tg-dot"></span><img src="{avatar_url(n)}" alt="">'
        f'<span class="n">{esc(n)}{" (you)" if n == current_user() else ""}</span>{badge_html(n)}</div>'
        for n in names
    )
    if guests:
        people += (f'<div class="tg-meta" style="padding:6px 0">+ {guests} visitor'
                   f'{"s" if guests != 1 else ""} not logged in</div>')
    st.markdown(people or '<div class="tg-meta">Nobody else is here right now.</div>',
                unsafe_allow_html=True)


def rerun_chat() -> None:
    """Rerun just the chat box when possible, otherwise the whole page."""
    try:
        st.rerun(scope="fragment")
    except st.errors.StreamlitAPIException:
        st.rerun()


def tab_chat() -> None:
    server_tab, staff_tab = st.tabs([":material/forum: Server Chat", ":material/lock: Staff Chat"])
    with server_tab:
        chat_room("server")
    with staff_tab:
        if is_mod():
            st.caption("Private chat for staff: admins, Owners and Moderators.")
            chat_room("staff")
        else:
            st.markdown('<div class="tg-empty">Staff Chat is only visible to staff.</div>',
                        unsafe_allow_html=True)


@st.fragment(run_every=CHAT_REFRESH_SECONDS)
def chat_room(channel: str) -> None:
    user = current_user()
    s = get_settings()
    if channel == "staff" and not is_mod():
        return
    with db() as conn:
        rows = conn.execute(
            "SELECT * FROM (SELECT * FROM chat WHERE channel = ? ORDER BY id DESC LIMIT ?) ORDER BY id ASC",
            (channel, CHAT_LIMIT),
        ).fetchall()

    with st.container(height=520, border=True):
        if not rows:
            st.markdown('<div class="tg-empty">No messages yet.</div>', unsafe_allow_html=True)
        for row in rows:
            name = row["username"]
            with st.chat_message("user" if name == user else "assistant", avatar=avatar_url(name)):
                cols = st.columns([14, 1]) if is_admin() else [st.container()]
                with cols[0]:
                    st.markdown(
                        f"**{esc(name)}** {badge_html(name)} "
                        f'<span class="tg-meta">&nbsp;{fmt_clock(row["created_at"])}</span>',
                        unsafe_allow_html=True,
                    )
                    st.text(row["message"])  # plain text: no markdown/HTML injection
                if is_admin():
                    if cols[1].button("", icon=":material/delete:", key=f"del_msg_{row['id']}",
                                      help="Delete message", type="tertiary"):
                        with db() as conn:
                            conn.execute("DELETE FROM chat WHERE id = ?", (row["id"],))
                        rerun_chat()

    if not user:
        st.info(s["chat_login_text"] or "Log in to chat.", icon=":material/lock:")
    elif channel == "server" and player_rank(user) == "Banned" and not is_admin():
        st.error("You are banned and can't send messages.", icon=":material/block:")
    else:
        msg = st.chat_input(f"Message as {user}…", max_chars=MAX_MESSAGE_LEN, key=f"chat_input_{channel}")
        if msg and msg.strip():
            with db() as conn:
                conn.execute(
                    "INSERT INTO chat(username, message, created_at, channel) VALUES (?,?,?,?)",
                    (user, msg.strip(), now_iso(), channel),
                )
            rerun_chat()


def render_tab(tab: sqlite3.Row, s: dict) -> None:
    if s["show_section_titles"] == "1":
        st.markdown(f'<div class="tg-section-title">{esc(tab["name"])}</div>', unsafe_allow_html=True)
    kind = tab["kind"]
    if kind == "home":
        tab_home(tab, s)
    elif kind == "updates":
        tab_updates(tab, s)
    elif kind == "chat":
        tab_chat()
    elif kind == "players":
        tab_players(tab, s)
    elif kind == "voting":
        tab_voting(tab, s)
    else:
        page_content(tab, s)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> None:
    init_db()
    s = get_settings()
    st.set_page_config(page_title=s["site_title"], page_icon=base64.b64decode(CREEPER_ICON_PNG), layout="centered")
    st.markdown(CSS.substitute(s), unsafe_allow_html=True)

    with st.sidebar:
        sidebar_account()
        st.divider()
        online_panel()
        if is_mod():
            st.divider()
            st.subheader("Admin Panel" if is_admin() else "Moderator Panel", anchor=False)
            manage_tabs_panel()
            if is_admin():
                admin_panels(s)

    header(s)
    tabs = get_tabs()
    for tab, container in zip(tabs, st.tabs([t["name"] for t in tabs])):
        with container:
            render_tab(tab, s)
    footer(s)


main()
