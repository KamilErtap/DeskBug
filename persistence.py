"""Atomic, backward-compatible local persistence and rotating diagnostics."""
import json
import logging
from logging.handlers import RotatingFileHandler
import os
import tempfile
from pathlib import Path

log = logging.getLogger("deskbug")

def data_directory():
    return Path(os.getenv("LOCALAPPDATA") or Path.home()) / "DeskBug"

def read_json(path):
    try:
        value = path.read_text(encoding="utf-8")
        data = decode_save(value)
        return data
    except FileNotFoundError:
        return {}
    except (OSError, ValueError, TypeError):
        log.warning("Unable to read save: %s", path, exc_info=True)
        return {}

def decode_save(value):
    def invalid_constant(value):
        raise ValueError(f'Non-finite JSON constant: {value}')
    data = json.loads(value, parse_constant=invalid_constant)
    if not isinstance(data, dict):
        raise ValueError('Expected a JSON object')
    return data


def write_json(path, data):
    """Never replace an unreadable save with fallback defaults.

    Stage a unique file in the same directory, then replace atomically. Keep
    unknown keys for forward compatibility and remove failed staging files.
    """
    temporary = None
    try:
        if not isinstance(data, dict):
            raise ValueError('Expected a JSON object')
        try:
            existing = decode_save(path.read_text(encoding='utf-8'))
        except FileNotFoundError:
            existing = {}
        payload = json.dumps(dict(existing, **data), indent=2, ensure_ascii=False, allow_nan=False)
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent,
                                         prefix=path.name+'.', suffix='.tmp', delete=False) as file:
            temporary = Path(file.name)
            file.write(payload)
            file.flush()
            os.fsync(file.fileno())
        temporary.replace(path)
        return True
    except (OSError, ValueError, TypeError):
        log.exception('Unable to save; original retained: %s', path)
        return False
    finally:
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                log.warning('Unable to remove staging file: %s', temporary, exc_info=True)


def configure_logging():
    close_logging()
    log.setLevel(logging.INFO)
    try:
        folder = data_directory()
        folder.mkdir(parents=True, exist_ok=True)
        handler = RotatingFileHandler(folder / "deskbug.log", maxBytes=524288, backupCount=2, encoding="utf-8")
    except OSError:
        handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter('%(asctime)s %(levelname)s %(name)s %(message)s'))
    log.addHandler(handler)


def close_logging():
    for handler in list(log.handlers):
        handler.close()
        log.removeHandler(handler)
