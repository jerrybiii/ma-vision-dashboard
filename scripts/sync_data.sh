#!/usr/bin/env bash
# Refresh the bundled ./data/ folder from the MA Vision Analyst pipeline output.
#
# Usage:
#   scripts/sync_data.sh [SOURCE_DIR]                 # newest COMPLETE enrollment month found in the source
#   MA_VISION_ENROLLMENT_MONTH=2026_12 scripts/sync_data.sh [SOURCE_DIR]   # a specific CPSC month
#   scripts/sync_data.sh --month 2026_12 [SOURCE_DIR]
#   scripts/sync_data.sh --list [SOURCE_DIR]          # show enrollment months found in the source and exit
#
# The enrollment month is NOT hardcoded: file names are resolved by config.resolve_files(), e.g.
#   summary/enrollment_weighted_2026_enr2026_12.csv, geo/rollup_state_2027_enr2026_12_approx.csv, ...
# Copies ONLY the files the dashboard reads (preserving summary/ and geo/ subfolders), removes bundled
# enrollment-month files from other months, and writes data/DATA_MANIFEST.json (source files, enrollment
# month, file mtimes, sync timestamp, plan-year / PBP metadata) that drives the in-app "Data as of" block.
# The source folder is only ever read, never modified.  Nothing is copied if any required file is missing.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PY="${PYTHON:-$HERE/venv/bin/python}"
[[ -x "$PY" ]] || PY=python3

MONTH="${MA_VISION_ENROLLMENT_MONTH:-}"
LIST=0
SRC=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --month) MONTH="${2:-}"; shift 2 ;;
    --month=*) MONTH="${1#--month=}"; shift ;;
    --list) LIST=1; shift ;;
    -h|--help) sed -n '2,16p' "$0"; exit 0 ;;
    *) SRC="$1"; shift ;;
  esac
done
SRC="${SRC:-/workspace/ma-vision}"

cd "$HERE"
SRC="$SRC" DST="$HERE/data" MONTH="$MONTH" LIST="$LIST" "$PY" - <<'PY'
import csv, hashlib, json, os, shutil, sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, os.getcwd())
import config as C  # noqa: E402  (central file-name templates)

src, dst = Path(os.environ["SRC"]).resolve(), Path(os.environ["DST"]).resolve()
want, list_only = os.environ.get("MONTH", "").strip(), os.environ.get("LIST") == "1"

def die(msg, code=1):
    print(f"ERROR: {msg}", file=sys.stderr)
    sys.exit(code)

if not (src / "summary").is_dir() and not (src / "geo").is_dir():
    die(f"source {src} has no summary/ or geo/ folder")
if src == dst:
    die("source and destination are the same folder")

months = C.available_months(src)
status = {m: C.resolve_files(m, src)[1] for m in months}
if list_only:
    print(f"Enrollment months found in {src}:")
    for m in months:
        miss = status[m]
        print(f"  {m} ({C.month_label(m)}): {'COMPLETE' if not miss else f'INCOMPLETE - missing {len(miss)}: ' + ', '.join(miss)}")
    if not months:
        print("  (none)")
    sys.exit(0)

if want:
    month = C.normalize_month(want)
    if not month:
        die(f"cannot parse enrollment month {want!r}; use YYYY_MM, e.g. 2026_12")
    how = "requested"
else:
    complete = [m for m in months if not status[m]]
    if not complete:
        die(f"no complete enrollment month found in {src}. Months seen: "
            + (", ".join(f"{m} (missing {len(status[m])})" for m in months) or "none"))
    month, how = complete[-1], "newest complete"

files, missing = C.resolve_files(month, src)
files, year_month = C.split_meta(files)
if missing:
    print(f"Enrollment month {month} ({C.month_label(month)}, {how}) is INCOMPLETE in {src}.", file=sys.stderr)
    for m in missing:
        print(f"  MISSING: {src / m}", file=sys.stderr)
    others = [m for m in months if m != month and not status[m]]
    if others:
        print(f"  Complete months available: {', '.join(others)}", file=sys.stderr)
    die(f"aborting; nothing was copied to {dst}.")

