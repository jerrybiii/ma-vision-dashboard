# MA Vision Benefits Explorer (Streamlit dashboard)

Interactive drill-down dashboard for Medicare Advantage supplemental-vision benefits (CMS PBP B17), built on the
cleaned, enrollment-weighted data from **MA Vision Analyst**.

Drill-down pathways:
1. **Geographic**: National → State → County (county plan tables where available)
2. **Carrier**: Parent organization → Contract → Plan

The repo is **self-contained**: the 16 data files the app reads are bundled under `data/` (~8 MB total, largest file ~3 MB),
so it deploys directly to Streamlit Community Cloud without access to `/workspace/ma-vision`.

## Deploy on Streamlit Community Cloud

1. Push this repository to GitHub (public or private). Make sure the `data/` folder is included.
2. Go to <https://share.streamlit.io> and sign in with GitHub.
3. Click **Create app** → **Deploy a public app from GitHub** (or *Yup, I have an app*).
4. Fill in:
   - **Repository**: `<your-github-user-or-org>/<repo-name>`
   - **Branch**: `main`
   - **Main file path**: `app.py`
   - (Optional) **App URL**: choose a custom `*.streamlit.app` subdomain.
5. (Optional) Open **Advanced settings**:
   - **Python version**: 3.11 or 3.12.
   - **Secrets** (TOML), all optional:
     ```toml
     # Default sidebar view mode. If unset, the app defaults to "Public Preview — Gated Granular Views"
     # so granular county / contract / plan tables and CSV downloads start gated.
     MA_VISION_DEFAULT_VIEW_MODE = "Public Preview — Gated Granular Views"
     # Target of the "Request access →" link shown in lock banners (leave empty to hide the link).
     MA_VISION_UPGRADE_URL = ""
     # Only needed if data lives somewhere other than the bundled ./data folder.
     # MA_VISION_DATA_DIR = "data"
     ```
6. Click **Deploy**. The first build installs `requirements.txt` (a few minutes).

To update the live app, commit and push to `main`; Streamlit Cloud redeploys automatically.

## Configuration

| Setting | Where | Resolution / default |
|---|---|---|
| `MA_VISION_DATA_DIR` | env var | env var → bundled `./data` (next to `app.py`) → `/workspace/ma-vision` |
| `MA_VISION_DEFAULT_VIEW_MODE` | env var or Streamlit secret | env var → `st.secrets` → **`Public Preview — Gated Granular Views`**. Accepts the full labels or `public` / `preview` / `full`. |
| `MA_VISION_UPGRADE_URL` | env var or Streamlit secret | env var → `st.secrets` → empty (no CTA link) |

Missing secrets files are handled gracefully for local runs.

## Refresh the bundled data

When MA Vision Analyst updates the pipeline, refresh `data/` and commit:

```bash
scripts/sync_data.sh                   # newest COMPLETE enrollment-month vintage in /workspace/ma-vision
scripts/sync_data.sh --list            # show vintages found in the source and whether each is complete
MA_VISION_ENROLLMENT_MONTH=2026_12 scripts/sync_data.sh   # a specific vintage (also: --month 2026_12)
scripts/sync_data.sh /path/to/source   # or another source folder
venv/bin/python verify.py              # re-run checks against the refreshed data
git add data && git commit -m "Refresh bundled data" && git push
```

The script copies only the 16 files the dashboard reads, never modifies the source folder, fails (copying nothing)
if any required file is missing, removes bundled files from superseded vintages, and writes `data/DATA_MANIFEST.json`
(source files, vintage, per-plan-year weighting month, file mtimes + sha256, sync timestamp, PBP metadata).

