import asyncio
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

import httpx
import pytest

from support_ai.gapgpt import (
    MAX_RESPONSE_BYTES,
    MODEL,
    URL,
    Client,
    GatewayError,
    combine_windows,
    windows,
)
from support_ai.gapgpt_state import APPROVED_SYNTHETIC_SHA256, Ledger, LiveGate
from support_ai.providers import Provenance, Segment, Transcript

pytestmark = pytest.mark.unit
QUOTE = "سفارش من هنوز نرسیده."


def original():
    segment = Segment(
        id=uuid4(),
        start_ms=0,
        end_ms=1000,
        role="unknown",
        text=f"تلفن ۰۹۱۲۳۴۵۶۷۸۹ است. {QUOTE}",
    )
    return Transcript(
        id=uuid4(),
        call_id=uuid4(),
        run_id=uuid4(),
        audio_id=uuid4(),
        duration_ms=1000,
        full_text=segment.text,
        segments=(segment,),
        provenance=Provenance(
            provider="taraneh", model="taraneh", model_version="pinned", synthetic=False
        ),
    )


def content():
    return {
        "highlights": [{"id": "s0", "quote": QUOTE}],
        "complaints": [
            {
                "evidence": [{"id": "s0", "quote": QUOTE}],
                "title": "سفارش من",
                "summary": QUOTE,
                "requested_action": None,
                "status": "unresolved",
                "uncertain": False,
            }
        ],
        "uncertain": False,
    }


def completed(body, **overrides):
    return httpx.Response(
        200,
        json={
            "model": MODEL,
            "choices": [
                {
                    "finish_reason": "stop",
                    "message": {"content": body, "reasoning": "private intermediate"},
                }
            ],
            "usage": {"prompt_tokens": 400, "completion_tokens": 90},
            **overrides,
        },
    )


@pytest.mark.asyncio
async def test_full_transcript_windows_preserve_payload_and_original_evidence():
    transcript = original()
    quote_at_end = "پاسخ نهایی هنوز نرسیده."
    source_text = transcript.full_text + "آ" * 10_000 + quote_at_end
    segment = transcript.segments[0].model_copy(update={"text": source_text})
    transcript = transcript.model_copy(update={"full_text": source_text, "segments": (segment,)})
    sent = []

    async def send(request):
        parts = json.loads(json.loads(request.content)["messages"][1]["content"])
        sent.extend(part["text"] for part in parts)
        return completed(
            json.dumps(
                {
                    "highlights": [
                        {"id": part["id"], "quote": quote}
                        for part in parts
                        for quote in (QUOTE, quote_at_end)
                        if quote in part["text"]
                    ],
                    "complaints": [],
                    "uncertain": False,
                }
            )
        )

    client = Client("test-key", transport=httpx.MockTransport(send))
    try:
        batches = windows(transcript, full_transcript=True)
        assert len(batches) == 2
        results = [
            await client.generate(transcript, sources, time.monotonic() + 3, lambda: False)
            for sources in batches
        ]
    finally:
        await client.close()
    assert "".join(sent) == source_text
    combined = combine_windows(transcript, results)
    assert combined.window_count == 2
    assert combined.summary.valid_for(transcript, combined.extraction)
    assert [item.text for item in combined.summary.highlights] == [QUOTE, quote_at_end]
    assert combined.summary.highlights[-1].evidence.start == source_text.index(quote_at_end)


