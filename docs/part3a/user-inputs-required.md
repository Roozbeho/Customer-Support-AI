# Part 3A · User inputs and acquisition checkpoints

**IMPLEMENTATION EVIDENCE AND FINAL BUILD PREREQUISITES**

### Decisions and dependencies

| Item | Status |
|---|---|
| Independent architecture review and plan approval | Completed and approved December 2, 2026. See the [accepted findings](architecture-review.md). |
| Business timezone, calendar, and branding | Reversible defaults are `Asia/Tehran`, Persian-calendar display with labeled Gregorian filter inputs, and the neutral local theme above. No branding asset required. |
| Deployment identity configuration | Existing local Keycloak is sufficient for development and tests. An existing imported realm needs the exact SPA entries added to the existing support-browser client by its authorized administrator or an isolated realm created for verification. Production issuer, HTTPS origin, consent, and retention are future operational inputs. |
| Independent runner and capture | Current host has a working standalone Compose and a launchable matching Chromium. Another runner needs the same pinned inputs or its own documented preflight. Browser assets, inner image layers, and package downloads are subject to the same 200 MB gate. |
| Part 2 evidence drift | Request fresh authorization only if a required real-provider gate is materially invalidated. Zero paid attempts are authorized for Part 3A. |

### Implementation update

The foundation acquisition is complete. The locked Linux x64 npm tarballs were
bounded at 77,638,837 bytes, and the later Playwright Core peer correction
installed from cache with npm in offline mode. Chromium 1234, FFmpeg 1011 and the
pinned OCI base images were verified locally. See the [acquisition evidence](08-progress-and-handoff.md#mandatory-manual-download-checkpoint).

The current runner can verify the integrated browser against the existing
CPU runtime with current source overlaid. The separate canonical
`--offline-build` gate requires the exact BuildKit cache for the no-network
FFmpeg layer and the locked Python dependency cache. The first observed
missing wheel is `cryptography-50.0.2-cp311-abi3-manylinux_2_34_x86_64.whl`
(4,752,576 bytes, SHA-256 `9dab55f57c74c3cad24c323bacbbd04be4705ba6eb0d92e920b1fc4837ed5079`).
The pinned historical apt transfer was approximately 143.2 MB including
indexes. Resolve and size all missing inputs together before any final cache
priming. The unchanged cached-runtime build is available for focused verification.
The historical planning estimates and acquisition commands are below.

### Candidate pins

Local Node **26.7.0** and npm **11.19.0** are the reproducible starting pins. Published version metadata supported the following combinations. TypeScript **5.9.3** satisfies `openapi-typescript`'s TypeScript 5 peer range. Confirm the full resolved graph, platform-specific packages, peer dependencies, scripts, and locked build at foundation. [Vite requirements](https://vite.dev/guide/) · [OpenAPI TypeScript release metadata](https://registry.npmjs.org/openapi-typescript/7.13.0)

| Area | Exact direct pins |
|---|---|
| Runtime | `react` and `react-dom` 19.3.1, `antd` 6.7.2, `@ant-design/icons` 6.3.4, `react-router-dom` 7.18.7, `@tanstack/react-query` 5.108.4, `keycloak-js` 26.2.5, `echarts` 6.1.0, `zod` 4.6.7 |
| Build and contract | `typescript` 5.9.3, `vite` 8.4.1, `@vitejs/plugin-react` 6.3.1, `openapi-typescript` 7.13.0, `@types/react` 19.3.3, `@types/react-dom` 19.3.0, `@types/node` 26.6.11 |
| Quality | `eslint` 10.16.0, `@eslint/js` 10.0.1, `typescript-eslint` 8.74.0, `eslint-plugin-react-hooks` 7.1.1, `prettier` 3.10.1 |
| Tests | `vitest` and `@vitest/coverage-v8` 4.1.9, `jsdom` 28.1.0, `@testing-library/react` 16.3.3, `@testing-library/dom` 10.4.2, `@testing-library/user-event` 14.6.14, `@testing-library/jest-dom` 6.9.1, `@playwright/test` 1.62.1, `@axe-core/playwright` 4.14.1 |

### Acquisition checkpoint

| Acquisition | Planning evidence and remaining transfer |
|---|---|
| npm packages | No project lockfile or npm content-addressed cache was found. The 30 pinned direct packages total **194,846,937 bytes unpacked** by registry metadata, including about 60.3 MB for ECharts and 49.5 MB for Ant Design. Exact compressed tarball and transitive totals are unresolved; direct tarball HEAD responses omitted lengths. The combined install is therefore a pending manual checkpoint unless a complete bound at or below 200,000,000 bytes is established from the approved lock, cache, per-package metadata, and script review. Allow at least 2 GB for `node_modules`, npm cache, and build/test output pending measured requirements. |
| Chromium and Playwright FFmpeg | Cached `chromium-1234` and `ffmpeg-1011` occupy **406,847,046** and **5,127,582** bytes. Current expected transfer is **0**. If both become missing, metadata reports **193,282,658** and **2,376,500** transfer bytes, totaling **195,659,158** before npm or OS dependencies. Reserve at least 650 MB for the browser archive and extraction. Use the matching full browser with `--no-shell`; review any remaining combined operation before transfer. [Playwright browser installation](https://playwright.dev/docs/browsers) |
| Docker and Python | Existing digests for SeaweedFS 4.55, Nginx 1.30.8, PostgreSQL 16.16, RabbitMQ 4.2.9, Redis 8.8.4, local Keycloak 26.8.2, Python 3.12.16 base, and uv 0.13.10 resolved locally. Expected missing image transfer is **0**. Pinned apt cache entries were visible, but a prior canonical build missed the FFmpeg layer. Use the offline launcher and check exact image and BuildKit cache keys before building. If a cache miss requires network, resolve the exact missing amd64 layer, apt and wheel sizes before acquisition. A focused cached-runtime overlay can unblock independent work; the canonical final build remains a separate gate. |
| Fonts, synthetic audio, AI | **0 bytes** planned. Use local/system fonts and generate fixtures from the existing test helper. Torch/CUDA, weights, and provider assets are outside the frontend acquisition batch. |

Planning observed approximately **17.1 GB** free under `/home` and **10.35 GB** free on the filesystem holding `/var/lib/docker` and `/tmp`. Recheck before build and verification. Include npm transitive tarballs, lifecycle scripts and native helpers, browser/OS dependencies, and image layers in the combined calculation. Record the approved lock digest, destination, disk estimate, and per-file evidence or uncertainty in `08-progress-and-handoff.md` before transfer. Do not divide a related batch to stay under the cap.

Once the manifest has been created after approval, resolve the lock using a metadata-only pass with scripts and audit disabled. If the combined acquisition still triggers the checkpoint, the user runs the locked install and any required browser acquisition after the exact batch is recorded.

```bash
cd /home/roozbeh/programming/DL/customer-support-ai/frontend
node --version
npm --version
npm install --package-lock-only --ignore-scripts --no-audit --no-fund \
  --cache /home/roozbeh/.npm/part3a
sha256sum package-lock.json

# User-run when required by the recorded checkpoint.
npm ci --foreground-scripts --no-audit --no-fund \
  --cache /home/roozbeh/.npm/part3a
npm ls --depth=0
./node_modules/.bin/playwright --version

# User-run only if the matching browser assets are missing and the batch requires it.
PLAYWRIGHT_BROWSERS_PATH=/home/roozbeh/.cache/ms-playwright \
  ./node_modules/.bin/playwright install --no-shell chromium
```

For the resume check, verify the committed lock digest, installed tree and platform, Playwright 1.62.1, browser revision 1234, browser version 151.0.7922.34, and `INSTALLATION_COMPLETE`. Run a local Chromium launch before browser work. If the Docker cache drifts, derive the exact image references from `docker-compose --profile pipeline --profile migration config --images` using the pinned registry env above and verify with `docker image inspect`. Record user-run commands for the specific missing pinned artifacts. The inspected browser and image assets were local. Canonical build inputs and the combined npm-related acquisition still require foundation preflight.
