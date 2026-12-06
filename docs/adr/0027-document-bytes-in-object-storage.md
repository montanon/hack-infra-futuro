# 0027. Keep document bytes in content-addressed S3 storage and their text in Postgres
- Status: Accepted
- Date: 2026-12-06
- Linear: HIF-104

- Accepted 2026-12-06 (HIF-186): implemented in `packages/documents/`, `infra/object_store.tf` and the `s3` service in `compose.yaml`.
## Context
The platform, the checker and the benchmark need the files behind each document: the e-SEIA PDFs, XML and
archives, and later what operators upload. Some facts about them (`data/seia`, checked 2026-12-06):
- **Volume:** 1,399 files over 4 expedientes, 2.1 GB, 565 PDFs. The largest file is 162 MB.
- **Shared files:** the same bytes are sometimes filed under two index rows.

Before this decision, `document_file` named a path (`data-seia`, `seed`, `object-store`, `seia-url`), but
nothing held the bytes outside the git submodule, which the deployed app cannot read. Two more constraints:
- **Production** runs on AWS (ECS, ADR-0022), so its object store is S3.
- **Development** needs the same code path without an AWS account.

## Decision
We will keep every file's bytes in an S3 bucket under a content-addressed key,
`blobs/sha256/<h[0:2]>/<h[2:4]>/<sha256>`, recorded once per distinct content in a `blob` table.
`document_file.blob_id` points at it, and `document_file.original_name` keeps the filed name (ADR-0024).

The code sees only the S3 API, through a small `ObjectStore` interface in `packages/documents`. Settings
choose the kind (`OBJECT_STORE_KIND`):
- **`s3`**, for AWS: the bucket and region come from the environment, and the credentials from the task role.
- **`s3-compatible`**, for development: the same plus an endpoint URL.
- **`memory`**, for unit tests.

Moving between environments changes environment variables only. The dev store in `compose.yaml` is
RustFS, pinned by tag and digest. It can be replaced by any S3-compatible image, because nothing in the
code depends on it.

Parsed text will live in Postgres, per page and per chunk, with a generated `tsvector` (Spanish) and a
GIN index (design §5.6b). Embeddings (pgvector) are deferred. They need an image change in three places
and their own decision.

## Alternatives considered
- **Bytes in Postgres (`bytea` or large objects):** this bloats backups and EFS-backed storage, and
  serving a file would go through the API process.
- **Keys named after the file or the document:** a name can change, and the same bytes would be stored
  twice. Content addressing makes re-imports a no-op and leaves no user-supplied text in a path.
- **MinIO as the dev store:** its repository is archived and it no longer publishes free images (see
  `.agents/skills/corpus/stack/pitfalls.md`).
- **LocalStack:** it needs an account token since April 2026, which is too much for S3 alone.
- **A local-disk store for development:** it would not exercise the S3 code path that production uses.

## Consequences
- **Same code everywhere:** `S3ObjectStore` runs against RustFS in development and against S3 in AWS.
  Tests use the in-memory store, and `moto` for the S3 implementation, so CI needs no container.
- **Integrity:** every put sends or verifies the SHA-256, and `blob` CHECKs the key's shape against its hash.
- **Production is a separate step:** it needs a bucket and a task-role policy in `infra/` before it can
  store anything. That change is deployed by a person.
- **Deletion:** a blob is never deleted while a `document_file` references it (FK `RESTRICT`).
