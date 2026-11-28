import os
import re
import shlex
import subprocess

import pytest


@pytest.fixture(scope="module")
def infra():
    project = os.environ.get("SUPPORT_M02_PROJECT")
    endpoint = os.environ.get("SUPPORT_M02_URL")
    if not project or not endpoint:
        pytest.skip("M2 requires a dedicated Compose project and its loopback URL")
    assert re.fullmatch(r"support-test-[a-f0-9]{8,24}", project)
    assert re.fullmatch(r"http://127\.0\.0\.1:[0-9]+", endpoint)
    compose = shlex.split(os.environ.get("SUPPORT_M02_COMPOSE", "docker compose"))

    def command(*args, source=None, variables=None):
        return subprocess.run(
            [*compose, "-p", project, *args],
            input=source,
            env=os.environ | (variables or {}),
            stdout=subprocess.PIPE,
            text=True,
            check=True,
            timeout=90,
        ).stdout

    return project, endpoint, command
