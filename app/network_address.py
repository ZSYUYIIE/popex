"""Where a tablet or phone in the same network finds PopEx, when it was started for more than this computer.

PopEx does not know how it was started: the web server does. So it asks itself. When this computer answers PopEx's port
under its address in the network, others in the network can reach it too. Nothing leaves the computer to find that out.
"""

from __future__ import annotations

import ipaddress
from pathlib import Path
import socket

#: An address that nobody has (RFC 5737). Connecting a UDP socket to it sends nothing; it only shows which way out is used.
_NOBODY = ("192.0.2.1", 9)
_PATIENCE_SECONDS = 0.3


def in_a_container() -> bool:
    """Inside a container this computer has an address that only the computer around it knows."""
    return Path("/.dockerenv").exists() or Path("/run/.containerenv").exists()


def own_address() -> str | None:
    """The address of this computer in its network, or ``None`` without one."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as way_out:
            way_out.connect(_NOBODY)
            address = way_out.getsockname()[0]
    except OSError:
        return None
    here = ipaddress.ip_address(address)
    return None if here.is_loopback or here.is_unspecified or here.is_link_local else address


def address_for_others(port: int) -> str | None:
    """What to open on another device, or ``None`` when only this computer can open PopEx."""
    address = None if in_a_container() else own_address()
    if address is None:
        return None
    try:
        with socket.create_connection((address, port), _PATIENCE_SECONDS):
            return f"http://{address}:{port}"
    except OSError:
        return None


__all__ = ["address_for_others", "in_a_container", "own_address"]
