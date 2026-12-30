"""Load category rules and match filenames and extensions."""

from collections.abc import Mapping, Sequence
from fnmatch import translate
from pathlib import Path
import re

import yaml

Rule = str | re.Pattern[str]
Rules = Mapping[str, Sequence[Rule]]

DEFAULT_RULES: dict[str, list[str]] = {
    "Images": [".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".bmp", ".ico"],
    "Documents": [".pdf", ".doc", ".docx", ".txt", ".md", ".rtf", ".odt", ".ppt", ".pptx"],
    "Spreadsheets": [".csv", ".xlsx", ".xls", ".ods", ".tsv"],
    "Audio": [".mp3", ".wav", ".flac", ".aac", ".ogg", ".m4a"],
    "Videos": [".mp4", ".mkv", ".mov", ".avi", ".webm"],
    "Archives": [".zip", ".tar", ".gz", ".bz2", ".7z", ".rar"],
    "Code": [".py", ".js", ".ts", ".jsx", ".tsx", ".json", ".yaml", ".yml", ".html", ".css", ".sh"],
    "Installers": [".exe", ".msi", ".dmg", ".deb", ".rpm", ".apk"],
}


def _filename_pattern(category: str, rule: dict) -> re.Pattern[str]:
    if len(rule) != 1 or not (rule.keys() & {"regex", "glob"}):
        raise ValueError(f"Invalid rules YAML: expected one 'regex' or 'glob' for '{category}'.")
    kind, pattern = next(iter(rule.items()))
    if not isinstance(pattern, str) or not pattern.strip():
        raise ValueError(f"Invalid rules YAML: {kind} for '{category}' must be a non-empty string.")
    try:
        return re.compile(translate(pattern) if kind == "glob" else pattern)
    except (re.error, OverflowError) as exc:
        raise ValueError(f"Invalid rules YAML: invalid {kind} for '{category}': {exc}") from exc


def load_rules(rules_path: Path | None) -> dict[str, list[Rule]]:
    """Load custom YAML category rules or return built-in defaults."""
    if rules_path is None:
        return {k: list(v) for k, v in DEFAULT_RULES.items()}

    if not rules_path.is_file():
        raise FileNotFoundError(f"Rules file not found: {rules_path}")

    raw = yaml.safe_load(rules_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or "categories" not in raw or not isinstance(raw["categories"], dict):
        raise ValueError("Invalid rules YAML: expected top-level 'categories' mapping.")

    rules: dict[str, list[Rule]] = {}
    for category, exts in raw["categories"].items():
        if not isinstance(category, str) or not category.strip():
            raise ValueError("Invalid rules YAML: category names must be non-empty strings.")
        if not isinstance(exts, list):
            raise ValueError(f"Invalid rules YAML: rules for '{category}' must be a list.")
        normalized: list[Rule] = []
        for ext in exts:
            if isinstance(ext, dict):
                normalized.append(_filename_pattern(category, ext))
                continue
            e = str(ext).strip().lower()
            if e and not e.startswith("."):
                e = f".{e}"
            if e:
                normalized.append(e)
        rules[category.strip()] = normalized
    return rules


def categorize_file(path: Path, rules: Rules) -> str:
    """Match the whole filename before falling back to the first matching extension."""
    for category, entries in rules.items():
        for entry in entries:
            if isinstance(entry, re.Pattern) and entry.fullmatch(path.name):
                return category

    ext = path.suffix.lower()
    for category, exts in rules.items():
        if ext in exts:
            return category
    return "Other"
