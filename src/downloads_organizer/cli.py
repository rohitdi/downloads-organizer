"""CLI entry point for downloads-organizer."""

import argparse
from pathlib import Path
import sys
import time

from .organizer import DEFAULT_LOG_NAME, execute_plan, plan_moves, undo_last_run
from .rules import load_rules


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="downloads-organizer",
        description="Sort a messy folder by file type and modified month, with dry-run and undo.",
    )
    parser.add_argument("target_dir", help="Directory to organize (or undo).")
    parser.add_argument("--dry-run", action="store_true", help="Preview changes without moving files.")
    parser.add_argument("--undo", action="store_true", help="Undo the last organize run using the undo log.")
    parser.add_argument("--rules", help="Path to custom YAML rules file.")
    parser.add_argument("--no-date", action="store_true", help="Group by category only (no YYYY-MM subfolder).")
    parser.add_argument("--skip-identical", action="store_true", help="Skip files whose SHA-256 already exists at destination.")
    parser.add_argument("--log-file", help=f"Custom path for undo log (default: <target_dir>/{DEFAULT_LOG_NAME}).")
    parser.add_argument("--watch", type=int, metavar="SECONDS", help="Repeat the scan every SECONDS until Ctrl+C.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.watch is not None:
        if args.watch <= 0:
            parser.error("--watch requires a positive number of seconds")
        if args.undo:
            parser.error("--watch cannot be combined with --undo")
    target_dir = Path(args.target_dir)

    if not target_dir.is_dir():
        print(f"Error: Directory not found: {target_dir}", file=sys.stderr)
        return 2

    log_path = Path(args.log_file) if args.log_file else target_dir / DEFAULT_LOG_NAME

    if args.undo:
        try:
            restored = undo_last_run(log_path, dry_run=args.dry_run)
        except FileNotFoundError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        prefix = "[DRY-RUN] Would restore" if args.dry_run else "Restored"
        for src, dst in restored:
            print(f"{prefix}: {src.name} -> {dst}")
        print(f"Total: {len(restored)} file(s).")
        return 0

    try:
        rules = load_rules(Path(args.rules) if args.rules else None)
    except (FileNotFoundError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    if args.watch is None:
        _scan(target_dir, rules, log_path, args)
        return 0

    try:
        while True:
            _scan(target_dir, rules, log_path, args)
            time.sleep(args.watch)
    except KeyboardInterrupt:
        return 0


def _scan(target_dir, rules, log_path, args):
    actions = plan_moves(
        target_dir=target_dir,
        rules=rules,
        by_date=not args.no_date,
        skip_identical=args.skip_identical,
        log_name=log_path.name,
    )

    if not actions:
        print("Nothing to organize.")
        return

    for act in actions:
        if act.kind == "skip_duplicate":
            print(f"[SKIP duplicate] {act.src.name}")
        elif act.dst is not None:
            rel = act.dst.relative_to(target_dir)
            tag = "[DRY-RUN]" if args.dry_run else "[MOVE]"
            print(f"{tag} {act.src.name} -> {rel}")

    execute_plan(actions, log_path=log_path, dry_run=args.dry_run)


if __name__ == "__main__":
    sys.exit(main())