# ---- copy (only after all files were confirmed present) ----
entries = []
for key in sorted(files):
    rel = files[key]
    s, d = src / rel, dst / rel
    d.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(s, d)
    st = s.stat()
    entries.append({
        "key": key, "path": rel, "source_path": str(s), "bytes": st.st_size,
        "source_mtime": datetime.fromtimestamp(st.st_mtime).astimezone().isoformat(timespec="seconds"),
        "sha256": hashlib.sha256(s.read_bytes()).hexdigest(),
    })

# ---- drop bundled files the dashboard no longer reads (other months / superseded trend or parquet) ----
keep = set(files.values())
managed_unsuffixed = {"summary/trend_by_year_2020_2027_enrollment_weighted.csv",
                      "geo/vision_plan_county_2026.parquet", "geo/vision_plan_county_2027.parquet"}
removed = []
for sub in ("summary", "geo"):
    if not (dst / sub).is_dir():
        continue
    for p in sorted((dst / sub).glob("*")):
        rel = f"{sub}/{p.name}"
        if rel in keep:
            continue
        if C._MONTH_RE.search(p.name) or rel in managed_unsuffixed:
            p.unlink()
            removed.append(rel)

# ---- manifest ----
trend = {}
try:
    with open(dst / files["trend"], newline="") as fh:
        trend = {int(r["year"]): r for r in csv.DictReader(fh)}
except Exception as e:  # pragma: no cover
    print(f"warning: could not read trend file for manifest metadata: {e}", file=sys.stderr)

def pbp_release(year):
    base = C.PBP_RELEASE_DEFAULTS.get(year, f"CMS PBP Benefits {year}")
    if year == 2027:  # note a refreshed 2027 PBP download if the Analyst kept one separately
        zips = sorted(src.glob("raw/refresh_*/pbp-benefits-2027*.zip"), key=lambda p: p.stat().st_mtime)
        if zips:
            z = zips[-1]
            base += f"; refreshed download raw/{z.parent.name}/{z.name}"
    return base

plan_years = [{
    "year": y, "pbp_release": pbp_release(y),
    "enrollment_month": trend[y].get("enrollment_month", ""),
    "enrollment_basis": trend[y].get("enrollment_basis", ""),
} for y in sorted(trend)]
basis27 = trend.get(2027, {}).get("enrollment_basis", "")
approx27 = ("approx" in basis27.lower()) if basis27 else any("_approx" in files[k] for k in files if k.endswith("_2027"))
now = datetime.now().astimezone()
manifest = {
    "schema_version": 1,
    "enrollment_month": month,
    "plan_year_enrollment_months": {str(k): v for k, v in year_month.items()},
    "enrollment_month_label": C.month_label(month),
    "enrollment_month_selection": how,
    "weights_2027_approximated": approx27,
    "weights_2027_basis": basis27,
    "synced_at": now.isoformat(timespec="seconds"),
    "snapshot_date": now.isoformat(timespec="seconds"),
    "source_dir": str(src),
    "source_newest_mtime": max(e["source_mtime"] for e in entries),
    "plan_years": plan_years,
    "files": entries,
}
(dst / C.MANIFEST_NAME).write_text(json.dumps(manifest, indent=2) + "\n")

print(f"Plan-year weighting months: 2026 -> {year_month[2026]}, 2027 -> {year_month[2027]}")
print(f"Synced {len(entries)} files for enrollment month {month} ({C.month_label(month)}, {how}) from {src} -> {dst}")
if removed:
    print("Removed bundled files from other enrollment months: " + ", ".join(removed))
print(f"2027 weights approximated: {approx27}")
for e in entries:
    print(f"  {e['bytes']:>9,}  {e['source_mtime']}  {e['path']}")
print(f"Wrote {dst / C.MANIFEST_NAME}")
PY
