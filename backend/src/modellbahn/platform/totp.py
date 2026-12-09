"""Time-based one-time passwords (RFC 6238) for the second login factor of the Stellwerk.

Six digits, 30-second steps, HMAC-SHA1: what every authenticator app (Google
Authenticator, Microsoft Authenticator, 1Password, Apple Passwords) reads from an
``otpauth://`` link. A code is accepted one step early or late, for clocks that drift.
"""

import base64
import hashlib
import hmac
import io
import secrets
import struct
from datetime import datetime
from typing import Final
from urllib.parse import quote, urlencode

import segno

DIGITS: Final = 6
STEP_SECONDS: Final = 30
SECRET_BYTES: Final = 20
# Steps before and after the current one that still count.
DRIFT_STEPS: Final = 1


def new_secret() -> str:
    """A random secret, base32 without padding as the apps expect it."""
    return base64.b32encode(secrets.token_bytes(SECRET_BYTES)).decode("ascii").rstrip("=")


def is_valid_secret(secret: str) -> bool:
    try:
        return len(_key(secret)) >= SECRET_BYTES // 2
    except ValueError:
        return False


def _key(secret: str) -> bytes:
    cleaned = secret.replace(" ", "").upper()
    return base64.b32decode(cleaned + "=" * (-len(cleaned) % 8))


def time_step(now: datetime) -> int:
    return int(now.timestamp()) // STEP_SECONDS


def code_at(secret: str, step: int) -> str:
    digest = hmac.new(_key(secret), struct.pack(">Q", step), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    value = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return str(value % 10**DIGITS).zfill(DIGITS)


def matching_step(secret: str, code: str, now: datetime, *, after: int | None = None) -> int | None:
    """The time step whose code is ``code``, or None.

    Steps up to ``after`` (the last one used) never match again, so a code read over
    someone's shoulder cannot be replayed within its 90 seconds.
    """
    code = code.replace(" ", "")
    if len(code) != DIGITS or not code.isdigit():
        return None
    current = time_step(now)
    for step in range(current - DRIFT_STEPS, current + DRIFT_STEPS + 1):
        if after is not None and step <= after:
            continue
        if hmac.compare_digest(code_at(secret, step), code):
            return step
    return None


def provisioning_uri(secret: str, *, account: str, issuer: str) -> str:
    """The ``otpauth://`` link the QR code carries."""
    label = quote(f"{issuer}:{account}", safe="")
    query = urlencode(
        {"secret": secret, "issuer": issuer, "digits": DIGITS, "period": STEP_SECONDS}
    )
    return f"otpauth://totp/{label}?{query}"


def qr_svg(uri: str) -> str:
    """The link as a standalone SVG QR code, black on white."""
    buffer = io.BytesIO()
    segno.make(uri, error="m", micro=False).save(
        buffer,
        kind="svg",
        scale=5,
        border=4,
        dark="#000",
        light="#fff",
        xmldecl=False,
        omitsize=True,
        svgclass=None,
        lineclass=None,
        title="QR-Code für die Authenticator-App",
    )
    return buffer.getvalue().decode("utf-8")
