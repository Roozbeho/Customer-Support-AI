"""Run the real verification stack under a new synthetic Compose identity."""

import argparse
import json
import os
import re
import secrets
import shlex
import socket
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]


def edge_port():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


def configure(directory, project):
    environment = {
        "COMPOSE_PROJECT_NAME": project,
        "SUPPORT_TEST_PROJECT": project,
        "SUPPORT_REALM": project,
        "SUPPORT_BUCKET": project,
        "SUPPORT_VHOST": project,
        "SUPPORT_DB_NAME": project.replace("-", "_"),
        "SUPPORT_PROFILE": "test",
        "SUPPORT_EDGE_PORT": str(edge_port()),
        "SUPPORT_WORKER_TEST_FAULTS": "true",
    }
    for stage in (
        "POSTGRES_SECRET",
        "DB_SECRET",
        "MIGRATION_SECRET",
        "IDP_DB_SECRET",
        "FILER_DB_SECRET",
        "BROKER_SECRET",
        "PUBLISH_SECRET",
        "CONSUME_SECRET",
        "INGEST_SECRET",
        "BROWSER_PASSWORD",
        "STORAGE_ADMIN",
        "STORAGE_UPLOAD",
        "STORAGE_READ",
        "STORAGE_MAINT",
        "VOLUME_WRITE_KEY",
        "VOLUME_READ_KEY",
        "FILER_WRITE_KEY",
        "FILER_READ_KEY",
        "TEST_KEYCLOAK_ADMIN_SECRET",
    ):
        environment[f"SUPPORT_{stage}"] = secrets.token_hex(20)
    for name in ("UPLOAD", "READ", "MAINT"):
        file = directory / f"s3-{name.lower()}"
        file.write_text(environment[f"SUPPORT_STORAGE_{name}"] + "\n")
        file.chmod(0o444)
        environment[f"SUPPORT_STORAGE_{name}_FILE"] = str(file)
    realm = json.loads((ROOT / "deploy/support-realm.json").read_text())
    for index in (1, 2):
        name = f"synthetic-burst-{index}"
        realm["users"].append(
            {
                "id": str(uuid4()),
                "username": name,
                "email": f"{name}@example.invalid",
                "firstName": "Synthetic",
                "lastName": "Burst",
                "emailVerified": True,
                "enabled": True,
                "credentials": [
                    {"type": "password", "value": "${SUPPORT_BROWSER_PASSWORD}", "temporary": False}
                ],
            }
        )
    realm_file = directory / "realm.json"
    realm_file.write_text(json.dumps(realm))
    realm_file.chmod(0o444)
    override = directory / "compose.test.json"
    override.write_text(
        json.dumps(
            {
                "services": {
                    "keycloak": {
                        "environment": {
                            "KC_BOOTSTRAP_ADMIN_CLIENT_ID": "support-test-rotation",
                            "KC_BOOTSTRAP_ADMIN_CLIENT_SECRET": environment[
                                "SUPPORT_TEST_KEYCLOAK_ADMIN_SECRET"
                            ],
                        },
                        "volumes": [
                            f"{realm_file}:/opt/keycloak/data/import/{project}-realm.json:ro"
                        ],
                    }
                }
            }
        )
    )
    envfile = directory / "compose.env"
    envfile.touch(mode=0o600)
    envfile.write_text("".join(f"{key}={value}\n" for key, value in environment.items()))
    return environment, envfile, override


