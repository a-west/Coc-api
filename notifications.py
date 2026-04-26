"""
notifications.py  —  Real-time war attack watcher
==================================================
Polls the CoC API every 60 s per watched clan and
sends Telegram messages when new attacks happen or
war state changes.
"""

import logging
import asyncio
from datetime import datetime, timezone
from telegram.ext import Application
import coc_api

logger = logging.getLogger(__name__)

# { chat_id: { "clan_tag": str, "last_attacks": set, "last_state": str } }
_watchers: dict = {}
_app: Application = None
_token: str = None
_task: asyncio.Task | None = None


# ════════════════════════════════════════════════════════════════════════════
#  Public API
# ════════════════════════════════════════════════════════════════════════════

def init(app: Application, coc_token: str):
    global _app, _token
    _app   = app
    _token = coc_token
    # Schedule the polling loop to start when the event loop is running
    app.job_queue.run_repeating(
        _poll_all,
        interval=60,
        first=10,
        name="coc_watcher"
    )
    logger.info("Notification watcher initialized (60 s interval)")


def start_watching(chat_id: int, clan_tag: str):
    _watchers[chat_id] = {
        "clan_tag":     clan_tag,
        "last_attacks": set(),   # set of attack order numbers already seen
        "last_state":   None,
    }
    logger.info("Chat %s now watching %s", chat_id, clan_tag)


def stop_watching(chat_id: int):
    _watchers.pop(chat_id, None)
    logger.info("Chat %s stopped watching", chat_id)


# ════════════════════════════════════════════════════════════════════════════
#  Background polling
# ════════════════════════════════════════════════════════════════════════════

async def _poll_all(context):
    """Called by JobQueue every 60 seconds."""
    if not _watchers:
        return

    for chat_id, watcher in list(_watchers.items()):
        try:
            await _check_war(chat_id, watcher, context.bot)
        except Exception as e:
            logger.error("Watcher error for chat %s: %s", chat_id, e)


async def _check_war(chat_id: int, watcher: dict, bot):
    clan_tag = watcher["clan_tag"]
    war      = coc_api.get_current_war(clan_tag, _token)

    if not war:
        return

    state = war.get("state", "notInWar")

    # ── State change notification ─────────────────────────────────────────
    if state != watcher["last_state"] and watcher["last_state"] is not None:
        state_msgs = {
            "preparation": (
                "🕐 *WAR PREPARATION STARTED!*\n"
                f"Clan `{war['clan']['name']}` vs `{war['opponent']['name']}`\n"
                "_Check your bases and get ready!_"
            ),
            "inWar": (
                "⚔️ *BATTLE DAY HAS BEGUN!*\n"
                f"`{war['clan']['name']}` vs `{war['opponent']['name']}`\n"
                "_Attack! Attack! Attack!_"
            ),
            "warEnded": (
                _war_ended_message(war)
            ),
        }
        msg = state_msgs.get(state)
        if msg:
            await bot.send_message(chat_id, msg, parse_mode="Markdown")

    watcher["last_state"] = state

    if state not in ("inWar", "warEnded"):
        return

    # ── Attack notifications ──────────────────────────────────────────────
    all_attacks = coc_api.get_war_members_attacked(war)
    seen        = watcher["last_attacks"]

    for atk in all_attacks:
        order = atk["order"]
        if order in seen:
            continue
        seen.add(order)

        # Is this our clan attacking or defending?
        our_tag = war["clan"]["tag"]

        # Find defender name & pos from war members
        defender_name = _find_member_name(war, atk["defender_tag"])
        attacker_name = atk["attacker_name"]

        stars       = atk["stars"]
        destruction = atk["destruction"]
        star_icons  = "⭐" * stars + "☆" * (3 - stars)

        if atk["side"] == "clan":
            # Our clan attacked the enemy
            msg = (
                f"🗡 *ATTACK!*\n"
                f"━━━━━━━━━━━━━━━━━━━━\n"
                f"👊 *{attacker_name}* (#{atk['attacker_pos']})\n"
                f"    attacked enemy *{defender_name}*\n\n"
                f"    {star_icons}\n"
                f"    💥 `{destruction:.0f}%` destruction\n"
                f"━━━━━━━━━━━━━━━━━━━━\n"
                f"_#{order} attack in war_"
            )
        else:
            # Enemy attacked our clan
            # Find which of our members was hit
            our_defender = _find_member_name(war, atk["defender_tag"], side="clan")
            msg = (
                f"🛡 *DEFENCE!*\n"
                f"━━━━━━━━━━━━━━━━━━━━\n"
                f"⚠️ *{attacker_name}* attacked *{our_defender}*\n\n"
                f"    {star_icons}\n"
                f"    💥 `{destruction:.0f}%` destruction\n"
                f"━━━━━━━━━━━━━━━━━━━━\n"
                f"_#{order} attack in war_"
            )

        await bot.send_message(chat_id, msg, parse_mode="Markdown")


def _find_member_name(war: dict, player_tag: str, side: str = None) -> str:
    """Look up a member name by tag from either side of the war."""
    sides = [side] if side else ["clan", "opponent"]
    for s in sides:
        for m in war.get(s, {}).get("members", []):
            if m["tag"] == player_tag:
                return m.get("name", player_tag[-4:])
    return f"#{player_tag[-4:]}"


def _war_ended_message(war: dict) -> str:
    clan  = war["clan"]
    enemy = war["opponent"]
    c_s   = clan.get("stars", 0)
    e_s   = enemy.get("stars", 0)

    if c_s > e_s:
        result = "🏆 *VICTORY!*"
        emoji  = "🎉🎊🏆"
    elif c_s < e_s:
        result = "💔 *DEFEAT*"
        emoji  = "😔"
    else:
        result = "🤝 *DRAW!*"
        emoji  = "🤝"

    return (
        f"{result} {emoji}\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"⭐ *{clan['name']}*: `{c_s}` stars\n"
        f"⭐ *{enemy['name']}*: `{e_s}` stars\n"
        f"💥 Us: `{clan.get('destructionPercentage',0):.1f}%` "
        f"| Them: `{enemy.get('destructionPercentage',0):.1f}%`\n"
        f"━━━━━━━━━━━━━━━━━━━━"
    )
