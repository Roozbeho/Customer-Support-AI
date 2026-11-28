# Original recordings and private storage

SeaweedFS serves the private bucket through an Nginx S3 proxy. The application uses SigV4 path-style boto3 requests via `ObjectStorage`. Test credentials and all recordings are synthetic. The runtime file-backed reader identity can get scoped objects. The storage bootstrap, upload and maintenance identities have distinct scopes. The private proxy filters control operations and public ACL headers.

New writes use fresh keys in `calls/YYYY/MM/DD/<call_id>/original/<attempt_id>.<extension>`, an expected byte count and SHA-256 and an S3 conditional request. A bounded HEAD and streamed SHA-256 readback confirm stored metadata and bytes. Temporary or denied storage results are distinct from confirmed missing or corrupt originals. The first durable public upload registration and outbox transaction are the M7 gate.

The media parser consumes one audio part and a bounded set of form fields. Synchronous parsing writes happen off the event loop. The spool rolls to the application's quota-limited temporary filesystem at 256 KiB. Inspection probes the actual codec and decodes under resource and time limits with local-file access. The media gate exercises WAV PCM, MP3, Ogg Opus and Vorbis, native FLAC and M4A AAC with the pinned FFmpeg package.

`GET /api/v1/calls/{id}/audio` verifies current full-recording permission before fetching bytes. It serves a full response or one HTTP byte range and records the access in PostgreSQL. The response uses a fixed filename and private cache controls.

## Reconciliation and restoration

An upload attempt has a two-minute lease. Reconciliation fences expired attempts in PostgreSQL, applies a one-hour cleanup grace period and checks current and historical references before storage deletion. Tombstones remain in the database and are periodically rechecked for late writes. Inventory discovery reads bounded pages and reports untracked keys. Cleanup of untracked keys requires separate authorized action.

Probe an original using its observed storage generation. Only repeatable missing or corrupt outcomes can change availability. A stale probe cannot overwrite a restored generation. An authorized restoration uses a fresh key and verifies the exact original digest before updating the current reference. The old physical reference, generation and original provenance remain in PostgreSQL history.

A test project with a generated storage credential should set `SUPPORT_STORAGE_READ_FILE` to its mounted synthetic reader credential file. The application image runs as UID 10001. Use the named object-storage and PostgreSQL volumes when repeating ordinary development restarts. The verification covers one process-failure model. Device failure and coordinated backup/restore qualify separately.
