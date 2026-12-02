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
from datetime import datetime, timedelta, timezone
from pathlib import Path
from string import Template

import streamlit as st
import streamlit.components.v1 as components

try:
    from zoneinfo import ZoneInfo
    EASTERN = ZoneInfo("America/New_York")      # EST in winter, EDT in summer
except Exception:                               # no time-zone data installed
    EASTERN = timezone(timedelta(hours=-5), "EST")

# "Remember me": a random token kept in a browser cookie for this many days.
REMEMBER_COOKIE = "tg_remember"
REMEMBER_DAYS = 30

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

# Site logo and browser-tab icon: a pixel-art retro computer (CRT monitor on a desktop case),
# drawn as an SVG of pixel blocks so it stays crisp at any size and never depends on another website.
LOGO_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 34 34" shape-rendering="crispEdges"><rect x="4" y="1" width="24" height="1" fill="#1b1712"/><rect x="28" y="1" width="2" height="1" fill="#8c8160"/><rect x="30" y="1" width="1" height="1" fill="#1b1712"/><rect x="3" y="2" width="1" height="1" fill="#1b1712"/><rect x="4" y="2" width="1" height="1" fill="#e8dfbf"/><rect x="5" y="2" width="24" height="1" fill="#ece4c6"/><rect x="29" y="2" width="1" height="1" fill="#b3a77f"/><rect x="30" y="2" width="1" height="1" fill="#1b1712"/><rect x="3" y="3" width="1" height="1" fill="#1b1712"/><rect x="4" y="3" width="25" height="1" fill="#e8dfbf"/><rect x="29" y="3" width="1" height="1" fill="#b3a77f"/><rect x="30" y="3" width="1" height="1" fill="#1b1712"/><rect x="2" y="4" width="26" height="1" fill="#1b1712"/><rect x="28" y="4" width="1" height="1" fill="#8c8160"/><rect x="29" y="4" width="1" height="1" fill="#b3a77f"/><rect x="30" y="4" width="1" height="1" fill="#1b1712"/><rect x="2" y="5" width="1" height="1" fill="#1b1712"/><rect x="3" y="5" width="24" height="1" fill="#ece4c6"/><rect x="27" y="5" width="1" height="1" fill="#b3a77f"/><rect x="28" y="5" width="1" height="1" fill="#8c8160"/><rect x="29" y="5" width="1" height="1" fill="#b3a77f"/><rect x="30" y="5" width="1" height="1" fill="#1b1712"/><rect x="2" y="6" width="1" height="1" fill="#1b1712"/><rect x="3" y="6" width="1" height="1" fill="#ece4c6"/><rect x="4" y="6" width="23" height="1" fill="#d9cfa9"/><rect x="27" y="6" width="1" height="1" fill="#b3a77f"/><rect x="28" y="6" width="1" height="1" fill="#8c8160"/><rect x="29" y="6" width="1" height="1" fill="#b3a77f"/><rect x="30" y="6" width="1" height="1" fill="#1b1712"/><rect x="2" y="7" width="1" height="1" fill="#1b1712"/><rect x="3" y="7" width="1" height="1" fill="#ece4c6"/><rect x="4" y="7" width="1" height="1" fill="#d9cfa9"/><rect x="5" y="7" width="21" height="1" fill="#1b1712"/><rect x="26" y="7" width="1" height="1" fill="#d9cfa9"/><rect x="27" y="7" width="1" height="1" fill="#b3a77f"/><rect x="28" y="7" width="1" height="1" fill="#8c8160"/><rect x="29" y="7" width="1" height="1" fill="#b3a77f"/><rect x="30" y="7" width="1" height="1" fill="#1b1712"/><rect x="2" y="8" width="1" height="1" fill="#1b1712"/><rect x="3" y="8" width="1" height="1" fill="#ece4c6"/><rect x="4" y="8" width="1" height="1" fill="#d9cfa9"/><rect x="5" y="8" width="2" height="1" fill="#1b1712"/><rect x="7" y="8" width="17" height="1" fill="#0b1a10"/><rect x="24" y="8" width="2" height="1" fill="#1b1712"/><rect x="26" y="8" width="1" height="1" fill="#d9cfa9"/><rect x="27" y="8" width="1" height="1" fill="#b3a77f"/><rect x="28" y="8" width="1" height="1" fill="#8c8160"/><rect x="29" y="8" width="1" height="1" fill="#b3a77f"/><rect x="30" y="8" width="1" height="1" fill="#1b1712"/><rect x="2" y="9" width="1" height="1" fill="#1b1712"/><rect x="3" y="9" width="1" height="1" fill="#ece4c6"/><rect x="4" y="9" width="1" height="1" fill="#d9cfa9"/><rect x="5" y="9" width="1" height="1" fill="#1b1712"/><rect x="6" y="9" width="1" height="1" fill="#0b1a10"/><rect x="7" y="9" width="1" height="1" fill="#123b22"/><rect x="8" y="9" width="1" height="1" fill="#10291a"/><rect x="9" y="9" width="1" height="1" fill="#9dffbf"/><rect x="10" y="9" width="4" height="1" fill="#39ff7a"/><rect x="14" y="9" width="3" height="1" fill="#10291a"/><rect x="17" y="9" width="4" height="1" fill="#39ff7a"/><rect x="21" y="9" width="2" height="1" fill="#10291a"/><rect x="23" y="9" width="1" height="1" fill="#123b22"/><rect x="24" y="9" width="1" height="1" fill="#0b1a10"/><rect x="25" y="9" width="1" height="1" fill="#1b1712"/><rect x="26" y="9" width="1" height="1" fill="#d9cfa9"/><rect x="27" y="9" width="1" height="1" fill="#b3a77f"/><rect x="28" y="9" width="1" height="1" fill="#8c8160"/><rect x="29" y="9" width="1" height="1" fill="#b3a77f"/><rect x="30" y="9" width="1" height="1" fill="#1b1712"/><rect x="2" y="10" width="1" height="1" fill="#1b1712"/><rect x="3" y="10" width="1" height="1" fill="#ece4c6"/><rect x="4" y="10" width="1" height="1" fill="#d9cfa9"/><rect x="5" y="10" width="1" height="1" fill="#1b1712"/><rect x="6" y="10" width="1" height="1" fill="#0b1a10"/><rect x="7" y="10" width="1" height="1" fill="#123b22"/><rect x="8" y="10" width="3" height="1" fill="#0b1a10"/><rect x="11" y="10" width="1" height="1" fill="#39ff7a"/><rect x="12" y="10" width="4" height="1" fill="#0b1a10"/><rect x="16" y="10" width="1" height="1" fill="#9dffbf"/><rect x="17" y="10" width="6" height="1" fill="#0b1a10"/><rect x="23" y="10" width="1" height="1" fill="#123b22"/><rect x="24" y="10" width="1" height="1" fill="#0b1a10"/><rect x="25" y="10" width="1" height="1" fill="#1b1712"/><rect x="26" y="10" width="1" height="1" fill="#d9cfa9"/><rect x="27" y="10" width="1" height="1" fill="#b3a77f"/><rect x="28" y="10" width="1" height="1" fill="#8c8160"/><rect x="29" y="10" width="1" height="1" fill="#b3a77f"/><rect x="30" y="10" width="1" height="1" fill="#1b1712"/><rect x="2" y="11" width="1" height="1" fill="#1b1712"/><rect x="3" y="11" width="1" height="1" fill="#ece4c6"/><rect x="4" y="11" width="1" height="1" fill="#d9cfa9"/><rect x="5" y="11" width="1" height="1" fill="#1b1712"/><rect x="6" y="11" width="1" height="1" fill="#0b1a10"/><rect x="7" y="11" width="1" height="1" fill="#123b22"/><rect x="8" y="11" width="3" height="1" fill="#10291a"/><rect x="11" y="11" width="1" height="1" fill="#39ff7a"/><rect x="12" y="11" width="4" height="1" fill="#10291a"/><rect x="16" y="11" width="1" height="1" fill="#39ff7a"/><rect x="17" y="11" width="6" height="1" fill="#10291a"/><rect x="23" y="11" width="1" height="1" fill="#123b22"/><rect x="24" y="11" width="1" height="1" fill="#0b1a10"/><rect x="25" y="11" width="1" height="1" fill="#1b1712"/><rect x="26" y="11" width="1" height="1" fill="#d9cfa9"/><rect x="27" y="11" width="1" height="1" fill="#b3a77f"/><rect x="28" y="11" width="1" height="1" fill="#8c8160"/><rect x="29" y="11" width="1" height="1" fill="#b3a77f"/><rect x="30" y="11" width="1" height="1" fill="#1b1712"/><rect x="2" y="12" width="1" height="1" fill="#1b1712"/><rect x="3" y="12" width="1" height="1" fill="#ece4c6"/><rect x="4" y="12" width="1" height="1" fill="#d9cfa9"/><rect x="5" y="12" width="1" height="1" fill="#1b1712"/><rect x="6" y="12" width="1" height="1" fill="#0b1a10"/><rect x="7" y="12" width="1" height="1" fill="#123b22"/><rect x="8" y="12" width="3" height="1" fill="#0b1a10"/><rect x="11" y="12" width="1" height="1" fill="#39ff7a"/><rect x="12" y="12" width="4" height="1" fill="#0b1a10"/><rect x="16" y="12" width="1" height="1" fill="#39ff7a"/><rect x="17" y="12" width="1" height="1" fill="#0b1a10"/><rect x="18" y="12" width="3" height="1" fill="#39ff7a"/><rect x="21" y="12" width="2" height="1" fill="#0b1a10"/><rect x="23" y="12" width="1" height="1" fill="#123b22"/><rect x="24" y="12" width="1" height="1" fill="#0b1a10"/><rect x="25" y="12" width="1" height="1" fill="#1b1712"/><rect x="26" y="12" width="1" height="1" fill="#d9cfa9"/><rect x="27" y="12" width="1" height="1" fill="#b3a77f"/><rect x="28" y="12" width="1" height="1" fill="#8c8160"/><rect x="29" y="12" width="1" height="1" fill="#b3a77f"/><rect x="30" y="12" width="1" height="1" fill="#1b1712"/><rect x="2" y="13" width="1" height="1" fill="#1b1712"/><rect x="3" y="13" width="1" height="1" fill="#ece4c6"/><rect x="4" y="13" width="1" height="1" fill="#d9cfa9"/><rect x="5" y="13" width="1" height="1" fill="#1b1712"/><rect x="6" y="13" width="1" height="1" fill="#0b1a10"/><rect x="7" y="13" width="1" height="1" fill="#123b22"/><rect x="8" y="13" width="3" height="1" fill="#10291a"/><rect x="11" y="13" width="1" height="1" fill="#39ff7a"/><rect x="12" y="13" width="4" height="1" fill="#10291a"/><rect x="16" y="13" width="1" height="1" fill="#39ff7a"/><rect x="17" y="13" width="3" height="1" fill="#10291a"/><rect x="20" y="13" width="1" height="1" fill="#39ff7a"/><rect x="21" y="13" width="2" height="1" fill="#10291a"/><rect x="23" y="13" width="1" height="1" fill="#123b22"/><rect x="24" y="13" width="1" height="1" fill="#0b1a10"/><rect x="25" y="13" width="1" height="1" fill="#1b1712"/><rect x="26" y="13" width="1" height="1" fill="#d9cfa9"/><rect x="27" y="13" width="1" height="1" fill="#b3a77f"/><rect x="28" y="13" width="1" height="1" fill="#8c8160"/><rect x="29" y="13" width="1" height="1" fill="#b3a77f"/><rect x="30" y="13" width="1" height="1" fill="#1b1712"/><rect x="2" y="14" width="1" height="1" fill="#1b1712"/><rect x="3" y="14" width="1" height="1" fill="#ece4c6"/><rect x="4" y="14" width="1" height="1" fill="#d9cfa9"/><rect x="5" y="14" width="1" height="1" fill="#1b1712"/><rect x="6" y="14" width="1" height="1" fill="#0b1a10"/><rect x="7" y="14" width="1" height="1" fill="#123b22"/><rect x="8" y="14" width="3" height="1" fill="#0b1a10"/><rect x="11" y="14" width="1" height="1" fill="#39ff7a"/><rect x="12" y="14" width="4" height="1" fill="#0b1a10"/><rect x="16" y="14" width="1" height="1" fill="#39ff7a"/><rect x="17" y="14" width="3" height="1" fill="#0b1a10"/><rect x="20" y="14" width="1" height="1" fill="#39ff7a"/><rect x="21" y="14" width="2" height="1" fill="#0b1a10"/><rect x="23" y="14" width="1" height="1" fill="#123b22"/><rect x="24" y="14" width="1" height="1" fill="#0b1a10"/><rect x="25" y="14" width="1" height="1" fill="#1b1712"/><rect x="26" y="14" width="1" height="1" fill="#d9cfa9"/><rect x="27" y="14" width="1" height="1" fill="#b3a77f"/><rect x="28" y="14" width="1" height="1" fill="#8c8160"/><rect x="29" y="14" width="1" height="1" fill="#b3a77f"/><rect x="30" y="14" width="1" height="1" fill="#1b1712"/><rect x="2" y="15" width="1" height="1" fill="#1b1712"/><rect x="3" y="15" width="1" height="1" fill="#ece4c6"/><rect x="4" y="15" width="1" height="1" fill="#d9cfa9"/><rect x="5" y="15" width="1" height="1" fill="#1b1712"/><rect x="6" y="15" width="1" height="1" fill="#0b1a10"/><rect x="7" y="15" width="1" height="1" fill="#123b22"/><rect x="8" y="15" width="3" height="1" fill="#10291a"/><rect x="11" y="15" width="1" height="1" fill="#39ff7a"/><rect x="12" y="15" width="5" height="1" fill="#10291a"/><rect x="17" y="15" width="3" height="1" fill="#39ff7a"/><rect x="20" y="15" width="3" height="1" fill="#10291a"/><rect x="23" y="15" width="1" height="1" fill="#123b22"/><rect x="24" y="15" width="1" height="1" fill="#0b1a10"/><rect x="25" y="15" width="1" height="1" fill="#1b1712"/><rect x="26" y="15" width="1" height="1" fill="#d9cfa9"/><rect x="27" y="15" width="1" height="1" fill="#b3a77f"/><rect x="28" y="15" width="1" height="1" fill="#8c8160"/><rect x="29" y="15" width="1" height="1" fill="#b3a77f"/><rect x="30" y="15" width="1" height="1" fill="#1b1712"/><rect x="2" y="16" width="1" height="1" fill="#1b1712"/><rect x="3" y="16" width="1" height="1" fill="#ece4c6"/><rect x="4" y="16" width="1" height="1" fill="#d9cfa9"/><rect x="5" y="16" width="1" height="1" fill="#1b1712"/><rect x="6" y="16" width="1" height="1" fill="#0b1a10"/><rect x="7" y="16" width="1" height="1" fill="#123b22"/><rect x="8" y="16" width="14" height="1" fill="#0b1a10"/><rect x="22" y="16" width="2" height="1" fill="#39ff7a"/><rect x="24" y="16" width="1" height="1" fill="#0b1a10"/><rect x="25" y="16" width="1" height="1" fill="#1b1712"/><rect x="26" y="16" width="1" height="1" fill="#d9cfa9"/><rect x="27" y="16" width="1" height="1" fill="#b3a77f"/><rect x="28" y="16" width="1" height="1" fill="#8c8160"/><rect x="29" y="16" width="1" height="1" fill="#b3a77f"/><rect x="30" y="16" width="1" height="1" fill="#1b1712"/><rect x="2" y="17" width="1" height="1" fill="#1b1712"/><rect x="3" y="17" width="1" height="1" fill="#ece4c6"/><rect x="4" y="17" width="1" height="1" fill="#d9cfa9"/><rect x="5" y="17" width="1" height="1" fill="#1b1712"/><rect x="6" y="17" width="1" height="1" fill="#0b1a10"/><rect x="7" y="17" width="1" height="1" fill="#123b22"/><rect x="8" y="17" width="15" height="1" fill="#10291a"/><rect x="23" y="17" width="1" height="1" fill="#123b22"/><rect x="24" y="17" width="1" height="1" fill="#0b1a10"/><rect x="25" y="17" width="1" height="1" fill="#1b1712"/><rect x="26" y="17" width="1" height="1" fill="#d9cfa9"/><rect x="27" y="17" width="1" height="1" fill="#b3a77f"/><rect x="28" y="17" width="1" height="1" fill="#8c8160"/><rect x="29" y="17" width="1" height="1" fill="#b3a77f"/><rect x="30" y="17" width="1" height="1" fill="#1b1712"/><rect x="2" y="18" width="1" height="1" fill="#1b1712"/><rect x="3" y="18" width="1" height="1" fill="#ece4c6"/><rect x="4" y="18" width="1" height="1" fill="#d9cfa9"/><rect x="5" y="18" width="2" height="1" fill="#1b1712"/><rect x="7" y="18" width="17" height="1" fill="#0b1a10"/><rect x="24" y="18" width="2" height="1" fill="#1b1712"/><rect x="26" y="18" width="1" height="1" fill="#d9cfa9"/><rect x="27" y="18" width="1" height="1" fill="#b3a77f"/><rect x="28" y="18" width="1" height="1" fill="#8c8160"/><rect x="29" y="18" width="1" height="1" fill="#b3a77f"/><rect x="30" y="18" width="1" height="1" fill="#1b1712"/><rect x="2" y="19" width="1" height="1" fill="#1b1712"/><rect x="3" y="19" width="1" height="1" fill="#ece4c6"/><rect x="4" y="19" width="1" height="1" fill="#d9cfa9"/><rect x="5" y="19" width="21" height="1" fill="#1b1712"/><rect x="26" y="19" width="1" height="1" fill="#d9cfa9"/><rect x="27" y="19" width="1" height="1" fill="#b3a77f"/><rect x="28" y="19" width="1" height="1" fill="#8c8160"/><rect x="29" y="19" width="1" height="1" fill="#b3a77f"/><rect x="30" y="19" width="1" height="1" fill="#1b1712"/><rect x="2" y="20" width="1" height="1" fill="#1b1712"/><rect x="3" y="20" width="1" height="1" fill="#ece4c6"/><rect x="4" y="20" width="1" height="1" fill="#d9cfa9"/><rect x="5" y="20" width="5" height="1" fill="#b3a77f"/><rect x="10" y="20" width="13" height="1" fill="#d9cfa9"/><rect x="23" y="20" width="1" height="1" fill="#3ee06b"/><rect x="24" y="20" width="3" height="1" fill="#d9cfa9"/><rect x="27" y="20" width="1" height="1" fill="#b3a77f"/><rect x="28" y="20" width="1" height="1" fill="#8c8160"/><rect x="29" y="20" width="1" height="1" fill="#b3a77f"/><rect x="30" y="20" width="1" height="1" fill="#1b1712"/><rect x="2" y="21" width="1" height="1" fill="#1b1712"/><rect x="3" y="21" width="1" height="1" fill="#ece4c6"/><rect x="4" y="21" width="1" height="1" fill="#d9cfa9"/><rect x="5" y="21" width="5" height="1" fill="#8c8160"/><rect x="10" y="21" width="17" height="1" fill="#d9cfa9"/><rect x="27" y="21" width="1" height="1" fill="#b3a77f"/><rect x="28" y="21" width="1" height="1" fill="#8c8160"/><rect x="29" y="21" width="1" height="1" fill="#b3a77f"/><rect x="30" y="21" width="1" height="1" fill="#1b1712"/><rect x="2" y="22" width="1" height="1" fill="#1b1712"/><rect x="3" y="22" width="25" height="1" fill="#b3a77f"/><rect x="28" y="22" width="1" height="1" fill="#1b1712"/><rect x="2" y="23" width="27" height="1" fill="#1b1712"/><rect x="11" y="24" width="1" height="1" fill="#1b1712"/><rect x="12" y="24" width="7" height="1" fill="#b3a77f"/><rect x="19" y="24" width="1" height="1" fill="#1b1712"/><rect x="1" y="25" width="33" height="1" fill="#1b1712"/><rect x="1" y="26" width="1" height="1" fill="#1b1712"/><rect x="2" y="26" width="29" height="1" fill="#ece4c6"/><rect x="31" y="26" width="1" height="1" fill="#b3a77f"/><rect x="32" y="26" width="1" height="1" fill="#8c8160"/><rect x="33" y="26" width="1" height="1" fill="#1b1712"/><rect x="1" y="27" width="1" height="1" fill="#1b1712"/><rect x="2" y="27" width="1" height="1" fill="#ece4c6"/><rect x="3" y="27" width="28" height="1" fill="#d9cfa9"/><rect x="31" y="27" width="1" height="1" fill="#b3a77f"/><rect x="32" y="27" width="1" height="1" fill="#8c8160"/><rect x="33" y="27" width="1" height="1" fill="#1b1712"/><rect x="1" y="28" width="1" height="1" fill="#1b1712"/><rect x="2" y="28" width="1" height="1" fill="#ece4c6"/><rect x="3" y="28" width="1" height="1" fill="#d9cfa9"/><rect x="4" y="28" width="1" height="1" fill="#1b1712"/><rect x="5" y="28" width="9" height="1" fill="#3a332a"/><rect x="14" y="28" width="1" height="1" fill="#1b1712"/><rect x="15" y="28" width="2" height="1" fill="#d9cfa9"/><rect x="17" y="28" width="8" height="1" fill="#8c8160"/><rect x="25" y="28" width="2" height="1" fill="#d9cfa9"/><rect x="27" y="28" width="1" height="1" fill="#3ee06b"/><rect x="28" y="28" width="1" height="1" fill="#d9cfa9"/><rect x="29" y="28" width="1" height="1" fill="#e2483d"/><rect x="30" y="28" width="1" height="1" fill="#d9cfa9"/><rect x="31" y="28" width="1" height="1" fill="#b3a77f"/><rect x="32" y="28" width="1" height="1" fill="#8c8160"/><rect x="33" y="28" width="1" height="1" fill="#1b1712"/><rect x="1" y="29" width="1" height="1" fill="#1b1712"/><rect x="2" y="29" width="1" height="1" fill="#ece4c6"/><rect x="3" y="29" width="1" height="1" fill="#d9cfa9"/><rect x="4" y="29" width="9" height="1" fill="#1b1712"/><rect x="13" y="29" width="1" height="1" fill="#b3a77f"/><rect x="14" y="29" width="1" height="1" fill="#1b1712"/><rect x="15" y="29" width="2" height="1" fill="#d9cfa9"/><rect x="17" y="29" width="8" height="1" fill="#b3a77f"/><rect x="25" y="29" width="6" height="1" fill="#d9cfa9"/><rect x="31" y="29" width="1" height="1" fill="#b3a77f"/><rect x="32" y="29" width="1" height="1" fill="#8c8160"/><rect x="33" y="29" width="1" height="1" fill="#1b1712"/><rect x="1" y="30" width="1" height="1" fill="#1b1712"/><rect x="2" y="30" width="1" height="1" fill="#ece4c6"/><rect x="3" y="30" width="24" height="1" fill="#d9cfa9"/><rect x="27" y="30" width="3" height="1" fill="#8c8160"/><rect x="30" y="30" width="1" height="1" fill="#d9cfa9"/><rect x="31" y="30" width="1" height="1" fill="#b3a77f"/><rect x="32" y="30" width="1" height="1" fill="#8c8160"/><rect x="33" y="30" width="1" height="1" fill="#1b1712"/><rect x="1" y="31" width="1" height="1" fill="#1b1712"/><rect x="2" y="31" width="30" height="1" fill="#b3a77f"/><rect x="32" y="31" width="1" height="1" fill="#8c8160"/><rect x="33" y="31" width="1" height="1" fill="#1b1712"/><rect x="1" y="32" width="33" height="1" fill="#1b1712"/></svg>"""
LOGO_DATA_URI = "data:image/svg+xml;base64," + base64.b64encode(LOGO_SVG.encode()).decode()
CHAT_LIMIT = 200
CHAT_REFRESH_SECONDS = 2
PRESENCE_REFRESH_SECONDS = 10   # how often each open tab checks in
ONLINE_WINDOW_SECONDS = 30      # counted as online if seen within this time
MAX_MESSAGE_LEN = 500
# Spam limit for Server Chat: more than this many messages in the window = temporary chat ban.
SPAM_MAX_MESSAGES = 20
SPAM_WINDOW_SECONDS = 30
SPAM_BAN_MINUTES = 15
# Only these accounts may lift a chat ban early (other admins can see bans but not lift them).
BAN_LIFTERS = {"Shriram22"}