@pytest.mark.asyncio
@pytest.mark.parametrize("inline", [False, True])
async def test_single_call_projects_extraction_summary_and_original_offsets(inline):
    transcript = original()
    observed = []

    async def send(request):
        observed.append(request)
        data = json.loads(request.content)
        assert str(request.url) == URL
        assert data["model"] == MODEL and data["max_tokens"] == 8192
        assert set(data) == {"model", "messages", "max_tokens"}
        assert request.headers["Authorization"] == "Bearer synthetic-test-key"
        transcript_payload = json.loads(data["messages"][1]["content"])
        assert transcript_payload[0]["id"] == "s0"
        assert "۰۹۱۲۳۴۵۶۷۸۹" not in transcript_payload[0]["text"]
        final = json.dumps(content())
        if inline:
            final = "<think>" + "private intermediate " * 1000 + "</think>\n" + final
        return completed(final)

    client = Client("synthetic-test-key", transport=httpx.MockTransport(send))
    try:
        result = await client.generate(
            transcript, windows(transcript)[0], time.monotonic() + 3, lambda: False
        )
    finally:
        await client.close()
    assert len(observed) == 1
    assert result.disposition == "complete"
    assert result.summary.valid_for(transcript, result.extraction)
    assert result.summary.items[0].text == QUOTE
    assert result.summary.highlights[0].text == QUOTE
    assert result.input_tokens == 400
    assert result.response_diagnostics is not None
    assert result.response_diagnostics.finish_reason == "stop"
    assert result.response_diagnostics.separate_reasoning_present
    assert result.response_diagnostics.inline_reasoning_present == inline
    assert "private intermediate" not in result.model_dump_json()
    [evidence] = result.extraction.items[0].evidence
    assert transcript.full_text[evidence.start : evidence.end] == QUOTE


@pytest.mark.asyncio
@pytest.mark.parametrize("legacy", [False, True])
async def test_spoken_call_without_complaints_keeps_versioned_highlights(legacy):
    from support_ai.gapgpt import LEGACY_PROMPT_VERSION, PROMPT_VERSION

    transcript = original()
    payload = content()
    payload["complaints"] = []
    version = LEGACY_PROMPT_VERSION if legacy else PROMPT_VERSION
    if legacy:
        del payload["highlights"]

    async def send(request):
        assert ("highlights" in json.loads(request.content)["messages"][0]["content"]) != legacy
        return completed(json.dumps(payload))

    client = Client("synthetic-test-key", transport=httpx.MockTransport(send))
    try:
        result = await client.generate(
            transcript,
            windows(transcript, version)[0],
            time.monotonic() + 3,
            lambda: False,
            version,
        )
    finally:
        await client.close()
    assert not result.extraction.items and not result.summary.items
    assert result.summary.valid_for(transcript, result.extraction)
    assert result.summary.provenance.prompt_version == version
    assert [item.text for item in result.summary.highlights] == ([] if legacy else [QUOTE])


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("fault", "expected", "retryable"),
    [
        ("key", "gapgpt_authentication", False),
        ("model", "gapgpt_wrong_model", False),
        ("rate", "gapgpt_rate_limit", True),
        ("unknown", "gapgpt_invalid_evidence", False),
        ("invented", "gapgpt_ungrounded_prose", False),
        ("invented_highlight", "gapgpt_invalid_evidence", False),
        ("missing_highlights", "gapgpt_invalid_schema", False),
        ("duplicate", "gapgpt_invalid_response", False),
        ("bad_json", "gapgpt_invalid_response", False),
        ("bad_schema", "gapgpt_invalid_schema", False),
        ("reasoning_only", "gapgpt_missing_final_content", False),
        ("oversized", "gapgpt_response_bound", False),
        ("deadline", "gapgpt_timeout", True),
        ("truncated", "gapgpt_completion_length", False),
        ("filtered", "gapgpt_completion_filtered", False),
        ("unknown_finish_reason", "gapgpt_incomplete", False),
    ],
)
async def test_wrong_or_unbounded_completion_is_rejected_without_retry(fault, expected, retryable):
    sent = 0

    async def send(_):
        nonlocal sent
        sent += 1
        data = content()
        if fault == "key":
            return httpx.Response(401, content=b"secret reflected by upstream")
        if fault == "rate":
            return httpx.Response(429, headers={"retry-after": "3"})
        if fault == "model":
            return completed(json.dumps(data), model="other")
        if fault == "unknown":
            data["complaints"][0]["evidence"][0]["id"] = "s99"
        if fault == "invented":
            data["complaints"][0]["summary"] = "مبلغ دو میلیون تومان بود."
        if fault == "invented_highlight":
            data["highlights"][0]["quote"] = "مبلغ دو میلیون تومان بود."
        if fault == "missing_highlights":
            del data["highlights"]
        if fault == "duplicate":
            return completed('{"uncertain":true,"uncertain":false,"complaints":[]}')
        if fault == "bad_json":
            return completed('{"complaints":')
        if fault == "bad_schema":
            data["complaints"][0]["reflected-secret-field"] = "private value"
        if fault == "reasoning_only":
            return completed(
                None,
                choices=[
                    {
                        "finish_reason": "stop",
                        "message": {"content": None, "reasoning_content": "private reasoning"},
                    }
                ],
            )
        if fault == "oversized":
            return httpx.Response(200, content=b"z" * (MAX_RESPONSE_BYTES + 1))
        if fault == "deadline":
            await asyncio.sleep(5)
        if fault in {"truncated", "filtered", "unknown_finish_reason"}:
            reason = {
                "truncated": "length",
                "filtered": "content_filter",
                "unknown_finish_reason": "unexpected provider reason",
            }[fault]
            return completed(
                "",
                choices=[{"finish_reason": reason, "message": {"content": ""}}],
                usage={
                    "completion_tokens": 8192,
                    "completion_tokens_details": {"reasoning_tokens": 8000},
                },
            )
        return completed(json.dumps(data))

    transcript = original()
    client = Client("synthetic-test-key", transport=httpx.MockTransport(send))
    try:
        timeout = 0.1 if fault == "deadline" else 3
        with pytest.raises(GatewayError, match=expected) as error:
            await client.generate(
                transcript, windows(transcript)[0], time.monotonic() + timeout, lambda: False
            )
    finally:
        await client.close()
    assert sent == 1
    assert error.value.retryable == retryable
    diagnostics = error.value.diagnostics
    assert diagnostics is not None
    if fault == "truncated":
        assert (diagnostics.http_status, diagnostics.finish_reason) == (200, "length")
        assert (diagnostics.output_tokens, diagnostics.reasoning_tokens) == (8192, 8000)
    if fault == "bad_json":
        assert diagnostics.failure_phase == "content_json"
        assert diagnostics.json_error_offset is not None
    if fault == "bad_schema":
        assert diagnostics.failure_phase == "schema"
        assert diagnostics.validation_error_types == ("extra_forbidden",)
    if fault == "reasoning_only":
        assert diagnostics.separate_reasoning_present
        assert diagnostics.final_content_present is False
    serialized = diagnostics.model_dump_json()
    assert all(
        value not in serialized
        for value in (
            "private value",
            "reflected-secret-field",
            "unexpected provider reason",
            "private reasoning",
        )
    )
    assert "secret reflected" not in str(error.value)


