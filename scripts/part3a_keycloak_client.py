"""Produce a minimal support-browser client update from its current representation."""

import argparse
import json
import sys
from urllib.parse import urlsplit


def update_client(client: dict, origin: str) -> dict:
    parts = urlsplit(origin)
    if (
        origin != f"{parts.scheme}://{parts.netloc}"
        or not parts.hostname
        or parts.username is not None
        or not (
            parts.scheme == "https" or (parts.scheme == "http" and parts.hostname == "127.0.0.1")
        )
    ):
        raise ValueError("Use the configured exact HTTPS origin or the development loopback.")
    if client.get("clientId") != "support-browser" or client.get("publicClient") is not True:
        raise ValueError("Expected the existing public support-browser client.")
    attrs = dict(client.get("attributes") or {})
    old_redirects = list(client.get("redirectUris") or [])
    post_logout = attrs.get("post.logout.redirect.uris", "")
    logout_paths = post_logout.split("##") if post_logout else []
    if "+" in logout_paths:
        logout_paths = [path for path in logout_paths if path != "+"] + old_redirects
    attrs["post.logout.redirect.uris"] = "##".join(
        dict.fromkeys([*logout_paths, f"{origin}/signed-out"])
    )
    return {
        "attributes": attrs,
        "redirectUris": list(dict.fromkeys([*old_redirects, f"{origin}/auth/callback"])),
        "webOrigins": list(dict.fromkeys([*(client.get("webOrigins") or []), origin])),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("origin")
    args = parser.parse_args()
    client = json.load(sys.stdin)
    json.dump(update_client(client, args.origin), sys.stdout)
    print()


if __name__ == "__main__":
    main()
