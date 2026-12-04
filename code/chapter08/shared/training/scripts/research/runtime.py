"""Small helpers shared by the per-chapter launchers, not a shared runtime env."""
from __future__ import annotations
import json
import os
from pathlib import Path
import platform
import subprocess
import sys


def environment(chapter: Path) -> dict[str, str]:
    env = os.environ.copy()
    path = chapter / ".env"
    if path.exists():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            key, sep, value = line.partition("=")
            if not sep or not key.strip().replace("_", "").isalnum():
                raise ValueError("Use KEY=value lines in the chapter .env")
            env.setdefault(key.strip(), value.strip().strip("\"'"))
    env.setdefault("WANDB_MODE", "disabled")
    env.setdefault("TOKENIZERS_PARALLELISM", "false")
    env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env.get("PATH", "")
    return env


def require_api(env: dict[str, str]) -> None:
    for key in ("LLM_MODEL", "LLM_BASE_URL", "LLM_API_KEY"):
        if not env.get(key):
            raise SystemExit(f"Fill {key} in this chapter's .env before running")


def require_gpu() -> None:
    if platform.system() != "Linux":
        raise SystemExit("This GPU profile requires Linux; use --plan on this host")
    import torch
    if not torch.cuda.is_available():
        raise SystemExit("CUDA unavailable in the current chapter environment")
    props = torch.cuda.get_device_properties(0)
    print(json.dumps({"torch": torch.__version__, "cuda": torch.version.cuda,
                      "gpu": props.name, "vram_gib": round(props.total_memory / 2**30, 2)}))


def plan(command: list[str], cwd: Path, sensitive: str | None = None) -> None:
    shown = ["<redacted>" if sensitive and x == sensitive else x for x in command]
    print(json.dumps({"cwd": str(cwd), "command": shown, "training_verified": False}, indent=2))


def execute(command: list[str], cwd: Path, env: dict[str, str]) -> None:
    subprocess.run(command, cwd=cwd, env=env, check=True)


def python() -> str:
    return sys.executable
