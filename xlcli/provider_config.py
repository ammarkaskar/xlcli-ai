"""Store provider preferences and ChatGPT sessions outside the workbook directory."""

import json
import os
import tempfile
from pathlib import Path

import click
from filelock import FileLock


def config_dir():
    return Path(click.get_app_dir("xlcli"))


def read_config(name="provider.json"):
    try:
        data = json.loads((config_dir() / name).read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError
        return data
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):
        raise ValueError(f"Could not read XLCLI settings in {name}.") from None


def config_lock(name):
    directory = _ensure_config_dir()
    return FileLock(str(directory / (name + ".lock")), timeout=35)


def _ensure_config_dir():
    directory = config_dir()
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    if os.name == "posix":
        directory.chmod(0o700)
    return directory


def write_config(data, name="provider.json"):
    directory = _ensure_config_dir()
    fd, temporary = tempfile.mkstemp(dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(data, stream)
        os.replace(temporary, directory / name)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
