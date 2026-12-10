"""Crash-safe writes for private JSON configuration files."""

import json
import os
import tempfile
from pathlib import Path
from typing import Any


def write_private_json(path: str | os.PathLike, data: dict[str, Any]) -> None:
    """Write in the same directory and atomically replace the destination."""
    target = Path(path).absolute()
    if target.is_symlink():
        raise OSError(f"Refusing to overwrite a config symlink: {target}")

    fd, temporary = tempfile.mkstemp(prefix=f".{target.name}.", dir=target.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(data, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, target)
    finally:
        Path(temporary).unlink(missing_ok=True)
