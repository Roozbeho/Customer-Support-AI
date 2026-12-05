"""Run the real verification stack under a new synthetic Compose identity."""

import argparse
import json
import os
import re
import secrets
import shlex
import socket
import stat
import subprocess
import sys
from hashlib import file_digest, sha256
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from time import monotonic, sleep
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]


RUNTIME = "support-ai-ffmpeg-deps:7.1.5-deb13-linux-amd64"
RUNTIME_ID = "sha256:865956c42064facbb53ad4950198edea27d0886d49a566a3e30ff35b2f1c8659"
LOCK_DIGEST = "1b257b0e0d4d0c3945a470675d87731ffd74b0ebce4d0d119c6a3d0c1f0a1da3"
CACHE_DIGEST = "67deebaa7493390500694468d2e7324c58616d2914b56e648d28eaf19e1727f2"


def cache_fingerprint(cache):
    digest = sha256()
    for path in sorted(cache.rglob("*")):
        name = path.relative_to(cache).as_posix()
        if path.is_symlink():
            target = path.resolve(strict=True)
            if not target.is_relative_to(cache.resolve()):
                raise ValueError(f"Cache link escapes the verified input: {name}")
            value = "link:" + str(path.readlink())
        elif path.is_file():
            with path.open("rb") as source:
                value = file_digest(source, "sha256").hexdigest()
        else:
            continue
        digest.update(f"{name}\0{value}\0".encode())
    return digest.hexdigest()


def verify_offline_inputs(root, cache):
    try:
        with (root / "uv.lock").open("rb") as lock:
            locked = file_digest(lock, "sha256").hexdigest()
        if locked != LOCK_DIGEST:
            raise ValueError("the dependency lock changed")
        if not cache.is_dir() or cache_fingerprint(cache) != CACHE_DIGEST:
            raise ValueError("the reviewed Python cache is absent or altered")
        runtime = subprocess.check_output(
            [
                "docker",
                "image",
                "inspect",
                "--format",
                "{{.Id}} {{.Os}}/{{.Architecture}}",
                RUNTIME,
            ],
            text=True,
            timeout=10,
        ).strip()
        if runtime != f"{RUNTIME_ID} linux/amd64":
            raise ValueError("the local FFmpeg dependency image has a different identity")
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        raise RuntimeError(f"Offline build input preflight failed: {error}") from error
    return {"ffmpeg_image": RUNTIME_ID, "uv_cache": CACHE_DIGEST, "uv_lock": LOCK_DIGEST}


def edge_port():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


def configure(directory, project, *, frontend=False):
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
    if frontend:
        realm["accessTokenLifespan"] = 35
    names = [f"synthetic-burst-{index}" for index in (1, 2)]
    if frontend:
        names.extend(
            f"synthetic-ui-{role}"
            for role in ("lead", "agent", "support", "outsider", "auditor", "disabled")
        )
    for name in names:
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


def offline_build(directory, compose, runtime_image):
    build = {"network": "none"}
    if runtime_image is not None:
        if not re.fullmatch(r"support-ai-support-test-[a-f0-9]{12,16}:local", runtime_image):
            raise ValueError("The offline base must be a cached isolated support image.")
        subprocess.run(
            ["docker", "image", "inspect", "--format", "{{.Id}}", runtime_image],
            check=True,
        )
        build["dockerfile_inline"] = (
            f"FROM {runtime_image}\n"
            "COPY src/support_ai/ /app/.venv/lib/python3.12/site-packages/support_ai/\n"
            "COPY alembic.ini /app/alembic.ini\n"
            "COPY migrations/ /app/migrations/\n"
        )
    override = directory / "compose.offline.json"
    override.write_text(json.dumps({"services": {"api": {"build": build}}}))
    compose.extend(["-f", str(override)])


