from artha.cli import main


def test_status_command(monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["artha", "status"])

    assert main() == 0
    assert "Phase 0" in capsys.readouterr().out

