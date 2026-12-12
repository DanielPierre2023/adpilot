#!/usr/bin/env bash
# Snapshot the Convex deployment (all tables + file storage) to a local ZIP.
#
#   CONVEX_DEPLOY_KEY=... scripts/convex_backup.sh [output-dir]
#
# * The deploy key selects the deployment (production key -> production). It is read
#   from the environment only and never printed. Without it the CLI uses the
#   deployment configured for this checkout (`npx convex dev` login).
# * Output: <dir>/convex-<UTC timestamp>.zip plus a .sha256 file. Default dir: backups/
#   (git-ignored). Keep copies off the machine (object storage with versioning).
# * BACKUP_KEEP_DAYS (default 30) prunes older local snapshots; 0 keeps everything.
# * BACKUP_FILE_STORAGE=0 skips file storage (much smaller; media is then not restorable).
#
# Restore (see deploy/cloudflare/README.md, "Backups and restore drill"):
#   npx convex import --deployment <staging> --replace-all -y <snapshot.zip>
set -euo pipefail

OUT_DIR="${1:-backups}"
KEEP_DAYS="${BACKUP_KEEP_DAYS:-30}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
FILE="$OUT_DIR/convex-$STAMP.zip"

mkdir -p "$OUT_DIR"
OUT_DIR="$(cd "$OUT_DIR" && pwd)"            # relative to where you ran it
FILE="$OUT_DIR/convex-$STAMP.zip"
cd "$(dirname "${BASH_SOURCE[0]}")/.."      # the repo root (convex/ lives here)
chmod 700 "$OUT_DIR" 2>/dev/null || true
umask 077

args=(convex export --path "$FILE")
if [ "${BACKUP_FILE_STORAGE:-1}" != "0" ]; then
  args+=(--include-file-storage)
fi
if [ -z "${CONVEX_DEPLOY_KEY:-}" ]; then
  echo "note: CONVEX_DEPLOY_KEY not set - exporting the deployment configured for this checkout" >&2
fi

echo "exporting Convex snapshot -> $FILE"
npx --yes "${args[@]}"

if [ ! -s "$FILE" ]; then
  echo "error: export produced no file" >&2
  exit 1
fi
# sanity: a snapshot is a ZIP with one <table>/documents.jsonl per table
if command -v unzip >/dev/null 2>&1; then
  tables="$(unzip -Z1 "$FILE" | grep -c '/documents.jsonl$' || true)"
  echo "snapshot has $tables table(s)"
  if [ "$tables" -lt 1 ]; then
    echo "error: snapshot contains no tables" >&2
    exit 1
  fi
fi
( cd "$OUT_DIR" && sha256sum "$(basename "$FILE")" > "$(basename "$FILE").sha256" )
echo "ok: $FILE ($(du -h "$FILE" | cut -f1))"

if [ "$KEEP_DAYS" != "0" ]; then
  find "$OUT_DIR" -maxdepth 1 -name 'convex-*.zip*' -type f -mtime "+$KEEP_DAYS" -print -delete
fi
