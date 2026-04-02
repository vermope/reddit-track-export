# Reddit Techno Track Exporter

Automatically exports saved posts from r/techno to a CSV file and removes them from your saved list. The CSV is compatible with [sldl](https://github.com/fiso64/sldl) for automatic downloading via Soulseek.

## Features

- Fetches all saved posts from r/techno
- Parses `Artist - Title` from post titles
- Exports to two CSV files:
  - `techno_tracks.csv` — full overview
  - `techno_tracks_sldl.csv` — ready for sldl
- Automatically unsaves posts after export

## Requirements

- Python 3.x
- Firefox with [Cookie Quick Manager](https://addons.mozilla.org/nl/firefox/addon/cookie-quick-manager/) extension

## Installation

```bash
pip install requests
```

## Setup

### 1. Export your Reddit cookies

1. Open Firefox and make sure you're logged into Reddit
2. Click the Cookie Quick Manager icon
3. Go to reddit.com and click **"Save all to file"**
4. Save the file as `cookies.json` in the same folder as the script

### 2. Run the script

```bash
python reddit_techno_export.py
```

### 3. Download with sldl

```bash
sldl "techno_tracks_sldl.csv"
```

## Notes

- **Cookies expire** after a few days — re-export from Firefox if you get a login error
- **Wait 5-10 minutes** if you get a 429 (Too Many Requests) error
- Never commit `cookies.json` to Git — it contains your Reddit session

## .gitignore

Make sure your `.gitignore` includes:

```
cookies.json
techno_tracks.csv
techno_tracks_sldl.csv
```
