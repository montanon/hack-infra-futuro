# Precedentes (HIF-246): the "Prueba ciega ST5" fixture

The backtest's result ("N de 125 coinciden", the reveal pairs) is evidence for the pitch; since HIF-251 the app no longer shows it.
The app reads only the findings, chapters and precedents from `fixture.json`; `reveal` and `measured` stay in it for these scripts.

Set `HIF_PRECEDENTES_SCRATCH` to a private directory outside the repo and `HIF_SEIA_DOCS` to the private `data/seia/docs` tree. Then run, in order: `uv run python -m scripts.precedentes.funnel`, `.dia_text`, `.icsara_st5`, `.run_findings`, `.measure`, `.build_fixture` and `.rephrase`. `.rephrase` rewrites each finding's advice in the fixture as an observation; `build_fixture` resets it, so rerun `.rephrase` after it.
`run_findings` and `measure` call gpt-6-luna through `platform_api.services.llm` and read the key from `.env`, so run them from the main checkout with `uv run --project <worktree>`. The committed fixture came from Velum `inkling-2-mini`: `run_findings --velum-per-theme`, which makes one call per theme, and `measure --velum`. Without a flag they use gpt-6-luna.
ST5's DIA text, its ICSARA text and the raw model outputs stay in the scratch directory. They are private (ADR-0014) and never committed; only `fixture.json` is.
After the run, write the reveal pairs to `reveal.json` in the scratch directory, and only after checking each pair by hand.
