import json

from artha.dashboard.operations import build_operations_snapshot


def test_build_operations_snapshot(tmp_path):
    raw = tmp_path / "data" / "raw" / "nse"
    raw.mkdir(parents=True)
    session = raw / "2021-12-01"
    session.mkdir()
    (session / "equity_daily.csv").write_text("x", encoding="utf-8")
    (raw / "raw_2021-12-01_to_2025-12-07.manifest.json").write_text(
        json.dumps({"start_date": "2021-12-01", "end_date": "2025-12-07", "completed": ["2021-12-01"], "skipped_existing": [], "unavailable": [], "failed": []}),
        encoding="utf-8",
    )
    releases = tmp_path / "data" / "membership" / "releases"
    releases.mkdir(parents=True)
    (releases / "release.csv").write_text("header\n", encoding="utf-8")
    configs = tmp_path / "configs"
    configs.mkdir()
    (configs / "nifty500_membership_changes_2022_2026.csv").write_text("header\nrow\n", encoding="utf-8")
    output = build_operations_snapshot(project_root=tmp_path, output_path=tmp_path / "operations.json")
    payload = json.loads(output.read_text(encoding="utf-8"))
    assert payload["summary"]["downloaded_sessions"] == 1
    assert payload["summary"]["ledger_rows"] == 1
    assert payload["download"]["status"] == "complete"


def test_operations_snapshot_combines_multiple_raw_manifests(tmp_path):
    raw = tmp_path / "data" / "raw" / "nse"
    raw.mkdir(parents=True)
    for session_date in ("2015-12-01", "2021-12-01"):
        session = raw / session_date
        session.mkdir()
        (session / "equity_daily.csv").write_text("x", encoding="utf-8")
    (raw / "raw_2015-12-01_to_2021-11-30.manifest.json").write_text(
        json.dumps({"start_date": "2015-12-01", "end_date": "2021-11-30", "unavailable": ["2015-12-02"], "failed": []}),
        encoding="utf-8",
    )
    (raw / "raw_2021-12-01_to_2025-12-07.manifest.json").write_text(
        json.dumps({"start_date": "2021-12-01", "end_date": "2025-12-07", "unavailable": [], "failed": []}),
        encoding="utf-8",
    )
    releases = tmp_path / "data" / "membership" / "releases"
    releases.mkdir(parents=True)
    configs = tmp_path / "configs"
    configs.mkdir()
    (configs / "nifty500_membership_changes_2022_2026.csv").write_text("header\n", encoding="utf-8")

    output = build_operations_snapshot(project_root=tmp_path, output_path=tmp_path / "operations.json")
    payload = json.loads(output.read_text(encoding="utf-8"))

    assert payload["summary"]["downloaded_sessions"] == 2
    assert payload["summary"]["unavailable_sessions"] == 1
    assert payload["download"]["start_date"] == "2015-12-01"
    assert payload["download"]["end_date"] == "2025-12-07"


def test_operations_snapshot_prefers_complete_membership_history(tmp_path):
    raw = tmp_path / "data" / "raw" / "nse"
    session = raw / "2015-12-01"
    session.mkdir(parents=True)
    (session / "equity_daily.csv").write_text("x", encoding="utf-8")
    (raw / "raw_2015-12-01_to_2026-12-08.manifest.json").write_text(
        json.dumps(
            {
                "start_date": "2015-12-01",
                "end_date": "2026-12-08",
                "unavailable": [],
                "failed": [],
            }
        ),
        encoding="utf-8",
    )
    membership = tmp_path / "data" / "membership"
    membership.mkdir(parents=True)
    (membership / "nifty500_intervals_2015_2026.csv").write_text(
        "symbol,entry_date,exit_date\nOLD,2015-12-01,2016-01-01\n",
        encoding="utf-8",
    )
    configs = tmp_path / "configs"
    configs.mkdir()
    (configs / "nifty500_membership_changes_2015_2026.csv").write_text(
        "header\nrow1\nrow2\n", encoding="utf-8"
    )

    output = build_operations_snapshot(
        project_root=tmp_path, output_path=tmp_path / "operations.json"
    )
    payload = json.loads(output.read_text(encoding="utf-8"))

    membership_stage = next(
        stage
        for stage in payload["stages"]
        if stage["name"] == "Validate historical membership"
    )
    assert payload["summary"]["ledger_rows"] == 2
    assert membership_stage["status"] == "attention"
    assert "1 securities on 1 sessions" in membership_stage["detail"]