def coverage_setup(directory, compose):
    import coverage

    coverage_path = Path(coverage.__file__).resolve().parent
    result = directory / "coverage"
    result.mkdir(mode=0o777)
    result.chmod(0o777)  # The isolated container UID and the host both write data.
    startup = directory / "support_coverage.pth"
    startup.write_text(
        'import os, signal, sys; os.getenv("COVERAGE_PROCESS_START") and sys.argv[0] != "-c" '
        'and (cov := __import__("coverage").process_startup()) and '
        "signal.signal(signal.SIGUSR1, lambda *_args, current=cov: current.save())\n"
    )
    packages = "/app/.venv/lib/python3.12/site-packages"
    config = "/etc/support/coverage.ini"
    service = {
        "environment": {
            "COVERAGE_PROCESS_START": config,
            "COVERAGE_FILE": "/coverage/.coverage",
        },
        "volumes": [
            f"{coverage_path}:{packages}/coverage:ro",
            f"{startup}:{packages}/support_coverage.pth:ro",
            f"{ROOT / '.coveragerc'}:{config}:ro",
            f"{result}:/coverage",
        ],
    }
    override = directory / "compose.coverage.json"
    override.write_text(
        json.dumps(
            {
                "services": {
                    name: service
                    for name in (
                        "api",
                        "publisher",
                        "worker-audio",
                        "worker-text",
                        "worker-routing",
                        "maintenance",
                        "broker-init",
                        "migrate",
                    )
                }
            }
        )
    )
    compose.extend(["-f", str(override)])
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--compose", default="docker compose")
    parser.add_argument("--keep-running", action="store_true")
    parser.add_argument("--all", action="store_true", help="Run the full pytest suite after smoke.")
    parser.add_argument("--coverage", action="store_true", help="Measure the full live suite.")
    args = parser.parse_args()
    if args.coverage and args.keep_running:
        parser.error("Coverage requires shutting down the test services to write their data.")
    project = f"support-test-{secrets.token_hex(8)}"
    assert re.fullmatch(r"support-test-[0-9a-f]{16}", project)
    directory = ROOT / "artifacts" / project
    directory.mkdir(mode=0o700, parents=True)
    values, envfile, override = configure(directory, project)
    compose = shlex.split(args.compose) + [
        "--env-file",
        str(envfile),
        "-f",
        str(ROOT / "compose.yaml"),
        "-f",
        str(override),
        "-p",
        project,
    ]
    coverage_directory = coverage_setup(directory, compose) if args.coverage else None
    url = f"http://127.0.0.1:{values['SUPPORT_EDGE_PORT']}"
    env = (
        os.environ
        | values
        | {
            "SUPPORT_M02_PROJECT": project,
            "SUPPORT_M02_URL": url,
            "SUPPORT_M02_COMPOSE": shlex.join(compose),
            "SUPPORT_M02_ALLOW_FAULTS": "1",
            "SUPPORT_M08_WORKERS": "1",
            "SUPPORT_M13_CLEAN": "1",
            "EDGE_URL": url,
            "COMPOSE": shlex.join(compose),
        }
    )
    # The calling Make invocation may specify its own Compose runner.
    for flag in ("MAKEFLAGS", "MAKEOVERRIDES", "MFLAGS"):
        env.pop(flag, None)
    print(
        f"Isolated project {project} at {url}. Evidence in {directory.relative_to(ROOT)}.",
        flush=True,
    )

    def run(*command):
        if command[0] == "make":
            command = (*command, f"COMPOSE={shlex.join(compose)}")
        subprocess.run(command, cwd=ROOT, env=env, check=True)

    if coverage_directory is not None:
        env["COVERAGE_FILE"] = str(coverage_directory / ".coverage")
    status = 0
    try:
        run("make", "build", "up", "STACK=infra")
        run("make", "migrate", "seed")
        options = "--tb=short -x --require-no-skips"
        run("make", "health", "smoke-test", f"PYTEST_ARGS={options}")
        if coverage_directory is not None:
            run(
                sys.executable,
                "-m",
                "coverage",
                "run",
                "-m",
                "pytest",
                "--tb=short",
                "-s",
                "--require-no-skips",
            )
        elif args.all:
            run("make", "test", f"PYTEST_ARGS={options} -s")
        else:
            run("make", "test-resilience", "test-e2e", f"PYTEST_ARGS={options} -s")
    except subprocess.CalledProcessError as failure:
        status = failure.returncode or 1
    finally:
        if coverage_directory is not None:
            checkpoint = subprocess.run(
                compose + ["exec", "-T", "api", "sh", "-c", "kill -USR1 1"],
                cwd=ROOT,
                env=env,
                check=False,
            )
            status = status or checkpoint.returncode
        with (directory / "services.log").open("w") as log:
            subprocess.run(
                compose + ["logs", "--tail=250"],
                cwd=ROOT,
                env=env,
                stdout=log,
                stderr=subprocess.STDOUT,
                check=False,
            )
        if not args.keep_running:
            subprocess.run(
                compose + ["--profile", "pipeline", "--profile", "migration", "down"],
                cwd=ROOT,
                env=env,
                check=False,
            )
    if coverage_directory is not None:
        report = directory / "coverage.json"
        try:
            run(sys.executable, "-m", "coverage", "combine", "--keep", str(coverage_directory))
            run(sys.executable, "-m", "coverage", "report", "-m")
            run(sys.executable, "-m", "coverage", "json", "-o", str(report))
            run(sys.executable, str(ROOT / "scripts/coverage_gate.py"), str(report))
        except subprocess.CalledProcessError as failure:
            status = status or failure.returncode or 1
    return status


if __name__ == "__main__":
    sys.exit(main())
