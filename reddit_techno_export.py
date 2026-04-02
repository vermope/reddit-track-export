"""
Reddit Saved Posts Exporter - r/techno (cookie-versie)
=======================================================
Haalt opgeslagen posts op uit r/techno via je browser-cookies,
exporteert naar twee CSV-bestanden:
  - techno_tracks.csv      : volledig overzicht (alle kolommen)
  - techno_tracks_sldl.csv : klaar voor sldl/slskdl (Artist, Title)

Unsaved de posts daarna automatisch.

INSTALLATIE:
    pip install requests

GEBRUIK:
    1. Zet cookies.json in dezelfde map als dit script
    2. python reddit_techno_export.py
"""

import requests
import time
import csv
import re
import os
import json
from datetime import datetime

# ============================================================
# CONFIG
# ============================================================
COOKIES_FILE     = "cookies.json"           # jouw geëxporteerde cookies
SUBREDDIT_FILTER = "techno"                 # alleen posts uit dit subreddit
OUTPUT_CSV       = "techno_tracks.csv"      # volledig overzicht
OUTPUT_SLDL      = "techno_tracks_sldl.csv" # voor sldl/slskdl
UNSAVE_POSTS     = True                     # True = direct unsaven na exporteren
# ============================================================


def load_cookies(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        raw = json.load(f)
    cookies = {}
    for c in raw:
        if c.get("Store raw") == "firefox-default":
            cookies[c["Name raw"]] = c["Content raw"]
    return cookies


def parse_artist_title(post_title: str) -> tuple:
    cleaned = re.sub(r"^\[.*?\]\s*", "", post_title).strip()
    cleaned = re.sub(r"^\(.*?\)\s*", "", cleaned).strip()
    if " - " in cleaned:
        parts  = cleaned.split(" - ", 1)
        artist = parts[0].strip()
        title  = re.sub(r"\s*[\[\(].*?[\]\)]$", "", parts[1]).strip()
        return artist, title
    return "", post_title.strip()


def get_username(session: requests.Session) -> str:
    resp = session.get("https://www.reddit.com/api/me.json")
    resp.raise_for_status()
    data = resp.json()
    # Reddit geeft gebruikersnaam terug in data.name
    return data["data"]["name"]


def get_saved_posts(session: requests.Session, username: str) -> list:
    posts = []
    after = None
    page  = 0
    while True:
        page  += 1
        url    = f"https://www.reddit.com/user/{username}/saved.json"
        params = {"limit": 100, "type": "links"}
        if after:
            params["after"] = after
        resp = session.get(url, params=params)
        resp.raise_for_status()
        data     = resp.json()
        children = data["data"]["children"]
        if not children:
            break
        for child in children:
            item = child["data"]
            if item.get("subreddit", "").lower() == SUBREDDIT_FILTER.lower():
                posts.append(item)
        after = data["data"].get("after")
        print(f"  Pagina {page}: {len(children)} items opgehaald, {len(posts)} techno-posts tot nu toe...")
        if not after:
            break
    return posts


def get_modhash(session: requests.Session) -> str:
    resp = session.get("https://www.reddit.com/api/me.json")
    resp.raise_for_status()
    return resp.json()["data"]["modhash"]


def unsave_post(session: requests.Session, fullname: str, modhash: str):
    resp = session.post(
        "https://www.reddit.com/api/unsave",
        data={"id": fullname, "uh": modhash},
        headers={"X-Modhash": modhash},
    )
    resp.raise_for_status()


def main():
    print("🍪 Cookies laden...")
    if not os.path.isfile(COOKIES_FILE):
        print(f"❌ Bestand '{COOKIES_FILE}' niet gevonden.")
        return

    cookies = load_cookies(COOKIES_FILE)
    if not cookies:
        print("❌ Geen geldige cookies gevonden.")
        return

    session = requests.Session()
    session.cookies.update(cookies)
    session.headers.update({"User-Agent": "Mozilla/5.0 (compatible; techno_exporter/1.0)"})

    print("🔗 Verbinden met Reddit...")
    try:
        username = get_username(session)
    except Exception as e:
        print(f"❌ Kon niet inloggen: {e}")
        print("   Exporteer nieuwe cookies uit Firefox en vervang cookies.json.")
        return

    print(f"✅ Ingelogd als: u/{username}\n")
    print(f"📥 Opgeslagen posts ophalen uit r/{SUBREDDIT_FILTER}...")

    posts = get_saved_posts(session, username)
    print(f"\n🎵 Totaal gevonden: {len(posts)} techno-posts\n")

    if not posts:
        print("Geen posts gevonden. Klaar!")
        return

    rows      = []
    fullnames = []

    for item in posts:
        artist, title = parse_artist_title(item["title"])
        rows.append({
            "artist":    artist,
            "title":     title,
            "raw_title": item["title"],
            "url":       f"https://reddit.com{item['permalink']}",
            "post_url":  item.get("url", ""),
            "saved_on":  datetime.utcfromtimestamp(item["created_utc"]).strftime("%Y-%m-%d"),
        })
        fullnames.append(item["name"])

    # --- Volledig CSV ---
    file_exists = os.path.isfile(OUTPUT_CSV)
    with open(OUTPUT_CSV, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["artist", "title", "raw_title", "url", "post_url", "saved_on"])
        if not file_exists:
            writer.writeheader()
        writer.writerows(rows)
    print(f"💾 Volledig overzicht: {OUTPUT_CSV}")

    # --- sldl CSV (Artist, Title kolommen) ---
    sldl_exists = os.path.isfile(OUTPUT_SLDL)
    with open(OUTPUT_SLDL, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["Artist", "Title"])
        if not sldl_exists:
            writer.writeheader()
        for row in rows:
            # Sla over als artiest of titel leeg is
            if row["artist"] and row["title"]:
                writer.writerow({"Artist": row["artist"], "Title": row["title"]})
            else:
                print(f"  ⚠️  Kon niet parsen (overgeslagen in sldl): {row['raw_title']}")
    print(f"🎧 sldl-bestand:       {OUTPUT_SLDL}")

    # Preview
    print("\n--- Preview (eerste 5 tracks) ---")
    for row in rows[:5]:
        print(f"  {row['artist'] or '?'} — {row['title']}")
    if len(rows) > 5:
        print(f"  ... en nog {len(rows) - 5} meer")

    # --- Unsaven ---
    if UNSAVE_POSTS:
        modhash = get_modhash(session)
        print(f"\n🗑️  Posts unsaven ({len(fullnames)} stuks)...")
        for i, (fullname, row) in enumerate(zip(fullnames, rows), 1):
            try:
                unsave_post(session, fullname, modhash)
                print(f"  [{i}/{len(fullnames)}] Unsaved: {row['raw_title'][:60]}...")
                time.sleep(0.5)
            except Exception as e:
                print(f"  [{i}/{len(fullnames)}] ⚠️  Mislukt: {e}")
        print("✅ Klaar met unsaven!")

    print(f"\n🎉 Klaar! Gebruik '{OUTPUT_SLDL}' in sldl met:")
    print(f"   sldl \"{OUTPUT_SLDL}\"")


if __name__ == "__main__":
    main()
