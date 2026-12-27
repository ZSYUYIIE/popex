"""PopEx has no login, so it only answers its own pages and the programs of the person who runs it.

Any website can make a browser send requests to this computer. Two things keep it out:

* A site can point a name of its own at this computer and then read PopEx as if it were part of the site. Such a name
  is always one from the public DNS. PopEx answers to numbers, to names without a dot and to names of local networks,
  and to others only when they are set in ``POPEX_SERVER_NAMES``.
* A page of another site cannot read an answer, but it could still upload, draft or change something. A browser says
  where such a request comes from. Programs that are no browser do not say it, and may.
"""

from __future__ import annotations

import ipaddress
import json
from collections.abc import Iterable, Mapping
from urllib.parse import urlsplit

#: Endings that the public DNS does not have.
_LOCAL_ENDINGS = (".local", ".localhost", ".internal", ".home.arpa", ".test")
_ONLY_READ = frozenset({"GET", "HEAD", "OPTIONS"})
_OWN = frozenset({"same-origin", "none"})


def host_name(host: str) -> str | None:
    """The name in a ``Host`` header, without the port; ``None`` when it is none."""
    try:
        name = urlsplit("//" + host).hostname
    except ValueError:
        return None
    return name.rstrip(".") if name else None


def is_own_name(host: str, names: Iterable[str] = ()) -> bool:
    name = host_name(host)
    if name is None:
        return False
    try:
        ipaddress.ip_address(name)
        return True
    except ValueError:
        return "." not in name or name.endswith(_LOCAL_ENDINGS) or name in names


def comes_from_elsewhere(method: str, headers: Mapping[str, str]) -> bool:
    """Would this request change something, on behalf of a page that is not PopEx's own?"""
    if method in _ONLY_READ:
        return False
    site = headers.get("sec-fetch-site")
    if site is not None:
        return site not in _OWN
    origin = headers.get("origin")  # browsers from before 2023, and pages without https
    if origin is None:
        return False
    try:
        return urlsplit(origin).netloc.lower() != headers.get("host", "").lower()
    except ValueError:
        return True


class OwnPagesOnly:
    """Refuses what :func:`is_own_name` and :func:`comes_from_elsewhere` find, before anything else sees it."""

    def __init__(self, app, names: Iterable[str] = ()) -> None:
        self.app, self.names = app, frozenset(name.lower() for name in names)

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] == "http":
            headers = {name.decode("latin-1").lower(): value.decode("latin-1") for name, value in scope["headers"]}
            page = "text/html" in headers.get("accept", "")
            if "host" in headers and not is_own_name(headers["host"], self.names):
                return await _refuse(
                    send, page, 421,
                    "PopEx does not answer under this address, because another site could stand behind it. Open it as "
                    "http://localhost with its port. If the address is yours, set POPEX_SERVER_NAMES to it and start PopEx again.",
                )
            if comes_from_elsewhere(scope["method"], headers):
                return await _refuse(send, page, 403, "This request came from another website, so PopEx did nothing.")
        await self.app(scope, receive, send)


async def _refuse(send, page: bool, status: int, detail: str) -> None:
    body = detail.encode() if page else json.dumps({"detail": detail}).encode()
    kind = b"text/plain; charset=utf-8" if page else b"application/json"
    await send({
        "type": "http.response.start", "status": status,
        "headers": [(b"content-type", kind), (b"content-length", str(len(body)).encode())],
    })
    await send({"type": "http.response.body", "body": body})


__all__ = ["OwnPagesOnly", "comes_from_elsewhere", "host_name", "is_own_name"]
