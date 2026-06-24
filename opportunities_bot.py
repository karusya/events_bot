import requests
import feedparser
import time
import json
import os
import hashlib
import re
from datetime import datetime

# ─── Config ───────────────────────────────────────────────────────────────────
# Secrets are read from environment variables. See .env.example.
TELEGRAM_TOKEN = os.environ["TELEGRAM_TOKEN"]
CHAT_ID = os.environ["CHAT_ID"]
REED_API_KEY = os.environ["REED_API_KEY"]
ADZUNA_APP_ID = os.environ["ADZUNA_APP_ID"]
ADZUNA_APP_KEY = os.environ["ADZUNA_APP_KEY"]

SEEN_FILE = "seen_opportunities.json"
CHECK_INTERVAL_HOURS = 6  # runs every 6 hours

# ─── Internship keywords ──────────────────────────────────────────────────────
INTERN_KEYWORDS = [
    "SDET intern",
    "QA automation graduate",
    "software engineer graduate scheme",
    "test automation placement",
    "QA engineer internship",
    "software tester graduate",
]

# ─── Meetup RSS feeds (London tech / women in tech / QA) ─────────────────────
MEETUP_FEEDS = [
    {"name": "London Tech Ladies",       "url": "https://www.meetup.com/London-Tech-Ladies/events/rss/"},
    {"name": "Tech Women London",        "url": "https://www.meetup.com/Tech-Women-London/events/rss/"},
    {"name": "Women in Tech UK",         "url": "https://www.meetup.com/women-in-tech-uk/events/rss/"},
    {"name": "London Software Testing",  "url": "https://www.meetup.com/london-software-testing-meetup/events/rss/"},
    {"name": "Women Who Code London",    "url": "https://www.meetup.com/Women-Who-Code-London/events/rss/"},
    {"name": "London New Tech",          "url": "https://www.meetup.com/london-new-tech/events/rss/"},
    # Add more groups here — format: https://www.meetup.com/[group-slug]/events/rss/
]

# ─── Mentorship / program pages to monitor ───────────────────────────────────
# Bot checks each page and alerts on ANY content change (fingerprint diff).
# For JS-rendered pages the bot reads meta tags — still reliable for detecting updates.
MENTORSHIP_PROGRAMS = [
    {
        "name": "Google pAIr Mentoring ⭐",  # HIGH PRIORITY — track every change
        "url": "https://rsvp.withgoogle.com/events/pair-ie-mentoring/home",
        "triggers": ["register", "apply", "open", "2026", "2027"],
    },
    {
        "name": "AWS She Builds Mentorship",
        "url": "https://aws.amazon.com/developer/community/shebuilds/",
        "triggers": ["apply now", "application", "mentee", "open", "2026"],
    },
    {
        "name": "Google Women Techmakers",
        "url": "https://developers.google.com/womentechmakers",
        "triggers": ["mentorship", "apply", "program", "2026"],
    },
    {
        "name": "Microsoft LEAP Apprenticeship",
        "url": "https://leap.microsoft.com/",
        "triggers": ["apply", "open", "applications", "2026"],
    },
    {
        "name": "Amazon She Builds Tech",
        "url": "https://www.amazon.jobs/en/landing_pages/she-builds-tech",
        "triggers": ["apply", "program", "open", "2026"],
    },
    # Add more programs here
]


# ─── Telegram ─────────────────────────────────────────────────────────────────
def send_telegram(message, retries=3):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    for attempt in range(retries):
        try:
            r = requests.post(url, json={
                "chat_id": CHAT_ID,
                "text": message,
                "parse_mode": "HTML",
                "disable_web_page_preview": True
            }, timeout=15)
            if r.status_code == 200:
                print(f"[{datetime.now()}] Telegram OK")
                return True
            else:
                print(f"[{datetime.now()}] Telegram error {r.status_code}: {r.text}")
        except Exception as e:
            print(f"[{datetime.now()}] Telegram exception attempt {attempt+1}: {e}")
        time.sleep(5)
    return False


# ─── Seen store ───────────────────────────────────────────────────────────────
def load_seen():
    if os.path.exists(SEEN_FILE):
        with open(SEEN_FILE) as f:
            return json.load(f)
    return {"internships": [], "events": [], "mentorships": {}}

