"""Outlier tracker: finds short videos doing far better than their channel's usual.

    python tracker.py --demo   # made-up sample data, no API key needed
    python tracker.py          # real data from the YouTube Data API
"""

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import median

from dashboard import render

ROOT = Path(__file__).resolve().parent
API = "https://www.googleapis.com/youtube/v3/"

MAX_SHORT_SECONDS = 180  # duration is the filter; the API has no "is a Short" field
SETTLE_DAYS = 2          # videos younger than this are left out of the "usual" figure
MIN_BASELINE = 5         # fewer comparison videos than this gives no score


class TrackerError(Exception):
    pass


def api_get(endpoint, params, key):
    url = API + endpoint + "?" + urllib.parse.urlencode(params)
    # The key goes in a header so it never shows up in a URL or an error message.
    request = urllib.request.Request(url, headers={"X-goog-api-key": key})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        try:
            reason = json.load(error)["error"]["message"]
        except (ValueError, KeyError, TypeError):
            reason = error.reason
        raise TrackerError(f"YouTube API error {error.code}: {reason}") from None
    except (urllib.error.URLError, TimeoutError, ValueError) as error:
        raise TrackerError(f"Could not reach YouTube: {error}") from None


def parse_duration(text):
    """Turns an ISO 8601 duration such as PT1M5S into seconds."""
    match = re.fullmatch(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?", text or "")
    if not match:
        return 0
    days, hours, minutes, seconds = (int(part or 0) for part in match.groups())
    return days * 86400 + hours * 3600 + minutes * 60 + seconds


def parse_time(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def fetch_channel(handle, key):
    """Returns (channel name, the latest uploads) for one @handle. Costs 3 API units."""
    found = api_get("channels", {"part": "snippet,contentDetails", "forHandle": handle}, key)
    if not found.get("items"):
        raise TrackerError("no channel has this handle")
    channel = found["items"][0]
    uploads = channel["contentDetails"]["relatedPlaylists"]["uploads"]
    listing = api_get("playlistItems", {"part": "contentDetails", "playlistId": uploads, "maxResults": 50}, key)
    ids = [item["contentDetails"]["videoId"] for item in listing.get("items", [])]
    if not ids:
        raise TrackerError("the channel has no uploads")
    details = api_get("videos", {"part": "snippet,statistics,contentDetails", "id": ",".join(ids)}, key)
    videos = [
        {
            "id": item["id"],
            "title": item["snippet"]["title"],
            "published": item["snippet"]["publishedAt"],
            "views": int(item["statistics"]["viewCount"]),
            "seconds": parse_duration(item["contentDetails"].get("duration")),
        }
        for item in details.get("items", [])
        if "viewCount" in item.get("statistics", {})
    ]
    return channel["snippet"]["title"], videos


def score_channel(name, videos, now, window_days):
    """Scores each recent short as its views divided by the median of the channel's other shorts."""
    shorts = [v for v in videos if 0 < v["seconds"] <= MAX_SHORT_SECONDS]
    settled = [v for v in shorts if now - parse_time(v["published"]) >= timedelta(days=SETTLE_DAYS)]
    scored = []
    for video in shorts:
        age = now - parse_time(video["published"])
        if age > timedelta(days=window_days):
            continue
        others = [v["views"] for v in settled if v["id"] != video["id"]]
        if len(others) < MIN_BASELINE or median(others) == 0:
            continue
        scored.append({
            **video,
            "channel": name,
            "usual": int(median(others)),
            "score": round(video["views"] / median(others), 1),
            "age_days": max(age.days, 0),
        })
    return scored


def run(handles, fetch, now, window_days):
    """Checks every channel. One broken channel is reported but does not stop the rest."""
    videos, problems, checked = [], [], 0
    for handle in handles:
        try:
            name, uploads = fetch(handle)
        except TrackerError as error:
            problems.append(f"{handle}: {error}")
            continue
        except (KeyError, IndexError, TypeError, ValueError) as error:
            problems.append(f"{handle}: unexpected data from YouTube ({error!r})")
            continue
        checked += 1
        scored = score_channel(name, uploads, now, window_days)
        if not scored:
            problems.append(f"{handle}: no short could be scored (none recent, or too few to compare)")
        videos.extend(scored)

    if not videos:
        status = "failed"
        if not problems:
            problems.append("No channels are listed in channels.json.")
    elif problems:
        status = "partial"
    else:
        status = "ok"
    videos.sort(key=lambda v: v["score"], reverse=True)
    return {
        "status": status,
        "ran_at": now.isoformat(timespec="seconds"),
        "data_from": now.isoformat(timespec="seconds"),
        "channels_checked": checked,
        "channels_total": len(handles),
        "problems": problems,
        "videos": videos,
    }


def save(result, out_dir):
    """Writes the dashboard. A failed run keeps the last good videos and says so."""
    out_dir.mkdir(parents=True, exist_ok=True)
    data_file = out_dir / "results.json"
    if result["status"] == "failed" and data_file.exists():
        try:
            previous = json.loads(data_file.read_text(encoding="utf-8"))
            result = {**result, "videos": previous["videos"], "data_from": previous["data_from"]}
        except (ValueError, KeyError, TypeError):
            result["problems"].append("The previous results file was unreadable.")
    data_file.write_text(json.dumps(result, indent=2), encoding="utf-8")
    (out_dir / "dashboard.html").write_text(render(result), encoding="utf-8")
    with (out_dir / "runs.log").open("a", encoding="utf-8") as log:
        log.write(f"{result['ran_at']} {result['status']} "
                  f"channels={result['channels_checked']}/{result['channels_total']} "
                  f"problems={len(result['problems'])}\n")
    return result


def load_key():
    key = os.environ.get("YOUTUBE_API_KEY", "")
    env_file = ROOT / ".env"
    if not key and env_file.exists():
        for line in env_file.read_text(encoding="utf-8-sig").splitlines():
            name, _, value = line.partition("=")
            if name.strip() == "YOUTUBE_API_KEY":
                key = value.strip().strip("\"'")
    return key


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--demo", action="store_true", help="use made-up sample data")
    parser.add_argument("--days", type=int, default=14, help="how far back to look for outliers (default 14)")
    args = parser.parse_args()
    now = datetime.now(timezone.utc)

    if args.demo:
        from sample_data import channels
        samples = channels(now)
        result = run(list(samples), samples.__getitem__, now, args.days)
        result["demo"] = True
        out_dir = ROOT / "output" / "demo"
    else:
        out_dir = ROOT / "output" / "live"
        try:
            handles = json.loads((ROOT / "channels.json").read_text(encoding="utf-8-sig"))
            if not isinstance(handles, list) or not all(isinstance(h, str) for h in handles):
                raise ValueError("expected a list of @handles")
            key = load_key()
            if not key:
                raise ValueError("no API key: put YOUTUBE_API_KEY=... in a file named .env (see README.md)")
            result = run(handles, lambda handle: fetch_channel(handle, key), now, args.days)
        except (OSError, ValueError) as error:
            # A setup problem still updates the dashboard, so a scheduled run can't fail unseen.
            result = run([], None, now, args.days)
            result["problems"] = [f"Setup problem: {error}"]

    result = save(result, out_dir)
    print(f"Status: {result['status'].upper()} "
          f"({result['channels_checked']}/{result['channels_total']} channels)")
    for problem in result["problems"]:
        print(f"  ! {problem}")
    print(f"Dashboard: {out_dir / 'dashboard.html'}")
    return {"ok": 0, "partial": 1, "failed": 2}[result["status"]]


if __name__ == "__main__":
    sys.exit(main())
