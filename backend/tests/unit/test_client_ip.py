from fastapi import Request

from app.core.client_ip import resolve_client_ip


def _request(peer: str, forwarded_for: str | None = None) -> Request:
    headers = []
    if forwarded_for:
        headers.append(
            (b"x-forwarded-for", forwarded_for.encode("ascii"))
        )
    return Request(
        {
            "type": "http",
            "method": "POST",
            "path": "/",
            "headers": headers,
            "client": (peer, 50000),
        }
    )


def test_forwarded_header_is_ignored_from_untrusted_peer() -> None:
    request = _request("203.0.113.10", "198.51.100.20")

    result = resolve_client_ip(
        request,
        trusted_proxy_cidrs=["10.0.0.0/8"],
    )

    assert result == "203.0.113.10"


def test_rightmost_untrusted_forwarded_address_is_used() -> None:
    request = _request(
        "10.0.0.2",
        "192.0.2.99, 198.51.100.20",
    )

    result = resolve_client_ip(
        request,
        trusted_proxy_cidrs=["10.0.0.0/8"],
    )

    assert result == "198.51.100.20"
