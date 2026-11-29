"""Optional live retrieval from SEC data.sec.gov. Disabled unless a caller explicitly enables it.

Fair-access rules (sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data): declare a
User-Agent identifying the requester, and stay within 10 requests/second. No API key is used.
"""
from datetime import datetime, timezone
import gzip
import http.client
import io
import re
import time
import urllib.error
import urllib.request
import zlib

from financials import RawSource, SnapshotError, sec_url

USER_AGENT_ENV = "ATLAS_SEC_USER_AGENT"
MIN_INTERVAL = 0.2  # seconds between requests from one client
MAX_BYTES = 100 * 1024 * 1024
TIMEOUT = 30


def require_user_agent(value):
    """Check the shape only. Atlas never supplies or guesses contact information."""
    if not isinstance(value, str) or not value.strip():
        raise SnapshotError(f"Set {USER_AGENT_ENV} to your own name or organization and contact email")
    value = value.strip()
    email = re.search(r"[^@\s<>]+@([^@\s<>]+\.[A-Za-z]{2,})", value)
    if len(value) > 200 or not value.isascii() or not value.isprintable() or not email:
        raise SnapshotError("SEC user agent must be one printable line that includes a contact email")
    domain = email.group(1).lower()
    if re.search(r"(^|\.)(example\.(com|org|net)|example|invalid|test)$", domain) or "sample company" in value.lower():
        raise SnapshotError("SEC user agent is a placeholder; configure real contact information")
    if value[:email.start()].strip() == "":
        raise SnapshotError("SEC user agent must name the requester before the contact email")
    return value


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _read_limited(stream):
    data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise SnapshotError("SEC response exceeds the size limit")
    return data


def _https_get(url, headers):
    """Return the response body with any gzip transfer encoding removed."""
    request = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.build_opener(_NoRedirect).open(request, timeout=TIMEOUT) as response:
            if response.status != 200:
                raise SnapshotError(f"SEC request returned HTTP {response.status}")
            body = _read_limited(response)
            encoding = (response.headers.get("Content-Encoding") or "identity").lower()
        if encoding == "gzip":
            with gzip.GzipFile(fileobj=io.BytesIO(body)) as unpacked:
                return _read_limited(unpacked)
        if encoding != "identity":
            raise SnapshotError("SEC response uses an unsupported encoding")
        return body
    except urllib.error.HTTPError as error:
        raise SnapshotError(f"SEC request returned HTTP {error.code}; not retried") from None
    except (OSError, EOFError, http.client.HTTPException, zlib.error) as error:
        raise SnapshotError(f"SEC request failed; not retried: {error}") from None


class SecClient:
    def __init__(self, *, live=False, user_agent=None, transport=_https_get,
                 clock=lambda: datetime.now(timezone.utc), sleep=time.sleep, monotonic=time.monotonic):
        if live is not True:
            raise SnapshotError("Live SEC retrieval is disabled by default")
        self._agent = require_user_agent(user_agent)
        self._transport, self._clock, self._sleep, self._monotonic = transport, clock, sleep, monotonic
        self._last = None

    def fetch(self, role, cik):
        url = sec_url(role, cik)
        if self._last is not None:
            wait = MIN_INTERVAL - (self._monotonic() - self._last)
            if wait > 0:
                self._sleep(wait)
        self._last = self._monotonic()
        body = self._transport(url, {"User-Agent": self._agent, "Accept-Encoding": "gzip"})
        return RawSource(role, url, self._clock(), "sec_live", body)
