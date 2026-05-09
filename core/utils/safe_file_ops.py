from __future__ import annotations

import shutil
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _resolve_project_path(path: str | Path) -> Path:
    candidate = Path(path)
    if not candidate.is_absolute():
        candidate = PROJECT_ROOT / candidate
    return candidate.resolve()


def _assert_safe_project_target(path: str | Path) -> Path:
    target = _resolve_project_path(path)
    if target == PROJECT_ROOT:
        raise ValueError("Refusing to modify the project root")
    if PROJECT_ROOT not in target.parents:
        raise ValueError(f"Refusing to modify path outside project: {target}")
    return target


def safe_remove_file(path: str | Path) -> None:
    target = _assert_safe_project_target(path)
    if target.exists():
        if not target.is_file():
            raise ValueError(f"Refusing to remove non-file path: {target}")
        target.unlink()


def safe_rmtree(path: str | Path) -> None:
    target = _assert_safe_project_target(path)
    if target.exists():
        if not target.is_dir():
            raise ValueError(f"Refusing to remove non-directory path: {target}")
        shutil.rmtree(target)


def safe_prepare_dir(path: str | Path) -> None:
    target = _assert_safe_project_target(path)
    safe_rmtree(target)
    target.mkdir(parents=True, exist_ok=True)


def safe_replace_path(src: str | Path, dst: str | Path) -> None:
    source = _assert_safe_project_target(src)
    target = _assert_safe_project_target(dst)

    if not source.exists():
        raise FileNotFoundError(source)
    if source.is_dir():
        safe_rmtree(target)
        shutil.copytree(source, target)
    elif source.is_file():
        safe_remove_file(target)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    else:
        raise ValueError(f"Refusing to copy unsupported path type: {source}")