def test_global_budget_survives_new_instances_and_races(tmp_path):
    file = tmp_path / "ledger"
    file.touch(mode=0o600)

    def reserve(index):
        try:
            return Ledger(file).reserve(f"test-{index}")
        except GatewayError as error:
            assert error.code == "gapgpt_live_budget_exhausted"
            return None

    with ThreadPoolExecutor(max_workers=4) as pool:
        reserved = list(pool.map(reserve, range(30)))
    assert sorted(item for item in reserved if item is not None) == list(range(1, 24))
    assert len(file.read_text().splitlines()) == 23
    Ledger(file).settle(1, "failed", code="gapgpt_timeout")
    with pytest.raises(GatewayError, match="exhausted"):
        Ledger(file).reserve("new-stack")


def test_corrupt_or_nonprivate_ledger_and_unapproved_export_fail_closed(tmp_path):
    file = tmp_path / "ledger"
    file.write_text('{"incomplete":')
    file.chmod(0o600)
    with pytest.raises(GatewayError, match="corrupt"):
        Ledger(file).reserve("test")
    file.chmod(0o644)
    with pytest.raises(GatewayError, match="unsafe"):
        Ledger(file).reserve("test")
    assert LiveGate(True, True, APPROVED_SYNTHETIC_SHA256).allows(APPROVED_SYNTHETIC_SHA256)
    for gate in (
        LiveGate(True, True, "other"),
        LiveGate(True, True, "synthetic"),
        LiveGate(True, False, APPROVED_SYNTHETIC_SHA256),
        LiveGate(False, True, APPROVED_SYNTHETIC_SHA256),
    ):
        assert not gate.allows("synthetic")
        assert not gate.allows(APPROVED_SYNTHETIC_SHA256)


