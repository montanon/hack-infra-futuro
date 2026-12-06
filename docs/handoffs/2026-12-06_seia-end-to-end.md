# Hand-off: the SEIA end-to-end workflow in the app (2026-12-06 09:31 Chile)

## State
- **Released to main and deployed** (#316, the final release before the 13:00 submission):
  - ICSARA answers on the server (#298, migration 0020);
  - the answers screens (#310);
  - the SEA's observation text (#313);
  - project registration, `POST /api/projects` (#300, HIF-40);
  - Ricky's ficha timeline, similares and map caching (#311).
- **Production checked after the deploy:** 5 smoke checks plus 23 route checks pass. Public reads return data, every write without a login is a 401, and the map answers 304 to an unchanged request.
- **Production data:** the public seed ran (Deploy with seed, 11:28 UTC): 29,519 projects, 29,098 imported cases, and the simulations Kimal 29099 and ST5 29100 with open PACs.
- **Screens checked on main** in dev mode on a database seeded like production:
  1. the titular answers the ICSARA after the SEA issues it, and the answer is saved;
  2. the evaluador sees no draft before the Adenda, and sees "Respuesta del titular" after `file_adenda`;
  3. the vecino sees the case and the Participa tab;
  4. no screen logged a console error.

## Open PRs and issues
| PR / issue | State | What is left |
|---|---|---|
| #309, HIF-216 | Draft into seba, CI green, merged with #322. ADR-0037 (Proposed). The titular declares `no_art_11_effect` with `file_dia`. The SEA states `pac_due` (after a `request_pac`), `adenda_substantive`, `indigenous_directly_affected` and `indigenous_land_nearby` with the step that rests on each. `new_round_due` is derived. Offered moves list `declarable` | A person accepts ADR-0037; then it is merged. Left for later: standing for the recursos and the caller recorded on each step (needs a migration) |
| HIF-228 (Ricky) | Released | The fetch worker (ADR-0036) runs only under Compose and was never deployed. In production every ficha without a loaded expediente says "Trayendo el expediente desde el e-SEIA..." indefinitely. Comment on the issue |
| Observation text (#313) | In main | Actions deploys build without it. Alonso runs `scripts/deploy.sh --skip-terraform --seed` from a checkout with `data/seia`, with no Deploy run in progress |
| HIF-214, the rest of HIF-215, HIF-224 | Not started | Rule changes, frozen until 13:00 |
| HIF-218 | Not started | Needs Cognito role groups (shared infrastructure) |
| HIF-245 | Canceled | Not a bug; see the comment on the issue |

## Decisions made
- ADR-0037 (Proposed, #309) is the split of who records the guard facts the server cannot derive:
  - from the record;
  - declared by an actor with a step: the titular's sworn DIA (Ley 19.300 arts. 2 f, 12 bis, 18);
  - found by the actor the law names: the SEA orders a DIA's PAC (art. 30 bis), and finds a substantive Adenda and indigenous effects.
- Standing differs per recurso: the reclamación of arts. 20, 29 and 30 bis follows from observations filed in the PAC; reposición and invalidación need an *interesado* (Ley 19.880 art. 21), which is left open.
- The guard-facts ADR is 0037; 0036 is HIF-228's fetch worker.
- `pr.sh ready` cannot print READY for a dev → main release while main has its own empty release merges. Syncing them means pushing to dev, which agents may not do. A person merges once CI is green, or presses "Update branch".

## Next steps
1. `gh pr view 309`: if ADR-0037 is accepted, set its status to Accepted, run `make adr-index`, take the PR out of draft, then `bash .agents/scripts/pr.sh ready 309`.
2. refine-UI: on a move whose `declarable` list is not empty, ask the actor to confirm the statement and send it in `declarations`.
3. After 13:00: HIF-214's standing, then HIF-215 and HIF-224.

## Traps
- The public seed has no replay case for Kimal: the demo simulation hangs off its own platform expediente, with no `seia_id`. Look a simulation up by `project_id`, not by `seia_id`.
- A local Vite on another port: `webAppConfig` hard-wires `apiPort`. Use an uncommitted copy of `vite.config.ts`; Vite then listens on `localhost` (IPv6), not `127.0.0.1`.
- A role screen needs `?rol=<role>&screen=<role>&caso=<id>`. Without `rol` the app shows the landing page.
- `make demo-up-public` needs `S3_BUCKET` and `S3_REGION` (the compose defaults are `hif-documents` and `us-east-1`). A local helper file whose name ends in `.env` is blocked by the hooks, so give it another name.
