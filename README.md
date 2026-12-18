# Courtside: when does NBA injury news reach prediction-market prices?

**ECE 473 final project** by Alicia Cheng and Misimi Sanni.

Courtside is a pre-game ledger for NBA prediction markets. For every change in a player's official status (for example *Questionable → Out*), it records when the NBA's official injury report showed it, when Bluesky and Reddit first carried it, how Polymarket's price and taker flow moved around those times, and what that cost the liquidity providers whose quotes were still resting.

**At a glance**
- **Data:** about 12,000 official NBA injury-report PDFs (2024-25 to Dec 2026) parsed into 1.12 million status rows; 116,196 Bluesky and 1,683 Reddit collection windows; Polymarket wallet-level trades (median 2,761 per game in 2025-26); ESPN box scores to validate the statuses.
- **Events:** 1,867 development and 2,070 confirmatory status changes, each matched to its game, player, market and first social report.
- **Rigor:** pre-registered hypotheses; the spec was frozen (SHA-256 recorded) before a single confirmatory run; Holm-adjusted bootstrap tests clustered by date; placebo and sensitivity checks; a ±1-point equivalence rule for null results.
- **Validation:** 150 social posts labelled independently by both authors (claim agreement 88%, κ 0.83; pipeline claim accuracy 91.8%); players listed "out" who still played: 0 of 1,220 in 2025-26; player matching 99.4–100%; hand checks of the parsed data against the raw PDFs; 6 ablations; 183 automated tests.
- **Product:** Game Center, a game timeline with each player's injury-news history, a cross-platform news feed with repeats grouped, a Research Lab, and a replay mode that hides everything not yet public at any chosen moment.

- **Product and code:** [`product/README.md`](product/README.md) (layout, data contract, how to run the app locally)
- **Pre-registration:** [`product/spec/PREREGISTRATION_DRAFT.md`](product/spec/PREREGISTRATION_DRAFT.md), frozen Dec 18, 2026 before the confirmatory run ([`product/spec/FROZEN.txt`](product/spec/FROZEN.txt): SHA-256 and cutoff; decisions in [`product/docs/PRE_FREEZE_REVIEW.md`](product/docs/PRE_FREEZE_REVIEW.md))
- **Results and their labels:** [`product/docs/REPORT_STATUS.md`](product/docs/REPORT_STATUS.md) and [`product/docs/REPORT_NUMBERS.md`](product/docs/REPORT_NUMBERS.md) (every number with its source file)
- **User study materials:** [`product/eval/user_study/STUDY_GUIDE.md`](product/eval/user_study/STUDY_GUIDE.md)
- **Known limits and critique:** [`product/docs/CRITIQUE.md`](product/docs/CRITIQUE.md)

## Design
- **Development season:** 2024-25 (exploratory). **Confirmatory seasons:** 2025-26 and 2026-27 up to Dec 17, 2026, run once under the frozen spec.
- **Hypotheses** (one-sided, Holm across three, date-cluster bootstrap): H1 the price moves in the news direction in the 30 minutes after the official report; H2 it moves before the report; H3 events that appeared first on the monitored social platforms have less left to move at the report.
- **Data:** official NBA injury-report PDFs, Bluesky and Reddit posts, Polymarket trades and prices (Kalshi as a second venue), ESPN schedules and box scores. Courtside's raw data are not in this repository.

## Confirmatory results (pre-registered, run once)
| Test | Estimate [95% CI] | Holm p | Label (spec §5) |
|---|---|---|---|
| H1: move after the report | +0.61 pts [0.50, 0.72], n = 2,064 | < 0.001 | significant |
| H2: move before the report | +0.46 pts [0.35, 0.60], n = 2,066 | < 0.001 | significant |
| H3: social-first − other, post-report move | −0.65 pts [−0.86, −0.45], 344 vs 1,720 | < 0.001 | significant |

All three effects are smaller than one price tick (1 pt). Statistical significance is not economic significance: see the spread and taker numbers in `REPORT_NUMBERS.md`. Development-season (2024-25) results are exploratory and reported separately there, including where they differ from the confirmatory run.

---

# Earlier work: social attention and in-game prediction-market activity

The sections below describe our earlier in-game study (archived; its games are referred to as previously evaluated, and its 202-game holdout was not rerun). Courtside, above, is the final project.

## Earlier study: results

The study covers **66 NBA games** across three chronological cohorts: eight
development games, 24 later October games, and 34 November games. The forecasting
experiments use earlier games for training and test whether Bluesky attention adds
information about price or volume and whether market activity adds information
about subsequent posting. The existing models primarily use posting activity and
attention measures. The joint human review describes the content of sampled posts.

- [Final technical status](reports/final_project_status.md)
- [Forecasting replication methods](reports/final_replication_methods.md)
- [66-game scoring reaction and game-bootstrap results](reports/scoring_reaction_66_handoff.md)
- [Joint human-review criteria](reports/social_annotation_guide.md)
- [Human validation results, figures, and integration handoff](reports/social_validation_handoff.md)

The second-by-second scoring analysis includes 7,451 eligible plays across all
66 games. Misimi Sanni and Alicia Cheng jointly classified the 100-post validation
sample from the eight pilot games: 73 relevant, 26 irrelevant, and one unclear.
The archive retains
the original pilot, unlabelled validation sample, and chronological holdout results.

