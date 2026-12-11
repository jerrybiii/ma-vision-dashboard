#!/usr/bin/env bash
# Refresh the bundled ./data/ folder from the MA Vision Analyst pipeline output.
# Usage: scripts/sync_data.sh [SOURCE_DIR]   (default source: /workspace/ma-vision)
# Copies ONLY the files the dashboard reads (see data_loader.py), preserving summary/ and geo/ subfolders.
# Source is only ever read, never modified.
set -euo pipefail

SRC="${1:-/workspace/ma-vision}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DST="$HERE/data"

FILES=(
  summary/trend_by_year_2020_2027_enrollment_weighted.csv
  summary/enrollment_weighted_2026_enr2026_11.csv
  summary/enrollment_weighted_2027_enr2026_11_approx.csv
  summary/enrollment_weighted_2026_enr2026_11_by_parent_org.csv
  summary/enrollment_weighted_2027_enr2026_11_approx_by_parent_org.csv
  summary/plan_level_enrollment_2026_enr2026_11.csv
  summary/plan_level_enrollment_2027_enr2026_11_approx.csv
  geo/rollup_national_2026_enr2026_11.csv
  geo/rollup_national_2027_enr2026_11_approx.csv
  geo/rollup_state_2026_enr2026_11.csv
  geo/rollup_state_2027_enr2026_11_approx.csv
  geo/rollup_county_2026_enr2026_11.csv
  geo/rollup_county_2027_enr2026_11_approx.csv
  geo/county_master_ssa_fips.csv
  geo/vision_plan_county_2026.parquet
  geo/vision_plan_county_2027.parquet
)

missing=0
for f in "${FILES[@]}"; do
  if [[ ! -f "$SRC/$f" ]]; then echo "MISSING in source: $SRC/$f" >&2; missing=1; fi
done
[[ $missing -eq 0 ]] || { echo "Aborting: source is missing required files." >&2; exit 1; }

for f in "${FILES[@]}"; do
  mkdir -p "$DST/$(dirname "$f")"
  cp -p "$SRC/$f" "$DST/$f"
done

echo "Synced ${#FILES[@]} files from $SRC -> $DST"
( cd "$DST" && find . -type f | sort | xargs ls -lh | awk '{print $5"\t"$9}' )
du -sh "$DST"
