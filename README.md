# ⚔️ Clash of Clans Telegram War Bot

A powerful, beautifully formatted Telegram bot for tracking Clan Wars,
Clan War League standings, and getting real-time attack notifications.

---

## 📁 File Structure

```
coc_telegram_bot/
├── bot.py             ← Main bot (commands & handlers)
├── coc_api.py         ← Clash of Clans API wrapper
├── notifications.py   ← Background watcher for attack alerts
├── requirements.txt   ← Python dependencies
└── .env.example       ← Copy to .env and fill in your tokens
```

---

## 🚀 Setup Guide

### Step 1 — Create your Telegram Bot

1. Open Telegram and message **@BotFather**
2. Send `/newbot` and follow the steps
3. Copy the **bot token** you receive

### Step 2 — Get your CoC API Token

1. Go to **https://developer.clashofclans.com**
2. Log in with your Supercell ID
3. Click **"My Account"** → **"Create New Key"**
4. Enter your **server's public IP address** (crucial — the API only accepts whitelisted IPs)
   - For local testing: find your IP at https://whatismyip.com
   - For a VPS/cloud server: use that server's IP
5. Copy the generated API key

### Step 3 — Configure the bot

```bash
cp .env.example .env
```

Edit `.env`:
```
TELEGRAM_BOT_TOKEN=1234567890:ABCdefGHIjklMNOpqrSTUvwxYZ
COC_API_TOKEN=eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzUxMiIsImtpZCI6...
MY_CLAN_TAG=#ABC123XYZ
```

### Step 4 — Install dependencies

```bash
pip install -r requirements.txt
```

### Step 5 — Run the bot

```bash
python bot.py
```

---

## 🤖 Commands

| Command | Description |
|---|---|
| `/war` | Current war status, score, time left |
| `/war #CLANTAG` | War status for any clan |
| `/warstats` | Per-member attack breakdown table |
| `/cwl #CLANTAG` | CWL group standings for any clan |
| `/cwlwar #CLANTAG` | Current CWL round war details |
| `/member #PLAYERTAG` | Player profile & war stats |
| `/watch` | 🔔 Enable real-time attack alerts |
| `/unwatch` | 🔕 Disable alerts |
| `/help` | Show command menu |

---

## 🔔 Real-Time Notifications

After typing `/watch`, the bot checks your war every **60 seconds** and sends you:

- 🗡 **Attack alert** — when your clan member attacks
- 🛡 **Defence alert** — when your base gets hit
- 🕐 **Preparation started** — war prep phase begins
- ⚔️ **Battle day** — war starts
- 🏆/💔 **War result** — victory or defeat message

---

## ☁️ Running 24/7 (optional)

To keep the bot always alive on a Linux server:

```bash
# Using screen
screen -S cocbot
python bot.py
# Ctrl+A then D to detach

# Or using systemd (create /etc/systemd/system/cocbot.service)
# Then: systemctl enable cocbot && systemctl start cocbot
```

---

## ⚠️ Common Issues

| Problem | Fix |
|---|---|
| `403 Forbidden` from CoC API | Your server IP isn't whitelisted in the CoC developer portal |
| `notInWar` on `/war` | Clan isn't in a war right now |
| No CWL data | CWL hasn't started, or clan isn't registered |
| Bot doesn't respond | Check your `TELEGRAM_BOT_TOKEN` is correct |

---

## 📜 Notes

- The CoC API is **read-only** — the bot can only view data, not interact with the game
- CWL data is only available during the CWL season (first week of each month)
- War log may be private for some clans (`403` on `/warlog` is normal)