def save_seen(seen):
    with open(SEEN_FILE, "w") as f:
        json.dump(seen, f, indent=2)


# ─── Internships (Reed) ───────────────────────────────────────────────────────
def search_reed_intern(keyword):
    try:
        r = requests.get(
            "https://www.reed.co.uk/api/1.0/search",
            params={
                "keywords": keyword,
                "location": "London",
                "distancefromlocation": 20,
                "resultsToTake": 10,
            },
            auth=(REED_API_KEY, ""), timeout=15
        )
        return r.json().get("results", [])
    except Exception as e:
        print(f"[{datetime.now()}] Reed intern error: {e}")
        return []

def search_adzuna_intern(keyword):
    try:
        r = requests.get(
            "https://api.adzuna.com/v1/api/jobs/gb/search/1",
            params={
                "app_id": ADZUNA_APP_ID,
                "app_key": ADZUNA_APP_KEY,
                "what": keyword,
                "where": "London",
                "distance": 20,
                "results_per_page": 10,
            },
            timeout=15
        )
        return r.json().get("results", [])
    except Exception as e:
        print(f"[{datetime.now()}] Adzuna intern error: {e}")
        return []

def check_internships(seen):
    new_items = []
    for keyword in INTERN_KEYWORDS:
        for job in search_reed_intern(keyword):
            jid = f"reed_{job.get('jobId')}"
            if jid not in seen["internships"]:
                seen["internships"].append(jid)
                salary = f"\n💰 £{int(job['minimumSalary']):,}" if job.get("minimumSalary") else ""
                new_items.append(
                    f"🎓 <b>{job.get('jobTitle','')}</b>\n"
                    f"🏢 {job.get('employerName','')}\n"
                    f"📍 {job.get('locationName','London')}{salary}\n"
                    f"🔗 https://www.reed.co.uk/jobs/{job.get('jobId')}\n"
                    f"📌 Reed"
                )
        for job in search_adzuna_intern(keyword):
            jid = f"adzuna_{job.get('id')}"
            if jid not in seen["internships"]:
                seen["internships"].append(jid)
                salary = f"\n💰 £{int(job['salary_min']):,}" if job.get("salary_min") else ""
                new_items.append(
                    f"🎓 <b>{job.get('title','')}</b>\n"
                    f"🏢 {job.get('company',{}).get('display_name','')}\n"
                    f"📍 {job.get('location',{}).get('display_name','London')}{salary}\n"
                    f"🔗 {job.get('redirect_url','')}\n"
                    f"📌 Adzuna"
                )
    return new_items


# ─── Events (Meetup RSS) ──────────────────────────────────────────────────────
def check_events(seen):
    new_items = []
    for feed_info in MEETUP_FEEDS:
        try:
            feed = feedparser.parse(feed_info["url"])
            for entry in feed.entries[:5]:  # latest 5 per group
                eid = hashlib.md5(entry.get("link", entry.get("id", "")).encode()).hexdigest()
                if eid not in seen["events"]:
                    seen["events"].append(eid)
                    date_str = ""
                    if hasattr(entry, "published"):
                        date_str = f"\n📅 {entry.published[:16]}"
                    new_items.append(
                        f"📣 <b>{entry.get('title','Event')}</b>\n"
                        f"👥 {feed_info['name']}{date_str}\n"
                        f"🔗 {entry.get('link','')}"
                    )
        except Exception as e:
            print(f"[{datetime.now()}] RSS error ({feed_info['name']}): {e}")
    return new_items


# ─── Mentorships (page monitoring) ───────────────────────────────────────────
def extract_meta(html):
    """Pull title + description from raw HTML meta tags (works even without JS)."""
    title = ""
    description = ""
    m = re.search(r'<title[^>]*>(.*?)</title>', html, re.IGNORECASE | re.DOTALL)
    if m:
        title = re.sub(r'\s+', ' ', m.group(1)).strip()
    for pattern in [
        r'<meta\s+name=["\']description["\']\s+content=["\'](.*?)["\']',
        r'<meta\s+property=["\']og:description["\']\s+content=["\'](.*?)["\']',
        r'<meta\s+name=["\']twitter:description["\']\s+content=["\'](.*?)["\']',
    ]:
        m = re.search(pattern, html, re.IGNORECASE)
        if m:
            description = m.group(1).strip()
            break
    return title, description

