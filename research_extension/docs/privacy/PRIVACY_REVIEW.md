# Privacy review of the public repository (Dec 15, 2026)

**Repository:** `github.com/msanni15/ece473-pm-social`.
- **Visibility:** public. As of Dec 15 the GitHub API reports 0 forks and 0 stars.
- **Owner:** `msanni15` (Misimi). Only the owner can change visibility.

**Scope:**
- Every file tracked on the integrated branch `final-research-integration` before clean-up.
- The history of every public branch.

**Constraint:** no history was rewritten and nothing was force-pushed.

## 1. How the inventory was made
**What was scanned:**
- Every tracked file (CSV, JSON, Markdown, HTML, logs, code), including the columns and the first 5,000 rows of every parquet file.
- Patterns: Bluesky account IDs (`did:plc:`), post URIs (`at://`), profile links (`bsky.app/profile/`), handles (`*.bsky.social`), Mastodon accounts.
- Columns named text, handle, display name, bio, author, URI.

**Other checks:**
- **Office and HTML:** the `.docx` and `.html` files were scanned too, and neither contains identifiers.
- **Figures:** two figures that might show post text (`figures/fig_final_injury_case_contexts.png`, `figures/fig_m2_bluesky_injury_timelines.png`) were inspected visually. They show prices, timelines and the names of two NBA players (public figures), but no post text or handles.
- **False positives** (no personal data): code that contains a URL template, and `event_studies.csv`, whose "description" column describes studies.

## 2. Inventory of identifiable material

| Group | Files | Content | Added or changed in commits (author, date) | Public branches containing it |
|---|---|---|---|---|
| A. Raw Bluesky search results | 993 JSON files, about 30 MB (`data/raw/bluesky/`, `bluesky_ingame/`, `final_social/bluesky/`, `social_validation/`) | Full post records: text, handles, display names, account IDs | `4a4913b`, `fe1916d`, `ab90ab0`, `1ce2e46` (Nov 11), `eeeb0e4` (Nov 12), `0769c33` (Nov 30); all Misimi | **All 12**, including `main` |
| B. Post-level parquet | 4 files, about 5 MB (`data/processed/*bluesky_posts.parquet`) | Post text, handles, account IDs | `4a4913b`, `fe1916d`, `1ce2e46`, `eeeb0e4`; Misimi | All 12 |
| C. Small result CSVs with post URIs or text | 5 top-level files (`data/processed/social_validation_review/{annotations,audit}.csv`, `social_validation_sample.csv`, `social_timestamp_diagnostics.csv`, `final_social/injury_source_checks.csv`) and 4 copies or derivatives in `research_extension/` | Post URIs (which contain account IDs), the text of 100 pilot posts, human labels | `1ce2e46`, `eeeb0e4`, `0769c33` (Misimi); `05f9ff3` (Alicia) | All 12 (top-level); `phase1-research-extension`, `misimi/experiments-6-2` |
| D. Annotation files from the research extension | 21 CSV files (`research_extension/review/labels_*.csv`, `review/phase2/*.csv`, `review/human_validation/{alicia,misimi}/*.csv`, `review/archive/*`) | Post text, handles, post URLs, and present-day **author bios and display names** for 200 accounts | `05f9ff3`, `a92effb`, `55f737a` (Dec 14; Alicia) | `phase1-research-extension`; `misimi/experiments-6-2` (relevance files from `05f9ff3` only) |

**Not identifiable** (kept public):
- aggregate results and figures;
- Misimi's Experiment 6 news-URL tables, which hold news articles about public candidates, not social-media users;
- Mastodon hashtag counts;
- the hashed sample manifest.

## 3. What was done on `final-research-integration`

1. **Removed from the branch (1,080 files):**
   - all of groups A, B and D, plus the superseded annotation packages;
   - paths and SHA-256 hashes are listed in `removed_files_manifest.csv`;
   - `.gitignore` rules (top level and `research_extension/`) stop them being re-added, along with any CSV under `research_extension/review/`.
2. **Redacted in place (9 CSVs, group C):**
   - post text dropped;
   - post URIs replaced by keyed hashes (HMAC-SHA256 with a private salt, 16 hex characters), so the two researchers can still link records;
   - labels, timestamps and all other columns kept.
   - `redacted_files_manifest.csv` records each original's SHA-256, so the earlier byte-identical reproduction checks can still be verified against the private originals.
   - Aggregate results computed from these files are unchanged.
3. **Private copies:** everything removed or redacted, with the redaction salt, is in `ece473_private_identifiable_originals.tar.gz`. The streamlined annotation files are in `ece473_human_validation_private.tar.gz`. Both are in `~/Desktop/ece473_share/` (checksums: `SHA256SUMS_private.txt`), for private sharing between Alicia and Misimi only.
4. **Code:** `code/privacy_redact.py` (package, manifest, redact) and `code/build_validation_samples.py` write identifiable material only to git-ignored folders.
5. **Retained:** all aggregate results, all analysis code, the frozen configurations, and the redacted files.
   - The original pipeline (`scripts/`) and the reproduction steps need the private data. See `PRIVATE_DATA.md` at the repository root.

## 4. Is identifiable material still accessible in earlier public commits?

**Yes.** Removing files at the branch tip does not remove them from history:
- **Groups A–C:** reachable from every public branch through Misimi's commits of Nov 11–30, including `main`.
- **Group D:** reachable through `05f9ff3`, `a92effb` and `55f737a` on `phase1-research-extension`, and `05f9ff3` on `misimi/experiments-6-2`.
- **Pull requests:** GitHub keeps pull-request refs (for example PR #10) and cached diff views. These can't be rewritten by a user push.

**Options to remove it fully** (each needs explicit approval from both researchers; none has been done):
- **(a) Make the repository private.** The fastest and most effective option, and it needs no history rewrite. Only Misimi, as owner, can do it.
- **(b) Rewrite history** on every branch (for example with `git filter-repo`) and force-push, then ask GitHub Support to purge cached views and pull-request refs.
  - Downsides: it changes every commit hash, so recorded hashes (spec, log entries) would have to be re-mapped. It breaks existing clones. It can't recall copies already downloaded.
- **(c) Delete and re-create the repository** from a cleaned history. Similar effect and downsides to (b).

**Recommendation:** option (a) now. Then consider (b) only if the repository must become public again.

## 5. Remaining privacy concerns
- **History:** as above, until the repository is made private or its history is rewritten.
- **Timestamps in the redacted files:** these files keep game identifiers and post timestamps to the second. Someone determined could search Bluesky for the public post at that moment. The risk is low, because the posts are public and no handle or text remains, but it is not zero.
- **Private packages:**
  - They include author bios and display names. Share them only with each other, on a restricted link.
  - The redaction salt is inside the private originals package. Don't publish it.
- **The expanded dataset archives (A and B)** contain the full post data for the 351 games. Share them only on a restricted link.
- **Account bios are present-day personal descriptions.** They are used only to check classifications, never as model inputs.
- **Platform terms:** redistributing post-level data should follow Bluesky's terms and the course's data-handling expectations. Aggregate results are unaffected.