**Enrollment month resolution (`config.py`).** Nothing hardcodes the month. The vintage defaults to the newest
complete `enrYYYY_MM` found in the data dir and can be overridden with env var / Streamlit secret
`MA_VISION_ENROLLMENT_MONTH`. Within a vintage, each plan year uses the weighting month the vintage's trend file
records for it: the Dec 2026 refresh (`*_enr2026_12`) keeps **2026 on Nov 2026 weights** and weights
**2027 (approx., crosswalk) with Dec 2026**, matching the Analyst's Dec 2026 briefing. Month-suffixed trend
(`trend_..._enr2026_12_approx.csv`) and plan × county parquet (`vision_plan_county_2027_enr2026_12.parquet`)
are picked up automatically. The sidebar **Data as of** block, the note at the top of each tab and the footer
are driven by the manifest.

## Run locally

```bash
python3 -m venv venv && venv/bin/pip install -r requirements.txt
./run.sh                                                # headless on 127.0.0.1:8501, log -> logs/streamlit.log
curl http://127.0.0.1:8501/_stcore/health                # -> ok
MA_VISION_DATA_DIR=./data venv/bin/python verify.py      # data + drill-down verification
MA_VISION_DATA_DIR=./data PYTHONPATH=. venv/bin/python tests/smoke_apptest.py   # headless UI smoke test
```

## Layout

| File | Purpose |
|---|---|
| `app.py` | entry point: sidebar (View Mode, coverage type, key metric), 3 tabs |
| `config.py` | data dir resolution, settings (env/secrets), labels, metric mapping, **gating tiers (`FEATURES`)** |
| `data_loader.py` | read-only `@st.cache_data` loaders |
| `analytics.py` | enrollment-weighted aggregation (Analyst definitions), year compare, formatting |
| `ui.py` | CSS, KPI cards, badges, gate banner, `render_table` (gating + CSV download) |
| `views/national.py`, `geographic.py`, `carrier.py` | one module per tab: data functions + render |
| `data/` | bundled data files (refreshed by `scripts/sync_data.sh`) |
| `verify.py`, `tests/smoke_apptest.py` | verification |

## Data used (bundled under `data/`, read-only)
- `summary/trend_by_year_2020_2027_enrollment_weighted.csv` — national trends
- `summary/enrollment_weighted_{2026,2027}_enrYYYY_MM[_approx].csv` — enrollment-weighted national summaries
- `summary/enrollment_weighted_*_by_parent_org.csv` — cross-check for the dashboard's own org aggregation
- `summary/plan_level_enrollment_{2026,2027}_enrYYYY_MM[_approx].csv` — plan-level vision benefits **with enrollment** (carrier pathway)
- `geo/rollup_national_*`, `geo/rollup_state_*`, `geo/rollup_county_*` — geographic roll-ups
- `geo/county_master_ssa_fips.csv` — county code reference
- `geo/vision_plan_county_{2026,2027}.parquet` — plan × county rows (county plan tables, plan service-area counts)

## Filters
- **Year**: 2020–2027 range slider on National; `2026 (Actual)` / `2027 (Approx.)` / `2026 → 2027 Change` on Geographic and Carrier.
- **Coverage type** (sidebar): Any supplemental vision vs Supplemental eyewear.
- **Key metric** (sidebar): Coverage %, Mean / Median annualized allowance, $0 exam copay share, Total enrollment.
- Carrier: plan type, SNP type, minimum org enrollment.

## Monetization structure
`config.FEATURES` tags every view `free` or `gated`. Sidebar **View Mode** switches *Full Access* (everything open)
vs *Public Preview — Gated Granular Views* (**default** when `MA_VISION_DEFAULT_VIEW_MODE` is unset;
free: national trends, state map/summary/KPIs, parent-org leaderboard/KPIs;
gated: county table/chart/KPIs/plans, contract table, plan table, CSV downloads → a few preview rows + lock banner).

**Important:** this is a **UI preview only, not access control**. The sidebar toggle lets any visitor switch to Full Access,
and because `data/` is bundled in the repo, granular data is in the deployed app either way. Real gating needs
server-side authentication and must not ship granular data to public sessions (e.g. keep granular files out of the
public repo / serve them from an authenticated backend).

## Caveats
2027 is an approximation (Dec 2026 enrollment via the CMS crosswalk in the current snapshot; see the in-app Data as of block). See the in-app *Methodology & caveats*.
