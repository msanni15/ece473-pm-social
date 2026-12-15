"""Extract lagged independent URL mentions from small GDELT Events exports."""

import re
import time
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from urllib.parse import unquote
from zipfile import BadZipFile, ZipFile

from pilot_collect import CACHE, END, OUT, START, THREAD, cached, pd, requests

PAT = {
    "Texas": r"\btalarico\b|\bpaxton\b",
    "Michigan": r"\bel sayed\b|\bmike rogers\b",
    "Alaska": r"\bpeltola\b|\bdan sullivan\b",
}
LAG = pd.Timedelta("1h")


def get(t):
    name = t.strftime("%Y%m%d%H%M%S")

    def fetch():
        if not hasattr(THREAD, "news"):
            THREAD.news = requests.Session()
        for i in range(3):
            try:
                r = THREAD.news.get(
                    "https://data.gdeltproject.org/gdeltv2/" + name + ".export.CSV.zip", timeout=20
                )
                r.raise_for_status()
                with ZipFile(BytesIO(r.content)) as z:
                    data = z.read(z.namelist()[0]).decode("utf-8", "replace")
                urls = {line.split("\t")[-1] for line in data.splitlines()}
                hits = []
                for url in sorted(urls):
                    s = re.sub("[^a-z]+", " ", unquote(url).lower())
                    for state, pat in PAT.items():
                        if re.search(pat + "|" + state.lower() + " senate", s):
                            hits.append([state, url])
                time.sleep(0.25)
                return {"n": len(urls), "hits": hits}
            except (requests.RequestException, BadZipFile, IndexError) as exc:
                if i == 2:
                    print("failed", name, type(exc).__name__, flush=True)
                    raise
                time.sleep(2**i)

    try:
        return cached(CACHE / "news" / (name + ".json.gz"), fetch)
    except (requests.RequestException, BadZipFile, IndexError):
        return None


def main():
    times = pd.date_range(START - LAG, END - LAG, freq="15min", inclusive="left")
    rows = []
    audit = []
    with ThreadPoolExecutor(4) as pool:
        for i, (t, b) in enumerate(zip(times, pool.map(get, times))):
            audit.append([t, b["n"] if b else 0])
            if b:
                for state, url in b["hits"]:
                    s = url.lower()
                    kind = next(
                        (
                            k
                            for k, v in [
                                ("poll", "poll|survey"),
                                ("endorsement", "endors"),
                                ("announcement", "announc|official|statement"),
                                ("breaking", "breaking|alert"),
                            ]
                            if re.search(v, s)
                        ),
                        "other",
                    )
                    rows.append([state, t, t + LAG, url, kind])
            if i % 100 == 0:
                print(i, len(rows), flush=True)
    pd.DataFrame(audit, columns=["file_utc", "urls"]).to_csv(OUT / "news_files.csv", index=False)
    d = pd.DataFrame(rows, columns=["state", "file_utc", "available_proxy", "url", "lead"])
    d.drop_duplicates(["state", "url"]).to_csv(OUT / "news_leads.csv", index=False)


if __name__ == "__main__":
    main()
