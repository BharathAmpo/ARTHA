"""Build a dashboard snapshot of local data-pipeline operations."""

from __future__ import annotations

import csv
import json
from collections import Counter
from datetime import date, datetime
from pathlib import Path


def _files(root: Path) -> list[Path]:
    return [path for path in root.rglob("*") if path.is_file()]


def _size(files: list[Path]) -> int:
    return sum(path.stat().st_size for path in files)


def _membership_counts(path: Path, sessions: set[date]) -> Counter[int]:
    deltas: Counter[date] = Counter()
    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            deltas[date.fromisoformat(row["entry_date"])] += 1
            if row["exit_date"]:
                deltas[date.fromisoformat(row["exit_date"])] -= 1
    counts: Counter[int] = Counter()
    events = iter(sorted(deltas.items()))
    event = next(events, None)
    active = 0
    for session in sorted(sessions):
        while event is not None and event[0] <= session:
            active += event[1]
            event = next(events, None)
        counts[active] += 1
    return counts


def _company_identity_counts(
    project_root: Path, intervals_path: Path, sessions: set[date]
) -> dict[str, int] | None:
    dashboard_root = project_root / "dashboard-site" / "dist"
    index_path = dashboard_root / "stocks" / "index.json"
    config = project_root / "configs"
    transitions_path = config / "nifty500_membership_overrides.csv"
    links_path = config / "nifty500_company_identity_links.csv"
    if not sessions or not all(
        path.exists() for path in (index_path, intervals_path, transitions_path, links_path)
    ):
        return None

    parent: dict[str, str] = {}

    def root(symbol: str) -> str:
        while symbol in parent:
            symbol = parent[symbol]
        return symbol

    with transitions_path.open(newline="", encoding="utf-8") as handle:
        transitions = [
            (row["removed_symbol"], row["added_symbol"])
            for row in csv.DictReader(handle)
            if row["operation"] == "add"
            and row["source_url"] == "NSE daily reports observed symbol transition"
        ]
    with links_path.open(newline="", encoding="utf-8") as handle:
        transitions.extend(
            (row["symbol"], row["related_symbol"])
            for row in csv.DictReader(handle)
            if row["source_url"]
        )
    for old, new in transitions:
        if old and new and root(old) != root(new):
            parent[root(old)] = root(new)

    observed = json.loads(index_path.read_text(encoding="utf-8"))
    tickers = {row["symbol"] for row in observed}
    first, last = min(sessions).isoformat(), max(sessions).isoformat()
    with intervals_path.open(newline="", encoding="utf-8") as handle:
        members = {
            row["symbol"] for row in csv.DictReader(handle)
            if row["entry_date"] <= last and (not row["exit_date"] or row["exit_date"] > first)
        }
    return {
        "observed_tickers": len(tickers),
        "observed_company_estimate": len({root(symbol) for symbol in tickers}),
        "ledger_tickers": len(members),
        "ledger_company_estimate": len({root(symbol) for symbol in members}),
    }


