# Host ML runtime

The local model runner uses the existing project `.venv/bin/python` with Python 3.12.16 on Linux x86-64. The CPU backend lock and container images exclude ML weights and the CUDA wheels. The [observed ML package pins](../../deploy/local-ml-constraints.txt) describe the separate host wheel inventory. The PyTorch CUDA wheel index supplies torch, torchvision and their CUDA dependencies. PyPI supplies the other ML dependencies. Use the [download policy](02-runtime-and-download-policy.md) before any acquisition. The current installation uses driver 580.173.02, host FFmpeg 6.1.1 and libseccomp2 2.5.5. [PyTorch CUDA 13.2 wheel index](https://download.pytorch.org/whl/cu132/)

The runner launcher clears the inherited environment and sets Hub and Transformers offline flags. Linux seccomp denies IP sockets and io_uring while permitting the Unix socket transport. Startup checks pinned file sizes, hashes and the Taraneh shard index and exposes only reviewed files in a private model directory. A readiness request checks the initialized socket without loading a model.

```bash
export SUPPORT_ML_WORKER_GID="$(id -g)"
support_project="/run/user/$(id -u)/support-ai/synthetic"
export SUPPORT_ML_SOCKET_DIR="$support_project/socket"

scripts/local_ml_runner.sh \
  --hub /home/roozbeh/.cache/huggingface/hub \
  --project-dir "$support_project" --worker-gid "$SUPPORT_ML_WORKER_GID" --gpu-index 0
```

The opt-in Compose overlay is `compose.local-ml.yaml`. It grants only the audio, text and routing workers the socket group and a read-only bind mount of the socket directory. Keep the project run directory isolated from other projects. Use the same absolute socket directory and worker GID when recreating the stack. Start the normal Compose configuration without the overlay for mock-only operation. Workflow selection and the real stack verification path are tracked in Stage 5.

The runner holds a host lock under `/run/lock` keyed by the physical GPU UUID. Its fresh model child inherits the same locked file description and confirms parent-death handling before CUDA initialization. The runner records the child's PID and start time before dispatching the first inference. Switching or terminating a GPU child reaps it and checks the device process list before starting another. A mismatched or still-active owner blocks GPU reuse. One GPU lane serves Taraneh and Mizan. A separate bounded lane accepts CPU Taraneh only after the CUDA fallback ladder is exhausted.

## Paid synthetic verification

Use the explicitly selected live launcher only after the user authorizes sending the approved synthetic transcript to GapGPT. The runner and service environment retain separate credentials. Keep the replacement key in a regular file under a private directory with mode `0700`. The key file uses mode `0640` with the host user's primary group. The launcher opens the same state ledger for every isolated project under `~/.local/state/support-ai/gapgpt-live-ledger.jsonl`. Keep the ledger across stack teardown. A reserved attempt consumes budget even if the process exits before a response.

```bash
SUPPORT_LIBRARY_REGISTRY=public.ecr.aws/docker/library \
SUPPORT_KEYCLOAK_IMAGE=support-m02-keycloak:26.8.2-75b5c435a83b \
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 UV_OFFLINE=1 UV_NO_SYNC=1 \
.venv/bin/python scripts/isolated_gate.py --compose docker-compose --live-ai \
  --audio /home/roozbeh/Downloads/shipping_support_v2.wav \
  --gapgpt-key-file /home/roozbeh/.local/state/support-ai/gapgpt-key
```

The text worker is the only service with the key, ledger and internal proxy network. The CONNECT proxy uses the existing pinned Python base with the standard library. It allows the GapGPT hostname on TLS port 443 and leaves TLS verification to the client. Summaries, titles and requested actions must be exact spans within quotes resolved to the original transcript. An uncertain result, unsupported prose or withheld export leads to review. Operational customer transcript export stays withheld pending organization authorization and an approved data policy.

The `persian-extractive-v3` prompt adds one to five evidence-backed excerpts for the whole call, including calls with no complaint. Classification still reads the original transcript independently. The summary stage projects the same persisted GapGPT result that supplies extraction. Silence, withheld export and incomplete summaries have distinct stage outcomes. V2-bound runs retain their original prompt and result contract.

To verify browser upload and summary rendering in the same live run, build the existing SPA with `npm --prefix frontend run build` and add `--live-ai-browser` to the command above. The browser uploads the pinned fixture once. The durable verification reuses that browser-created job and checks its persisted summary, classification and review.

The runner's health RPC and all offline test selections leave the paid budget untouched. The explicit live test asserts a single reservation, a single shared response for extraction and summary, original-transcript evidence, and a real human-review outcome. It verifies zero automatic tickets before synthetic reviewer approval and one ticket after approval. The `--cached-runtime-image` option for focused or live checks is useful when running with network disabled in Docker build steps. It uses an existing CPU runtime and overlays the current source, so the canonical Dockerfile build remains a separate gate. To use the verified local runtime on this host, add `--offline-build --cached-runtime-image support-ai-support-test-a2f971fa78da3ea7:local` to the command above.

## Reviewed runtime profile and rollout

New real jobs persist the `part2-reviewed-v2` binding with the Taraneh checkpoint, Mizan checkpoint, adapter revisions and GapGPT prompt version. The worker rejects unavailable bindings explicitly. Before upgrading a deployed real queue, stop real intake and drain pending prior-profile work with its compatible release and the same production export prohibition. Confirm there is no running or retryable prior-profile work before enabling the new consumer. A rollback must preserve that same version boundary. Mock bindings and historical artifacts remain readable. Actual device, precision, fallback, classifier context limit and per-pass schema and source spans live in the runtime artifact metadata.

The host readiness probe confirms the verified assets, socket and GPU ownership guard before work starts. Production API readiness has separate database and service scope. Operators must verify runner readiness before admitting real jobs. A process without a discoverable NVIDIA GPU cannot run Mizan and does not qualify as a reviewed real stack.

Taraneh accepts the configured audio size and duration limits, subject to the 145-second stage wall clock. Adjacent overlapping whole-window captions preserve the union of their coarse bounds and remove exact repeated seam words. Mixed timing conflicts and exhausted decoding remain fenced partial outcomes. Quantized and CPU fallback are considered only after CUDA failure. A complete fallback can remain preferred for five minutes before FP16 is tried again. Target-hardware throughput for maximum-duration audio and real OOM fallback capacity are unverified.

The live launcher checks the file against the independently pinned approved synthetic digest. Changing the path does not change approval. It mounts the key file only in the isolated text worker and uses the persistent host ledger. Actual customer export has no enabled path in this release. Before extending it, obtain separate authorization and implement retention, approved minimization and source mapping, and explicitly scoped provider and retry behavior.

The launcher saves `candidate.json` with source, deployment, test and runtime package fingerprints. Use the image ID in the corresponding log alongside that file. The reviewed real end-to-end test passed after the user authorized one additional request for the same pinned fixture. The user subsequently authorized 20 additional requests for the approved synthetic fixture. The cumulative cap is 23, including the original three reservations on the same host ledger. See the [attempt ledger](08-progress-and-handoff.md#live-api-budget-ledger) for current usage and the [verification report](final-verification-report.md) for measured results.

Local verification checks for existing infrastructure images and build cache. The hosted regression workflow explicitly permits acquisition of the pinned CPU-only infrastructure on its cold runner. That option is incompatible with paid verification and offline builds.

## Company-authorized customer summaries

For a real deployment approved to export full transcript text, add `-f compose.gapgpt-customer.yaml` after `compose.local-ml.yaml` in the existing Compose invocation. Set `SUPPORT_GAPGPT_KEY_FILE` to the approved private key file. The API marks new and reprocessed runs with the operational export binding. The worker must also have export enabled at dispatch. The text worker alone receives the key and reaches the TLS allowlist proxy. The GPU runner keeps its existing socket and configuration.

Deploy compatible workers before enabling intake on the updated API. Retain the same project and storage. The existing active runs keep their original binding. For rollback, disable customer export at the API first and drain operational runs on compatible workers before removing the overlay. Previously saved results and historical stage outcomes remain readable.

Operational dispatch reserves each window in PostgreSQL. There is no cumulative request quota for customer runs. Input and response size, execution time, and window counts remain bounded. Each confirmed result is reusable after redelivery. A reservation without a persisted result is treated as an uncertain send and is never silently repeated. Existing resource permissions govern the saved summaries and evidence.
