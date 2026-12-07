"""Core file planning, safe duplicate handling, execution, and undo logic."""

from dataclasses import dataclass
from datetime import datetime
import hashlib
import json
from pathlib import Path
from time import time
import shutil

from .rules import categorize_file

DEFAULT_LOG_NAME = ".organizer-undo.json"


@dataclass
class PlannedAction:
    src: Path
    dst: Path | None
    kind: str  # "move" | "skip_duplicate"


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _unique_path(candidate: Path, reserved: set[Path]) -> Path:
    stem = candidate.stem
    suffix = candidate.suffix
    parent = candidate.parent
    counter = 1
    while candidate.exists() or candidate in reserved:
        candidate = parent / f"{stem}_{counter}{suffix}"
        counter += 1
    return candidate


def plan_moves(
    target_dir: Path,
    rules: dict[str, list[str]],
    by_date: bool = True,
    skip_identical: bool = False,
    log_name: str = DEFAULT_LOG_NAME,
    min_age_days: int = 0,
) -> list[PlannedAction]:
    """Plan moves for top-level files inside target_dir."""
    if not target_dir.is_dir():
        raise FileNotFoundError(f"Target directory not found: {target_dir}")

    if min_age_days < 0:
        raise ValueError("min_age_days must be non-negative")
    cutoff = time() - min_age_days * 86400 if min_age_days else None

    actions: list[PlannedAction] = []
    reserved: set[Path] = set()
    claimed_hashes: dict[Path, str] = {}

    for entry in sorted(target_dir.iterdir(), key=lambda p: p.name.lower()):
        if not entry.is_file():
            continue
        if entry.name == log_name or entry.name.startswith("."):
            continue

        if cutoff is not None and entry.stat().st_mtime > cutoff:
            continue

        category = categorize_file(entry, rules)
        if by_date:
            month_folder = datetime.fromtimestamp(entry.stat().st_mtime).strftime("%Y-%m")
            dest_dir = target_dir / category / month_folder
        else:
            dest_dir = target_dir / category

        desired = dest_dir / entry.name

        if desired.exists() or desired in reserved:
            if skip_identical:
                src_hash = file_sha256(entry)
                existing_hash = claimed_hashes.get(desired)
                if existing_hash is None and desired.exists():
                    existing_hash = file_sha256(desired)
                if existing_hash == src_hash:
                    actions.append(PlannedAction(src=entry, dst=None, kind="skip_duplicate"))
                    continue
            desired = _unique_path(desired, reserved)

        reserved.add(desired)
        if skip_identical:
            claimed_hashes[desired] = file_sha256(entry)
        actions.append(PlannedAction(src=entry, dst=desired, kind="move"))

    return actions


def execute_plan(
    actions: list[PlannedAction],
    log_path: Path,
    dry_run: bool = False,
) -> list[tuple[Path, Path]]:
    """Execute planned moves (unless dry_run) and save an undo log."""
    moves: list[dict[str, str]] = []
    executed: list[tuple[Path, Path]] = []

    for act in actions:
        if act.kind != "move" or act.dst is None:
            continue
        if not dry_run:
            act.dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(act.src), str(act.dst))
        moves.append({"src": str(act.src), "dst": str(act.dst)})
        executed.append((act.src, act.dst))

    if not dry_run and moves:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        log_path.write_text(json.dumps({"moves": moves}, indent=2), encoding="utf-8")

    return executed


def undo_last_run(log_path: Path, dry_run: bool = False) -> list[tuple[Path, Path]]:
    """Reverse the moves recorded in log_path."""
    if not log_path.is_file():
        raise FileNotFoundError(f"Undo log not found: {log_path}")

    data = json.loads(log_path.read_text(encoding="utf-8"))
    moves = data.get("moves", [])
    restored: list[tuple[Path, Path]] = []
    dirs_to_prune: set[Path] = set()

    for item in reversed(moves):
        src = Path(item["src"])
        dst = Path(item["dst"])
        if not dst.exists():
            continue
        target = _unique_path(src, set()) if src.exists() else src
        if not dry_run:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(dst), str(target))
            dirs_to_prune.add(dst.parent)
        restored.append((dst, target))

    if not dry_run:
        # Prune empty category/month folders bottom-up
        for d in sorted(dirs_to_prune, key=lambda p: len(p.parts), reverse=True):
            for candidate in (d, d.parent):
                if candidate.is_dir() and not any(candidate.iterdir()):
                    candidate.rmdir()
        log_path.unlink(missing_ok=True)

    return restored
