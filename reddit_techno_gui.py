"""
Reddit Techno Track Exporter - GUI versie
==========================================
INSTALLATIE:
    pip install requests

GEBRUIK:
    python reddit_techno_gui.py
"""

import tkinter as tk
from tkinter import filedialog, scrolledtext
import threading
import requests
import csv
import re
import os
import json
import time
from datetime import datetime


# ─── Reddit logica ────────────────────────────────────────────────────────────

def load_cookies(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        raw = json.load(f)
    cookies = {}
    for c in raw:
        if c.get("Store raw") == "firefox-default":
            cookies[c["Name raw"]] = c["Content raw"]
    return cookies


def parse_artist_title(post_title: str):
    cleaned = re.sub(r"^\[.*?\]\s*", "", post_title).strip()
    cleaned = re.sub(r"^\(.*?\)\s*", "", cleaned).strip()
    if " - " in cleaned:
        parts  = cleaned.split(" - ", 1)
        artist = parts[0].strip()
        title  = re.sub(r"\s*[\[\(].*?[\]\)]$", "", parts[1]).strip()
        return artist, title
    return "", post_title.strip()


def get_username(session):
    resp = session.get("https://www.reddit.com/api/me.json")
    resp.raise_for_status()
    return resp.json()["data"]["name"]


def get_modhash(session):
    resp = session.get("https://www.reddit.com/api/me.json")
    resp.raise_for_status()
    return resp.json()["data"]["modhash"]


def get_saved_posts(session, username, subreddit, log):
    posts = []
    after = None
    page  = 0
    while True:
        page  += 1
        url    = f"https://www.reddit.com/user/{username}/saved.json"
        params = {"limit": 100, "type": "links"}
        if after:
            params["after"] = after
        resp     = session.get(url, params=params)
        resp.raise_for_status()
        data     = resp.json()
        children = data["data"]["children"]
        if not children:
            break
        for child in children:
            item = child["data"]
            if item.get("subreddit", "").lower() == subreddit.lower():
                posts.append(item)
        log(f"  Pagina {page}: {len(posts)} techno-posts tot nu toe...")
        after = data["data"].get("after")
        if not after:
            break
    return posts


def run_export(cookies_path, output_dir, subreddit, unsave, log, on_done):
    try:
        log("🍪 Cookies laden...")
        cookies = load_cookies(cookies_path)
        if not cookies:
            log("❌ Geen geldige cookies gevonden.")
            on_done(False)
            return

        session = requests.Session()
        session.cookies.update(cookies)
        session.headers.update({"User-Agent": "Mozilla/5.0 (X11; Linux x86_64; rv:124.0) Gecko/20100101 Firefox/124.0"})

        log("🔗 Verbinden met Reddit...")
        try:
            username = get_username(session)
        except Exception as e:
            log(f"❌ Kon niet inloggen: {e}")
            log("   Exporteer nieuwe cookies uit Firefox en vervang cookies.json.")
            on_done(False)
            return

        log(f"✅ Ingelogd als: u/{username}\n")
        log(f"📥 Opgeslagen posts ophalen uit r/{subreddit}...")

        posts = get_saved_posts(session, username, subreddit, log)
        log(f"\n🎵 Totaal gevonden: {len(posts)} posts\n")

        if not posts:
            log("Geen posts gevonden. Klaar!")
            on_done(True)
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

        # Volledig CSV
        out_full = os.path.join(output_dir, "techno_tracks.csv")
        file_exists = os.path.isfile(out_full)
        with open(out_full, "a", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=["artist","title","raw_title","url","post_url","saved_on"])
            if not file_exists:
                writer.writeheader()
            writer.writerows(rows)
        log(f"💾 Volledig overzicht: {out_full}")

        # sldl CSV
        out_sldl = os.path.join(output_dir, "techno_tracks_sldl.csv")
        sldl_exists = os.path.isfile(out_sldl)
        skipped = 0
        with open(out_sldl, "a", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=["Artist","Title"])
            if not sldl_exists:
                writer.writeheader()
            for row in rows:
                if row["artist"] and row["title"]:
                    writer.writerow({"Artist": row["artist"], "Title": row["title"]})
                else:
                    skipped += 1
        log(f"🎧 sldl-bestand:       {out_sldl}")
        if skipped:
            log(f"⚠️  {skipped} posts overgeslagen (geen 'Artiest - Titel' formaat)")

        # Unsaven
        if unsave:
            log(f"\n🗑️  Posts unsaven ({len(fullnames)} stuks)...")
            modhash = get_modhash(session)
            for i, (fullname, row) in enumerate(zip(fullnames, rows), 1):
                try:
                    session.post(
                        "https://www.reddit.com/api/unsave",
                        data={"id": fullname, "uh": modhash},
                        headers={"X-Modhash": modhash},
                    ).raise_for_status()
                    log(f"  [{i}/{len(fullnames)}] Unsaved: {row['raw_title'][:55]}...")
                    time.sleep(0.5)
                except Exception as e:
                    log(f"  [{i}/{len(fullnames)}] ⚠️  Mislukt: {e}")
            log("✅ Klaar met unsaven!")

        log(f"\n🎉 {len(rows)} tracks geëxporteerd!")
        on_done(True)

    except Exception as e:
        log(f"\n❌ Onverwachte fout: {e}")
        on_done(False)


# ─── GUI ──────────────────────────────────────────────────────────────────────

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Reddit Techno Track Exporter")
        self.resizable(False, False)
        self.configure(bg="#0d0d0d")

        # Kleuren
        BG      = "#0d0d0d"
        PANEL   = "#161616"
        ACCENT  = "#ff3c00"
        FG      = "#f0f0f0"
        MUTED   = "#666666"
        BORDER  = "#2a2a2a"
        SUCCESS = "#00e676"

        self._bg     = BG
        self._accent = ACCENT
        self._fg     = FG
        self._panel  = PANEL
        self._success = SUCCESS

        pad = dict(padx=24, pady=10)

        # ── Header ──
        header = tk.Frame(self, bg=BG)
        header.pack(fill="x", padx=24, pady=(24, 4))
        tk.Label(header, text="TECHNO", font=("Courier New", 22, "bold"),
                 bg=BG, fg=ACCENT).pack(side="left")
        tk.Label(header, text=" TRACK EXPORTER", font=("Courier New", 22),
                 bg=BG, fg=FG).pack(side="left")

        tk.Label(self, text="r/techno  →  CSV  →  sldl", font=("Courier New", 10),
                 bg=BG, fg=MUTED).pack(anchor="w", padx=24, pady=(0, 16))

        # ── Divider ──
        tk.Frame(self, bg=BORDER, height=1).pack(fill="x", padx=24)

        # ── Cookies ──
        f1 = tk.Frame(self, bg=BG)
        f1.pack(fill="x", **pad)
        tk.Label(f1, text="COOKIES.JSON", font=("Courier New", 9, "bold"),
                 bg=BG, fg=MUTED).pack(anchor="w")
        row1 = tk.Frame(f1, bg=BG)
        row1.pack(fill="x", pady=(4, 0))
        self.cookies_var = tk.StringVar(value="Geen bestand geselecteerd")
        tk.Label(row1, textvariable=self.cookies_var, font=("Courier New", 10),
                 bg=PANEL, fg=FG, anchor="w", width=44,
                 relief="flat", padx=10, pady=8).pack(side="left")
        tk.Button(row1, text="KIES", font=("Courier New", 9, "bold"),
                  bg=ACCENT, fg="white", relief="flat", padx=16, pady=8,
                  cursor="hand2", activebackground="#cc3000", activeforeground="white",
                  command=self.pick_cookies).pack(side="left", padx=(8, 0))

        # ── Output map ──
        f2 = tk.Frame(self, bg=BG)
        f2.pack(fill="x", **pad)
        tk.Label(f2, text="OUTPUT MAP", font=("Courier New", 9, "bold"),
                 bg=BG, fg=MUTED).pack(anchor="w")
        row2 = tk.Frame(f2, bg=BG)
        row2.pack(fill="x", pady=(4, 0))
        self.output_var = tk.StringVar(value=os.path.expanduser("~\\Desktop"))
        tk.Label(row2, textvariable=self.output_var, font=("Courier New", 10),
                 bg=PANEL, fg=FG, anchor="w", width=44,
                 relief="flat", padx=10, pady=8).pack(side="left")
        tk.Button(row2, text="KIES", font=("Courier New", 9, "bold"),
                  bg=PANEL, fg=FG, relief="flat", padx=16, pady=8,
                  cursor="hand2", activebackground=BORDER, activeforeground=FG,
                  command=self.pick_output).pack(side="left", padx=(8, 0))

        # ── Opties ──
        f3 = tk.Frame(self, bg=BG)
        f3.pack(fill="x", **pad)
        tk.Label(f3, text="OPTIES", font=("Courier New", 9, "bold"),
                 bg=BG, fg=MUTED).pack(anchor="w")
        opts = tk.Frame(f3, bg=BG)
        opts.pack(fill="x", pady=(6, 0))

        self.unsave_var = tk.BooleanVar(value=True)
        cb = tk.Checkbutton(opts, text="Automatisch unsaven na export",
                            variable=self.unsave_var,
                            font=("Courier New", 10), bg=BG, fg=FG,
                            selectcolor=PANEL, activebackground=BG,
                            activeforeground=FG)
        cb.pack(side="left")

        # ── Divider ──
        tk.Frame(self, bg=BORDER, height=1).pack(fill="x", padx=24)

        # ── Start knop ──
        self.start_btn = tk.Button(self, text="▶  START EXPORT",
                                   font=("Courier New", 12, "bold"),
                                   bg=ACCENT, fg="white", relief="flat",
                                   padx=24, pady=12, cursor="hand2",
                                   activebackground="#cc3000", activeforeground="white",
                                   command=self.start)
        self.start_btn.pack(fill="x", padx=24, pady=16)

        # ── Log ──
        tk.Label(self, text="LOG", font=("Courier New", 9, "bold"),
                 bg=BG, fg=MUTED).pack(anchor="w", padx=24)
        self.log_box = scrolledtext.ScrolledText(
            self, font=("Courier New", 9), bg=PANEL, fg=FG,
            relief="flat", height=14, width=60,
            insertbackground=FG, state="disabled",
            padx=12, pady=10
        )
        self.log_box.pack(padx=24, pady=(4, 24))

        self.cookies_path = None

    def pick_cookies(self):
        path = filedialog.askopenfilename(
            title="Selecteer cookies.json",
            filetypes=[("JSON bestanden", "*.json"), ("Alle bestanden", "*.*")]
        )
        if path:
            self.cookies_path = path
            self.cookies_var.set(os.path.basename(path))

    def pick_output(self):
        path = filedialog.askdirectory(title="Selecteer output map")
        if path:
            self.output_var.set(path)

    def log(self, msg):
        self.log_box.configure(state="normal")
        self.log_box.insert("end", msg + "\n")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def start(self):
        if not self.cookies_path:
            self.log("❌ Selecteer eerst een cookies.json bestand.")
            return

        self.start_btn.configure(state="disabled", text="⏳  BEZIG...", bg="#444")
        self.log_box.configure(state="normal")
        self.log_box.delete("1.0", "end")
        self.log_box.configure(state="disabled")

        threading.Thread(
            target=run_export,
            args=(
                self.cookies_path,
                self.output_var.get(),
                "techno",
                self.unsave_var.get(),
                lambda msg: self.after(0, self.log, msg),
                lambda ok: self.after(0, self.on_done, ok),
            ),
            daemon=True
        ).start()

    def on_done(self, success):
        if success:
            self.start_btn.configure(
                state="normal", text="▶  START EXPORT",
                bg=self._success, fg="#000"
            )
            self.after(3000, lambda: self.start_btn.configure(
                bg=self._accent, fg="white", text="▶  START EXPORT"
            ))
        else:
            self.start_btn.configure(
                state="normal", text="▶  START EXPORT", bg=self._accent, fg="white"
            )


if __name__ == "__main__":
    app = App()
    app.mainloop()
