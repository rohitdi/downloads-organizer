"""Tests for downloads-organizer."""

from datetime import datetime
import os
from pathlib import Path

import pytest

from downloads_organizer.cli import main
from downloads_organizer.rules import categorize_file, load_rules


def _touch(path: Path, content: str, ts: float | None = None) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    if ts is not None:
        os.utime(path, (ts, ts))
    return path


def test_watch_picks_up_new_files_and_preserves_undo_on_idle(tmp_path, monkeypatch):
    waits = []

    def pause(seconds):
        waits.append(seconds)
        if len(waits) == 1:
            _touch(tmp_path / "late.pdf", "pdf")
        if len(waits) == 3:
            raise KeyboardInterrupt

    monkeypatch.setattr("downloads_organizer.cli.time.sleep", pause)
    assert main([str(tmp_path), "--watch", "5", "--no-date"]) == 0
    assert waits == [5, 5, 5]
    assert (tmp_path / "Documents" / "late.pdf").is_file()
    assert main([str(tmp_path), "--undo"]) == 0
    assert (tmp_path / "late.pdf").read_text() == "pdf"


@pytest.mark.parametrize("args", [["0"], ["-1"], ["5", "--undo"]])
def test_watch_rejects_invalid_options(tmp_path, args):
    with pytest.raises(SystemExit) as error:
        main([str(tmp_path), "--watch", *args])
    assert error.value.code == 2


def test_organize_by_type_and_date_and_undo(tmp_path: Path):
    ts = datetime(2026, 5, 10, 12, 0).timestamp()
    _touch(tmp_path / "pic.jpg", "img", ts)
    _touch(tmp_path / "doc.pdf", "pdf", ts)
    _touch(tmp_path / "unknown.xyz", "bin", ts)

    assert main([str(tmp_path)]) == 0
    assert (tmp_path / "Images" / "2026-05" / "pic.jpg").is_file()
    assert (tmp_path / "Documents" / "2026-05" / "doc.pdf").is_file()
    assert (tmp_path / "Other" / "2026-05" / "unknown.xyz").is_file()
    assert not (tmp_path / "pic.jpg").exists()

    # Undo restores files and cleans up empty subfolders
    assert main([str(tmp_path), "--undo"]) == 0
    assert (tmp_path / "pic.jpg").is_file()
    assert (tmp_path / "doc.pdf").is_file()
    assert (tmp_path / "unknown.xyz").is_file()
    assert not (tmp_path / "Images").exists()


def test_dry_run_makes_zero_changes(tmp_path: Path, capsys):
    _touch(tmp_path / "song.mp3", "audio")
    code = main([str(tmp_path), "--dry-run"])
    assert code == 0
    assert "[DRY-RUN]" in capsys.readouterr().out
    assert (tmp_path / "song.mp3").is_file()
    assert not (tmp_path / "Audio").exists()
    assert not (tmp_path / ".organizer-undo.json").exists()


def test_custom_yaml_rules_and_no_date(tmp_path: Path):
    rules = tmp_path / "rules.yaml"
    rules.write_text("categories:\n  CustomNotes:\n    - .note\n", encoding="utf-8")
    folder = tmp_path / "inbox"
    _touch(folder / "todo.note", "buy milk")

    assert main([str(folder), "--rules", str(rules), "--no-date"]) == 0
    assert (folder / "CustomNotes" / "todo.note").is_file()


def test_filename_rules_take_priority_and_undo_restores_the_files(tmp_path, capsys):
    rules = tmp_path / "rules.yaml"
    rules.write_text(
        r"""categories:
  Docs: [pdf]
  Paid:
    - regex: '(?i)Invoice_\d+_paid\.pdf'
  Invoices:
    - glob: 'Invoice_*.pdf'
""",
        encoding="utf-8",
    )
    folder = tmp_path / "Invoice_inbox.pdf"
    expected = {
        "Invoice_42_paid.pdf": "Paid",
        "invoice_84_PAID.PDF": "Paid",
        "Invoice_client.pdf": "Invoices",
        "Old_Invoice_42_paid.pdf": "Docs",
        "notes.PDF": "Docs",
        "Invoice_42_paid.pdf.bak": "Other",
    }
    for name in expected:
        _touch(folder / name, name)

    args = [str(folder), "--rules", str(rules), "--no-date"]
    assert main([*args, "--dry-run"]) == 0
    assert "Invoices" in capsys.readouterr().out
    assert {path.name for path in folder.iterdir()} == set(expected)
    assert main(args) == 0
    for name, category in expected.items():
        assert (folder / category / name).read_text() == name
    assert main([str(folder), "--undo"]) == 0
    assert {path.name for path in folder.iterdir()} == set(expected)


@pytest.mark.parametrize(
    "rule",
    ["regex: '['", "regex: 'x{10000000000}'", "regex: 3", "glob: ''", "other: abc", "regex: a, glob: b"],
)
def test_invalid_filename_rule_stops_before_moving_files(tmp_path, capsys, rule):
    rules = _touch(tmp_path / "rules.yaml", f"categories:\n  Docs: [pdf]\n  Match:\n    - {{{rule}}}\n")
    source = _touch(tmp_path / "inbox" / "a.pdf", "content")
    assert main([str(source.parent), "--rules", str(rules)]) == 2
    assert "Match" in capsys.readouterr().err
    assert list(source.parent.iterdir()) == [source]


def test_filename_rules_can_share_a_category_with_extensions(tmp_path):
    path = _touch(tmp_path / "rules.yaml", "categories:\n  Builds: [zip, {regex: 'BUILD-[0-9]+'}]\n")
    rules = load_rules(path)
    assert categorize_file(Path("BUILD-22"), rules) == "Builds"
    assert categorize_file(Path("other.ZIP"), rules) == "Builds"
    assert categorize_file(Path("BUILD-22/notes"), rules) == "Other"


def test_duplicate_collision_renames_safely(tmp_path: Path):
    ts = datetime(2026, 6, 1, 10, 0).timestamp()
    _touch(tmp_path / "Documents" / "2026-06" / "report.txt", "existing", ts)
    _touch(tmp_path / "report.txt", "new content", ts)

    assert main([str(tmp_path)]) == 0
    assert (tmp_path / "Documents" / "2026-06" / "report.txt").read_text(encoding="utf-8") == "existing"
    assert (tmp_path / "Documents" / "2026-06" / "report_1.txt").read_text(encoding="utf-8") == "new content"


def test_skip_identical_leaves_duplicate_without_overwriting(tmp_path: Path, capsys):
    ts = datetime(2026, 6, 1, 10, 0).timestamp()
    _touch(tmp_path / "Documents" / "2026-06" / "same.txt", "identical", ts)
    _touch(tmp_path / "same.txt", "identical", ts)

    assert main([str(tmp_path), "--skip-identical"]) == 0
    assert "[SKIP duplicate]" in capsys.readouterr().out
    assert not (tmp_path / "Documents" / "2026-06" / "same_1.txt").exists()


def test_errors_on_missing_dir_invalid_yaml_and_missing_undo(tmp_path: Path, capsys):
    assert main([str(tmp_path / "missing")]) == 2

    bad_yaml = tmp_path / "bad.yaml"
    bad_yaml.write_text("wrong_key: []\n", encoding="utf-8")
    folder = tmp_path / "box"
    folder.mkdir()
    assert main([str(folder), "--rules", str(bad_yaml)]) == 2
    assert "Invalid rules YAML" in capsys.readouterr().err

    assert main([str(folder), "--undo"]) == 1
