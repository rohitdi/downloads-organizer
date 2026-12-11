# downloads-organizer

Automatically sort a messy folder into clean category and `YYYY-MM` subfolders with dry-run, custom YAML rules, duplicate safety, and one-command undo.

## Features

- Organizes files by extension (`Images`, `Documents`, `Spreadsheets`, `Audio`, `Videos`, `Archives`, `Code`, `Installers`, `Other`) and `YYYY-MM` modified date.
- `--dry-run` previews every move without changing disk state.
- `--undo` restores the last run's files and cleans up empty created folders.
- Custom category rules via `--rules rules.yaml`.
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

Organize for real and undo if needed:

```bash
downloads-organizer ~/Downloads
downloads-organizer ~/Downloads --undo
```

To leave recently modified files in place, use `downloads-organizer ~/Downloads --min-age-days 1`. Age means elapsed 24-hour days at planning time; the exact boundary is included. Zero (the default) disables the filter. The same selection applies to dry runs, while undo restores the recorded moves as before.

## Running tests

```bash
pytest -q
```

## Contributing

Contributions are welcome! See [CONTRIBUTING.md](CONTRIBUTING.md) for setup and commit guidelines.

### Good first issues

1. Add `--min-age-days <N>` so files modified today aren't moved while still being edited.
2. Add filename regex rules in `rules.yaml` (e.g. `Invoice_*.pdf -> Invoices`).
3. Add a `--watch` daemon mode that polls every N seconds.

## Roadmap

- [ ] Multi-step undo history (keep last N runs)
- [ ] Optional `--delete-duplicates` flag alongside `--skip-identical`
- [ ] Exclude-patterns support (`.organizerignore`)
