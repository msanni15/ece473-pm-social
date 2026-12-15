"""Privacy clean-up for the public branch final-research-integration (Dec 15, 2026).

Steps (run in this order):
  package : copy every identifiable original (raw post archives, post-level parquet files, superseded annotation files,
            and the originals of the files redacted below) plus the private annotation materials into two tarballs in
            ~/Desktop/ece473_share/, with SHA-256 checksums. Nothing is deleted by this step.
  redact  : rewrite the registered small result CSVs: drop post text; replace post URIs with keyed hashes
            (HMAC-SHA256 with a private salt, 16 hex chars) so the two researchers can still link records; record the
            SHA-256 of each original so the earlier byte-identical reproduction checks remain verifiable privately.
  manifest: write research_extension/docs/privacy/{removed_files,redacted_files}_manifest.csv (paths and hashes only).

Removal of the raw files from the branch is done with `git rm` (see docs/privacy/PRIVACY_REVIEW.md). History is not
rewritten. No analysis result, model or frozen file is changed.
"""
import argparse
import hashlib
import hmac
import io
import secrets
import subprocess
import tarfile
from pathlib import Path

import pandas as pd

REMOVE_PREFIXES = [  # original project (top level): post-level data with text, handles or DIDs
    "data/raw/bluesky/", "data/raw/bluesky_ingame/", "data/raw/final_social/bluesky/", "data/raw/social_validation/",
    "data/processed/bluesky_posts.parquet", "data/processed/ingame_bluesky_posts.parquet",
    "data/processed/final_social/bluesky_posts.parquet", "data/processed/final_replication/bluesky_posts.parquet",
    # research extension: superseded annotation files with post text, handles and bios
    "research_extension/review/archive/", "research_extension/review/human_validation/alicia/",
    "research_extension/review/human_validation/misimi/"]
REDACT = {  # path: (identifier columns to key, columns to drop)
    "data/processed/final_social/injury_source_checks.csv": (["post_uri"], []),
    "data/processed/social_timestamp_diagnostics.csv": (["uri"], []),
    "data/processed/social_validation_review/annotations.csv": (["uri"], ["text"]),
    "data/processed/social_validation_review/audit.csv": (["uri"], []),
    "data/processed/social_validation_sample.csv": (["uri"], ["text"]),
    "research_extension/results/phase1/query_validation/human_labels_vs_rule.csv": (["uri"], ["text"]),
    "research_extension/reproduction/original_outputs/final_social/injury_source_checks.csv": (["post_uri"], []),
    "research_extension/reproduction/original_outputs/social_validation_review/annotations.csv": (["uri"], ["text"]),
    "research_extension/reproduction/original_outputs/social_validation_review/audit.csv": (["uri"], []),
}


def sha(b):
    return hashlib.sha256(b).hexdigest()


def tracked(repo):
    return subprocess.run(["git", "ls-files"], cwd=repo, capture_output=True, text=True, check=True).stdout.split("\n")


def to_remove(repo):
    return [f for f in tracked(repo) if f and any(f.startswith(p) for p in REMOVE_PREFIXES)]


def salt_path(ext):
    return ext / "private_identifiable/redaction_salt.txt"


def get_salt(ext):
    p = salt_path(ext)
    if not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(secrets.token_hex(32))
    return bytes.fromhex(p.read_text().strip())


def key(salt, v):
    return v if pd.isna(v) or v == "" else hmac.new(salt, str(v).encode(), hashlib.sha256).hexdigest()[:16]


def package(repo, ext, share):
    removed = to_remove(repo)
    originals = removed + [p for p in REDACT if (repo / p).exists()]
    out1 = share / "ece473_private_identifiable_originals.tar.gz"
    with tarfile.open(out1, "w:gz") as t:
        for p in originals:
            t.add(repo / p, arcname=f"identifiable_originals/{p}")
        t.add(salt_path(ext), arcname="redaction_salt.txt")
    out2 = share / "ece473_human_validation_private.tar.gz"
    with tarfile.open(out2, "w:gz") as t:
        t.add(ext / "review/human_validation/private", arcname="human_validation_private")
        for doc in ("README.md", "ANNOTATION_GUIDE.md", "sample_manifest.csv"):
            t.add(ext / "review/human_validation" / doc, arcname=f"human_validation_private/{doc}")
    lines = [f"{sha(p.read_bytes())}  {p.name}" for p in (out1, out2)]
    (share / "SHA256SUMS_private.txt").write_text("\n".join(lines) + "\n")
    print(f"packaged {len(originals)} identifiable originals -> {out1.name}; annotation materials -> {out2.name}")
    return removed


def redact(root, ext, paths):
    salt = get_salt(ext)
    rows = []
    for p in paths:
        f = root / p
        if not f.exists():
            continue
        raw = f.read_bytes()
        if b"_key" in raw.split(b"\n", 1)[0]:
            print("already redacted:", p)
            continue
        keep = ext / "private_identifiable/originals" / p          # local private copy (git-ignored); also in the tarball
        keep.parent.mkdir(parents=True, exist_ok=True)
        keep.write_bytes(raw)
        ids, drop = REDACT[p]
        d = pd.read_csv(io.BytesIO(raw), dtype=str, keep_default_na=False)
        for c in ids:
            d.insert(list(d.columns).index(c), f"{c}_key", d[c].map(lambda v: key(salt, v)))
        d = d.drop(columns=ids + drop)
        d.to_csv(f, index=False)
        rows.append({"path": p, "original_sha256": sha(raw), "redacted_sha256": sha(f.read_bytes()),
                     "identifier_columns_replaced_by_keyed_hash": ";".join(ids), "columns_dropped": ";".join(drop), "rows": len(d)})
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["package", "redact", "manifest"])
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--ext", type=Path, required=True)
    ap.add_argument("--share", type=Path, default=Path.home() / "Desktop/ece473_share")
    a = ap.parse_args()
    docs = a.ext / "docs/privacy"
    docs.mkdir(parents=True, exist_ok=True)
    if a.step == "package":
        get_salt(a.ext)
        package(a.repo, a.ext, a.share)
    elif a.step == "manifest":
        rem = to_remove(a.repo)
        pd.DataFrame({"path": rem, "sha256": [sha((a.repo / p).read_bytes()) for p in rem],
                      "bytes": [(a.repo / p).stat().st_size for p in rem]}).to_csv(docs / "removed_files_manifest.csv", index=False)
        print("removed-files manifest:", len(rem))
    else:
        top = [p for p in REDACT if not p.startswith("research_extension/")]
        ext_paths = [p for p in REDACT if p.startswith("research_extension/")]
        rows = redact(a.repo, a.ext, top)
        rows += redact(a.ext.parent, a.ext, ext_paths)   # research_extension files in the working copy (synced to the repo later)
        if rows:
            prev = docs / "redacted_files_manifest.csv"
            old = pd.read_csv(prev) if prev.exists() else pd.DataFrame()
            pd.concat([old, pd.DataFrame(rows)]).drop_duplicates("path", keep="last").to_csv(prev, index=False)
        print("redacted:", [r["path"] for r in rows])


if __name__ == "__main__":
    main()
