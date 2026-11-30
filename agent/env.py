"""Read KEY=VALUE lines from .env into the environment, without a dependency.

A key already set in the environment wins, and an empty value is skipped, so a blank
template line never hides a real setting. Secrets stay in .env (CLAUDE.md).
"""

import os
from pathlib import Path

from agent.paths import repo_root


def load_env(path: Path | None = None) -> None:
    path = path or repo_root() / ".env"
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip().strip("'\"")
        if value and key not in os.environ:
            os.environ[key] = value
