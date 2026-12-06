"""Local secret-check utility to prevent accidental credential commits.

Scans tracked Git files (plus .env.example) for common API key or private key
patterns without printing matched secret values.
"""

from pathlib import Path
import re
import subprocess
import sys

SECRET_PATTERNS = {
    "Google/Gemini API Key": re.compile(r"(AIza[0-9A-Za-z_-]{20,}|AQ\.[0-9A-Za-z_-]{20,})"),
    "OpenAI/Bearer Key": re.compile(r"\bsk-[A-Za-z0-9]{20,}"),
    "GitHub PAT": re.compile(r"\bghp_[A-Za-z0-9]{20,}"),
    "Private Key Block": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
}


def scan_files(paths: list[Path]) -> list[tuple[str, str]]:
    """Return (file_path, pattern_name) pairs for any detected secret patterns."""
    findings: list[tuple[str, str]] = []
    for path in paths:
        if not path.is_file():
            continue
        try:
            content = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for label, pattern in SECRET_PATTERNS.items():
            if pattern.search(content):
                findings.append((str(path), label))
    return findings


_EXCLUDED_DIRS = {
    ".git",
    ".venv",
    "node_modules",
    "dist",
    "__pycache__",
    ".pytest_cache",
    "logs",
}
_EXCLUDED_FILES = {".env", "Junior_AI_Automation_Assignment.pdf"}
_EXCLUDED_SUFFIXES = {".db", ".db-shm", ".db-wal", ".pdf", ".png", ".jpg", ".jpeg", ".pyc"}


def _walk_workspace_files(root: Path = Path(".")) -> list[Path]:
    """Safely collect non-ignored workspace files when Git metadata is unavailable."""
    collected: list[Path] = []
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        if any(part in _EXCLUDED_DIRS for part in path.parts):
            continue
        if path.name in _EXCLUDED_FILES or path.suffix.lower() in _EXCLUDED_SUFFIXES:
            continue
        collected.append(path)
    return collected


def main() -> int:
    """Scan all Git-tracked files (or workspace files if Git is unavailable) and .env.example."""
    git_available = True
    try:
        tracked = subprocess.check_output(
            ["git", "ls-files"],
            text=True,
            stderr=subprocess.DEVNULL,
        ).splitlines()
    except (subprocess.CalledProcessError, FileNotFoundError, OSError):
        git_available = False
        tracked = []

    if git_available and tracked:
        candidate_paths = sorted({Path(p) for p in tracked} | {Path(".env.example")})
    else:
        print("Notice: Git metadata unavailable; falling back to direct workspace file scan.")
        candidate_paths = sorted(set(_walk_workspace_files()) | {Path(".env.example")})

    if not candidate_paths:
        print("SECURITY CHECK FAILED: No project files found to scan.")
        return 1

    findings = scan_files(candidate_paths)
    if findings:
        print("SECURITY CHECK FAILED: Potential secret pattern(s) detected:")
        for file_path, label in findings:
            print(f"  - {file_path}: {label}")
        return 1

    print(f"Security check passed: scanned {len(candidate_paths)} file(s), 0 secret patterns found.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