def build_operations_snapshot(*, project_root: Path, output_path: Path) -> Path:
    data_root = project_root / "data"
    raw_root = data_root / "raw" / "nse"
    membership_root = data_root / "membership"
    release_root = membership_root / "releases"
    archive_release_root = membership_root / "archive_scan_2015_2021"
    raw_files = _files(raw_root)
    all_data_files = _files(data_root)
    release_files = sorted(release_root.glob("*.csv")) + sorted(
        archive_release_root.glob("*.csv")
    )
    manifest_paths = sorted(raw_root.glob("raw_*.manifest.json"))
    manifests = [json.loads(path.read_text(encoding="utf-8")) for path in manifest_paths]
    if not manifests:
        raise FileNotFoundError(f"No raw backfill manifests found in {raw_root}")
    canonical_folders = [
        folder
        for folder in raw_root.iterdir()
        if folder.is_dir()
        and folder.name[:1].isdigit()
        and (folder / "equity_daily.csv").exists()
    ]
    canonical_dates = {date.fromisoformat(folder.name) for folder in canonical_folders}
    manifest_start = min(date.fromisoformat(item["start_date"]) for item in manifests)
    manifest_end = max(date.fromisoformat(item["end_date"]) for item in manifests)
    start_date = min({manifest_start, *canonical_dates})
    end_date = max({manifest_end, *canonical_dates})
    downloaded_dates = {
        folder.name
        for folder in canonical_folders
        if start_date <= date.fromisoformat(folder.name) <= end_date
    }
    downloaded = len(downloaded_dates)
    unavailable_dates = {
        value
        for manifest in manifests
        for value in manifest.get("unavailable", [])
        if value not in downloaded_dates
    }
    failed_dates = {
        value
        for manifest in manifests
        for value in manifest.get("failed", [])
        if value not in downloaded_dates
    }
    failed = len(failed_dates)
    full_ledger_path = (
        project_root / "configs" / "nifty500_membership_changes_2015_2026.csv"
    )
    recent_ledger_path = (
        project_root / "configs" / "nifty500_membership_changes_2022_2026.csv"
    )
    ledger_path = full_ledger_path if full_ledger_path.exists() else recent_ledger_path
    ledger_rows = max(sum(1 for _ in ledger_path.open(encoding="utf-8")) - 1, 0)
    full_intervals_path = membership_root / "nifty500_intervals_2015_2026.csv"
    membership_counts = (
        _membership_counts(full_intervals_path, canonical_dates)
        if full_intervals_path.exists()
        else Counter()
    )
    dashboard_path = project_root / "dashboard-site" / "dist" / "data.json"
    dashboard_counts: Counter[int] = Counter()
    dashboard_dates: set[date] = set()
    if dashboard_path.exists() and full_intervals_path.exists():
        snapshot = json.loads(dashboard_path.read_text(encoding="utf-8"))
        dashboard_dates = {
            date.fromisoformat(row["date"]) for row in snapshot.get("equity_curve", [])
        }
        dashboard_counts = _membership_counts(full_intervals_path, dashboard_dates)
    if membership_counts:
        distribution = ", ".join(
            f"{size} securities on {sessions:,} sessions"
            for size, sessions in sorted(membership_counts.items())
        )
        membership_detail = f"Intervals rebuilt. Source reconciliation pending. {distribution}."
    else:
        membership_detail = "Full historical membership audit pending."
    combined_features = data_root / "features" / "nifty500" / "2021-12-01_to_2026-12-04_point_in_time.csv"
    historical_features = data_root / "features" / "nifty500" / "2021-12-01_to_2025-12-07_point_in_time.csv"
    features_path = combined_features if combined_features.exists() else historical_features
    quality_path = features_path.with_suffix(".quality.json")
    combined_baseline = data_root / "analysis" / "baseline" / "nifty500_2021-12-01_to_2026-12-04_point_in_time.summary.json"
    historical_baseline = data_root / "analysis" / "baseline" / "nifty500_2021-12-01_to_2025-12-07_point_in_time.summary.json"
    baseline_path = combined_baseline if combined_baseline.exists() else historical_baseline
    quality = json.loads(quality_path.read_text(encoding="utf-8")) if quality_path.exists() else {}
    extremes = int(quality.get("extreme_return_rows", 0))
    reviews_path = project_root / "configs" / "extreme_move_reviews_2021_2025.csv"
    reviewed_extremes = (
        max(sum(1 for _ in reviews_path.open(encoding="utf-8")) - 1, 0)
        if reviews_path.exists()
        else 0
    )
    categories = []
    for label, relative in (
        ("Raw NSE reports", Path("raw/nse")),
        ("Processed datasets", Path("processed")),
        ("Features", Path("features")),
        ("Analysis outputs", Path("analysis")),
        ("Membership sources", Path("membership")),
        ("Benchmarks", Path("benchmarks")),
    ):
        files = _files(data_root / relative)
        categories.append({"name": label, "files": len(files), "bytes": _size(files)})
    recent = sorted(all_data_files, key=lambda path: path.stat().st_mtime, reverse=True)[:12]
    payload = {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "summary": {
            "downloaded_sessions": downloaded,
            "unavailable_sessions": len(unavailable_dates),
            "failed_sessions": failed,
            "raw_bytes": _size(raw_files),
            "data_bytes": _size(all_data_files),
            "data_files": len(all_data_files),
            "release_files": len(release_files),
            "ledger_rows": ledger_rows,
            "membership_sessions": sum(dashboard_counts.values()),
            "sessions_above_500": sum(
                sessions for size, sessions in dashboard_counts.items() if size > 500
            ),
        },
        "company_identity": _company_identity_counts(
            project_root, full_intervals_path, dashboard_dates
        ),
        "download": {
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "downloaded": downloaded,
            "unavailable": len(unavailable_dates),
            "failed": failed,
            "status": "complete" if failed == 0 else "attention",
        },
        "stages": [
            {"name": "Download official reports", "status": "complete", "detail": f"{downloaded} trading sessions cached"},
            {"name": "Extract membership releases", "status": "complete", "detail": f"{len(release_files)} official CSV sources"},
            {"name": "Combine membership ledger", "status": "complete", "detail": f"{ledger_rows} extracted change rows"},
            {"name": "Validate historical membership", "status": "attention", "detail": membership_detail},
            {"name": "Load point-in-time candles", "status": "complete" if features_path.exists() else "waiting", "detail": f"{int(quality.get('output_rows', 0)):,} adjusted feature rows across {int(quality.get('sessions', 0)):,} sessions" if features_path.exists() else "Starts after membership validation passes"},
            {"name": "Baselines and transaction costs", "status": "complete" if baseline_path.exists() else "waiting", "detail": "Multi-year equal-weight and three cost scenarios complete" if baseline_path.exists() else "Not started"},
            {"name": "Review extreme moves", "status": "attention" if extremes or not quality else "complete", "detail": f"{extremes} flags in the processed feature output. {reviewed_extremes} entries in the historical review ledger. Review coverage requires matching by symbol and date." if quality else "Feature quality report unavailable."},
        ],
        "categories": categories,
        "recent_files": [
            {
                "path": path.relative_to(project_root).as_posix(),
                "bytes": path.stat().st_size,
                "modified": datetime.fromtimestamp(path.stat().st_mtime).astimezone().isoformat(timespec="seconds"),
            }
            for path in recent
        ],
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return output_path
