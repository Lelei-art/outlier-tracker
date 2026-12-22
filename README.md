# Outlier Tracker

Finds short videos doing far better than their channel's usual, so a content team can see
what is taking off. It needs Python 3 and nothing else.

## Try it with sample data

```
python tracker.py --demo
```

Then open `output/demo/dashboard.html`.

## Use real YouTube data

1. In the [Google Cloud Console](https://console.cloud.google.com/), create a project.
2. Enable **YouTube Data API v3**.
3. Under **Credentials**, create an API key and restrict it to that API.
4. Copy `.env.example` to `.env` and paste your key after `YOUTUBE_API_KEY=`.
5. Put the channels you want to watch in `channels.json`. The ones there are only a starting point.
6. Run `python tracker.py`, then open `output/live/dashboard.html`.

Keep `.env` private. It is listed in `.gitignore` so Git leaves it out.

## How the score works

A video's score is its views divided by the median views of the same channel's other recent
shorts. 1x is normal and 5x is five times the usual. Videos of 3 minutes or less count as
shorts. Only the latest 50 uploads are read, and a channel needs at least 5 comparison shorts.

## Nothing breaks quietly

- One broken channel is named on the dashboard while the others still run.
- A run that finds nothing is marked failed, and the last good videos stay on screen with their date.
- The dashboard warns you when no run has finished in over 36 hours.
- Each run adds a line to `runs.log`. The exit code is 0 (ok), 1 (some problems) or 2 (failed).

## Script writer

In Claude Code, run `/write-script` from this folder. It drafts hooks and a script from a top
outlier, using the style in `voice.md`. `python script_writer.py check <file>` blocks a script
that is too long or short, uses overworked phrases, or still has unverified claims. After
posting, record the views with `python script_writer.py log <file> <views>`.

## Tests

```
python -m unittest
```

## Limits and next steps

- It runs when you start it. To run it daily on Windows, `schedule_daily.ps1` sets up a task (optional).
- Newer videos have had less time to collect views, so their scores tend to run low.
- A short video is not always a YouTube Short, because the filter only looks at length.
