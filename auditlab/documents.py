"""Reading the JSON documents the lab works from.

Every document is a file the reviewer writes and keeps: the claims about a
protocol, a program's scope, a finding, its gate answers, an impact table. The
helpers here turn a missing field into a sentence that names the file, the
place in it, and what was expected, because a schema error at midnight should
not need a debugger.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional


class DocumentError(Exception):
    """A document is missing, unreadable, or does not have the shape it needs."""


def load(path: str, what: str) -> Dict[str, Any]:
    file = Path(path)
    try:
        text = file.read_text(encoding="utf-8")
    except OSError as exc:
        raise DocumentError(f"cannot read the {what} at {path}: {exc.strerror}") from exc
    try:
        data = json.loads(text)
    except ValueError as exc:
        raise DocumentError(f"{path} is not valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise DocumentError(f"{path} holds a JSON {type(data).__name__}; the {what} must be an object")
    return data


def text_field(data: Dict[str, Any], key: str, where: str) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise DocumentError(f"{where} needs a non-empty string in \"{key}\"")
    return value.strip()


def optional_text(data: Dict[str, Any], key: str) -> Optional[str]:
    value = data.get(key)
    if value is None:
        return None
    if not isinstance(value, str):
        raise DocumentError(f"\"{key}\" must be a string")
    return value.strip()


def list_field(data: Dict[str, Any], key: str, where: str) -> List[Any]:
    value = data.get(key)
    if value is None:
        return []
    if not isinstance(value, list):
        raise DocumentError(f"{where} needs \"{key}\" to be a list")
    return value


def object_field(data: Dict[str, Any], key: str, where: str) -> Dict[str, Any]:
    value = data.get(key)
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise DocumentError(f"{where} needs \"{key}\" to be an object")
    return value


def integer_field(data: Dict[str, Any], key: str, where: str) -> int:
    value = data.get(key)
    if isinstance(value, bool) or not isinstance(value, int):
        raise DocumentError(f"{where} needs \"{key}\" to be an integer")
    return value


def boolean_field(data: Dict[str, Any], key: str, where: str) -> bool:
    value = data.get(key)
    if not isinstance(value, bool):
        raise DocumentError(f"{where} needs \"{key}\" to be true or false")
    return value
