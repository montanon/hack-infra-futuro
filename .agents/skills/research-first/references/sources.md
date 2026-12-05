# Sources

Where each part of the skill comes from. For reviewing or updating the skill, not for running
it. The skill is adapted from [`research-first`](https://github.com/platanus-hack/platanus-hack-26-cl-team-14/blob/main/.agents/skills/research-first/SKILL.md)
by BipBop Labs (MIT); this table is translated from its `references/sources.md`.

| Part of the skill | Source |
|---|---|
| Frame the question before searching | WIPO, prior-art search: a vague idea gives a vague picture. [PDF](https://www.wipo.int/edocs/mdocs/innovation/en/wipo_ip_msu_97/wipo_ip_msu_97_2.pdf) |
| Clarify in one batch, then research | OpenAI, [deep research](https://developers.openai.com/api/docs/guides/deep-research); LangChain, [open_deep_research](https://github.com/langchain-ai/open_deep_research) |
| Look inside first, then outside | Nielsen Norman Group, [secondary research in UX](https://www.nngroup.com/articles/secondary-research-in-ux/); GOV.UK, [user needs](https://www.gov.uk/service-manual/user-centred-design/user-needs) |
| Budget by task, broad to specific, stopping rules, primary sources | Anthropic, [multi-agent research system](https://www.anthropic.com/engineering/multi-agent-research-system) |
| Lateral reading | Stanford History Education Group, [fact-checkers vs. historians](https://news.stanford.edu/stories/2017/10/fact-checkers-outperform-historians-evaluating-online-information) |
| Trace the claim to its origin | Mike Caulfield, [SIFT](https://hapgood.us/2019/06/19/sift-the-four-moves/) |
| Date and currency of each source | CSU Chico, [CRAAP test](https://library.csuchico.edu/sites/default/files/craap-test.pdf) |
| Source hierarchy | Wikipedia, [reliable sources](https://en.wikipedia.org/wiki/Wikipedia:Reliable_sources) |
| State the shortcuts and what the review cannot claim | Cochrane, [rapid review methods](https://methods.cochrane.org/rapidreviews/cochrane-rr-methods) |
| Stop at saturation | Guest, Bunce and Johnson (2006), [How many interviews are enough?](https://journals.sagepub.com/doi/10.1177/1525822X05279903) |
| Options with "do nothing"; skip the phase when nothing is ambiguous | Malte Ubl, [Design docs at Google](https://www.industrialempathy.com/posts/design-docs-at-google/) |
| Keep facts apart from the decision | Michael Nygard, [Documenting architecture decisions](https://www.cognitect.com/blog/2011/11/15/documenting-architecture-decisions) |
| Content farms | Google Search Central, [scaled content abuse](https://developers.google.com/search/blog/2024/03/core-update-spam-policies) |
| Security in software | [OWASP Cheat Sheet Series](https://cheatsheetseries.owasp.org) |
| Regex code search over public GitHub, also as an MCP | Vercel, [Grep a million GitHub repositories via MCP](https://vercel.com/blog/grep-a-million-github-repositories-via-mcp) (2025) |
| Limits of `gh search code` (legacy engine, no regex) | GitHub CLI, [gh search code](https://cli.github.com/manual/gh_search_code) |
| Treat other repos' content as untrusted; never run their setup | Mozilla 0DIN via Help Net Security, [indirect prompt injection in AI coding agents](https://www.helpnetsecurity.com/2026/06/29/mozilla-warns-of-indirect-prompt-injection-risk-in-ai-coding-agents/) (2026) |
| Judge whether a project is maintained | OpenSSF, [Scorecard](https://openssf.org/blog/2024/03/05/openssf-scorecard-evaluating-and-improving-the-health-of-critical-oss-projects/) |
| Repo summaries and versioned docs as pointers | Devin, [DeepWiki MCP](https://docs.devin.ai/work-with-devin/deepwiki-mcp); Upstash, [Context7](https://github.com/upstash/context7) |
| Search literal code, not keywords; examples of the current version | ArabelaTso, [reference-searcher](https://github.com/ArabelaTso/Skills-4-SE/blob/main/skills/reference-searcher/SKILL.md) |
| Count uses in public code as a consensus signal | dotnet/runtime, [api-proposal skill](https://github.com/dotnet/runtime/blob/main/.github/skills/api-proposal/SKILL.md) |

Changes in this adaptation: English; checks the repository, ADRs and the `corpus` skill before
searching outside; durable facts go to `corpus-ingest`; the brief is stored in the Linear issue,
PR body or ADR; checklists for sponsor APIs and SEIA replace the communications checklist.
