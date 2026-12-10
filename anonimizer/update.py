"""Avisa se o GitHub tiver uma release mais recente. Não transfere binários."""

from __future__ import annotations

import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from anonimizer import __version__

# Origem fixa. Não há parâmetro para a mudar.
REPO = "ruibarbosareb/anonimizer"
RELEASES_API = f"https://api.github.com/repos/{REPO}/releases/latest"
RELEASES_PAGE = f"https://github.com/{REPO}/releases"


def available_update(local: str = __version__) -> str | None:
    """Devolve a tag remota se for mais recente do que a versão local."""
    remote = _latest_tag()
    if remote and _is_newer(remote, local):
        return remote
    return None


def notice(tag: str) -> str:
    return f"Há uma versão nova ({tag}) em github.com/{REPO}"


def _latest_tag() -> str | None:
    if RELEASES_API != "https://api.github.com/repos/ruibarbosareb/anonimizer/releases/latest":
        return None
    request = Request(
        RELEASES_API,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "Rebortec anonymizer",
        },
    )
    try:
        with urlopen(request, timeout=4) as response:
            if response.geturl() != RELEASES_API:
                return None
            payload = json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError, OSError):
        return None
    tag = payload.get("tag_name") if isinstance(payload, dict) else None
    if not isinstance(tag, str) or not _version(tag):
        return None
    return tag


def _is_newer(remote: str, local: str) -> bool:
    left = _version(remote)
    right = _version(local)
    if not left or not right:
        return False
    return left > right


def _version(value: str) -> tuple[int, ...] | None:
    text = value.strip()
    if text[:1] in {"v", "V"}:
        text = text[1:]
    if not text:
        return None
    parts: list[int] = []
    for piece in text.split("."):
        digits = ""
        for char in piece:
            if char.isdigit():
                digits += char
            else:
                break
        if not digits:
            return None
        parts.append(int(digits))
    return tuple(parts)
