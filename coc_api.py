"""
coc_api.py  —  Clash of Clans API wrapper
==========================================
Thin, synchronous wrapper around the official CoC REST API.
All functions return parsed JSON dicts (or None on error).
"""

import logging
import requests

logger = logging.getLogger(__name__)

BASE = "https://api.clashofclans.com/v1"


def _headers(token: str) -> dict:
    return {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
    }


def _get(path: str, token: str, params: dict = None) -> dict | None:
    url = BASE + path
    try:
        r = requests.get(url, headers=_headers(token), params=params, timeout=10)
        if r.status_code == 200:
            return r.json()
        elif r.status_code == 403:
            logger.error("CoC API 403 Forbidden — check your IP whitelist on developer.clashofclans.com")
        elif r.status_code == 404:
            logger.warning("CoC API 404 Not Found: %s", path)
        elif r.status_code == 503:
            logger.warning("CoC API 503 — game is in maintenance")
        else:
            logger.error("CoC API %d: %s", r.status_code, r.text[:200])
    except requests.exceptions.Timeout:
        logger.error("CoC API request timed out: %s", path)
    except requests.exceptions.RequestException as e:
        logger.error("CoC API request error: %s", e)
    return None


def _encode_tag(tag: str) -> str:
    """URL-encode the # in clan/player tags."""
    return tag.replace("#", "%23")


# ── Clan ─────────────────────────────────────────────────────────────────────

def get_clan(clan_tag: str, token: str) -> dict | None:
    """General clan info (name, level, members, etc.)"""
    return _get(f"/clans/{_encode_tag(clan_tag)}", token)


# ── Current War ──────────────────────────────────────────────────────────────

def get_current_war(clan_tag: str, token: str) -> dict | None:
    """
    Returns the current regular war for a clan.
    state values: 'notInWar' | 'preparation' | 'inWar' | 'warEnded'
    """
    return _get(f"/clans/{_encode_tag(clan_tag)}/currentwar", token)


def get_war_log(clan_tag: str, token: str, limit: int = 10) -> dict | None:
    """Past war log (public clans only)."""
    return _get(f"/clans/{_encode_tag(clan_tag)}/warlog", token, {"limit": limit})


# ── Clan War League ──────────────────────────────────────────────────────────

def get_cwl_group(clan_tag: str, token: str) -> dict | None:
    """
    Returns the CWL group the clan is in, including all clans and round warTags.
    Returns None if clan is not in CWL.
    """
    return _get(f"/clans/{_encode_tag(clan_tag)}/currentwar/leaguegroup", token)


def get_cwl_war(war_tag: str, token: str) -> dict | None:
    """
    Returns details for a specific CWL round war by its warTag.
    war_tag comes from the rounds[].warTags[] array in get_cwl_group().
    """
    return _get(f"/clanwarleagues/wars/{_encode_tag(war_tag)}", token)


# ── Players ───────────────────────────────────────────────────────────────────

def get_player(player_tag: str, token: str) -> dict | None:
    """Full player profile."""
    return _get(f"/players/{_encode_tag(player_tag)}", token)


# ── Convenience ──────────────────────────────────────────────────────────────

def get_war_members_attacked(war_data: dict) -> list[dict]:
    """
    Returns list of attack events from a war dict.
    Each item: { attacker_tag, attacker_name, attacker_pos,
                 defender_tag, defender_name, defender_pos,
                 stars, destruction, order }
    """
    events = []
    for side_key in ("clan", "opponent"):
        side = war_data.get(side_key, {})
        for member in side.get("members", []):
            for atk in member.get("attacks", []):
                events.append({
                    "side":            side_key,
                    "attacker_tag":    member["tag"],
                    "attacker_name":   member.get("name", "?"),
                    "attacker_pos":    member.get("mapPosition", 0),
                    "defender_tag":    atk.get("defenderTag", "?"),
                    "stars":           atk.get("stars", 0),
                    "destruction":     atk.get("destructionPercentage", 0),
                    "order":           atk.get("order", 0),
                })
    events.sort(key=lambda e: e["order"])
    return events
