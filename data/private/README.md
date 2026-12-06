# data/private

Exports of the private `data/seia` submodule that the platform-api image carries. Everything here except this
README is git-ignored and never committed: the repository is public.

| File | Written by | Read by |
|---|---|---|
| `icsara_text.json` | `uv run python -m scripts.seia_replay.observation_text export` (run by `scripts/deploy.sh` before it builds, when `data/seia` is checked out) | the public seed (`scripts/seed_public.sh` → `scripts.seia_replay.public`), which fills the text of seeded ICSARA observations whose text is null |

`icsara_text.json` holds only the text of ICSARA observations, keyed by expediente `seia_id`, ICSARA sequence
and observation number (or observation key for a round transcribed by key). `.dockerignore` lets in this README
and that one file; without the export the image builds and the observations keep a null text.
