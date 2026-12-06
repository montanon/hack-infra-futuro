# 0034. Unpack archives in docparse into content-addressed members, each parsed on its own
- Status: Accepted
- Date: 2026-12-06
- Linear: HIF-153

- Accepted 2026-12-06 (HIF-186): implemented in `services/docparse/`, tested by `services/docparse/tests/test_unpack.py`.
## Context
- **Archives are common and large.** e-SEIA expedientes in `data/seia` hold 28 ZIP and 11 RAR archives, about
  1.8 GB in all, with 1,027 entries (measured 2026-12-06). There are 309 PDFs, 266 JPEGs, 45 KMZ files,
  23 XLSX files, shapefiles, nested ZIPs, and even `.exe` and `.bat` files.
- **One call cannot parse an archive.** One RAR holds 145 PDFs; parsing them takes far longer than the 900 s
  that `/parse` allows (ADR-0032).
- **Unpacking untrusted archives is risky.** Zip bombs, path traversal, links and device files are all
  possible. RAR needs native code (libarchive). The platform API worker is small and should not run any of it.
- **Storage is content-addressed.** HIF-104 keeps bytes as blobs keyed by sha256 (ADR-0027), and design
  §5.6b slice D8 already plans archive members as `document_file` rows with `storage='archive'`, a parent
  file and the member's name.
- **Names are mixed.** ZIP names arrive as CP437 or flagged UTF-8; all 745 non-ASCII names in the sample
  decode to Spanish accents.

## Decision
We will add `POST /unpack` to docparse. It takes an archive (ZIP, RAR or 7z) as the raw body and returns a
stored ZIP:
- `manifest.json` comes first. It lists every entry with its normalized path, size, sha256, media type,
  whether `/parse` supports it, whether its bytes are included, and why not. It also carries the source,
  `docparse_output` and `config_sha256`.
- `members/<sha256>` follows for each supported member, deduplicated.

The storage worker keeps each included member as its own blob and parses it with `/parse`. Archives inside
archives are unpacked to a depth of 3, and their entries are listed under `outer.zip/inner.zip/...`.

ZIP is read with Python's `zipfile`, for correct names. RAR and 7z are read by `bsdtar` in its own process,
which is killed when it passes a limit or the deadline. No entry can escape the scratch directory: absolute
paths, `..` and links are listed and skipped. The limits are:
- the total expanded size (2 GiB) and the entry count (5,000), which return 413;
- the size of one member (`max_bytes`), past which the member is listed and skipped;
- a deadline (600 s), which returns 504.

An encrypted archive returns 400 `encrypted`; an unreadable one returns 400 `unparseable`.

Path normalization (NFC, `/` separators, no `./`) is part of `docparse_output`, which is now a constant in
`engine.py` and is bumped to 4. The worker keys members on their name, so a change re-unpacks instead of
duplicating them.

## Alternatives considered
- **Parse a whole archive in one call:** impossible within any sensible timeout, and one bad member would fail
  all of them.
- **Unpack in the storage worker:** RAR needs libarchive in the API image, and bombs would run next to the API.
- **Return JSON with base64 members:** the expanded size can reach 2 GiB, and base64 adds a third.
- **`bsdtar` for ZIP too:** one code path, but it misreads CP437 names without a charset hint, which we saw on
  real e-SEIA archives.
- **Drop original paths, for privacy:** the worker needs them for citations. e-SEIA file names are public record
  (ADR-0024), and they live only in the database, never in logs.

## Consequences
- **Easier:** every e-SEIA archive becomes searchable member by member, with a citation path, through the same
  `/parse` as other documents. A member found in two archives is stored once.
- **Harder:** the worker handles a second response type (a ZIP) and verifies each member's sha256 before upload.
- **Watch:**
  - `bsdtar`'s RAR5 support is partial; an archive it cannot read is 400 `unparseable`, and the archive blob still
    keeps the original.
  - Unsupported members (images of drawings, shapefiles) are listed but not stored as members.
- **Enforced by:** `services/docparse/tests/test_unpack.py` covers traversal, links, encryption, bombs, nesting,
  damaged archives, 7z through libarchive and the HTTP answer. The docparse CI job installs `libarchive-tools`.
