"""Category rules loading and file extension matching."""

from pathlib import Path
import yaml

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


def load_rules(rules_path: Path | None) -> dict[str, list[str]]:
    """Load custom YAML category rules or return built-in defaults."""
    if rules_path is None:
        return {k: list(v) for k, v in DEFAULT_RULES.items()}

    if not rules_path.is_file():
        raise FileNotFoundError(f"Rules file not found: {rules_path}")

    raw = yaml.safe_load(rules_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or "categories" not in raw or not isinstance(raw["categories"], dict):
        raise ValueError("Invalid rules YAML: expected top-level 'categories' mapping.")

    rules: dict[str, list[str]] = {}
    for category, exts in raw["categories"].items():
        if not isinstance(category, str) or not category.strip():
            raise ValueError("Invalid rules YAML: category names must be non-empty strings.")
        if not isinstance(exts, list):
            raise ValueError(f"Invalid rules YAML: extensions for '{category}' must be a list.")
        normalized = []
        for ext in exts:
            e = str(ext).strip().lower()
            if e and not e.startswith("."):
                e = f".{e}"
            if e:
                normalized.append(e)
        rules[category.strip()] = normalized
    return rules


def categorize_file(path: Path, rules: dict[str, list[str]]) -> str:
    """Return the category name for a file based on its extension."""
    ext = path.suffix.lower()
    for category, exts in rules.items():
        if ext in exts:
            return category
    return "Other"