def page_fingerprint(title, description, text_snippet):
    """Fingerprint based on meta content — stable for JS-heavy pages."""
    combined = f"{title}|{description}|{text_snippet[:500]}"
    return hashlib.md5(combined.encode()).hexdigest()

def check_mentorships(seen):
    new_items = []
    if "mentorships" not in seen:
        seen["mentorships"] = {}

    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                      "AppleWebKit/537.36 (KHTML, like Gecko) "
                      "Chrome/124.0.0.0 Safari/537.36"
    }

    for program in MENTORSHIP_PROGRAMS:
        name = program["name"]
        try:
            r = requests.get(program["url"], headers=headers, timeout=20)
            html = r.text
            text = html.lower()

            title, description = extract_meta(html)
            fp = page_fingerprint(title, description, text)

            # Check which trigger keywords appear in the page
            matched = [kw for kw in program["triggers"] if kw in text]

            prev = seen["mentorships"].get(name, {})
            prev_fp = prev.get("fingerprint", "")
            prev_matched = set(prev.get("matched", []))

            changed = fp != prev_fp
            new_triggers = set(matched) - prev_matched

            # Alert if page changed OR new trigger keywords appeared
            if changed or new_triggers:
                reason = "⚡ Page updated!" if changed else ""
                if new_triggers:
                    reason += f"\n🔑 New keywords: {', '.join(new_triggers)}"
                desc_line = f"\n📝 {description[:200]}" if description else ""
                new_items.append(
                    f"🌟 <b>{name}</b>\n"
                    f"{reason}{desc_line}\n"
                    f"🔗 {program['url']}"
                )

            seen["mentorships"][name] = {
                "fingerprint": fp,
                "matched": matched,
                "title": title,
                "last_checked": datetime.now().isoformat(),
            }
            print(f"[{datetime.now()}] {name}: fp={'changed' if changed else 'same'}, triggers={matched}")

        except Exception as e:
            print(f"[{datetime.now()}] Mentorship check error ({name}): {e}")

    return new_items


# ─── Main loop ────────────────────────────────────────────────────────────────
def run_check():
    seen = load_seen()

    # --- Internships ---
    print(f"[{datetime.now()}] Checking internships...")
    intern_results = check_internships(seen)
    if intern_results:
        send_telegram(f"🎓 <b>{len(intern_results)} нових стажувань / graduate програм!</b>")
        for msg in intern_results:
            send_telegram(msg)
            time.sleep(1)
    else:
        print(f"[{datetime.now()}] No new internships")

    # --- Events ---
    print(f"[{datetime.now()}] Checking events...")
    event_results = check_events(seen)
    if event_results:
        send_telegram(f"📣 <b>{len(event_results)} нових подій!</b>")
        for msg in event_results:
            send_telegram(msg)
            time.sleep(1)
    else:
        print(f"[{datetime.now()}] No new events")

    # --- Mentorships ---
    print(f"[{datetime.now()}] Checking mentorship programs...")
    mentorship_results = check_mentorships(seen)
    if mentorship_results:
        send_telegram(f"🌟 <b>{len(mentorship_results)} програм відкрили набір!</b>")
        for msg in mentorship_results:
            send_telegram(msg)
            time.sleep(1)
    else:
        print(f"[{datetime.now()}] No mentorship updates")

    save_seen(seen)


if __name__ == "__main__":
    print(f"[{datetime.now()}] Opportunities Bot starting...")
    send_telegram(
        "✅ <b>Opportunities Bot started!</b>\n"
        "Перевіряю кожні 6 годин:\n"
        "🎓 Internships (Reed + Adzuna)\n"
        "📣 Events (Meetup London)\n"
        "🌟 Mentorship programs"
    )
    while True:
        try:
            run_check()
        except Exception as e:
            print(f"[{datetime.now()}] Top-level error: {e}")
        print(f"[{datetime.now()}] Sleeping {CHECK_INTERVAL_HOURS}h...")
        time.sleep(CHECK_INTERVAL_HOURS * 3600)
