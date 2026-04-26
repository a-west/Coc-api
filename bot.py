"""
⚔️ Clash of Clans Telegram Bot
================================
A powerful Telegram bot for Clash of Clans war tracking,
CWL stats, and real-time attack notifications.

Setup:
    pip install python-telegram-bot requests python-dotenv aiohttp

Usage:
    1. Fill in your .env file with tokens
    2. python bot.py
"""

import os
import asyncio
import logging
from datetime import datetime, timezone
from dotenv import load_dotenv
from telegram import Update, Bot
from telegram.ext import (
    ApplicationBuilder, CommandHandler, ContextTypes,
    MessageHandler, filters
)
import coc_api
import notifications

load_dotenv()

# ── Logging ──────────────────────────────────────────────────────────────────
logging.basicConfig(
    format="%(asctime)s │ %(levelname)-8s │ %(name)s │ %(message)s",
    level=logging.INFO,
    datefmt="%Y-%m-%d %H:%M:%S"
)
logger = logging.getLogger(__name__)

TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
COC_API_TOKEN  = os.getenv("COC_API_TOKEN")
MY_CLAN_TAG    = os.getenv("MY_CLAN_TAG", "#YOUR_CLAN_TAG")  # default clan


# ════════════════════════════════════════════════════════════════════════════
#  HELPERS
# ════════════════════════════════════════════════════════════════════════════

def stars(n: int) -> str:
    return "⭐" * n + "☆" * (3 - n)

def pct(used, total) -> str:
    if not total:
        return "0%"
    return f"{int(used / total * 100)}%"

def bar(used, total, width=10) -> str:
    filled = int(used / total * width) if total else 0
    return "█" * filled + "░" * (width - filled)

def tag(t: str) -> str:
    """Ensure clan/player tag starts with #"""
    return t if t.startswith("#") else f"#{t}"


# ════════════════════════════════════════════════════════════════════════════
#  COMMAND: /start
# ════════════════════════════════════════════════════════════════════════════

async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    text = (
        "⚔️ *CLASH OF CLANS WAR BOT* ⚔️\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        "🏰 *Available Commands:*\n\n"
        "🗡 `/war` — Current war status & score\n"
        "📊 `/warstats` — Detailed attack breakdown\n"
        "🏆 `/cwl [#tag]` — Clan War League standings\n"
        "🛡 `/cwlwar [#tag]` — CWL current round\n"
        "👤 `/member [#tag]` — Player war performance\n"
        "🔔 `/watch` — Start attack notifications\n"
        "🔕 `/unwatch` — Stop notifications\n"
        "ℹ️ `/help` — Show this menu\n\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "📌 Default clan: `" + MY_CLAN_TAG + "`\n"
        "_Use #TAG to check any clan_"
    )
    await update.message.reply_text(text, parse_mode="Markdown")


# ════════════════════════════════════════════════════════════════════════════
#  COMMAND: /war  — current war overview
# ════════════════════════════════════════════════════════════════════════════

