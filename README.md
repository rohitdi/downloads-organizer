# downloads-organizer

Automatically sort a messy folder into clean category and `YYYY-MM` subfolders with dry-run, custom YAML rules, duplicate safety, and one-command undo.

## Features

- Organizes files by extension (`Images`, `Documents`, `Spreadsheets`, `Audio`, `Videos`, `Archives`, `Code`, `Installers`, `Other`) and `YYYY-MM` modified date.
- `--dry-run` previews every move without changing disk state.
- `--undo` restores the last run's files and cleans up empty created folders.
- Custom extension and filename rules via `--rules rules.yaml`.
- Never overwrites existing files: renames collisions (`file_1.ext`) or skips identical files (`--skip-identical` via SHA-256).

![downloads-organizer demo](docs/demo.svg)

## Install

```bash
cd projects/downloads-organizer
python -m venv .venv
# On Windows: .venv\Scripts\activate
# On macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
```

## Usage

Preview organizing the included sample folder:

```bash
downloads-organizer examples/messy-folder --dry-run --rules examples/rules.yaml
```

Sample output:

```text
[DRY-RUN] budget.csv -> Data/2026-12/budget.csv
[DRY-RUN] notes.txt -> Docs/2026-12/notes.txt
[DRY-RUN] photo.jpg -> Photos/2026-12/photo.jpg
[DRY-RUN] script.py -> Scripts/2026-12/script.py
```

### Matching filenames

Use `glob` for a wildcard or `regex` for a Python regular expression. Either can
share a list with extensions. Single quotes keep backslashes intact in YAML.

```yaml
categories:
  Docs: [.pdf]
  Invoices:
    - glob: 'Invoice_*.pdf'
  Receipts:
    - regex: '(?i)Receipt_\d{4}-\d{2}\.pdf'
```

Filename rules match the entire name, including its extension, without the
parent directory. They are case-sensitive by default. The first matching
filename rule in YAML order wins, even if an earlier category matches the
extension. For example, `Invoice_A.pdf` goes to `Invoices`, `receipt_2026-05.PDF`
goes to `Receipts` (the `(?i)` ignores case), and `report.PDF` goes to `Docs`.
If no filename matches, extension matching stays case-insensitive and unmatched
files go to `Other`. Invalid patterns stop the run before any files move.

### Watching and undoing

Watch a folder in the foreground with `downloads-organizer ~/Downloads --watch 30`.
It scans immediately and waits 30 seconds between scans. Use `--dry-run` to
preview, and Ctrl+C to stop. The interval must be a positive integer. Run
`--undo` separately; it restores only the last logged batch.

Organize for real and undo if needed:

```bash
downloads-organizer ~/Downloads
downloads-organizer ~/Downloads --undo
```

## Running tests

```bash
pytest -q
```

## Contributing

Contributions are welcome! See [CONTRIBUTING.md](CONTRIBUTING.md) for setup and commit guidelines.

### Good first issues

1. Add `--min-age-days <N>` so files modified today aren't moved while still being edited.

## Roadmap

- [ ] Multi-step undo history (keep last N runs)
- [ ] Optional `--delete-duplicates` flag alongside `--skip-identical`
- [ ] Exclude-patterns support (`.organizerignore`)
