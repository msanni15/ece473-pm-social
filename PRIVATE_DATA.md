# Private data (not in this repository)

From the branch `final-research-integration` onward, post-level social-media data is **not committed**. That means post text, handles, account IDs and author bios. It is shared privately between the researchers.

The full review is in `research_extension/docs/privacy/PRIVACY_REVIEW.md`.

## What to restore, and from where

| Needed for | Private archive | Restore to |
|---|---|---|
| The original pipeline (`scripts/`): raw Bluesky searches and post-level parquet files | `ece473_private_identifiable_originals.tar.gz`, folder `identifiable_originals/` | The same relative paths at the repository root (`data/raw/...`, `data/processed/...`) |
| Byte-identical checks of the redacted result files | the same archive | Compare with the original SHA-256 values in `research_extension/docs/privacy/redacted_files_manifest.csv` |
| The research extension (351 games) | `ece473_expanded_dataset_A_required.tar.gz` (and optional B) | `research_extension/data/` |
| Human validation | `ece473_human_validation_private.tar.gz` | `research_extension/review/human_validation/private/` |

**Checksums:**
- `SHA256SUMS.txt`: the dataset archives.
- `SHA256SUMS_private.txt`: the private archives.

Share these archives only between the two researchers, on restricted links.
