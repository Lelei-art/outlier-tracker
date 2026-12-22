"""Turns a run's results into a single HTML page."""

from html import escape
from urllib.parse import quote

STALE_HOURS = 36  # a daily run older than this means the schedule has stopped

PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Outlier Tracker</title>
<style>
  :root { --bg:#f7f7f5; --card:#fff; --ink:#1c1c1a; --mute:#6b6b66; --line:#e3e3de; --hot:#c2410c; }
  @media (prefers-color-scheme: dark) {
    :root { --bg:#161615; --card:#1f1f1d; --ink:#ededea; --mute:#a3a39d; --line:#33332f; --hot:#fb923c; }
  }
  body { margin:0; background:var(--bg); color:var(--ink); font:15px/1.5 system-ui,sans-serif; }
  main { max-width:860px; margin:0 auto; padding:32px 16px; }
  h1 { margin:0; font-size:26px; }
  .meta { color:var(--mute); margin:4px 0 20px; }
  .banner { border:1px solid; border-radius:8px; padding:12px 16px; margin-bottom:16px; }
  .banner ul { margin:6px 0 0; padding-left:20px; }
  .ok { color:#15803d; } .partial { color:#b45309; } .failed { color:#dc2626; }
  .video { display:flex; gap:16px; background:var(--card); border:1px solid var(--line);
           border-radius:8px; padding:12px 16px; margin-bottom:8px; }
  .score { min-width:72px; font-size:22px; font-weight:700; color:var(--mute); }
  .score.hot { color:var(--hot); }
  .video a { color:inherit; font-weight:600; overflow-wrap:anywhere; }
  .video small { display:block; color:var(--mute); }
</style>
</head>
<body>
<main>
  <h1>Outlier Tracker</h1>
  <p class="meta">__META__</p>
  <div id="stale" class="banner failed" hidden>
    <strong>This page is out of date.</strong> No run has finished in over __STALE__ hours. Check the schedule.
  </div>
  __BANNER__
  __VIDEOS__
</main>
<script>
  const ranAt = new Date("__RAN_AT__");
  document.getElementById("stale").hidden = Date.now() - ranAt < __STALE__ * 3600000;
</script>
</body>
</html>
"""


def banner(result):
    status = result["status"]
    headline = {
        "ok": "All channels checked.",
        "partial": "Some channels had problems.",
        "failed": "The last run failed.",
    }[status]
    if status == "failed" and result["videos"]:
        headline += f" The videos below are from {result['data_from'][:10]}."
    problems = "".join(f"<li>{escape(p)}</li>" for p in result["problems"])
    return (f'<div class="banner {status}"><strong>{escape(headline)}</strong>'
            f'{f"<ul>{problems}</ul>" if problems else ""}</div>')


def card(video, demo):
    title = escape(video["title"])
    unit = "day" if video["age_days"] == 1 else "days"
    if not demo:
        title = f'<a href="https://www.youtube.com/watch?v={quote(video["id"])}">{title}</a>'
    else:
        title = f"<strong>{title}</strong>"
    hot = " hot" if video["score"] >= 3 else ""
    return (f'<div class="video"><div class="score{hot}">{video["score"]}x</div><div>{title}'
            f'<small>{escape(video["channel"])} · {video["views"]:,} views '
            f'(usually {video["usual"]:,}) · {video["age_days"]} {unit} old</small></div></div>')


def render(result):
    demo = result.get("demo", False)
    meta = (f"Last run {result['ran_at'][:16].replace('T', ' ')} UTC · "
            f"{result['channels_checked']} of {result['channels_total']} channels · "
            f"score = views compared with that channel's usual short")
    if demo:
        meta = "SAMPLE DATA, not real videos · " + meta
    videos = "".join(card(v, demo) for v in result["videos"]) or "<p>No videos to show yet.</p>"
    return (PAGE.replace("__META__", escape(meta, quote=False))
            .replace("__STALE__", str(STALE_HOURS))
            .replace("__RAN_AT__", escape(result["ran_at"]))
            .replace("__BANNER__", banner(result))
            # Video text goes in last so a title can't be mistaken for a placeholder.
            .replace("__VIDEOS__", videos))
