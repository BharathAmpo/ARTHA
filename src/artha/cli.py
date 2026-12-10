"""Command-line entry point for ARTHA."""

from __future__ import annotations

import argparse
import csv
from calendar import monthrange
from datetime import date
from pathlib import Path

from artha import __version__
from artha.analysis.baseline import build_baseline
from artha.analysis.strategy_validation import build_strategy_validation
from artha.backtesting.costs import DeliveryCostModel
from artha.backtesting.equal_weight import simulate_equal_weight
from artha.backtesting.momentum_strategy import run_walk_forward_strategy
from artha.benchmarks.nse_daily_indices import fetch_price_benchmarks
from artha.corporate_actions.adjust import adjust_candles
from artha.corporate_actions.ledger import fetch_corporate_action_ledger
from artha.dashboard.operations import build_operations_snapshot
from artha.dashboard.snapshot import build_dashboard_snapshot
from artha.dashboard.stocks import build_stock_explorer_data
from artha.features.daily import build_daily_features
from artha.market_data.backfill import (
    MonthlyEodBackfill,
    backfill_raw_reports,
    planned_sessions,
)
from artha.market_data.providers.nse_bhavcopy import NseBhavcopyProvider
from artha.universe.history import build_membership_intervals, write_membership_intervals
from artha.universe.nifty500 import Nifty500UniverseProvider
from artha.universe.press_release import (
    apply_membership_overrides,
    extract_release,
    merge_release_ledgers,
    scan_release_archive,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="artha", description="ARTHA research platform")
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("status", help="Show the current project phase")
    fetch = subparsers.add_parser("fetch-eod", help="Fetch an official NSE daily equity report")
    fetch.add_argument("--date", required=True, type=date.fromisoformat, dest="session_date")
    fetch.add_argument("--output", type=Path, default=Path("data/raw/nse"))
    universe = subparsers.add_parser(
        "update-universe", help="Download and snapshot the current official Nifty 500 universe"
    )
    universe.add_argument("--output", type=Path, default=Path("data/universes/nifty500"))
    membership = subparsers.add_parser(
        "build-membership-history",
        help="Build entry/exit intervals from an official constituent-change ledger",
    )
    membership.add_argument("--universe", required=True, type=Path)
    membership.add_argument("--changes", required=True, type=Path)
    membership.add_argument("--start", required=True, type=date.fromisoformat)
    membership.add_argument("--end", required=True, type=date.fromisoformat)
    membership.add_argument("--output", required=True, type=Path)
    extract_membership = subparsers.add_parser(
        "extract-membership-release", help="Extract Nifty 500 changes from an official PDF"
    )
    extract_membership.add_argument("--effective", required=True, type=date.fromisoformat)
    extract_membership.add_argument("--url", required=True)
    extract_membership.add_argument("--output", required=True, type=Path)
    merge_membership = subparsers.add_parser(
        "merge-membership-releases",
        help="Merge extracted official release CSVs into one audit ledger",
    )
    merge_membership.add_argument("--releases", required=True, type=Path)
    merge_membership.add_argument("--include", action="append", default=[], type=Path)
    merge_membership.add_argument("--output", required=True, type=Path)
    scan_membership = subparsers.add_parser(
        "scan-membership-releases", help="Scan the official archive for Nifty 500 changes"
    )
    scan_membership.add_argument("--start-year", required=True, type=int)
    scan_membership.add_argument("--end-year", required=True, type=int)
    scan_membership.add_argument("--output", required=True, type=Path)
    scan_membership.add_argument("--inventory", required=True, type=Path)
    override_membership = subparsers.add_parser(
        "apply-membership-overrides", help="Apply audited revocations and ticker migrations"
    )
    override_membership.add_argument("--ledger", required=True, type=Path)
    override_membership.add_argument("--overrides", required=True, type=Path)
    override_membership.add_argument("--output", required=True, type=Path)
    backfill = subparsers.add_parser(
        "backfill-eod", help="Backfill and extract a month of Nifty 500 end-of-day data"
    )
    backfill.add_argument("--month", required=True, help="Month in YYYY-MM format")
    backfill.add_argument("--universe", required=True, type=Path)
    backfill.add_argument("--raw-output", type=Path, default=Path("data/raw/nse"))
    backfill.add_argument(
        "--processed-output", type=Path, default=Path("data/processed/nifty500")
    )
    features = subparsers.add_parser(
        "build-features", help="Build daily candle features and a quality report"
    )
    features.add_argument("--input", required=True, type=Path)
    features.add_argument("--output", required=True, type=Path)
    adjust = subparsers.add_parser(
        "adjust-corporate-actions", help="Create an adjusted candle dataset"
    )
    adjust.add_argument("--input", required=True, type=Path)
    adjust.add_argument("--actions", required=True, type=Path)
    adjust.add_argument("--output", required=True, type=Path)
    adjust.add_argument("--known-actions", type=Path)
    action_ledger = subparsers.add_parser(
        "fetch-corporate-actions", help="Build an official NSE corporate-action ledger"
    )
    action_ledger.add_argument("--start", required=True, type=date.fromisoformat)
    action_ledger.add_argument("--end", required=True, type=date.fromisoformat)
    action_ledger.add_argument("--universe", required=True, type=Path)
    action_ledger.add_argument("--output", required=True, type=Path)
    action_ledger.add_argument(
        "--known-actions", type=Path, default=Path("configs/corporate_actions.csv")
    )
    action_ledger.add_argument(
        "--membership-changes", type=Path, help="Include historical constituent symbols"
    )
    baseline = subparsers.add_parser(
        "analyze-baseline", help="Build an equal-weight baseline and momentum ranking"
    )
    baseline.add_argument("--input", required=True, type=Path)
    baseline.add_argument("--output", required=True, type=Path)
    baseline.add_argument("--name", required=True)
    benchmarks = subparsers.add_parser(
        "fetch-benchmarks", help="Download official NSE Indices total-return histories"
    )
    benchmarks.add_argument("--start", required=True, type=date.fromisoformat)
    benchmarks.add_argument("--end", required=True, type=date.fromisoformat)
    benchmarks.add_argument("--output", required=True, type=Path)
    benchmarks.add_argument(
        "--sessions-from",
        type=Path,
        help="CSV containing session_date values; uses the exchange calendar when omitted",
    )
    dashboard = subparsers.add_parser(
        "build-dashboard", help="Generate the dashboard data snapshot"
    )
    dashboard.add_argument("--summary", required=True, type=Path)
    dashboard.add_argument("--equity-curve", required=True, type=Path)
    dashboard.add_argument("--momentum", required=True, type=Path)
    dashboard.add_argument("--quality", required=True, type=Path)
    dashboard.add_argument("--benchmarks", required=True, type=Path)
    dashboard.add_argument(
        "--cost-summary", required=True, type=Path, action="append"
    )
    dashboard.add_argument("--output", required=True, type=Path)
    dashboard.add_argument("--strategy-summary", type=Path)
    dashboard.add_argument("--strategy-curve", type=Path)
    dashboard.add_argument("--strategy-decisions", type=Path)
    operations = subparsers.add_parser(
        "build-operations-dashboard", help="Generate download and file-operation dashboard data"
    )
    operations.add_argument("--project-root", type=Path, default=Path("."))
    operations.add_argument("--output", required=True, type=Path)
    stock_explorer = subparsers.add_parser(
        "build-stock-explorer", help="Generate per-symbol dashboard candle data"
    )
    stock_explorer.add_argument("--features", required=True, type=Path)
    stock_explorer.add_argument("--output", required=True, type=Path)
    costs = subparsers.add_parser(
        "simulate-costs", help="Simulate equal-weight performance with execution costs"
    )
    costs.add_argument("--features", required=True, type=Path)
    costs.add_argument("--cost-config", required=True, type=Path)
    costs.add_argument("--output", required=True, type=Path)
    costs.add_argument("--name", required=True)
    costs.add_argument("--universe", type=Path)
    costs.add_argument("--membership-changes", type=Path)
    costs.add_argument(
        "--rebalance-every",
        type=int,
        default=None,
        help="Rebalance every N sessions; omit for buy-and-hold after initial allocation",
    )
    strategy = subparsers.add_parser(
        "run-strategy", help="Run the monthly walk-forward stock-selection baseline"
    )
    strategy.add_argument("--features", required=True, type=Path)
    strategy.add_argument("--cost-config", required=True, type=Path)
    strategy.add_argument("--output", required=True, type=Path)
    strategy.add_argument("--name", default="momentum_25_monthly")
    validate_strategy = subparsers.add_parser(
        "validate-strategy", help="Build calendar-year and full-period strategy metrics"
    )
    validate_strategy.add_argument("--curve", required=True, type=Path)
    validate_strategy.add_argument("--benchmarks", required=True, type=Path)
    validate_strategy.add_argument("--output", required=True, type=Path)
    validate_strategy.add_argument("--benchmark-name", default="Nifty 500")
    backfill.add_argument(
        "--session-exceptions",
        type=Path,
        default=Path("configs/nse_session_exceptions.csv"),
    )
    backfill_range = subparsers.add_parser(
        "backfill-range", help="Backfill and extract a custom end-of-day date range"
    )
    backfill_range.add_argument("--start", required=True, type=date.fromisoformat)
    backfill_range.add_argument("--end", required=True, type=date.fromisoformat)
    backfill_range.add_argument("--universe", required=True, type=Path)
    backfill_range.add_argument("--name", required=True)
    backfill_range.add_argument("--raw-output", type=Path, default=Path("data/raw/nse"))
    backfill_range.add_argument(
        "--processed-output", type=Path, default=Path("data/processed/nifty500")
    )
    raw_backfill = subparsers.add_parser(
        "backfill-raw", help="Resumably download full-market reports without universe filtering"
    )
    raw_backfill.add_argument("--start", required=True, type=date.fromisoformat)
    raw_backfill.add_argument("--end", required=True, type=date.fromisoformat)
    raw_backfill.add_argument("--output", type=Path, default=Path("data/raw/nse"))
    raw_backfill.add_argument(
        "--session-exceptions",
        type=Path,
        default=Path("configs/nse_session_exceptions.csv"),
    )
    backfill_range.add_argument(
        "--session-exceptions",
        type=Path,
        default=Path("configs/nse_session_exceptions.csv"),
    )
    backfill_range.add_argument(
        "--membership-changes",
        type=Path,
        help="Official point-in-time constituent change ledger",
    )
    return parser