def approved_fixture(audio):
    from support_ai.gapgpt_state import APPROVED_SYNTHETIC_SHA256
    from support_ai.media import inspect_audio

    audio = audio.resolve(strict=True)
    with audio.open("rb") as source:
        digest = file_digest(source, "sha256").hexdigest()
        if digest != APPROVED_SYNTHETIC_SHA256:
            raise ValueError(
                "The recording does not match the independently approved synthetic digest."
            )
        source.seek(0)
        media = inspect_audio(source, audio.name, "audio/wav", 15)
        if media.duration_ms < 5000:
            raise ValueError("The approved synthetic recording must be 5–15 seconds.")
    return audio, digest


def live_configuration(audio, key, project, env, compose):
    audio, digest = approved_fixture(audio)
    state = Path.home() / ".local" / "state" / "support-ai"
    state.mkdir(mode=0o700, parents=True, exist_ok=True)
    if state.is_symlink() or stat.S_IMODE(state.stat().st_mode) != 0o700:
        raise ValueError("The persistent GapGPT state directory must have mode 0700.")
    key_stat = key.lstat()
    if (
        not stat.S_ISREG(key_stat.st_mode)
        or key_stat.st_uid != os.getuid()
        or key_stat.st_gid != os.getgid()
        or stat.S_IMODE(key_stat.st_mode) != 0o640
    ):
        raise ValueError(
            "The replacement key must be a regular file with mode 0640 and your primary group."
        )
    ledger = state / "gapgpt-live-ledger.jsonl"
    try:
        fd = os.open(ledger, os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_WRONLY, 0o660)
    except FileExistsError:
        pass
    else:
        try:
            os.fchmod(fd, 0o660)
            os.fsync(fd)
        finally:
            os.close(fd)
        parent = os.open(state, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(parent)
        finally:
            os.close(parent)
    ledger_stat = ledger.lstat()
    if (
        not stat.S_ISREG(ledger_stat.st_mode)
        or ledger_stat.st_uid != os.getuid()
        or ledger_stat.st_gid != os.getgid()
        or stat.S_IMODE(ledger_stat.st_mode) != 0o660
    ):
        raise ValueError("The persistent GapGPT ledger must be a regular file with mode 0660.")
    from support_ai.gapgpt_state import MAX_LIVE_ATTEMPTS, Ledger

    with Ledger(ledger)._open() as journal:
        attempts, _ = Ledger._entries(journal)
    if len(attempts) >= MAX_LIVE_ATTEMPTS:
        raise ValueError("The persistent GapGPT synthetic verification budget is exhausted.")
    runtime = Path("/run/user") / str(os.getuid()) / "support-ai" / project
    env.pop("GAPGPT_API_KEY", None)
    env.update(
        {
            "SUPPORT_WORKER_TEST_FAULTS": "false",
            "SUPPORT_M02_ALLOW_FAULTS": "0",
            "SUPPORT_ML_SOCKET_DIR": str(runtime / "socket"),
            "SUPPORT_ML_WORKER_GID": str(os.getgid()),
            "SUPPORT_GAPGPT_FIXTURE_SHA256": digest,
            "SUPPORT_GAPGPT_KEY_FILE": str(key),
            "SUPPORT_GAPGPT_LEDGER_FILE": str(ledger),
            "SUPPORT_LIVE_AI_FIXTURE": str(audio),
        }
    )
    compose.extend(
        ["-f", str(ROOT / "compose.local-ml.yaml"), "-f", str(ROOT / "compose.gapgpt-live.yaml")]
    )
    env["SUPPORT_M02_COMPOSE"] = shlex.join(compose)
    env["COMPOSE"] = shlex.join(compose)
    return runtime


def check_runner(process, runtime):
    deadline = monotonic() + 80
    socket_path = runtime / "socket" / "runner.sock"
    while monotonic() < deadline and process.poll() is None:
        if socket_path.exists() and stat.S_IMODE(socket_path.stat().st_mode) == 0o660:
            return
        sleep(0.25)
    raise RuntimeError("Host ML runner did not become ready. See runner.log.")


def preflight_acquisitions(compose, env, project, *, offline, cached_runtime):
    images = subprocess.check_output(
        [*compose, "--profile", "pipeline", "--profile", "migration", "config", "--images"],
        cwd=ROOT,
        env=env,
        text=True,
        timeout=20,
    ).splitlines()
    build_image = f"support-ai-{project}:local"
    required = {image for image in images if image != build_image}
    if not cached_runtime:
        registry = env.get("SUPPORT_LIBRARY_REGISTRY", "docker.io/library")
        required.update(
            {
                f"{registry}/python:3.12.16-slim-trixie@sha256:191083cdf6c7bda8c76158983163ead5d5cf7b77cf3033e805bb0f5296f51b4b",
                "ghcr.io/astral-sh/uv:0.13.10@sha256:a3ea1357342c1a4bf9a0c53a3deb1b55379aefa037338d8113d5771efa01774f",
            }
        )
    for image in sorted(required):
        inspected = subprocess.run(
            ["docker", "image", "inspect", image],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=10,
            check=False,
        )
        if inspected.returncode:
            raise RuntimeError(f"Acquisition checkpoint: image is missing locally: {image}")
    if not offline:
        cache = subprocess.check_output(
            ["docker", "buildx", "du", "--filter", "description~=snapshot.debian.org.*apt-get"],
            text=True,
            timeout=20,
        )
        if not any(
            len(line.split()) >= 4 and line.split()[1] in {"true", "false"}
            for line in cache.splitlines()
        ):
            raise RuntimeError("Acquisition checkpoint: the pinned apt build layer is not cached.")
    print(
        "Acquisition preflight: required images are local; no image transfers expected.", flush=True
    )


def write_candidate_fingerprint(directory, fixture, *, frontend=False):
    roots = ("src", "tests", "scripts", "deploy", "migrations")
    files = [
        path
        for base in roots
        for path in (ROOT / base).rglob("*")
        if path.is_file()
        and "__pycache__" not in path.parts
        and path.suffix != ".pyc"
        and not path.is_relative_to(ROOT / "deploy" / "secrets")
    ]
    files.extend(
        ROOT / name
        for name in (
            "Dockerfile",
            ".dockerignore",
            "alembic.ini",
            "Makefile",
            ".github/workflows/verify.yml",
            "pyproject.toml",
            "uv.lock",
            ".coveragerc",
            "compose.yaml",
            "compose.local-ml.yaml",
            "compose.gapgpt-live.yaml",
        )
    )
    if frontend:
        files.extend(
            ROOT / name
            for name in ("compose.frontend.yaml", ".github/workflows/part3a-frontend.yml")
        )
        for folder in ("src", "e2e", "dist", "scripts"):
            files.extend(path for path in (ROOT / "frontend" / folder).rglob("*") if path.is_file())
        files.extend(path for path in (ROOT / "frontend").iterdir() if path.is_file())
    hashes = {}
    for path in sorted(files):
        with path.open("rb") as source:
            hashes[str(path.relative_to(ROOT))] = file_digest(source, "sha256").hexdigest()
    packages = {}
    for package in ("torch", "transformers", "bitsandbytes", "accelerate", "httpx", "coverage"):
        try:
            packages[package] = version(package)
        except PackageNotFoundError:
            packages[package] = None
    if fixture is not None:
        with fixture.open("rb") as source:
            hashes["approved_synthetic_fixture"] = file_digest(source, "sha256").hexdigest()
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    (directory / "candidate.json").write_text(
        json.dumps(
            {"head": head, "files": hashes, "python": sys.version, "packages": packages},
            indent=2,
            sort_keys=True,
        )
        + "\n"
    )


def write_runtime_fingerprint(directory, compose, env, frontend):
    images = subprocess.check_output(
        [*compose, "--profile", "pipeline", "--profile", "migration", "config", "--images"],
        cwd=ROOT,
        env=env,
        text=True,
        timeout=20,
    ).splitlines()
    runtime = {
        "compose": subprocess.check_output([*compose, "version", "--short"], text=True).strip(),
        "images": {
            image: subprocess.check_output(
                [
                    "docker",
                    "image",
                    "inspect",
                    "--format",
                    "{{.Id}} {{.Os}}/{{.Architecture}}",
                    image,
                ],
                text=True,
                timeout=10,
            ).strip()
            for image in sorted(set(images))
        },
    }
    if frontend:
        chromium = env.get("SUPPORT_CHROMIUM_PATH") or str(
            Path.home() / ".cache/ms-playwright/chromium-1234/chrome-linux64/chrome"
        )
        runtime["browser"] = {
            "chromium": subprocess.check_output([chromium, "--version"], text=True).strip(),
            "node": subprocess.check_output(["node", "--version"], text=True).strip(),
            "npm": subprocess.check_output(["npm", "--version"], text=True).strip(),
        }
    (directory / "runtime.json").write_text(json.dumps(runtime, indent=2, sort_keys=True) + "\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--compose", default="docker compose")
    parser.add_argument("--keep-running", action="store_true")
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument(
        "--all", action="store_true", help="Run the full pytest suite after smoke."
    )
    selection.add_argument("--coverage", action="store_true", help="Measure the full live suite.")
    selection.add_argument(
        "--focus", action="append", help="Run the specified pytest node after smoke."
    )
    selection.add_argument(
        "--live-ai", action="store_true", help="Opt in to the isolated paid synthetic check."
    )
    selection.add_argument(
        "--frontend-e2e",
        action="store_true",
        help="Verify the built SPA against isolated services.",
    )
    parser.add_argument(
        "--live-ai-browser",
        action="store_true",
        help="Upload through the SPA in the isolated paid synthetic check.",
    )
    parser.add_argument(
        "--offline-build", action="store_true", help="Disable networking for image build steps."
    )
    parser.add_argument(
        "--allow-infrastructure-acquisition",
        action="store_true",
        help="Allow the existing pinned CPU-only infrastructure build on a cold CI runner.",
    )
    parser.add_argument(
        "--cached-runtime-image", help="Reuse a local runtime for focused or live checks."
    )
    parser.add_argument("--audio", type=Path)
    parser.add_argument("--gapgpt-key-file", type=Path)
    parser.add_argument("--hub", type=Path, default=Path.home() / ".cache/huggingface/hub")
    args = parser.parse_args()
    if args.live_ai_browser and not args.live_ai:
        parser.error("--live-ai-browser requires --live-ai.")
    browser = args.frontend_e2e or args.live_ai_browser
    if args.coverage and args.keep_running:
        parser.error("Coverage requires shutting down the test services to write their data.")
    if args.live_ai and (not args.audio or not args.gapgpt_key_file or args.keep_running):
        parser.error(
            "--live-ai requires a synthetic --audio and --gapgpt-key-file and tears down the stack."
        )
    if args.cached_runtime_image and (
        not args.offline_build or not (args.focus or args.live_ai or args.frontend_e2e)
    ):
        parser.error("--cached-runtime-image requires --offline-build and a focused gate.")
    if args.allow_infrastructure_acquisition and (args.live_ai or args.offline_build):
        parser.error("--allow-infrastructure-acquisition requires a non-paid, non-offline run.")
    if args.frontend_e2e and args.allow_infrastructure_acquisition:
        parser.error("The frontend browser gate requires preprovisioned dependencies.")
    if browser and any(
        not (ROOT / name).is_file()
        for name in ("frontend/dist/index.html", "frontend/node_modules/.bin/playwright")
    ):
        parser.error("The frontend browser gate requires the locked install and a local SPA build.")
    project = f"support-test-{secrets.token_hex(8)}"
    assert re.fullmatch(r"support-test-[0-9a-f]{16}", project)
    directory = ROOT / "artifacts" / project
    directory.mkdir(mode=0o700, parents=True)
    values, envfile, override = configure(directory, project, frontend=browser)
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
    if browser:
        compose.extend(["-f", str(ROOT / "compose.frontend.yaml")])
    if args.offline_build:
        offline_build(directory, compose, args.cached_runtime_image)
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
    if browser:
        env["SUPPORT_FRONTEND_ARTIFACTS"] = str(directory / "browser")
    if args.live_ai_browser:
        env["SUPPORT_LIVE_AI_BROWSER_RESULT"] = str(directory / "live-browser-result.json")
    runtime = None
    if args.live_ai:
        try:
            runtime = live_configuration(
                args.audio, args.gapgpt_key_file.resolve(), project, env, compose
            )
        except (OSError, ValueError) as error:
            parser.error(str(error))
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
    runner = None
    try:
        if not args.allow_infrastructure_acquisition:
            preflight_acquisitions(
                compose,
                env,
                project,
                offline=args.offline_build,
                cached_runtime=args.cached_runtime_image,
            )
        canonical = args.offline_build and not args.cached_runtime_image
        if canonical:
            cache = Path(
                env.get(
                    "SUPPORT_OFFLINE_UV_CACHE",
                    str(ROOT / "artifacts/part3a/independent-uv-runtime.cCYQR9"),
                )
            ).resolve()
            inputs = verify_offline_inputs(ROOT, cache)
            (directory / "offline-inputs.json").write_text(json.dumps(inputs, indent=2))
        write_candidate_fingerprint(
            directory, args.audio if args.live_ai else None, frontend=browser
        )
        if runtime is not None:
            with (directory / "runner.log").open("w") as log:
                runner = subprocess.Popen(
                    [
                        str(ROOT / "scripts/local_ml_runner.sh"),
                        "--hub",
                        str(args.hub),
                        "--project-dir",
                        str(runtime),
                    ],
                    cwd=ROOT,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                )
            check_runner(runner, runtime)
        if canonical:
            registry = env.get("SUPPORT_LIBRARY_REGISTRY", "docker.io/library")
            base = (
                f"{registry}/python:3.12.16-slim-trixie@"
                "sha256:191083cdf6c7bda8c76158983163ead5d5cf7b77cf3033e805bb0f5296f51b4b"
            )
            run(
                "docker",
                "buildx",
                "build",
                "--load",
                "--pull=false",
                "--network",
                "none",
                "--target",
                "offline",
                "--build-context",
                f"part3a_uv_cache={cache}",
                "--build-arg",
                f"PYTHON_IMAGE={base}",
                "--build-arg",
                f"OFFLINE_RUNTIME_IMAGE={RUNTIME}",
                "-t",
                f"support-ai-{project}:local",
                ".",
            )
            run("make", "up", "STACK=infra")
        else:
            run("make", "build", "up", "STACK=infra")
        if canonical:
            write_runtime_fingerprint(directory, compose, env, browser)
        run("make", "migrate")
        if args.live_ai:
            # Seed synthetic identities in a one-off container. The serving API
            # and workers retain the real provider binding from the live overlay.
            run(
                *compose,
                "run",
                "--rm",
                "--no-deps",
                "-e",
                "SUPPORT_AI_MOCK_PROVIDERS=true",
                "api",
                "python",
                "-m",
                "support_ai.seed",
            )
        else:
            run("make", "seed")
        options = "--tb=short -x --require-no-skips"
        run("make", "health")
        if not args.live_ai:
            run("make", "smoke-test", f"PYTEST_ARGS={options}")
        if args.frontend_e2e:
            run("make", "up", "STACK=pipeline")
            run(
                sys.executable,
                "-m",
                "pytest",
                "--tb=short",
                "-x",
                "--require-no-skips",
                "tests/integration/frontend_seed.py",
            )
            run("npm", "--prefix", "frontend", "run", "test:e2e")
        elif args.live_ai or args.focus:
            if args.live_ai_browser:
                run("make", "up", "STACK=pipeline")
                run("npm", "--prefix", "frontend", "run", "test:e2e", "--", "live-summary.spec.ts")
            nodes = ["tests/integration/live_ai_check.py"] if args.live_ai else args.focus
            run(sys.executable, "-m", "pytest", "--tb=short", "-x", "--require-no-skips", *nodes)
        elif coverage_directory is not None:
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
    except RuntimeError as failure:
        print(str(failure), file=sys.stderr)
        status = 1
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
        if runner is not None:
            if runner.poll() is None:
                runner.terminate()
            runner.wait(timeout=15)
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