### Reproduce the final descriptive outputs

From the repository root, install the dependencies and run the two scripts against
the checked-in inputs. Both analyses run offline and leave forecasting artifacts intact.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scripts/run_scoring_reaction.py
.venv/bin/python scripts/run_social_validation.py
.venv/bin/python -m pytest -q
```

## Original Milestone I pilot

This pilot dataset and analysis link **Polymarket** NBA game-winner (moneyline) markets with hourly
**Bluesky** post counts and **GDELT** news-article counts. They are used to test whether outside
attention helps forecast next-hour price moves and trading volume beyond the market's own history.

* Sample: 8 regular-season games, Oct 21–26, 2026 (see `data/processed/markets.csv`)
* Results: `reports/milestone1_summary.md`
* Validation evidence: `reports/validation_report.md`

## Layout
```
src/pmsocial/         reusable modules
  config.py           paths, endpoints, team names/search terms, sample criteria
  apilog.py           HTTP GET with retry/backoff; logs every request to logs/api_requests.jsonl
  polymarket.py       market discovery/selection, hourly prices, trades
  bluesky.py          hourly post search, dedup, abnormal attention
  gdelt.py            raw GKG 15-min files -> team-matched articles -> hourly counts
  integrate.py        (game, hour) panel, features/targets, structural validation
  models.py           baseline vs enhanced linear models, leave-one-game-out CV
  plots.py            figures + descriptive table
scripts/run_pipeline.py   staged CLI
notebooks/milestone1.ipynb  Colab-compatible walkthrough (runs the pipeline, shows outputs)
tests/                unit tests on synthetic fixtures (logic only, never research data)
data/raw/             cached API responses (the genuine source data)
data/processed/       cleaned/merged datasets, checks, model results
figures/              PNG figures
reports/              Milestone I summary + validation report
logs/                 api_requests.jsonl (every request made) + run logs
```

## API requirements
**No accounts or keys are needed.** All of these were verified on 2026-10-27:

| Source | Endpoint | Notes |
|---|---|---|
| Polymarket metadata | `gamma-api.polymarket.com/events?tag_slug=nba` | public |
| Polymarket prices | `clob.polymarket.com/prices-history?market=<token>&fidelity=60` | long ranges are rejected, so requests are chunked in 5-day pieces |
| Polymarket trades | `data-api.polymarket.com/trades?market=<conditionId>&end=<ts>` | offset paging stops at about 5k trades, so we page backward in time with `end` |
| Bluesky | `api.bsky.app/xrpc/app.bsky.feed.searchPosts` | Without login, only page 1 (≤100 posts) is returned and cursor requests get 403. We query 1-hour windows and split any full window down to 15, 5, then 1 minute. `public.api.bsky.app` returns 403 for search. |
| GDELT | `data.gdeltproject.org/gdeltv2/<YYYYMMDDHHMMSS>.gkg.csv.zip` | The DOC API (`api.gdeltproject.org`) returned HTTP 429 on every request from our network, so we read the raw 15-minute GKG files instead. |

## Run locally
```bash
python3 -m venv .venv && source .venv/bin/activate     # or: uv venv --python 3.11
pip install -r requirements.txt
python -m pytest -q tests
python scripts/run_pipeline.py --all
```
Reruns use the cache in `data/raw/` and finish in about a minute, needing only one network request (a logged
probe of the GDELT DOC API).

To re-download everything from scratch, delete the `data/raw/*` contents first. That takes about 30–60 minutes,
mostly Bluesky hourly searches and about 1,500 GDELT files of about 5 MB each, which are streamed and not stored.

Individual stages: `python scripts/run_pipeline.py --stages merge analyze`.

## Run in Google Colab
1. Zip the project folder as `ece473-pm-social.zip` (the top-level folder inside the zip must be `ece473-pm-social/`).
   On a Mac, right-click the folder and choose **Compress**.
2. Open https://colab.research.google.com, then **File → Upload notebook**, and pick `notebooks/milestone1.ipynb`.
3. In Colab's left sidebar, click the 📁 **Files** icon, then the upload icon, and upload `ece473-pm-social.zip`.
   Wait for the upload to finish.
4. **Runtime → Run all.** The first cell unzips the project, the second installs the requirements, and the rest run
   the pipeline from the cached raw data and display tables and figures.

   *Alternative:* put the unzipped folder in Google Drive at `MyDrive/ece473-pm-social`, skip step 3,
   and approve the Drive-mount prompt when the first cell runs.

## Reproducibility notes
* All timestamps are UTC. Panel row `t` covers `[t, t+1h)`. Features use hour `t` and earlier, and targets are hour `t+1`.
  Only pregame hours are kept: an hour whose interval ends after scheduled tip-off is dropped.
* Missing data is never turned into zero:
  * A failed Bluesky window is stored as NaN.
  * A GDELT hour with fewer than 4 processed files is NaN.
  * Hours without a price snapshot are forward-filled and flagged (`price_observed`).
* The sample is fixed by the rules in `config.py`: moneyline volume ≥ $250k, at least 48 pregame hourly price
  points, highest volume first, and no team used twice.
