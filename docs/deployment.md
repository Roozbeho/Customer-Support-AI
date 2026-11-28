# Development infrastructure

Run on a Docker-enabled Linux host using the Compose CLI plugin or standalone Compose. Build context excludes local inputs and credentials. Library image digests are pinned in `compose.yaml`. Where Docker Hub is unavailable, set `SUPPORT_LIBRARY_REGISTRY=public.ecr.aws/docker/library` to use identical digests through the public mirror. Check that the mirror actually has each digest. Runtime defaults are synthetic and scoped to a single project.

```sh
make build up health STACK=infra
make logs
```

Use a project-specific Compose env file for an isolated verification run. Set `COMPOSE_PROJECT_NAME`, `SUPPORT_TEST_PROJECT`, `SUPPORT_REALM`, `SUPPORT_BUCKET` and `SUPPORT_VHOST` to the same newly generated `support-test-<hex>` string. Set `SUPPORT_DB_NAME` to that string with underscores in place of hyphens, `SUPPORT_PROFILE=test`, and `SUPPORT_EDGE_PORT` to an available loopback port. Generate independent synthetic secrets for the PostgreSQL, broker, Keycloak, and storage variables in `compose.yaml`. Store the env file outside Git with mode 0600.

Supply `COMPOSE='docker-compose --env-file /path/to/isolated.env'` to the build and startup commands for standalone Compose. Supply `EDGE_URL` for the isolated port. For the live pytest suite, export the same file variables and set `SUPPORT_M02_COMPOSE` to the same Compose invocation, `SUPPORT_M02_PROJECT` to the isolated project, `SUPPORT_M02_URL` to the loopback edge URL and `SUPPORT_M02_ALLOW_FAULTS=1`. Then run `make test PYTEST_ARGS='-m m02'`. The fault test checks the project name and container ownership label before terminating its SeaweedFS process.

Only the edge proxy binds a host port. PostgreSQL uses distinct databases and service roles for application data, Keycloak and filer metadata. Only the SeaweedFS bootstrap and private proxy share its control network. The runtime storage probe reaches Nginx on the private storage network. `make down` leaves named volumes in place. The current stack uses development HTTP inside its isolation boundary. This deployment does not qualify TLS, multi-node availability or coordinated recovery.

## SeaweedFS provenance and startup

For the pinned SeaweedFS index, verify the GitHub Actions release identity against the digest published in the upstream Docker Hub repository. The project can pull the identical digest from GHCR.

```sh
cosign verify \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com \
  --certificate-identity https://github.com/seaweedfs/seaweedfs/.github/workflows/container_release_unified.yml@refs/tags/4.55 \
  docker.io/chrislusf/seaweedfs@sha256:7ca46aeae2f223b37e5d91593c17ab37738eec6df6ab69b48a0487f7643342b9
```

Repeat verification for the platform manifest digest embedded in the index. For Linux amd64 it is `sha256:340bc0cbb1eb0da6472bd45a7225dd9a48bae6d72771c98ead52200b5abd4352`. The image reports upstream revision `a98c9e27185cf1003eca095761a39973c60734db`.

SeaweedFS keeps volume bytes and master state on its named volume. PostgreSQL keeps filer metadata. Bootstrap checks that the per-bucket write-sync rule took effect, applies the public-access block and installs the bucket policy. Health requires filer readiness, an elected master and the registered volume server. Process restart tests measure recovery against the same volumes. The results cover that fault model and leave device failure and power-loss behavior unverified.
