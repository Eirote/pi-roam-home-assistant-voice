"""Authenticated Pi Roam Voice v1 client. Never replay a voice POST."""

from __future__ import annotations

import re
from typing import Any

from aiohttp import ClientError, ClientSession, ClientTimeout
from yarl import URL


class PiRoamConnectionError(Exception):
    """Only a fixed error category may leave the transport."""

    def __init__(self, category: str):
        super().__init__(category)
        self.error_category = category


class PiRoamAuthError(PiRoamConnectionError):
    """The bridge refused our token."""


def normalize_url(raw: str) -> str:
    """Only send credentials to an explicit HTTPS origin or loopback."""
    url = URL(raw.strip())
    if (
        not url.host
        or url.user is not None
        or url.password is not None
        or url.raw_path not in ("", "/")
        or url.query_string
        or url.fragment
        or not url.port
        or (
            url.scheme != "https"
            and not (
                url.scheme == "http" and url.host in ("localhost", "127.0.0.1", "::1")
            )
        )
    ):
        raise ValueError("invalid_url")
    return str(url.origin())


class PiRoamApiClient:
    def __init__(self, session: ClientSession, url: str, token: str):
        self.session = session
        self.base = normalize_url(url) + "/api/voice/v1/"
        if not re.fullmatch(r"[A-Za-z0-9_-]{43}", token):
            raise PiRoamAuthError("auth")
        self._token = token

    async def _request(
        self, path: str, body: dict[str, str] | None = None
    ) -> dict[str, Any]:
        try:
            async with self.session.request(
                "POST" if body else "GET",
                self.base + path,
                json=body,
                headers={"Authorization": "Bearer " + self._token},
                timeout=ClientTimeout(total=70 if body else 8, connect=5),
                allow_redirects=False,
            ) as response:
                if response.status in (401, 403):
                    raise PiRoamAuthError("auth")
                if response.status != 200:
                    category = {409: "busy", 504: "timeout"}.get(
                        response.status,
                        "redirect" if 300 <= response.status < 400 else "server",
                    )
                    raise PiRoamConnectionError(category)
                if response.content_type != "application/json":
                    raise PiRoamConnectionError("malformed")
                data = await response.json()
        except TimeoutError:
            raise PiRoamConnectionError("timeout") from None
        except ClientError:
            raise PiRoamConnectionError("unreachable") from None
        except ValueError:
            raise PiRoamConnectionError("malformed") from None
        if not isinstance(data, dict):
            raise PiRoamConnectionError("malformed")
        return data

    async def async_check_connection(self) -> None:
        version = (await self._request("health")).get("version")
        if type(version) is not int or version != 1:
            raise PiRoamConnectionError("unsupported")

    async def async_ask(self, text: str, request_id: str) -> str:
        if not text.strip() or len(text) > 4096:
            raise PiRoamConnectionError("malformed")
        data = await self._request(
            "conversation", {"requestId": request_id, "text": text}
        )
        speech = data.get("speech")
        if (
            data.get("requestId") != request_id
            or not isinstance(speech, str)
            or not speech.strip()
        ):
            raise PiRoamConnectionError("malformed")
        return speech