def main() -> int:
    args = build_parser().parse_args()
    if args.command == "status":
        print(f"ARTHA {__version__} - Phase 0: project foundation (research only)")
        return 0
    if args.command == "build-operations-dashboard":
        output = build_operations_snapshot(
            project_root=args.project_root.resolve(), output_path=args.output
        )
        print(f"Saved data-operations dashboard snapshot to {output}")
        return 0
    if args.command == "fetch-eod":
        result = NseBhavcopyProvider().fetch(args.session_date)
        output = result.write_csv(args.output)
        print(f"Saved {len(result.candles)} validated candles to {output}")
        return 0
    if args.command == "run-strategy":
        summary = run_walk_forward_strategy(
            features_path=args.features,
            cost_model=DeliveryCostModel.from_json(args.cost_config),
            output_root=args.output,
            name=args.name,
        )
        print(
            f"Strategy net return {summary.net_return:.2%}; "
            f"rebalances={summary.rebalance_events}; costs=Rs {summary.total_cost_rupees:,.0f}"
        )
        return 0
    if args.command == "validate-strategy":
        json_path, markdown_path = build_strategy_validation(
            curve_path=args.curve,
            benchmarks_path=args.benchmarks,
            output_root=args.output,
            benchmark_name=args.benchmark_name,
        )
        print(f"Saved strategy validation to {json_path} and {markdown_path}")
        return 0
    if args.command == "update-universe":
        snapshot = Nifty500UniverseProvider().fetch()
        output = snapshot.write_csv(args.output)
        print(f"Saved {len(snapshot.constituents)} Nifty 500 constituents to {output}")
        return 0
    if args.command == "build-membership-history":
        with args.universe.open(newline="", encoding="utf-8") as handle:
            current_symbols = frozenset(
                row["symbol"].strip() for row in csv.DictReader(handle)
            )
        intervals = build_membership_intervals(
            current_symbols=current_symbols,
            start_date=args.start,
            end_date=args.end,
            changes_path=args.changes,
        )
        output = write_membership_intervals(intervals, args.output)
        historical_symbols = len({interval.symbol for interval in intervals})
        print(
            f"Saved {len(intervals)} membership intervals for "
            f"{historical_symbols} historical symbols to {output}"
        )
        return 0
    if args.command == "extract-membership-release":
        output = extract_release(
            effective_date=args.effective, source_url=args.url, output_path=args.output
        )
        print(f"Saved extracted Nifty 500 changes to {output}")
        return 0
    if args.command == "merge-membership-releases":
        output = merge_release_ledgers(
            release_directory=args.releases,
            included_paths=tuple(args.include),
            output_path=args.output,
        )
        with output.open(newline="", encoding="utf-8") as handle:
            row_count = sum(1 for _ in csv.DictReader(handle))
        print(f"Saved {row_count} official Nifty 500 changes to {output}")
        return 0
    if args.command == "scan-membership-releases":
        inventory = scan_release_archive(
            start_year=args.start_year,
            end_year=args.end_year,
            output_directory=args.output,
            inventory_path=args.inventory,
        )
        print(f"Saved official release scan inventory to {inventory}")
        return 0
    if args.command == "apply-membership-overrides":
        output = apply_membership_overrides(
            ledger_path=args.ledger,
            overrides_path=args.overrides,
            output_path=args.output,
        )
        print(f"Saved reconciled Nifty 500 membership ledger to {output}")
        return 0
    if args.command == "backfill-eod":
        year, month = (int(part) for part in args.month.split("-", maxsplit=1))
        start_date = date(year, month, 1)
        end_date = date(year, month, monthrange(year, month)[1])
        manifest, output = MonthlyEodBackfill().run(
            start_date=start_date,
            end_date=end_date,
            universe_path=args.universe,
            raw_root=args.raw_output,
            processed_root=args.processed_output,
            session_exceptions_path=args.session_exceptions,
        )
        print(
            f"Saved {manifest.universe_rows} Nifty 500 rows to {output}; "
            f"completed={len(manifest.completed)}, "
            f"cached={len(manifest.skipped_existing)}, "
            f"unavailable={len(manifest.unavailable)}, failed={len(manifest.failed)}"
        )
        return 1 if manifest.failed else 0
    if args.command == "backfill-range":
        manifest, output = MonthlyEodBackfill().run(
            start_date=args.start,
            end_date=args.end,
            universe_path=args.universe,
            raw_root=args.raw_output,
            processed_root=args.processed_output,
            session_exceptions_path=args.session_exceptions,
            dataset_name=args.name,
            membership_changes_path=args.membership_changes,
        )
        print(
            f"Saved {manifest.universe_rows} Nifty 500 rows to {output}; "
            f"completed={len(manifest.completed)}, "
            f"cached={len(manifest.skipped_existing)}, "
            f"unavailable={len(manifest.unavailable)}, failed={len(manifest.failed)}"
        )
        return 1 if manifest.failed else 0
    if args.command == "backfill-raw":
        manifest, manifest_path = backfill_raw_reports(
            start_date=args.start,
            end_date=args.end,
            raw_root=args.output,
            session_exceptions_path=args.session_exceptions,
        )
        print(
            f"Raw backfill saved {len(manifest.completed)} sessions and "
            f"{manifest.candles:,} candles; cached={len(manifest.skipped_existing)}, "
            f"unavailable={len(manifest.unavailable)}, failed={len(manifest.failed)}; "
            f"manifest={manifest_path}"
        )
        return 1 if manifest.failed else 0
    if args.command == "build-features":
        report = build_daily_features(args.input, args.output)
        _, markdown_path = report.write(args.output.parent, args.output.stem)
        print(
            f"Saved {report.output_rows} feature rows to {args.output}; "
            f"quality report: {markdown_path}"
        )
        return 0
    if args.command == "adjust-corporate-actions":
        rows = adjust_candles(
            args.input, args.actions, args.output, args.known_actions
        )
        print(f"Saved {rows} adjusted candle rows to {args.output}")
        return 0
    if args.command == "fetch-corporate-actions":
        rows = fetch_corporate_action_ledger(
            start_date=args.start,
            end_date=args.end,
            universe_path=args.universe,
            output_path=args.output,
            known_actions_path=args.known_actions,
            membership_changes_path=args.membership_changes,
        )
        adjusting = sum(row["action_type"] in {"bonus", "split"} for row in rows)
        print(
            f"Saved {len(rows)} Nifty 500 corporate actions to {args.output}; "
            f"price-adjusting={adjusting}"
        )
        return 0
    if args.command == "analyze-baseline":
        summary = build_baseline(args.input, args.output, args.name)
        print(
            f"Baseline complete: return={summary.cumulative_return:.2%}, "
            f"volatility={summary.annualized_volatility:.2%}, "
            f"max_drawdown={summary.maximum_drawdown:.2%}"
        )
        return 0
    if args.command == "fetch-benchmarks":
        if args.sessions_from:
            with args.sessions_from.open(newline="", encoding="utf-8") as handle:
                sessions = tuple(
                    sorted(
                        {
                            date.fromisoformat(row["session_date"])
                            for row in csv.DictReader(handle)
                            if args.start <= date.fromisoformat(row["session_date"]) <= args.end
                        }
                    )
                )
        else:
            sessions = planned_sessions(
                args.start, args.end, Path("configs/nse_session_exceptions.csv")
            )
        names = {"Nifty 500", "Nifty 50", "Nifty Midcap 100", "Nifty Smallcap 100"}
        output = fetch_price_benchmarks(
            sessions=sessions,
            index_names=names,
            raw_root=Path("data/raw/nse_indices"),
            output_path=args.output,
        )
        print(f"Saved {len(sessions) * len(names)} price-index benchmark rows to {output}")
        return 0
    if args.command == "build-dashboard":
        output = build_dashboard_snapshot(
            summary_path=args.summary,
            equity_curve_path=args.equity_curve,
            momentum_path=args.momentum,
            quality_path=args.quality,
            benchmarks_path=args.benchmarks,
            cost_summary_paths=args.cost_summary,
            output_path=args.output,
            strategy_summary_path=args.strategy_summary,
            strategy_curve_path=args.strategy_curve,
            strategy_decisions_path=args.strategy_decisions,
        )
        print(f"Saved dashboard snapshot to {output}")
        return 0
    if args.command == "build-stock-explorer":
        symbols = build_stock_explorer_data(
            features_path=args.features, output_root=args.output
        )
        print(f"Saved Stock Explorer data for {symbols} symbols to {args.output}")
        return 0
    if args.command == "simulate-costs":
        summary = simulate_equal_weight(
            features_path=args.features,
            cost_model=DeliveryCostModel.from_json(args.cost_config),
            output_root=args.output,
            name=args.name,
            rebalance_every_sessions=args.rebalance_every,
            universe_path=args.universe,
            membership_changes_path=args.membership_changes,
        )
        print(
            f"Cost simulation complete: gross={summary.gross_return:.2%}, "
            f"net={summary.net_return:.2%}, costs=INR {summary.total_cost_rupees:,.2f}"
        )
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())