@pytest.mark.asyncio
async def test_proxy_rejects_unapproved_hosts_and_only_dials_fixed_tls_port():
    from runpy import run_path

    proxy_class = run_path(str(Path(__file__).parents[2] / "deploy/gapgpt_proxy.py"))["Proxy"]
    targets = []

    async def connect(host, port):
        targets.append((host, port))
        raise OSError("test upstream offline")

    server = await asyncio.start_server(proxy_class(connect).handle, "127.0.0.1", 0)
    address = server.sockets[0].getsockname()
    try:
        for target, status in (
            ("api.gapgpt.ir:444", b"403"),
            ("evil.test:443", b"403"),
            ("api.gapgpt.ir:443", b"502"),
        ):
            reader, writer = await asyncio.open_connection(*address)
            writer.write(f"CONNECT {target} HTTP/1.1\r\n\r\n".encode())
            await writer.drain()
            assert (await asyncio.wait_for(reader.readline(), 2)).split()[1] == status
            writer.close()
            await writer.wait_closed()
    finally:
        server.close()
        await server.wait_closed()
    assert targets == [("api.gapgpt.ir", 443)]


@pytest.mark.asyncio
async def test_proxy_preserves_tls_verification_for_fixed_endpoint(tmp_path):
    import ssl
    from datetime import UTC, datetime, timedelta
    from runpy import run_path

    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import NameOID

    common_name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "api.gapgpt.ir")])
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    certificate = (
        x509.CertificateBuilder()
        .subject_name(common_name)
        .issuer_name(common_name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(datetime.now(UTC) - timedelta(minutes=1))
        .not_valid_after(datetime.now(UTC) + timedelta(minutes=10))
        .add_extension(x509.SubjectAlternativeName([x509.DNSName("api.gapgpt.ir")]), critical=False)
        .sign(key, hashes.SHA256())
    )
    certfile, keyfile = tmp_path / "cert.pem", tmp_path / "key.pem"
    certfile.write_bytes(certificate.public_bytes(serialization.Encoding.PEM))
    keyfile.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    server_tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    server_tls.load_cert_chain(certfile, keyfile)
    names = []
    server_tls.sni_callback = lambda _, name, _context: names.append(name)

    async def http(reader, writer):
        try:
            await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), 3)
            writer.write(b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\nConnection: close\r\n\r\nOK")
            await writer.drain()
        finally:
            writer.close()

    target = await asyncio.start_server(http, "127.0.0.1", 0, ssl=server_tls)
    proxy_class = run_path(str(Path(__file__).parents[2] / "deploy/gapgpt_proxy.py"))["Proxy"]

    async def connect(host, port):
        assert (host, port) == ("api.gapgpt.ir", 443)
        return await asyncio.open_connection(*target.sockets[0].getsockname())

    proxy = await asyncio.start_server(proxy_class(connect).handle, "127.0.0.1", 0)
    port = proxy.sockets[0].getsockname()[1]
    try:
        async with httpx.AsyncClient(
            proxy=f"http://127.0.0.1:{port}",
            verify=ssl.create_default_context(cafile=str(certfile)),
            timeout=3,
            trust_env=False,
        ) as client:
            response = await client.get(URL)
            assert response.text == "OK"
        assert names == ["api.gapgpt.ir"]
    finally:
        proxy.close()
        target.close()
        await asyncio.gather(proxy.wait_closed(), target.wait_closed())


def test_launcher_rejects_duration_valid_but_unapproved_recording(tmp_path):
    import wave
    from runpy import run_path

    clip = tmp_path / "unapproved.wav"
    with wave.open(str(clip), "wb") as audio:
        audio.setparams((1, 2, 8000, 0, "NONE", "not compressed"))
        audio.writeframes(b"\x00\x00" * 40000)
    check = run_path(str(Path(__file__).parents[2] / "scripts/isolated_gate.py"))
    with pytest.raises(ValueError, match="independently approved synthetic digest"):
        check["approved_fixture"](clip)


@pytest.mark.asyncio
@pytest.mark.parametrize("large", [False, True])
async def test_compressed_gateway_bodies_are_bounded_and_sanitized(large):
    import gzip

    class Compressed(httpx.AsyncByteStream):
        async def __aiter__(self):
            yield gzip.compress(b"x" * (MAX_RESPONSE_BYTES + 1)) if large else b"bad gzip"

    async def send(request):
        assert request.headers["accept-encoding"] == "identity"
        return httpx.Response(200, headers={"content-encoding": "gzip"}, stream=Compressed())

    transcript = original()
    client = Client("synthetic-test-key", transport=httpx.MockTransport(send))
    try:
        with pytest.raises(GatewayError, match="gapgpt_unsupported_encoding") as error:
            await client.generate(
                transcript, windows(transcript)[0], time.monotonic() + 3, lambda: False
            )
        assert error.value.diagnostics.http_status == 200
        assert error.value.diagnostics.failure_phase == "response_body"
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_revoked_authority_interrupts_stalled_response_headers():
    sent = asyncio.Event()
    closed = asyncio.Event()
    revoked = asyncio.Event()

    async def send(_):
        sent.set()
        try:
            await asyncio.sleep(10)
        finally:
            closed.set()

    transcript = original()
    client = Client("synthetic-test-key", transport=httpx.MockTransport(send))
    try:
        task = asyncio.create_task(
            client.generate(
                transcript, windows(transcript)[0], time.monotonic() + 3, revoked.is_set
            )
        )
        await asyncio.wait_for(sent.wait(), 1)
        revoked.set()
        with pytest.raises(GatewayError, match="gapgpt_cancelled"):
            await asyncio.wait_for(task, 0.5)
        assert closed.is_set()
    finally:
        await client.close()


def test_conservative_input_accounting_is_independent_of_byte_cap(monkeypatch):
    import support_ai.gapgpt as gateway

    monkeypatch.setattr(gateway, "MAX_INPUT_TOKENS", gateway.CHAT_TEMPLATE_ALLOWANCE + 16)
    with pytest.raises(GatewayError, match="gapgpt_input_bound"):
        windows(original())


@pytest.mark.asyncio
async def test_unknown_resolution_is_preserved_with_candidate_uncertainty():
    data = content()
    data["complaints"][0]["status"] = "unknown"
    transcript = original()

    async def send(_):
        return completed(json.dumps(data))

    client = Client("synthetic-test-key", transport=httpx.MockTransport(send))
    try:
        projected = await client.generate(
            transcript, windows(transcript)[0], time.monotonic() + 3, lambda: False
        )
    finally:
        await client.close()
    assert projected.disposition == "uncertain"
    [candidate] = projected.extraction.items
    assessment = projected.candidates[str(candidate.extraction_id)]
    assert assessment.resolution == "unknown" and assessment.uncertain
    assert projected.summary.valid_for(transcript, projected.extraction)


def test_cold_launcher_rejects_a_missing_image_before_build(monkeypatch):
    from runpy import run_path
    from types import SimpleNamespace

    launcher = run_path(str(Path(__file__).parents[2] / "scripts/isolated_gate.py"))
    subprocess = launcher["subprocess"]
    seen = []
    monkeypatch.setattr(subprocess, "check_output", lambda *args, **kwargs: "unavailable:latest\n")

    def inspect(command, **kwargs):
        seen.append(command)
        return SimpleNamespace(returncode=1)

    monkeypatch.setattr(subprocess, "run", inspect)
    with pytest.raises(RuntimeError, match="image is missing locally"):
        launcher["preflight_acquisitions"](
            ["docker-compose"],
            {},
            "support-test-0000000000000000",
            offline=True,
            cached_runtime="local",
        )
    assert seen == [["docker", "image", "inspect", "unavailable:latest"]]


@pytest.mark.parametrize("outcome", ["stale", "encoding", "success"])
def test_extract_settles_named_outcomes_and_rechecks_authority(tmp_path, monkeypatch, outcome):
    from types import SimpleNamespace

    from support_ai import real_pipeline
    from support_ai.runs import REAL_BINDINGS
    from support_ai.workflow import StageError

    fixture = tmp_path / "key"
    fixture.write_text("synthetic-test-key")
    path = tmp_path / "ledger"
    path.touch(mode=0o600)
    settings = SimpleNamespace(
        environment="test",
        test_project="isolated",
        gapgpt_live_enabled=True,
        gapgpt_fixture_sha256=APPROVED_SYNTHETIC_SHA256,
        gapgpt_api_key_file=str(fixture),
        gapgpt_proxy="http://127.0.0.1:1",
        gapgpt_ledger=str(path),
    )
    calls = []

    async def send(_):
        calls.append("http")
        if outcome == "encoding":
            return httpx.Response(200, headers={"content-encoding": "gzip"})
        return completed(json.dumps(content()))

    def dispatch_authority(*args):
        calls.append("authority")
        if outcome == "stale":
            raise GatewayError("gapgpt_fence_lost")

    monkeypatch.setattr(
        real_pipeline, "Client", lambda key, proxy: Client(key, transport=httpx.MockTransport(send))
    )
    monkeypatch.setattr(
        real_pipeline,
        "reserve",
        lambda engine, lease, slot, identity, ledger, version: ledger.reserve(identity),
    )
    monkeypatch.setattr(real_pipeline, "assert_dispatch_authority", dispatch_authority)
    monkeypatch.setattr(real_pipeline, "record_result", lambda *args: calls.append("persisted"))
    runtime = real_pipeline.Runtime(settings)
    args = (
        None,
        None,
        SimpleNamespace(audio_sha256=APPROVED_SYNTHETIC_SHA256, provider_bindings=REAL_BINDINGS),
        original(),
        time.monotonic() + 2,
        lambda: False,
    )
    try:
        if outcome == "stale":
            with pytest.raises(StageError, match="gapgpt_fence_lost"):
                runtime.extract(*args)
            assert calls == ["authority"]
        else:
            result = runtime.extract(*args)
            if outcome == "encoding":
                assert result.disposition == "incomplete"
                assert result.outcome_code == "gapgpt_unsupported_encoding"
                assert result.response_diagnostics.http_status == 200
                assert calls == ["authority", "http"]
            else:
                assert result.disposition == "complete"
                assert calls == ["authority", "http", "persisted"]
    finally:
        runtime.close()
    reserved, settled = [json.loads(line) for line in path.read_text().splitlines()]
    assert reserved["attempt"] == settled["attempt"] == 1
    assert settled["event"] == ("succeeded" if outcome == "success" else "failed")
    assert "synthetic-test-key" not in path.read_text()


def test_real_routing_uses_original_evidence_for_each_complaint(monkeypatch):
    from contextlib import nullcontext
    from types import SimpleNamespace

    from support_ai import pipeline
    from support_ai.gapgpt import LlmOutput, _project
    from support_ai.local_ml.asr_contract import RealTranscript
    from support_ai.providers import Decision, Outcome
    from support_ai.real_pipeline import MIZAN_PROVENANCE, execute, original_sources
    from support_ai.runs import REAL_BINDINGS
    from support_ai.workflow import StageError

    payment = "مبلغ فاکتور را دوبار پرداخت کردم."
    base = original().model_dump()
    base.update(
        full_text=f"{base['full_text']} {payment}",
        duration_ms=2000,
        segments=(
            base["segments"][0],
            dict(id=uuid4(), start_ms=1000, end_ms=2000, role="unknown", text=payment),
        ),
        disposition="speech",
    )
    base["provenance"]["contract_version"] = "2"
    transcript = RealTranscript.model_validate(base)
    raw = content()
    raw["complaints"].append(
        {
            "evidence": [{"id": "s1", "quote": payment}],
            "title": "دوبار پرداخت",
            "summary": payment,
            "requested_action": None,
            "status": "unknown",
            "uncertain": True,
        }
    )
    result = _project(
        transcript,
        windows(transcript)[0],
        LlmOutput.model_validate_json(json.dumps(raw)),
        1,
        400,
        65,
    )
    policy = uuid4()

    def decision(code, needs_review):
        return Decision(
            transcript_id=transcript.id,
            policy_version=policy,
            outcome=Outcome.COMPLAINT,
            scores=((code, 0.9),),
            requires_review=needs_review,
            provenance=MIZAN_PROVENANCE,
        )

    def runtime_artifact(body, metadata):
        return {**body.model_dump(mode="json"), "_runtime": metadata}

    artifacts = {
        "transcribe": transcript.model_dump(mode="json"),
        "extract": runtime_artifact(
            result.extraction, result.model_dump(mode="json", exclude={"summary", "extraction"})
        ),
        "classify": runtime_artifact(decision("logistics", False), {"primary": "logistics"}),
        "gapgpt_result_0": {"projection": result.model_dump(mode="json")},
    }
    monkeypatch.setattr(
        pipeline,
        "_read_artifact",
        lambda db, run, stage, **kwargs: artifacts[kwargs.get("kind", stage)],
    )
    engine = SimpleNamespace(connect=lambda: nullcontext(None))
    info = SimpleNamespace(
        id=transcript.run_id,
        policy_id=policy,
        provider_bindings=REAL_BINDINGS,
        snapshot={
            "departments": [
                {"code": "logistics", "description": "تحویل"},
                {"code": "finance", "description": "صورتحساب"},
            ]
        },
    )
    seen = []

    def classify(source, departments, policy_version, deadline, cancelled, candidate=None):
        assert source == transcript and policy_version == policy
        assert {dep.code for dep in departments} == {"logistics", "finance"}
        assert candidate is not None
        seen.append(candidate.extraction_id)
        # The classification input contains only original segments and their neighboring context.
        spans = original_sources(source, candidate)
        assert [span.id for span in spans] == [str(seg.id) for seg in source.segments]
        assert all(span.text == seg.text for span, seg in zip(spans, source.segments, strict=True))
        code = (
            "finance" if candidate.evidence[0].segment_id == source.segments[1].id else "logistics"
        )
        return decision(code, code == "finance"), code, None

    runtime = SimpleNamespace(classify=classify, extract=lambda *args: result)

    def stage(name):
        return execute(
            engine, None, SimpleNamespace(name=name), info, runtime, lambda: False, time.monotonic()
        )

    extracted = stage("extract")
    assert [v["resolution"] for v in extracted["_runtime"]["candidates"].values()] == [
        "unresolved",
        "unknown",
    ]
    assert stage("summarize")["items"] == result.summary.model_dump(mode="json")["items"]
    routed = stage("route")
    assert seen == [item.extraction_id for item in result.extraction.items]
    assert [
        (
            proposal["primary"],
            proposal["valid_evidence"],
            proposal["review_reason"],
            proposal["resolution"],
        )
        for proposal in routed["proposals"]
    ] == [
        ("logistics", True, None, "unresolved"),
        ("finance", True, "candidate_uncertain", "unknown"),
    ]
    info.provider_bindings = {**REAL_BINDINGS, "asr": "retired"}
    with pytest.raises(StageError, match="provider_version_unavailable"):
        stage("route")


@pytest.mark.asyncio
@pytest.mark.parametrize("duplicate", [False, True])
async def test_overlapping_complaints_each_require_review(duplicate):
    transcript = original()
    payload = content()
    quote = QUOTE if duplicate else "هنوز نرسیده."
    payload["complaints"].append(
        {
            "title": "نرسیده",
            "summary": quote,
            "requested_action": None,
            "status": "unresolved",
            "uncertain": False,
            "evidence": [{"id": "s0", "quote": quote}],
        }
    )
    client = Client(
        "synthetic-test-key",
        transport=httpx.MockTransport(lambda _: completed(json.dumps(payload))),
    )
    try:
        result = await client.generate(
            transcript, windows(transcript)[0], time.monotonic() + 3, lambda: False
        )
    finally:
        await client.close()
    assert result.disposition == "uncertain"
    assert len(result.candidates) == (1 if duplicate else 2)
    assert all(item.uncertain for item in result.candidates.values())


@pytest.mark.parametrize(
    "mode",
    [
        ["--offline-build"],
        ["--live-ai", "--audio", "audio.wav", "--gapgpt-key-file", "keyfile"],
    ],
)
def test_launcher_rejects_cold_infrastructure_opt_in_with_protected_modes(
    monkeypatch, capsys, mode
):
    import sys
    from runpy import run_path

    launcher = run_path(str(Path(__file__).parents[2] / "scripts/isolated_gate.py"))
    monkeypatch.setattr(
        sys, "argv", ["isolated_gate.py", "--allow-infrastructure-acquisition", *mode]
    )
    with pytest.raises(SystemExit) as exc:
        launcher["main"]()
    assert exc.value.code == 2
    assert "requires a non-paid, non-offline run" in capsys.readouterr().err
