# Opportunities Bot

A Telegram bot that polls job boards (Reed, Adzuna) and tech-event RSS feeds (Meetup)
for internships, graduate schemes, and QA/SDET opportunities, then sends new matches
to a Telegram chat. Runs on a fixed interval (default every 6 hours).

## Setup

1. Install dependencies:

   ```bash
   pip install -r requirements_opportunities.txt
   ```

2. Configure secrets:

   ```bash
   cp .env.example .env
   # edit .env with your own tokens/keys
   ```

3. Load the environment and run:

   ```bash
   set -a && source .env && set +a
   python opportunities_bot.py
   ```

## Configuration

Secrets are read from environment variables (see [.env.example](.env.example)):

| Variable | Description |
| --- | --- |
| `TELEGRAM_TOKEN` | Telegram bot token from [@BotFather](https://t.me/BotFather) |
| `CHAT_ID` | Telegram chat ID to send messages to |
| `REED_API_KEY` | Reed.co.uk API key |
| `ADZUNA_APP_ID` | Adzuna application ID |
| `ADZUNA_APP_KEY` | Adzuna application key |

Search keywords and feeds are configured at the top of
[opportunities_bot.py](opportunities_bot.py).
