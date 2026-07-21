from ipaddress import ip_address, ip_network

from fastapi import Request


def resolve_client_ip(
    request: Request,
    *,
    trusted_proxy_cidrs: list[str],
) -> str:
    peer = request.client.host if request.client else "unknown"
    try:
        peer_address = ip_address(peer)
    except ValueError:
        return peer

    trusted_networks = [
        ip_network(cidr, strict=False)
        for cidr in trusted_proxy_cidrs
    ]
    if not any(peer_address in network for network in trusted_networks):
        return peer

    forwarded_addresses = []
    for value in request.headers.get("x-forwarded-for", "").split(","):
        try:
            forwarded_addresses.append(ip_address(value.strip()))
        except ValueError:
            continue

    if not forwarded_addresses:
        return peer

    for candidate in reversed(forwarded_addresses):
        if not any(candidate in network for network in trusted_networks):
            return str(candidate)
    return str(forwarded_addresses[0])