# One-time maintenance reset: every account except these is removed. People whose
# account was removed see RESET_MESSAGE and can sign up again with the same name.
KEEP_ACCOUNTS = {"Shriram22", "TaranTHEPRO", "CHONGYUN", "CHONGYUN_alt"}
RESET_MESSAGE = "Your account info was reset for maintenance. Please sign up again."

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
    "header_color": "#0f172a",
    "accent_color": "#3b82f6",
    "heading_color": "#0f172a",
    "text_color": "#1f2937",
    "page_color": "#ffffff",
    "background_color": "#f3f5fa",
    "text_size": "15",
}
# The previous (Google-Docs style) design. Sites still using it are moved to the new one.
OLD_DESIGN = {
    "header_color": "#1f3a5f", "accent_color": "#1a73e8", "heading_color": "#1f3a5f",
    "text_color": "#202124", "page_color": "#ffffff", "background_color": "#eef1f5",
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
            CREATE TABLE IF NOT EXISTS remember_tokens (
                token_hash TEXT PRIMARY KEY,       -- SHA-256 of the cookie value
                username   TEXT NOT NULL COLLATE NOCASE,
                expires_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS chat_bans (
                username   TEXT PRIMARY KEY COLLATE NOCASE,
                until      TEXT NOT NULL,          -- UTC time the chat ban ends
                reason     TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS login_fingerprints (
                username   TEXT NOT NULL COLLATE NOCASE,
                fp         TEXT NOT NULL,          -- scrambled IP (HMAC), never the real address
                first_seen TEXT NOT NULL,
                last_seen  TEXT NOT NULL,
                PRIMARY KEY (username, fp)
            );
            CREATE TABLE IF NOT EXISTS reset_accounts (
                username TEXT PRIMARY KEY COLLATE NOCASE,   -- removed in the maintenance reset
                reset_at TEXT NOT NULL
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
        if "mc_name" not in user_cols:
            conn.execute("ALTER TABLE users ADD COLUMN mc_name TEXT NOT NULL DEFAULT ''")
        if "appear_offline" not in user_cols:
            conn.execute("ALTER TABLE users ADD COLUMN appear_offline INTEGER NOT NULL DEFAULT 0")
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
        # Move colours still on the old Google-Docs preset to the new sleek preset
        # (colours an admin picked themselves are left alone).
        if not conn.execute("SELECT 1 FROM meta WHERE key = 'design_v2'").fetchone():
            for key, old in OLD_DESIGN.items():
                conn.execute("UPDATE settings SET value = ? WHERE key = ? AND lower(value) = ?",
                             (DEFAULT_SETTINGS[key], key, old))
            conn.execute("INSERT INTO meta(key, value) VALUES ('design_v2', ?)", (now_iso(),))
        conn.execute("DELETE FROM remember_tokens WHERE expires_at < ?", (now_iso(),))
        # The sidebar is back: restore the default sign-in message if it still has the no-sidebar wording.
        conn.execute("UPDATE settings SET value = ? WHERE key = 'chat_login_text' AND value = ?",
                     (DEFAULT_SETTINGS["chat_login_text"],
                      "Log in or create an account in the Log in / Sign up tab to join the chat."))

        # One-time maintenance reset: remove every account not in KEEP_ACCOUNTS.
        # Their remember-me tokens are kept on purpose so we can tell them what happened.
        if not conn.execute("SELECT 1 FROM meta WHERE key = 'account_reset_v1'").fetchone():
            keep = {k.lower() for k in KEEP_ACCOUNTS}
            removed = [r["username"] for r in conn.execute("SELECT username FROM users")
                       if r["username"].lower() not in keep]
            for name in removed:
                conn.execute("INSERT OR REPLACE INTO reset_accounts(username, reset_at) VALUES (?,?)",
                             (name, now_iso()))
                conn.execute("DELETE FROM users WHERE username = ?", (name,))
                conn.execute("DELETE FROM presence WHERE username = ?", (name,))
            conn.execute("INSERT INTO meta(key, value) VALUES ('account_reset_v1', ?)", (now_iso(),))

        # One-time clean-up of the starter text from an older version.
        if not conn.execute("SELECT 1 FROM meta WHERE key = 'v3_cleanup'").fetchone():
            conn.execute("DELETE FROM updates WHERE author = 'TG Server Team'")
            conn.execute("INSERT INTO meta(key, value) VALUES ('v3_cleanup', ?)", (now_iso(),))


def to_eastern(iso: str) -> datetime:
    """Stored times are UTC; everything on the site is shown in US Eastern time."""
    dt = datetime.fromisoformat(iso)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(EASTERN)


def fmt_time(iso: str | None) -> str:
    """e.g. 'Dec 02, 2026 · 4:10 PM EST'."""
    try:
        dt = to_eastern(iso)
        return dt.strftime("%b %d, %Y · ") + dt.strftime("%I:%M %p %Z").lstrip("0")
    except Exception:
        return iso or ""


def fmt_clock(iso: str) -> str:
    """Short time for chat bubbles, e.g. '4:10 PM'."""
    try:
        return to_eastern(iso).strftime("%I:%M %p").lstrip("0")
    except Exception:
        return iso


def fmt_day(iso: str) -> str:
    """Chat date divider: 'Today', 'Yesterday', or a date (Eastern time)."""
    try:
        d = to_eastern(iso).date()
    except Exception:
        return ""
    today = datetime.now(EASTERN).date()
    if d == today:
        return "Today"
    if d == today - timedelta(days=1):
        return "Yesterday"
    return d.strftime("%B %d, %Y")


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
    with db() as conn:   # signed up again after the maintenance reset
        conn.execute("DELETE FROM reset_accounts WHERE username = ?", (username,))
    st.session_state.pop("reset_notice", None)
    return None


def login(username: str, password: str) -> str | None:
    with db() as conn:
        row = conn.execute(
            "SELECT username, pw_hash, salt FROM users WHERE username = ?", (username.strip(),)
        ).fetchone()
    if row and hmac.compare_digest(row["pw_hash"], hash_pw(password, row["salt"])):
        return row["username"]
    return None


def was_reset(username: str | None) -> bool:
    """True if this name's account was removed in the maintenance reset (and not re-created)."""
    if not username:
        return False
    with db() as conn:
        return bool(conn.execute(
            "SELECT 1 FROM reset_accounts r WHERE r.username = ? "
            "AND NOT EXISTS (SELECT 1 FROM users u WHERE u.username = r.username)",
            (username.strip(),)).fetchone())


def reset_user_for_token(token: str | None) -> str | None:
    """If a remember-me cookie belongs to a reset account, return that name (and forget the token)."""
    if not isinstance(token, str) or not token:
        return None
    with db() as conn:
        row = conn.execute("SELECT username FROM remember_tokens WHERE token_hash = ?",
                           (_token_hash(token),)).fetchone()
    if row and was_reset(row["username"]):
        forget_token(token)
        return row["username"]
    return None


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_remember_token(username: str) -> str:
    """New random token for the browser cookie; only its hash is stored."""
    token = secrets.token_urlsafe(32)
    expires = (datetime.now(timezone.utc) + timedelta(days=REMEMBER_DAYS)).isoformat(timespec="seconds")
    with db() as conn:
        conn.execute("INSERT INTO remember_tokens(token_hash, username, expires_at) VALUES (?,?,?)",
                     (_token_hash(token), username, expires))
    return token


def user_from_token(token: str | None) -> str | None:
    if not isinstance(token, str) or not token:
        return None
    with db() as conn:
        row = conn.execute(
            "SELECT u.username FROM remember_tokens t JOIN users u ON u.username = t.username "
            "WHERE t.token_hash = ? AND t.expires_at > ?",
            (_token_hash(token), now_iso()),
        ).fetchone()
    return row["username"] if row else None


def forget_token(token: str | None) -> None:
    if isinstance(token, str) and token:
        with db() as conn:
            conn.execute("DELETE FROM remember_tokens WHERE token_hash = ?", (_token_hash(token),))


def forget_all_tokens(username: str) -> None:
    with db() as conn:
        conn.execute("DELETE FROM remember_tokens WHERE username = ?", (username,))


def change_password(username: str, current: str, new: str) -> str | None:
    """Returns an error message, or None on success. Logs out every remembered device."""
    if not login(username, current):
        return "Your current password is wrong."
    if len(new) < 6:
        return "The new password must be at least 6 characters."
    salt = secrets.token_hex(16)
    with db() as conn:
        conn.execute("UPDATE users SET pw_hash = ?, salt = ? WHERE username = ?",
                     (hash_pw(new, salt), salt, username))
    forget_all_tokens(username)
    return None


def delete_account(username: str) -> None:
    """Removes the account. Their old chat messages and votes stay, like on WhatsApp."""
    with db() as conn:
        conn.execute("DELETE FROM users WHERE username = ?", (username,))
        conn.execute("DELETE FROM presence WHERE username = ?", (username,))
    forget_all_tokens(username)
    profiles.clear()


def set_browser_cookie(value: str | None) -> None:
    """Save (or, with None, remove) the remember-me cookie in the visitor's browser."""
    if value is None:
        cookie = f"{REMEMBER_COOKIE}=; path=/; max-age=0; SameSite=Lax"
    else:
        cookie = f"{REMEMBER_COOKIE}={value}; path=/; max-age={REMEMBER_DAYS * 86400}; SameSite=Lax"
    components.html(
        "<script>"
        f"var c = {json.dumps(cookie)};"
        "try { if (window.parent.location.protocol === 'https:') c += '; Secure'; } catch (e) {}"
        "window.parent.document.cookie = c;"
        "</script>",
        height=0,
    )


def log_in(username: str, remember: bool) -> None:
    st.session_state["user"] = username
    if remember:
        st.session_state["cookie_action"] = ("set", create_remember_token(username))


def log_out(everywhere: bool = False) -> None:
    user = current_user()
    forget_token(st.context.cookies.get(REMEMBER_COOKIE))
    if everywhere and user:
        forget_all_tokens(user)
    st.session_state.pop("user", None)
    st.session_state["logged_out"] = True          # don't log straight back in from the old cookie
    st.session_state["cookie_action"] = ("clear", None)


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
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

html, body, .stApp, .stMarkdown, p, li, td, th, label, input, textarea, button, h1, h2, h3, h4 {
    font-family: 'Inter', 'Segoe UI', Roboto, Arial, sans-serif !important;
}
.stApp { background: $background_color; }

/* Full-width page with a flat sidebar; hide Streamlit's menu/toolbar but keep the sidebar toggle */
[data-testid="stHeader"] { background: transparent !important; }
[data-testid="stToolbar"], #MainMenu, footer, [data-testid="stDecoration"] { display: none !important; }
section[data-testid="stSidebar"] { background: $page_color; border-right: 1px solid #dfe3ea; box-shadow: none !important; }
section[data-testid="stSidebar"] .tg-side-title {
    font-size: 12px; font-weight: 700; letter-spacing: .12em; text-transform: uppercase; color: #5b6472;
    margin: 4px 0 8px;
}
.block-container { max-width: none !important; padding: 0 56px 48px !important; }
@media (max-width: 760px) { .block-container { padding: 0 16px 32px !important; } }

/* ---- Header band (full width, flat) ---- */
.tg-header {
    position: relative; margin: -1rem -56px 0; padding: 56px 56px 46px; text-align: center;
    background: linear-gradient(160deg, $header_color 0%, color-mix(in srgb, $header_color 78%, $accent_color) 100%);
    border-bottom: 4px solid $accent_color;
}
.tg-header::after {   /* faint block grid */
    content: ""; position: absolute; inset: 0; pointer-events: none; opacity: .06;
    background-image: linear-gradient(#fff 1px, transparent 1px), linear-gradient(90deg, #fff 1px, transparent 1px);
    background-size: 32px 32px;
}
.tg-header > * { position: relative; z-index: 1; }
.tg-logo { width: 104px; height: 104px; margin: 0 auto 10px; display: block; image-rendering: pixelated;
            filter: drop-shadow(0 10px 16px rgba(0,0,0,.4)); }
.tg-kicker { color: $title_color; opacity: .75; font-size: 12.5px; font-weight: 600; letter-spacing: .3em;
             text-transform: uppercase; margin-bottom: 12px; }
.tg-title {
    font-family: 'Inter', sans-serif !important;
    font-size: ${title_size}px; font-weight: 800; color: $title_color; line-height: 1.05;
    letter-spacing: -0.025em; margin: 0;
}
.tg-header p.tg-subtitle { color: $title_color !important; opacity: .85; font-size: 18px !important;
                           margin: 14px auto 0; max-width: 680px; line-height: 1.55; }
.tg-chips { display: flex; flex-wrap: wrap; justify-content: center; gap: 10px; margin-top: 22px; }
.tg-pill {
    display: inline-flex; align-items: center; gap: 8px; padding: 6px 14px; border-radius: 4px;
    border: 1px solid rgba(255,255,255,.35); color: $title_color;
    font-size: 13px; font-weight: 600; letter-spacing: .04em;
}
.tg-pill .live { width: 8px; height: 8px; border-radius: 50%; background: #22c55e; }
.tg-pill code { background: none; color: inherit; font-size: 13px; padding: 0; font-weight: 700; }
@media (max-width: 760px) {
    .tg-header { margin: -1rem -16px 0; padding: 36px 16px 30px; }
    .tg-title { font-size: calc(${title_size}px * .6); }
}

/* ---- Text ---- */
.stMarkdown p, .stMarkdown li { font-size: ${text_size}px; line-height: 1.7; color: $text_color; }
.stMarkdown h1, .stMarkdown h2, .stMarkdown h3, .stMarkdown h4, h1, h2, h3 {
    font-family: 'Inter', sans-serif !important; color: $heading_color !important;
}
.tg-section-title {
    font-family: 'Inter', sans-serif; font-size: 26px; font-weight: 700; color: $heading_color;
    margin: 8px 0 18px; padding-bottom: 10px; border-bottom: 1px solid #dfe3ea;
}

/* ---- Tabs: flat navigation bar spanning the page ---- */
.stTabs [role="tablist"] {
    gap: 4px; flex-wrap: wrap; background: $page_color; border-bottom: 1px solid #dfe3ea !important;
    margin: 0 -56px; padding: 0 56px;
}
@media (max-width: 760px) { .stTabs [role="tablist"] { margin: 0 -16px; padding: 0 16px; } }
.stTabs [role="tab"] {
    padding: 14px 16px !important; height: auto !important; border-radius: 0 !important;
    border-bottom: 3px solid transparent; background: transparent; cursor: pointer;
}
.stTabs [role="tab"] p { font-size: 15px !important; font-weight: 600 !important; color: #5b6472 !important; }
.stTabs [role="tab"]:hover p { color: $heading_color !important; }
.stTabs [role="tab"][aria-selected="true"] { border-bottom-color: $accent_color; }
.stTabs [role="tab"][aria-selected="true"] p { color: $heading_color !important; }
.stTabs .react-aria-SelectionIndicator { display: none !important; }
.stTabs [role="tabpanel"] { padding-top: 26px; }
/* Tabs inside a tab (e.g. Server Chat / Staff Chat) stay compact */
.stTabs .stTabs [role="tablist"] { margin: 0; padding: 0; background: transparent; }

/* ---- Cards: flat, bordered ---- */
.tg-card {
    background: $page_color; border: 1px solid #dfe3ea; border-radius: 6px; padding: 16px 18px; margin-bottom: 16px;
}
.tg-card h4 {
    margin: 0 0 8px !important; padding: 0 !important; line-height: 1.4 !important;
    font-family: 'Inter', sans-serif !important; font-size: 12px !important; font-weight: 700;
    color: #5b6472 !important; letter-spacing: .12em; text-transform: uppercase;
}
[data-testid="stVerticalBlockBorderWrapper"] { border-radius: 6px !important; border-color: #dfe3ea !important; background: $page_color; }
.tg-row { display: flex; justify-content: space-between; padding: 9px 0;
          border-bottom: 1px solid #eef1f5; font-size: 14px; gap: 10px; }
.tg-row:last-child { border-bottom: none; }
.tg-row .k { color: #5b6472; }
.tg-row .val { color: $text_color; font-weight: 600; text-align: right; word-break: break-all; }
.tg-staff { display: flex; align-items: center; gap: 10px; padding: 6px 0; font-size: 14px; }
.tg-staff img { width: 26px; height: 26px; border-radius: 4px; image-rendering: pixelated; }
.tg-staff .n { color: $text_color; font-weight: 500; }
.tg-dot { width: 8px; height: 8px; border-radius: 50%; background: #22c55e; flex: none; }

.tg-badge {
    display: inline-block; padding: 0 7px; border-radius: 3px; margin-left: 6px; vertical-align: middle;
    font-size: 10.5px; font-weight: 700; letter-spacing: .06em; text-transform: uppercase;
    color: $accent_color; border: 1px solid color-mix(in srgb, $accent_color 45%, transparent);
}
.tg-meta { font-size: 13px; color: #5b6472; }
.tg-empty { color: #8a93a3; padding: 3rem 0; text-align: center; font-style: italic; }
.tg-footer { margin: 48px -56px -48px; padding: 22px 56px; text-align: center; font-size: 12.5px;
             color: #8a93a3; line-height: 1.7; border-top: 1px solid #dfe3ea; background: $page_color; }

/* ---- Widgets ---- */
.stButton button, .stFormSubmitButton button { border-radius: 4px !important; font-weight: 600; }
.stTextInput input, .stTextArea textarea, [data-baseweb="select"] > div { border-radius: 4px !important; }
[data-testid="stExpander"] details { border-radius: 6px !important; border-color: #dfe3ea !important; background: $page_color; }
[data-testid="stBaseButton-primary"], [data-testid="stBaseButton-primaryFormSubmit"] {
    background: $accent_color !important; border-color: $accent_color !important; color: #fff !important;
}
[data-testid="stBaseButton-primary"]:hover, [data-testid="stBaseButton-primaryFormSubmit"]:hover { filter: brightness(.92); }
[data-testid="stBaseButton-secondary"]:hover, [data-testid="stBaseButton-secondaryFormSubmit"]:hover {
    border-color: $accent_color !important; color: $accent_color !important;
}

/* ---- Active players ---- */
.tg-players { width: 100%; border-collapse: collapse; font-size: 14.5px; background: $page_color; border: 1px solid #dfe3ea; }
.tg-players th { text-align: left; background: #f5f7fa; color: #5b6472; font-size: 12px; font-weight: 700;
                 text-transform: uppercase; letter-spacing: .1em; padding: 11px 14px; border-bottom: 1px solid #dfe3ea; }
.tg-players td { padding: 10px 14px; border-bottom: 1px solid #eef1f5; color: $text_color; vertical-align: middle; }
.tg-players td img { width: 26px; height: 26px; border-radius: 4px; image-rendering: pixelated; vertical-align: middle; margin-right: 10px; }
.tg-rank { display: inline-block; padding: 2px 10px; border-radius: 3px; color: #fff;
           font-size: 11px; font-weight: 700; letter-spacing: .06em; text-transform: uppercase; }
.tg-banned { text-decoration: line-through; color: #8a93a3 !important; }
.tg-counts { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 14px; }
.tg-counts span { font-size: 13px; background: $page_color; border: 1px solid #dfe3ea;
                  border-radius: 4px; padding: 4px 12px 4px 4px; color: $text_color; }

/* ---- Voting ---- */
.tg-poll-tag { display: inline-block; font-size: 10.5px; font-weight: 700; letter-spacing: .08em; text-transform: uppercase;
               padding: 2px 9px; margin-right: 6px; border-radius: 3px; border: 1px solid #dfe3ea; color: #5b6472; }
.tg-poll-tag.staff { border-color: $accent_color; color: $accent_color; }
.tg-poll-tag.closed { background: $header_color; border-color: $header_color; color: #fff; }
.tg-bar-row { margin: 12px 0; }
.tg-bar-label { display: flex; justify-content: space-between; font-size: 14px; color: $text_color; margin-bottom: 6px; }
.tg-bar-label .mine { font-weight: 700; }
.tg-bar { height: 10px; background: #eef1f5; border-radius: 2px; overflow: hidden; }
.tg-bar > div { height: 100%; background: $accent_color; }
.tg-bar.win > div { background: $header_color; }

/* ---- Chat (WhatsApp layout, site colours) ---- */
.wa { border: 1px solid #dfe3ea; border-radius: 6px; overflow: hidden; }
.wa-head { background: $header_color; color: $title_color; padding: 12px 16px; display: flex; align-items: center; gap: 12px; }
.wa-head .ic { width: 38px; height: 38px; border-radius: 50%; background: rgba(255,255,255,.16);
               display: flex; align-items: center; justify-content: center; font-weight: 700; font-size: 16px;
               font-family: 'Inter', sans-serif; }
.wa-head .t { font-weight: 700; font-size: 16px; line-height: 1.2; }
.wa-head .s { font-size: 13px; opacity: .85; }
.wa-body {
    height: 520px; overflow-y: auto; display: flex; flex-direction: column-reverse;   /* stays scrolled to the newest */
    padding: 10px 4%; background-color: color-mix(in srgb, $accent_color 4%, $background_color);
    background-image: radial-gradient(color-mix(in srgb, $accent_color 12%, transparent) 1px, transparent 1px);
    background-size: 18px 18px;
}
.wa-list { display: flex; flex-direction: column; }
.wa-day { align-self: center; background: #fff; color: #5b6472; font-size: 12.5px; font-weight: 600;
          padding: 4px 12px; border-radius: 4px; margin: 12px 0 6px; border: 1px solid #e3e7ee; }
.wa-row { display: flex; align-items: flex-start; gap: 6px; margin-top: 2px; }
.wa-row.first { margin-top: 10px; }
.wa-row.me { justify-content: flex-end; }
.wa-av { width: 28px; height: 28px; border-radius: 50%; image-rendering: pixelated; flex: none; }
.wa-av.blank { visibility: hidden; }
.wa-b { position: relative; max-width: min(70%, 620px); padding: 6px 9px 7px; border-radius: 7px;
        background: #fff; color: #111b21; font-size: 14.5px; line-height: 1.45; box-shadow: 0 1px .5px rgba(11,20,26,.12); }
.wa-row.me .wa-b { background: color-mix(in srgb, $accent_color 14%, #ffffff); }
.wa-row.first.them .wa-b { border-top-left-radius: 0; }
.wa-row.first.me .wa-b { border-top-right-radius: 0; }
.wa-row.first.them .wa-b::before { content: ""; position: absolute; top: 0; left: -8px;
    border-top: 8px solid #fff; border-left: 8px solid transparent; }
.wa-row.first.me .wa-b::before { content: ""; position: absolute; top: 0; right: -8px;
    border-top: 8px solid color-mix(in srgb, $accent_color 14%, #ffffff); border-right: 8px solid transparent; }
.wa-name { font-size: 13px; font-weight: 700; margin-bottom: 1px; }
.wa-name .tg-badge { font-size: 9px; padding: 0 5px; }
.wa-text { white-space: pre-wrap; word-wrap: break-word; overflow-wrap: anywhere; }
.wa-time { float: right; font-size: 11px; color: #5b6472; margin: 7px 0 -3px 12px; white-space: nowrap; }
.wa-empty { align-self: center; margin: auto; background: #fff; color: #5b6472; font-size: 13px;
            padding: 8px 14px; border-radius: 4px; border: 1px solid #e3e7ee; }

/* ---- Head picker grid ---- */
.tg-head-img { text-align: center; }
.tg-head-img img { width: 52px; height: 52px; image-rendering: pixelated; border-radius: 4px; }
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
def profiles() -> dict[str, dict]:
    """username (lower-case) -> profile settings for every account."""
    with db() as conn:
        rows = conn.execute("SELECT username, avatar, mc_name, appear_offline, created_at FROM users").fetchall()
    return {
        r["username"].lower(): {
            "avatar": r["avatar"] if r["avatar"] in HEAD_KEYS else "",
            "mc_name": r["mc_name"],
            "offline": bool(r["appear_offline"]),
            "created_at": r["created_at"],
        }
        for r in rows
    }


def profile(name: str | None) -> dict:
    return profiles().get((name or "").lower(), {"avatar": "", "mc_name": "", "offline": False, "created_at": ""})


def head_src(key: str, size: int = 32) -> str:
    """Image URL for a mob head key, or for a Minecraft player's skin when given their name."""
    return f"https://mc-heads.net/avatar/{key}/{size}"


def avatar_url(name: str, size: int = 32) -> str:
    """Chosen mob head, else the skin of their Minecraft name, else of their username."""
    p = profile(name)
    return head_src(p["avatar"] or p["mc_name"] or name, size)


def update_profile(user: str, **fields) -> None:
    allowed = {"avatar", "mc_name", "appear_offline"}
    with db() as conn:
        for k, v in fields.items():
            if k in allowed:
                conn.execute(f"UPDATE users SET {k} = ? WHERE username = ?", (v, user))
    profiles.clear()


def set_avatar(user: str, key: str) -> None:
    if key in HEAD_KEYS:
        update_profile(user, avatar=key)


def head_picker() -> None:
    """Grid of heads to choose from, shown inside the Account tab."""
    user = current_user()
    if not user:
        return
    current = profile(user)["avatar"]
    own = profile(user)["mc_name"] or user
    st.caption("Pick the head shown next to your name in chat and around the website.")
    per_row = 8
    for start in range(0, len(HEAD_CHOICES), per_row):
        cols = st.columns(per_row)
        for col, (key, label) in zip(cols, HEAD_CHOICES[start:start + per_row]):
            with col:
                st.markdown(f'<div class="tg-head-img"><img src="{head_src(key or own, 64)}" alt=""></div>',
                            unsafe_allow_html=True)
                chosen = key == current
                if st.button(label, key=f"head_{key or 'own'}", icon=":material/check:" if chosen else None,
                             use_container_width=True, type="primary" if chosen else "secondary"):
                    set_avatar(user, key)
                    st.rerun()


# ---------------------------------------------------------------------------
# Header & footer
# ---------------------------------------------------------------------------
def header(s: dict) -> None:
    names, guests = online_people()
    chips = [f'<span class="tg-pill"><span class="live"></span>{len(names) + guests} online now</span>']
    if s["pill_text"].strip():
        chips.insert(0, f'<span class="tg-pill">{esc(s["pill_text"])}</span>')
    if s["server_ip"].strip():
        chips.append(f'<span class="tg-pill">IP&nbsp;<code>{esc(s["server_ip"])}</code></span>')
    subtitle = f'<p class="tg-subtitle">{esc(s["subtitle"])}</p>' if s["subtitle"].strip() else ""
    st.markdown(
        '<div class="tg-header">'
        f'<img class="tg-logo" src="{LOGO_DATA_URI}" alt="">'
        '<div class="tg-kicker">Official Eaglercraft Server</div>'
        f'<div class="tg-title">{esc(s["site_title"])}</div>{subtitle}'
        f'<div class="tg-chips">{"".join(chips)}</div></div>',
        unsafe_allow_html=True,
    )


def footer(s: dict) -> None:
    lines = [esc(x) for x in (s["footer_text"], s["disclaimer"]) if x.strip()]
    if lines:
        st.markdown(f'<div class="tg-footer">{"<br>".join(lines)}</div>', unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Sidebar: account + staff panel
# ---------------------------------------------------------------------------
def sidebar_panel(s: dict) -> None:
    """The sidebar: account, who's online, and staff tools. Flat, no pop-ups."""
    user = current_user()
    st.markdown('<div class="tg-side-title">Account</div>', unsafe_allow_html=True)
    if user:
        st.markdown(
            f'<div class="tg-staff"><img src="{avatar_url(user)}">'
            f'<span class="n"><b>{esc(user)}</b></span>{badge_html(user)}</div>',
            unsafe_allow_html=True,
        )
        st.caption("Change your head, profile and password in the "
                   f"**{user}** tab on the page.")
        if st.button("Log out", icon=":material/logout:", use_container_width=True, key="side_logout"):
            log_out()
            st.rerun()
    else:
        if st.session_state.get("reset_notice"):
            st.error(RESET_MESSAGE, icon=":material/restart_alt:")
        login_forms()

    st.divider()
    online_panel()

    if is_mod():
        st.divider()
        st.markdown(f'<div class="tg-side-title">{"Admin Panel" if is_admin() else "Moderator Panel"}</div>',
                    unsafe_allow_html=True)
        manage_tabs_panel()
        if is_admin():
            admin_panels(s)
            alt_check_panel()


def login_forms() -> None:
    """Log in / Sign up for visitors who aren't logged in (shown in the sidebar)."""
    c_login, c_signup = st.tabs(["Log in", "Sign up"])
    with c_login:
        with st.form("login_form"):
            u = st.text_input("Username")
            p = st.text_input("Password", type="password")
            remember = st.checkbox("Remember me", help=f"Stay logged in on this device for {REMEMBER_DAYS} days.")
            if st.form_submit_button("Log in", use_container_width=True, type="primary"):
                name = login(u, p)
                if name:
                    log_in(name, remember)
                    st.rerun()
                elif was_reset(u):
                    st.session_state["reset_notice"] = u.strip()
                    st.error(RESET_MESSAGE, icon=":material/restart_alt:")
                else:
                    st.error("Wrong username or password.")
    with c_signup:
        with st.form("signup_form"):
            u = st.text_input("Choose a username")
            p = st.text_input("Choose a password", type="password")
            p2 = st.text_input("Confirm password", type="password")
            code = st.text_input("Staff code (staff only)", type="password",
                                 help="Only needed for staff accounts.")
            remember = st.checkbox("Remember me", key="remember_signup",
                                   help=f"Stay logged in on this device for {REMEMBER_DAYS} days.")
            if st.form_submit_button("Create account", use_container_width=True, type="primary"):
                if p != p2:
                    st.error("Passwords don't match.")
                else:
                    err = register(u, p, code)
                    if err:
                        st.error(err)
                    else:
                        log_in(login(u, p), remember)
                        st.rerun()


def account_tab() -> None:
    """Everything that used to be in the sidebar and the settings pop-up."""
    user = current_user()
    if not user:
        login_forms()
        return

    p = profile(user)
    joined = fmt_time(p["created_at"]).split(" · ")[0] if p["created_at"] else "—"
    role = "Admin" if is_admin() else (player_rank(user) or "Member")
    top, out = st.columns([5, 1])
    top.markdown(
        f'<div class="tg-staff"><img src="{avatar_url(user, 64)}" style="width:52px;height:52px">'
        f'<div><div style="font-weight:700;font-size:19px">{esc(user)} {badge_html(user)}</div>'
        f'<div class="tg-meta">{esc(role)} · Joined {esc(joined)}</div></div></div>',
        unsafe_allow_html=True,
    )
    if out.button("Log out", icon=":material/logout:", use_container_width=True):
        log_out()
        st.rerun()

    t_head, t_profile, t_security, t_danger = st.tabs(
        ["Head", "Profile", "Password & devices", "Delete account"])

    with t_head:
        head_picker()

    with t_profile:
        with st.form("profile_form"):
            mc = st.text_input(
                "Minecraft username", value=p["mc_name"], max_chars=16,
                help="Used for your head when you pick 'My skin'. Leave blank to use your website username.",
            )
            offline = st.toggle("Appear offline", value=p["offline"],
                                help="Hide yourself from the 'Online now' list.")
            if st.form_submit_button("Save profile", type="primary"):
                mc = mc.strip()
                if mc and not re.fullmatch(r"[A-Za-z0-9_]{3,16}", mc):
                    st.error("Minecraft usernames are 3–16 letters, numbers or underscores.")
                else:
                    update_profile(user, mc_name=mc, appear_offline=int(offline))
                    st.rerun()

    with t_security:
        with st.form("password_form", clear_on_submit=True):
            cur = st.text_input("Current password", type="password")
            new = st.text_input("New password", type="password")
            new2 = st.text_input("Confirm new password", type="password")
            if st.form_submit_button("Change password", type="primary"):
                if new != new2:
                    st.error("The new passwords don't match.")
                else:
                    err = change_password(user, cur, new)
                    if err:
                        st.error(err)
                    else:
                        st.session_state["cookie_action"] = ("clear", None)
                        st.success("Password changed. Other devices have been logged out.")
        st.markdown("**Remembered devices**")
        st.caption("Log out on every phone and computer where you ticked 'Remember me', including this one.")
        if st.button("Log out of all devices", icon=":material/devices:"):
            log_out(everywhere=True)
            st.rerun()

    with t_danger:
        st.warning("This permanently deletes your account. Your old chat messages and votes stay on the site.",
                   icon=":material/warning:")
        confirm = st.text_input(f"Type your username ({user}) to confirm")
        if st.button("Delete my account", type="primary", disabled=confirm.strip() != user):
            delete_account(user)
            log_out()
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


def admin_panels(s: dict, part: str = "all") -> None:
    if part in ("all", "text"):
        _site_text_panel(s)
    if part in ("all", "boxes"):
        _home_boxes_panel(s)
    if part in ("all", "design"):
        _design_panel(s)


def _site_text_panel(s: dict) -> None:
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



def _home_boxes_panel(s: dict) -> None:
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



def _design_panel(s: dict) -> None:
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
    main_col, side_col = st.columns([5, 2], gap="large")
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
                with st.expander("Edit this update", icon=":material/edit:"):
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
                if st.button("Delete update", key=f"del_update_{post['id']}", icon=":material/delete:"):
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
            c1, c2, _ = st.columns([1, 1, 3])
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
            with st.expander("Who voted", icon=":material/group:"):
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
def online_people() -> tuple[list[str], int]:
    """(logged-in names, number of visitors not logged in) seen in the last 30 seconds.
    People who chose 'Appear offline' are left out."""
    cutoff = datetime.now(timezone.utc).timestamp() - ONLINE_WINDOW_SECONDS
    with db() as conn:
        rows = conn.execute("SELECT username, last_seen FROM presence").fetchall()
    online = [r for r in rows if datetime.fromisoformat(r["last_seen"]).timestamp() >= cutoff]
    # A person with several tabs open is only listed once.
    names = sorted({r["username"] for r in online
                    if r["username"] and not profile(r["username"])["offline"]}, key=str.lower)
    guests = sum(1 for r in online if not r["username"])
    return names, guests


def _you_label(name: str) -> str:
    if name != current_user():
        return ""
    return " (you, hidden)" if profile(name)["offline"] else " (you)"


def record_presence() -> None:
    """Note that this browser tab is open right now."""
    sid = st.session_state.setdefault("presence_id", secrets.token_hex(12))
    now = datetime.now(timezone.utc)
    with db() as conn:
        conn.execute(
            "INSERT INTO presence(session_id, username, last_seen) VALUES (?,?,?) "
            "ON CONFLICT(session_id) DO UPDATE SET username = excluded.username, last_seen = excluded.last_seen",
            (sid, current_user(), now.isoformat(timespec="seconds")),
        )
        # Forget tabs that closed more than a day ago.
        conn.execute("DELETE FROM presence WHERE last_seen < ?",
                     (datetime.fromtimestamp(now.timestamp() - 86400, timezone.utc).isoformat(timespec="seconds"),))


@st.fragment(run_every=PRESENCE_REFRESH_SECONDS)
def online_panel() -> None:
    """Keep this tab marked as online, then list everyone currently online."""
    record_presence()
    names, guests = online_people()
    me = current_user()
    if me and profile(me)["offline"] and me not in names:
        names = sorted(names + [me], key=str.lower)   # you still see yourself

    people = "".join(
        f'<div class="tg-staff"><span class="tg-dot"></span><img src="{avatar_url(n)}" alt="">'
        f'<span class="n">{esc(n)}{_you_label(n)}</span>{badge_html(n)}</div>'
        for n in names
    )
    if guests:
        people += (f'<div class="tg-meta" style="padding:6px 0">+ {guests} visitor'
                   f'{"s" if guests != 1 else ""} not logged in</div>')
    people = people or '<div class="tg-meta">Nobody else is here right now.</div>'
    st.markdown(f'<div class="tg-card"><h4>Online now · {len(names) + guests}</h4>{people}</div>',
                unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Alt-account check (scrambled IP fingerprints)
# ---------------------------------------------------------------------------
def visitor_ip() -> str | None:
    """The visitor's IP: the address forwarded by a host's proxy (Streamlit Cloud),
    else the direct connection. None on localhost or if unknown."""
    try:
        fwd = st.context.headers.get("X-Forwarded-For")
    except Exception:
        fwd = None
    if isinstance(fwd, str) and fwd.strip():
        return fwd.split(",")[0].strip()
    try:
        ip = st.context.ip_address
    except Exception:
        ip = None
    return ip if isinstance(ip, str) and ip else None


def _fp_salt() -> bytes:
    """Secret random key used to scramble IPs, created once per database."""
    with db() as conn:
        row = conn.execute("SELECT value FROM meta WHERE key = 'fp_salt'").fetchone()
        if row:
            return row["value"].encode()
        salt = secrets.token_hex(32)
        conn.execute("INSERT INTO meta(key, value) VALUES ('fp_salt', ?)", (salt,))
        return salt.encode()


def ip_fingerprint(ip: str) -> str:
    """One-way scramble: the same IP always gives the same code, but the code can't be turned back into the IP."""
    return hmac.new(_fp_salt(), ip.encode(), hashlib.sha256).hexdigest()[:16]


def record_login_fingerprint(user: str) -> None:
    """Once per visit, remember which (scrambled) network a logged-in account used."""
    if st.session_state.get("fp_recorded_for") == user:
        return
    st.session_state["fp_recorded_for"] = user
    ip = visitor_ip()
    if not ip:
        return
    now = now_iso()
    with db() as conn:
        conn.execute(
            "INSERT INTO login_fingerprints(username, fp, first_seen, last_seen) VALUES (?,?,?,?) "
            "ON CONFLICT(username, fp) DO UPDATE SET last_seen = excluded.last_seen",
            (user, ip_fingerprint(ip), now, now),
        )


def alt_check_panel() -> None:
    """Read-only view for admins: accounts that have logged in from the same network."""
    with st.expander("Alt account check", icon=":material/policy:"):
        st.caption("Accounts that logged in from the same network (scrambled IP). Read-only. "
                   "A match is a hint, not proof: family Wi-Fi, schools and phone networks can share an IP.")
        with db() as conn:
            rows = conn.execute(
                "SELECT fp, username, last_seen FROM login_fingerprints WHERE fp IN ("
                "  SELECT fp FROM login_fingerprints GROUP BY fp HAVING COUNT(DISTINCT username) > 1"
                ") ORDER BY fp, last_seen DESC"
            ).fetchall()
            accounts = [r["username"] for r in conn.execute(
                "SELECT DISTINCT username FROM login_fingerprints ORDER BY username COLLATE NOCASE")]

        # Look up one account
        if accounts:
            who = st.selectbox("Check an account", accounts, key="alt_lookup")
            with db() as conn:
                linked = conn.execute(
                    "SELECT DISTINCT b.username FROM login_fingerprints a JOIN login_fingerprints b "
                    "ON a.fp = b.fp AND b.username != a.username WHERE a.username = ? "
                    "ORDER BY b.username COLLATE NOCASE", (who,)).fetchall()
            if linked:
                names = ", ".join(f"**{esc(r['username'])}**" for r in linked)
                st.markdown(f"Shares a network with: {names}")
            else:
                st.markdown("No other accounts share a network with this one.")
        else:
            st.markdown('<div class="tg-meta">No logins recorded yet.</div>', unsafe_allow_html=True)

        # All groups
        if rows:
            st.markdown("**All shared networks**")
            groups: dict[str, list] = {}
            for r in rows:
                groups.setdefault(r["fp"], []).append(r)
            for i, members in enumerate(groups.values(), 1):
                people = "".join(
                    f'<div class="tg-staff"><img src="{avatar_url(m["username"])}" alt="">'
                    f'<span class="n">{esc(m["username"])}</span>'
                    f'<span class="tg-meta">&nbsp;· last {fmt_time(m["last_seen"]).split(" · ")[0]}</span></div>'
                    for m in members
                )
                st.markdown(f'<div class="tg-card"><h4>Network {i} · {len(members)} accounts</h4>{people}</div>',
                            unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Chat spam limit
# ---------------------------------------------------------------------------
def chat_ban_until(user: str) -> datetime | None:
    """When this user's temporary chat ban ends, or None if they aren't banned."""
    with db() as conn:
        row = conn.execute("SELECT until FROM chat_bans WHERE username = ?", (user,)).fetchone()
    if not row:
        return None
    until = datetime.fromisoformat(row["until"])
    return until if until > datetime.now(timezone.utc) else None


def is_spamming(user: str) -> bool:
    """True if sending one more message would go over the limit.
    If so, the user gets a temporary chat ban. This applies to everyone, admins included."""
    now = datetime.now(timezone.utc)
    since = (now - timedelta(seconds=SPAM_WINDOW_SECONDS)).isoformat(timespec="seconds")
    with db() as conn:
        recent = conn.execute(
            "SELECT COUNT(*) FROM chat WHERE username = ? AND channel = 'server' AND created_at >= ?",
            (user, since),
        ).fetchone()[0]
        if recent < SPAM_MAX_MESSAGES:
            return False
        until = (now + timedelta(minutes=SPAM_BAN_MINUTES)).isoformat(timespec="seconds")
        conn.execute(
            "INSERT INTO chat_bans(username, until, reason) VALUES (?,?,?) "
            "ON CONFLICT(username) DO UPDATE SET until = excluded.until, reason = excluded.reason",
            (user, until, f"Sent more than {SPAM_MAX_MESSAGES} messages in {SPAM_WINDOW_SECONDS} seconds"),
        )
    return True


def len_all(channel: str) -> int:
    """Total messages stored in a chat (not just the ones on screen)."""
    with db() as conn:
        return conn.execute("SELECT COUNT(*) FROM chat WHERE channel = ?", (channel,)).fetchone()[0]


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
            chat_room("staff")
        else:
            st.markdown('<div class="tg-empty">Staff Chat is only visible to staff.</div>',
                        unsafe_allow_html=True)


# Sender-name colours inside chat bubbles, like WhatsApp group chats.
NAME_COLORS = ["#c2185b", "#1565c0", "#e65100", "#00897b", "#6a1b9a",
               "#ad1457", "#2e7d32", "#5d4037", "#0277bd", "#9e7700"]


def name_color(name: str) -> str:
    return NAME_COLORS[int(hashlib.md5(name.lower().encode()).hexdigest(), 16) % len(NAME_COLORS)]


def chat_html(rows: list, user: str | None, title: str, subtitle: str, icon: str) -> str:
    """The whole chat window as one block of HTML (messages are escaped, so no HTML gets through)."""
    parts, prev_user, prev_day = [], None, None
    for r in rows:
        day = fmt_day(r["created_at"])
        if day != prev_day:
            parts.append(f'<div class="wa-day">{esc(day)}</div>')
            prev_user = None
        name = r["username"]
        mine = user is not None and name == user
        first = name != prev_user          # first bubble in a run from the same person
        side = "me" if mine else "them"
        avatar = "" if mine else (
            f'<img class="wa-av" src="{esc(avatar_url(name))}" alt="">' if first
            else '<span class="wa-av blank"></span>'
        )
        sender = (f'<div class="wa-name" style="color:{name_color(name)}">{esc(name)}{badge_html(name)}</div>'
                  if first and not mine else "")
        parts.append(
            f'<div class="wa-row {side}{" first" if first else ""}">{avatar}<div class="wa-b">{sender}'
            f'<span class="wa-text">{esc(r["message"])}</span>'
            f'<span class="wa-time">{fmt_clock(r["created_at"])}</span></div></div>'
        )
        prev_user, prev_day = name, day
    body = "".join(parts) or '<div class="wa-empty">No messages yet. Start the conversation.</div>'
    return (
        f'<div class="wa"><div class="wa-head"><div class="ic">{icon}</div>'
        f'<div><div class="t">{esc(title)}</div><div class="s">{esc(subtitle)}</div></div></div>'
        f'<div class="wa-body"><div class="wa-list">{body}</div></div></div>'
    )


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

    if channel == "staff":
        title, subtitle, icon = "Staff Chat", "Admins, Owners and Moderators", "S"
    else:
        names, guests = online_people()
        title = f"{s['site_title']} · Server Chat"
        subtitle = f"{len(names) + guests} online" + (f": {', '.join(names[:6])}" if names else "")
        icon = esc(s["site_title"][:1].upper() or "#")
    st.html(chat_html(rows, user, title, subtitle, icon))

    # Admins: delete messages (WhatsApp-style bubbles have no buttons inside them).
    if is_admin() and rows:
        with st.expander("Manage messages", icon=":material/delete:"):
            recent = list(reversed(rows[-50:]))
            pick = st.selectbox(
                "Message", [r["id"] for r in recent], key=f"del_pick_{channel}",
                format_func=lambda i: next(
                    f"{r['username']}: {r['message'][:60]} · {fmt_clock(r['created_at'])}" for r in recent if r["id"] == i),
            )
            if st.button("Delete message", key=f"del_btn_{channel}", icon=":material/delete:"):
                with db() as conn:
                    conn.execute("DELETE FROM chat WHERE id = ?", (pick,))
                rerun_chat()

            st.divider()
            chat_name = "Staff Chat" if channel == "staff" else "Server Chat"
            st.markdown(f"**Clear {chat_name}**")
            sure = st.checkbox(f"Yes, permanently delete all {len_all(channel)} messages in {chat_name}",
                               key=f"clear_ok_{channel}")
            if st.button("Delete all messages", key=f"clear_btn_{channel}", type="primary",
                         icon=":material/delete_sweep:", disabled=not sure):
                with db() as conn:
                    conn.execute("DELETE FROM chat WHERE channel = ?", (channel,))
                st.session_state.pop(f"clear_ok_{channel}", None)
                st.toast(f"All messages in {chat_name} were deleted.", icon=":material/delete_sweep:")
                rerun_chat()

    # Admins: see temporary spam bans. Only BAN_LIFTERS can lift them.
    if is_admin() and channel == "server":
        can_lift = user in BAN_LIFTERS
        with db() as conn:
            bans = conn.execute("SELECT username, until FROM chat_bans WHERE until > ? ORDER BY until",
                                (now_iso(),)).fetchall()
        if bans:
            with st.expander(f"Chat bans ({len(bans)})", icon=":material/timer:"):
                if not can_lift:
                    st.caption("Only Shriram22 can lift chat bans.")
                for b in bans:
                    c1, c2 = st.columns([4, 1])
                    c1.markdown(f"**{esc(b['username'])}** · muted until "
                                f"{fmt_time(b['until']).split(' · ')[1]}")
                    if can_lift and c2.button("Lift", key=f"lift_{b['username']}", use_container_width=True):
                        if current_user() in BAN_LIFTERS:     # double-check on click
                            with db() as conn:
                                conn.execute("DELETE FROM chat_bans WHERE username = ?", (b["username"],))
                        rerun_chat()

    if not user:
        st.info(s["chat_login_text"] or "Log in to chat.", icon=":material/lock:")
    elif channel == "server" and player_rank(user) == "Banned" and not is_admin():
        st.error("You are banned and can't send messages.", icon=":material/block:")
    elif channel == "server" and (ban_end := chat_ban_until(user)):
        st.error(
            f"You're muted from Server Chat until {fmt_time(ban_end.isoformat()).split(' · ')[1]} "
            f"for sending more than {SPAM_MAX_MESSAGES} messages in {SPAM_WINDOW_SECONDS} seconds.",
            icon=":material/timer:",
        )
    else:
        msg = st.chat_input(f"Message as {user}…", max_chars=MAX_MESSAGE_LEN, key=f"chat_input_{channel}")
        if msg and msg.strip():
            if channel == "server" and is_spamming(user):
                st.toast(f"Slow down! You're muted from Server Chat for {SPAM_BAN_MINUTES} minutes.",
                         icon=":material/timer:")
                rerun_chat()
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
    st.set_page_config(page_title=s["site_title"], page_icon=LOGO_SVG,
                       layout="wide", initial_sidebar_state="expanded")
    st.markdown(CSS.substitute(s), unsafe_allow_html=True)

    # Someone still logged in as an account that was removed in the maintenance reset.
    if current_user() and was_reset(current_user()):
        st.session_state["reset_notice"] = st.session_state.pop("user")
        st.session_state["cookie_action"] = ("clear", None)

    # "Remember me": log back in from the browser cookie on a fresh visit.
    if "user" not in st.session_state and not st.session_state.get("logged_out"):
        cookie = st.context.cookies.get(REMEMBER_COOKIE)
        remembered = user_from_token(cookie)
        if remembered:
            st.session_state["user"] = remembered
        elif (reset_name := reset_user_for_token(cookie)):
            st.session_state["reset_notice"] = reset_name
            st.session_state["cookie_action"] = ("clear", None)

    if current_user():
        record_login_fingerprint(current_user())   # for the admins' alt account check
    record_presence()          # count this visit before the header shows "N online now"

    with st.sidebar:
        sidebar_panel(s)

    header(s)
    if st.session_state.get("reset_notice") and not current_user():
        st.warning(f"**{st.session_state['reset_notice']}** — {RESET_MESSAGE}", icon=":material/restart_alt:")

    # Site tabs, plus an Account tab (head, profile, password) for logged-in users.
    tabs = get_tabs()
    user = current_user()
    labels = [t["name"] for t in tabs]
    if user:
        labels.append(f":material/account_circle: {user}")
    containers = st.tabs(labels)

    for tab, container in zip(tabs, containers):
        with container:
            render_tab(tab, s)
    if user:
        with containers[len(tabs)]:
            if s["show_section_titles"] == "1":
                st.markdown('<div class="tg-section-title">Your account</div>', unsafe_allow_html=True)
            account_tab()
    footer(s)

    # Save or remove the remember-me cookie after logging in or out.
    action = st.session_state.pop("cookie_action", None)
    if action:
        set_browser_cookie(action[1] if action[0] == "set" else None)


main()
