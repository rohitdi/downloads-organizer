"""Age limits filter plans before any move, with dry-run and undo unchanged."""

import os
import pytest
from downloads_organizer.cli import main
from downloads_organizer.organizer import plan_moves
import downloads_organizer.organizer as organizer
from downloads_organizer.rules import load_rules

NOW = 1800000000.0


def make_file(path, modified):
    path.write_text(path.name)
    os.utime(path, (modified, modified))


@pytest.mark.parametrize("by_date", [False, True])
def test_minimum_age_includes_boundary_and_skips_recent_and_future(tmp_path, monkeypatch, by_date):
    monkeypatch.setattr(organizer, "time", lambda: NOW, raising=False)
    for name, age in [("old.pdf", 172800), ("boundary.pdf", 86400), ("recent.pdf", 86399), ("future.pdf", -60)]:
        make_file(tmp_path / name, NOW - age)
    actions = plan_moves(tmp_path, load_rules(None), by_date=by_date, min_age_days=1)
    assert {action.src.name for action in actions} == {"old.pdf", "boundary.pdf"}
    assert all((tmp_path / name).is_file() for name in ["old.pdf", "boundary.pdf", "recent.pdf", "future.pdf"])


def test_zero_age_preserves_default_including_future_timestamp(tmp_path, monkeypatch):
    monkeypatch.setattr(organizer, "time", lambda: NOW, raising=False)
    make_file(tmp_path / "future.pdf", NOW + 60)
    assert len(plan_moves(tmp_path, load_rules(None))) == 1
    assert len(plan_moves(tmp_path, load_rules(None), min_age_days=0)) == 1


def test_cli_dry_run_real_move_and_undo_only_touch_eligible_files(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(organizer, "time", lambda: NOW, raising=False)
    make_file(tmp_path / "old.pdf", NOW - 172800)
    make_file(tmp_path / "recent.pdf", NOW)
    args = [str(tmp_path), "--min-age-days", "1", "--no-date"]
    assert main([*args, "--dry-run"]) == 0
    output = capsys.readouterr().out
    assert "old.pdf" in output and "recent.pdf" not in output
    assert {p.name for p in tmp_path.iterdir()} == {"old.pdf", "recent.pdf"}
    assert main(args) == 0
    assert (tmp_path / "Documents" / "old.pdf").read_text() == "old.pdf"
    assert (tmp_path / "recent.pdf").read_text() == "recent.pdf"
    assert main([str(tmp_path), "--undo"]) == 0
    assert (tmp_path / "old.pdf").read_text() == "old.pdf"
    assert (tmp_path / "recent.pdf").read_text() == "recent.pdf"


@pytest.mark.parametrize("days", ["-1", "not-days"])
def test_invalid_age_exits_before_moving_files(tmp_path, capsys, days):
    make_file(tmp_path / "file.pdf", NOW)
    with pytest.raises(SystemExit) as error:
        main([str(tmp_path), "--min-age-days", days])
    assert error.value.code == 2
    assert "error" in capsys.readouterr().err
    assert {p.name for p in tmp_path.iterdir()} == {"file.pdf"}


def test_negative_programmatic_age_is_rejected(tmp_path):
    with pytest.raises(ValueError, match="non-negative"):
        plan_moves(tmp_path, load_rules(None), min_age_days=-1)
