"""Made-up channels and videos, so the tracker can be shown without an API key."""

from datetime import timedelta


def channels(now):
    def channel(name, usual, hits):
        videos = []
        for n in range(12):
            title, views = hits.get(n, (f"{name}: regular update #{n + 1}", usual + (n % 5 - 2) * usual // 10))
            videos.append({
                "id": f"{name}-{n}",
                "title": title,
                "published": (now - timedelta(days=n * 2 + 1)).isoformat(),
                "views": views,
                "seconds": 45,
            })
        return name, videos

    return {
        "@sample-ai-tools": channel("Sample AI Tools", 8000, {1: ("I let an AI agent plan my whole week", 96000)}),
        "@sample-code-lab": channel("Sample Code Lab", 3000, {2: ("3 prompts that fixed my messy code", 14400)}),
        "@sample-creator": channel("Sample Creator", 20000, {0: ("This free tool edits your videos", 52000)}),
    }
