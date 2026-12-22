# ADR-012: SeaweedFS replaces MinIO for local object storage

- Status: Accepted
- Date: 2026-12-22

## Context

The stack used MinIO for S3-compatible storage of bronze originals, with bucket versioning as a second guard against overwrites (ADR-005). On 2026-12-22, `minio/minio` and `minio/mc` could no longer be pulled from Docker Hub or Quay, so `make up` failed.

Candidates whose images were available were tested the same way: create a bucket, enable versioning, write one key twice, read the older version back, and check that wrong or missing credentials are refused.

| | SeaweedFS 4.59 | RustFS | Garage |
| --- | --- | --- | --- |
| Licence | Apache-2.0 | Apache-2.0 | AGPL-3.0 |
| Bucket versioning | passed | passed | not supported |
| Credentials enforced | passed (from environment variables) | passed | not tested |
| Maturity | since 2014, frequent releases | young project, image has no version label | stable |

## Decision

Use SeaweedFS (`chrislusf/seaweedfs:4.59`) in single-container `server -s3` mode. Bucket setup moves from MinIO's `mc` to Amazon's official `amazon/aws-cli:2.44.6`, which creates `ssfa-data` and enables versioning. Both images are pinned to exact versions. Settings are `S3_ACCESS_KEY`, `S3_SECRET_KEY` and `S3_PORT` (8333).

## Consequences

Code that talks to storage must use only the standard S3 API, so the store can be swapped again. Pinned images avoid surprise breakage but need deliberate upgrades. Production storage is a separate decision; any S3 service with versioning fits.
