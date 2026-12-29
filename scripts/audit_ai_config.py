"""Inspect local configuration and reachable Git history without printing credentials."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]


def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=ROOT, text=True, capture_output=True, check=False)


def main() -> int:
    root_env = ROOT / ".env"
    legacy_env = ROOT / "backend" / ".env"
    active = root_env if root_env.exists() else legacy_env
    print("Configuration:", active.relative_to(ROOT) if active.exists() else "No .env file found")
    print("Duplicate .env files:", "YES (root wins; back up the legacy file)" if root_env.exists() and legacy_env.exists() else "No")
    settings = dotenv_values(active) if active.exists() else {}
    if root_env.exists() and legacy_env.exists():
        root_key = settings.get("GEMINI_API_KEY")
        legacy_key = dotenv_values(legacy_env).get("GEMINI_API_KEY")
        print("Keys match across files:", "Yes" if root_key and root_key == legacy_key else "No or missing")
    for name in ("GEMINI_API_KEY", "GEMINI_MODEL", "GEMINI_FALLBACK_MODEL", "GEMINI_FALLBACK_MODEL_2", "LLM_STARTUP_CHECK"):
        value = os.environ.get(name)
        if value is not None:
            print(f"Process override for {name}:", "matches file" if value == settings.get(name) else "DIFFERS from file")
    for name in (".env", "backend/.env", "backend/.env.backup"):
        result = git("check-ignore", "--no-index", name)
        print(f"{name} ignored by Git:", "Yes" if result.returncode == 0 else "NO")
    tracked = git("ls-files")
    if tracked.returncode:
        print("Git audit failed. Run from a valid Git repository.")
        return 1

    def sensitive(path: str) -> bool:
        name = Path(path).name
        return (name == ".env" or name.startswith(".env.")) and name != ".env.example"

    historical_paths = git("log", "--all", "--pretty=format:", "--name-only")
    if historical_paths.returncode:
        print("Git history could not be inspected.")
        return 1
    suspicious_paths = sorted({p for p in (tracked.stdout + "\n" + historical_paths.stdout).splitlines() if sensitive(p)})
    print("Tracked or historical private env files:", ", ".join(suspicious_paths) if suspicious_paths else "None found")

    # Recognizable key formats only. Print paths, never the matching content.
    pattern = r"(AIza[A-Za-z0-9_-]{35}|AQ\.[A-Za-z0-9_-]{30,}|sk-or-v1-[A-Za-z0-9_-]{40,})"
    commits = git("rev-list", "--all")
    if commits.returncode:
        print("Unable to enumerate Git history.")
        return 1
    matches: set[str] = set()
    for revision in [""] + commits.stdout.splitlines():
        args = ["grep", "-l", "-I", "-E", pattern]
        if revision:
            args.append(revision)
        args += ["--", "."]
        result = git(*args)
        if result.returncode not in (0, 1):
            print("Git secret pattern scan incomplete.")
            return 1
        for line in result.stdout.splitlines():
            path = line.split(":", 1)[1] if revision and ":" in line else line
            matches.add(path)
    print("Potential key patterns in tracked files or reachable history:", ", ".join(sorted(matches)) if matches else "None found")
    print("Pattern scan is not proof that a key was never exposed. Remote-only history, external logs and screenshots are not inspected.")
    return 1 if suspicious_paths or matches else 0


if __name__ == "__main__":
    raise SystemExit(main())
