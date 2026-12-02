import json
from pathlib import Path
from subprocess import check_output
from sys import executable

ROOT = Path(__file__).resolve().parents[2]


def test_imported_realm_patch_preserves_existing_redirects_and_is_idempotent():
    origin = "http://127.0.0.1:18080"
    client = {
        "clientId": "support-browser",
        "publicClient": True,
        "redirectUris": [f"{origin}/docs/oauth2-redirect", "https://oauth.pstmn.io/v1/callback"],
        "attributes": {"pkce.code.challenge.method": "S256", "post.logout.redirect.uris": "+"},
    }

    def apply(state):
        return json.loads(
            check_output(
                [executable, str(ROOT / "scripts/part3a_keycloak_client.py"), origin],
                input=json.dumps(state),
                text=True,
            )
        )

    patch = apply(client)
    assert patch == apply({**client, **patch})
    assert patch["webOrigins"] == [origin]
    assert patch["redirectUris"] == [*client["redirectUris"], f"{origin}/auth/callback"]
    assert patch["attributes"]["pkce.code.challenge.method"] == "S256"
    assert patch["attributes"]["post.logout.redirect.uris"].split("##") == [
        *client["redirectUris"],
        f"{origin}/signed-out",
    ]