async def cmd_war(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    clan_tag = ctx.args[0] if ctx.args else MY_CLAN_TAG
    clan_tag = tag(clan_tag)

    await update.message.reply_text("🔍 Fetching war data…")

    data = coc_api.get_current_war(clan_tag, COC_API_TOKEN)
    if not data or data.get("state") == "notInWar":
        await update.message.reply_text(
            f"😴 *{clan_tag}* is not in a war right now.",
            parse_mode="Markdown"
        )
        return

    state    = data.get("state", "unknown")
    clan     = data["clan"]
    enemy    = data["opponent"]
    end_time = data.get("endTime", "")

    # Parse end time
    time_left = ""
    if end_time:
        try:
            end_dt = datetime.strptime(end_time, "%Y%m%dT%H%M%S.%fZ").replace(tzinfo=timezone.utc)
            delta  = end_dt - datetime.now(timezone.utc)
            h, rem = divmod(int(delta.total_seconds()), 3600)
            m      = rem // 60
            time_left = f"{h}h {m}m remaining" if delta.total_seconds() > 0 else "War ended"
        except Exception:
            time_left = ""

    c_stars  = clan.get("stars", 0)
    e_stars  = enemy.get("stars", 0)
    c_dest   = clan.get("destructionPercentage", 0)
    e_dest   = enemy.get("destructionPercentage", 0)
    c_atks   = clan.get("attacks", 0)
    e_atks   = enemy.get("attacks", 0)
    war_size = data.get("teamSize", 0)
    max_atks = war_size * 2

    # Determine leader
    if c_stars > e_stars:
        lead = "🟢 YOUR CLAN IS WINNING"
    elif c_stars < e_stars:
        lead = "🔴 OPPONENT IS WINNING"
    else:
        lead = "🟡 IT'S A TIE"

    state_map = {
        "preparation": "🕐 PREPARATION",
        "inWar":       "⚔️ BATTLE DAY",
        "warEnded":    "🏁 WAR ENDED",
    }
    state_label = state_map.get(state, state.upper())

    text = (
        f"⚔️ *WAR STATUS* ⚔️\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"📌 *State:* {state_label}\n"
        f"⏱ _{time_left}_\n\n"
        f"🏰 *{clan['name']}*\n"
        f"  ⭐ Stars:  `{c_stars}` {bar(c_stars, c_stars + e_stars + 1)}\n"
        f"  💥 Dest:   `{c_dest:.1f}%`\n"
        f"  ⚔️ Attacks: `{c_atks}/{max_atks}`\n\n"
        f"🔥 *{enemy['name']}*\n"
        f"  ⭐ Stars:  `{e_stars}`\n"
        f"  💥 Dest:   `{e_dest:.1f}%`\n"
        f"  ⚔️ Attacks: `{e_atks}/{max_atks}`\n\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"📊 {lead}\n"
        f"📏 War Size: `{war_size}v{war_size}`"
    )
    await update.message.reply_text(text, parse_mode="Markdown")


# ════════════════════════════════════════════════════════════════════════════
#  COMMAND: /warstats  — per-member attack table
# ════════════════════════════════════════════════════════════════════════════

async def cmd_warstats(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    clan_tag = ctx.args[0] if ctx.args else MY_CLAN_TAG
    clan_tag = tag(clan_tag)

    await update.message.reply_text("📊 Building war stats…")

    data = coc_api.get_current_war(clan_tag, COC_API_TOKEN)
    if not data or data.get("state") == "notInWar":
        await update.message.reply_text("😴 Clan not in war.")
        return

    members = data["clan"].get("members", [])
    members.sort(key=lambda m: m.get("mapPosition", 99))

    lines = [
        "📊 *WAR ATTACK STATS*\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "`#  Name              Atk Stars  Dest`\n"
        "`─────────────────────────────────────`"
    ]

    for m in members:
        pos    = m.get("mapPosition", "?")
        name   = m.get("name", "Unknown")[:14].ljust(14)
        attacks = m.get("attacks", [])
        n_atk  = len(attacks)
        total_stars = sum(a.get("stars", 0) for a in attacks)
        total_dest  = sum(a.get("destructionPercentage", 0) for a in attacks)
        avg_dest    = total_dest / n_atk if n_atk else 0

        atk_icon = "✅" if n_atk >= 2 else ("⚠️" if n_atk == 1 else "❌")
        lines.append(
            f"`{str(pos).zfill(2)} {name} {atk_icon}{n_atk}/2 "
            f"{'⭐'*total_stars:<6} {avg_dest:5.1f}%`"
        )

    # Summary
    total_atks  = sum(len(m.get("attacks", [])) for m in members)
    total_stars = sum(
        sum(a.get("stars", 0) for a in m.get("attacks", []))
        for m in members
    )
    unused = len(members) * 2 - total_atks

    lines.append(
        f"\n━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"✅ Attacks used: `{total_atks}/{len(members)*2}`\n"
        f"⭐ Total stars: `{total_stars}`\n"
        f"💤 Unused attacks: `{unused}`"
    )

    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")


# ════════════════════════════════════════════════════════════════════════════
#  COMMAND: /cwl  — Clan War League group standings
# ════════════════════════════════════════════════════════════════════════════

async def cmd_cwl(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    clan_tag = ctx.args[0] if ctx.args else MY_CLAN_TAG
    clan_tag = tag(clan_tag)

    await update.message.reply_text("🏆 Fetching CWL standings…")

    data = coc_api.get_cwl_group(clan_tag, COC_API_TOKEN)
    if not data or "clans" not in data:
        await update.message.reply_text(
            "❌ No CWL data found. Either the clan isn't in CWL "
            "or CWL hasn't started yet."
        )
        return

    season  = data.get("season", "Unknown")
    rounds  = data.get("rounds", [])
    clans   = data.get("clans", [])

    # Build star table from war results
    clan_stats = {c["tag"]: {"name": c["name"], "stars": 0, "dest": 0.0, "wins": 0, "wars": 0}
                  for c in clans}

    for round_data in rounds:
        for war_tag in round_data.get("warTags", []):
            if war_tag == "#0":
                continue
            war = coc_api.get_cwl_war(war_tag, COC_API_TOKEN)
            if not war or war.get("state") == "notInWar":
                continue
            for side in ["clan", "opponent"]:
                t = war[side]["tag"]
                if t in clan_stats:
                    clan_stats[t]["stars"] += war[side].get("stars", 0)
                    clan_stats[t]["dest"]  += war[side].get("destructionPercentage", 0)
                    clan_stats[t]["wars"]  += 1
                    if war.get("state") == "warEnded":
                        opp = "opponent" if side == "clan" else "clan"
                        if war[side]["stars"] > war[opp]["stars"]:
                            clan_stats[t]["wins"] += 1

    # Sort by stars desc, then destruction
    ranked = sorted(clan_stats.values(), key=lambda x: (-x["stars"], -x["dest"]))

    medal_map = {0: "🥇", 1: "🥈", 2: "🥉"}
    lines = [
        f"🏆 *CWL STANDINGS* — Season `{season}`\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "`Rank  Clan                Stars  W`"
    ]
    for i, c in enumerate(ranked):
        medal = medal_map.get(i, f"#{i+1} ")
        name  = c["name"][:18].ljust(18)
        lines.append(
            f"`{medal}  {name} {str(c['stars']).rjust(5)}  {c['wins']}`"
        )

    lines.append(f"\n_Total rounds: {len(rounds)}_")
    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")


# ════════════════════════════════════════════════════════════════════════════
#  COMMAND: /cwlwar  — current CWL round war
# ════════════════════════════════════════════════════════════════════════════

async def cmd_cwlwar(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    clan_tag = ctx.args[0] if ctx.args else MY_CLAN_TAG
    clan_tag = tag(clan_tag)

    await update.message.reply_text("🔍 Fetching current CWL war…")

    data = coc_api.get_cwl_group(clan_tag, COC_API_TOKEN)
    if not data or "rounds" not in data:
        await update.message.reply_text("❌ No CWL data found.")
        return

    # Find latest active round
    active_war = None
    for round_data in reversed(data["rounds"]):
        for war_tag in round_data.get("warTags", []):
            if war_tag == "#0":
                continue
            war = coc_api.get_cwl_war(war_tag, COC_API_TOKEN)
            if war and war.get("state") in ("inWar", "preparation"):
                # Check if this war involves our clan
                if (war.get("clan", {}).get("tag") == clan_tag or
                        war.get("opponent", {}).get("tag") == clan_tag):
                    active_war = war
                    break
        if active_war:
            break

    if not active_war:
        await update.message.reply_text(
            "😴 No active CWL war found for this clan right now."
        )
        return

    # Reuse war display logic
    clan  = active_war["clan"]
    enemy = active_war["opponent"]
    state = active_war.get("state", "unknown")

    # Ensure our clan is on the left
    if clan["tag"] != clan_tag:
        clan, enemy = enemy, clan

    lines = [
        f"⚔️ *CWL WAR — {state.upper()}*\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"🏰 *{clan['name']}*  vs  🔥 *{enemy['name']}*\n\n"
        f"⭐ `{clan.get('stars',0)}` — `{enemy.get('stars',0)}`\n"
        f"💥 `{clan.get('destructionPercentage',0):.1f}%` — "
        f"`{enemy.get('destructionPercentage',0):.1f}%`\n"
        f"⚔️ Attacks: `{clan.get('attacks',0)}` — `{enemy.get('attacks',0)}`\n\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "🗡 *Our Attacks:*"
    ]

    members = sorted(clan.get("members", []), key=lambda m: m.get("mapPosition", 99))
    for m in members:
        atks = m.get("attacks", [])
        name = m.get("name", "?")[:14]
        if atks:
            for a in atks:
                lines.append(
                    f"  `#{m['mapPosition']}` {name} → "
                    f"#{a['defenderTag'][-4:]} "
                    f"{stars(a.get('stars',0))} `{a.get('destructionPercentage',0):.0f}%`"
                )
        else:
            lines.append(f"  `#{m['mapPosition']}` {name} — _no attack_")

    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")


# ════════════════════════════════════════════════════════════════════════════
#  COMMAND: /member  — individual player war performance
# ════════════════════════════════════════════════════════════════════════════

async def cmd_member(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not ctx.args:
        await update.message.reply_text(
            "Usage: `/member #PLAYERTAG`", parse_mode="Markdown"
        )
        return

    player_tag = tag(ctx.args[0])
    await update.message.reply_text(f"👤 Fetching player `{player_tag}`…", parse_mode="Markdown")

    data = coc_api.get_player(player_tag, COC_API_TOKEN)
    if not data or "name" not in data:
        await update.message.reply_text("❌ Player not found.")
        return

    name    = data.get("name", "Unknown")
    th      = data.get("townHallLevel", "?")
    trophies = data.get("trophies", 0)
    war_stars = data.get("warStars", 0)
    league  = data.get("league", {}).get("name", "Unranked")
    clan_name = data.get("clan", {}).get("name", "No clan")
    role    = data.get("role", "member").capitalize()

    text = (
        f"👤 *{name}*\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"🏰 Town Hall: `{th}`\n"
        f"🏆 Trophies: `{trophies}`\n"
        f"🏅 League: `{league}`\n"
        f"⭐ War Stars: `{war_stars}`\n"
        f"🛡 Clan: `{clan_name}` _{role}_\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"🔗 Tag: `{player_tag}`"
    )
    await update.message.reply_text(text, parse_mode="Markdown")


# ════════════════════════════════════════════════════════════════════════════
#  COMMAND: /watch & /unwatch  — attack notifications
# ════════════════════════════════════════════════════════════════════════════

async def cmd_watch(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    chat_id  = update.effective_chat.id
    clan_tag = ctx.args[0] if ctx.args else MY_CLAN_TAG
    clan_tag = tag(clan_tag)

    notifications.start_watching(chat_id, clan_tag)

    await update.message.reply_text(
        f"🔔 *Attack notifications ON!*\n"
        f"Watching clan `{clan_tag}`\n\n"
        f"You'll be alerted when:\n"
        f"  • Your clan gets attacked 🛡\n"
        f"  • Your clan attacks 🗡\n"
        f"  • War state changes 🔄\n\n"
        f"_Use /unwatch to stop_",
        parse_mode="Markdown"
    )


async def cmd_unwatch(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    notifications.stop_watching(chat_id)
    await update.message.reply_text(
        "🔕 Notifications stopped.", parse_mode="Markdown"
    )


# ════════════════════════════════════════════════════════════════════════════
#  COMMAND: /help
# ════════════════════════════════════════════════════════════════════════════

async def cmd_help(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await cmd_start(update, ctx)


# ════════════════════════════════════════════════════════════════════════════
#  MAIN
# ════════════════════════════════════════════════════════════════════════════

def main():
    if not TELEGRAM_TOKEN:
        raise RuntimeError("TELEGRAM_BOT_TOKEN not set in .env")
    if not COC_API_TOKEN:
        raise RuntimeError("COC_API_TOKEN not set in .env")

    app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()

    # Register commands
    app.add_handler(CommandHandler("start",    cmd_start))
    app.add_handler(CommandHandler("help",     cmd_help))
    app.add_handler(CommandHandler("war",      cmd_war))
    app.add_handler(CommandHandler("warstats", cmd_warstats))
    app.add_handler(CommandHandler("cwl",      cmd_cwl))
    app.add_handler(CommandHandler("cwlwar",   cmd_cwlwar))
    app.add_handler(CommandHandler("member",   cmd_member))
    app.add_handler(CommandHandler("watch",    cmd_watch))
    app.add_handler(CommandHandler("unwatch",  cmd_unwatch))

    # Start notification background job
    notifications.init(app, COC_API_TOKEN)

    logger.info("⚔️  CoC War Bot started!")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
