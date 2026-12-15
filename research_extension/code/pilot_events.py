"""Post-collection audit only. Never enter these selected events in regressions."""

import re

from pilot_collect import OUT, pd, requests

LEADS = {
    "KFOX": (
        "https://kfoxtv.com/news/nation-world/elon-musk-endorses-ken-paxton-in-texas-us-senate-race",
        "endorsement report",
    ),
    "Fox News": (
        "https://www.foxnews.com/politics/fox-news-poll-texas-senate-race-galloping-toward-photo-finish",
        "poll report",
    ),
    "Newsweek": (
        "https://www.newsweek.com/michigan-senate-debate-mike-rogers-abdul-el-sayed-12596649",
        "debate coverage",
    ),
    "NBC News": (
        "https://www.nbcnews.com/politics/2026-election/trump-justice-department-lawsuit-alaska-senate-rcna605229",
        "official action report",
    ),
    "Guardian": (
        "https://www.theguardian.com/us-news/2026/oct/23/trump-doj-lawsuit-alaska-senate-dan-sullivan",
        "breaking legal news (same action)",
    ),
}


def main():
    d = pd.read_csv(OUT / "news_leads.csv")
    rows = []
    for name, (url, topic) in LEADS.items():
        hit = d[d.url == url]
        if hit.empty:
            continue
        row = {
            "state": hit.iloc[0].state,
            "source": name,
            "topic": topic,
            "url": url,
            "gdelt_utc": hit.iloc[0].file_utc,
        }
        try:
            r = requests.get(url, timeout=12)
            row["http"] = r.status_code
            if r.ok:
                match = re.search(r'"datePublished"\s*:\s*"([^"]+)"', r.text)
                if match:
                    stamp = pd.Timestamp(match[1])
                    if stamp.tzinfo:
                        row["published_utc"] = stamp.tz_convert("UTC")
        except (requests.RequestException, ValueError):
            row["http"] = "unavailable"
        rows.append(row)
    pd.DataFrame(rows).to_csv(OUT / "event_checks.csv", index=False)


if __name__ == "__main__":
    main()
