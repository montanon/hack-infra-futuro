---
trigger: glob
globs:
  - "specs/**"
---
<!-- Generated from .agents/rules/specs.md by `make sync-agents`. Edit the source. -->
# TLA+ rules

1. One folder per flow: `specs/<flow>/<Module>.tla` with `<Module>.cfg` (must pass) and
   `<Module>_buggy.cfg` (a planted bug that must produce a counterexample).
2. Keep models small: 2-3 workers, 2-3 deliveries. TLC explores every interleaving; small
   bounds find almost every concurrency bug in seconds.
3. Name invariants after the promise they keep (`FulfilledAtMostOnce`), and state one liveness
   property when "it eventually happens" matters.
4. A spec mirrors a real code path: say in its header which module or endpoint it models, and
   update both together.
5. Run `make tla` (Docker) before pushing. Skill: `tla-spec`.
