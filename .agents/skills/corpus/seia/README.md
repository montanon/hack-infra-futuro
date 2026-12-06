# SEIA (environmental assessment, Chile)

Chile's Sistema de Evaluación de Impacto Ambiental, from the law (Ley 19.300, version in force
2026-11-01), its regulation (DS 40/2012, version 2026-01-21 from DS 17/2025) and the SEA's own pages and
diagrams. Relevant to the agent-ready government track: permitting is slow, public and
document-heavy, and the construction chamber (CChC) sponsors the event.

| Question | Read |
|---|---|
| What is the whole process, from "must it enter?" to the SMA's sanctions, with every branch, deadline and article? (master diagram) | [process-map.md](process-map.md) |
| What is the SEIA, who decides, which laws apply, what do ICSARA, ICE and RCA mean? | [overview.md](overview.md) |
| Who takes part, or can: every agency, court, party and system, with role, phase, legal basis and an entity id | [actors.md](actors.md) |
| How a sectoral permit (PAS) moves through the SEIA (flow diagram), which 51 PAS exist (111-161), under which norm, and which agency likely grants each | [pas-permits.md](pas-permits.md) |
| Must a project enter the SEIA, and as a DIA or an EIA? (decision diagram) | [entry.md](entry.md) |
| What are the stages and deadlines of a DIA and an EIA? (both flow diagrams) | [procedure.md](procedure.md) |
| What is each agency's (OAECA) deadline to report on a DIA, EIA or Adenda, what happens if it reports late or not at all, when may it report, and how does the EIA ICE visación work? | [agency-reports.md](agency-reports.md) |
| When is there PAC or consulta indígena, for how long, and when does each run against the ICSARA and Adenda? | [participation.md](participation.md) |
| How is a decision appealed (reclamación, invalidación, reposición, courts), and what does an RCA do? | [appeals-and-rca.md](appeals-and-rca.md) |
| Who enforces RCAs, and where is enforcement data? | [enforcement.md](enforcement.md) |
| How do I find projects and documents; is there an API? | [systems-and-data.md](systems-and-data.md) |
| What do LETRA_TIPOLOGIA values mean, and why does one letter have two meanings? | [tipologia-lists.md](tipologia-lists.md) |
| What changed recently (Ley 21.850), and which reforms are pending? | [reforms.md](reforms.md) |
| Which real SEIA files are our ground truth and benchmark, what each one tests, and its full document timeline? | [benchmark-cases.md](benchmark-cases.md) |
| What happened in the HVDC Kimal - Lo Aguirre EIA (benchmark case 4): ficha, milestones, days, Indigenous consultation and appeals? | [benchmark-kimal-lo-aguirre.md](benchmark-kimal-lo-aguirre.md) |
| Which of ST5's 125 first-round observations a pre-filing check could have caught, with the labelling rule and agreement | [gold-st5-icsara1.md](gold-st5-icsara1.md) |
| Which agency raised each of ST5's first-round ICSARA observations, what the SEA filtered out, and letter dates versus index dates | [gold-st5-attribution.md](gold-st5-attribution.md) |
| How ST5's titular answered each observation, which round-2 items were catchable in the Adenda, and where the 253 suspended days went (estimate) | [gold-st5-adenda.md](gold-st5-adenda.md) |
| What an expediente's document index, deadline view and PAC tab contain; how e-SEIA serves the index (endpoints, table templates), the UA policy and host behaviour for extraction; how an ICSARA is structured; Tier-1 ground truth and the 116/116 validation | [expediente-anatomy.md](expediente-anatomy.md) |
| Which ST5 Adenda answers that point to a corrected chapter really deliver the content, and which chapter was filed empty? | [gold-st5-pointer-check.md](gold-st5-pointer-check.md) |
| How many of Kimal - Lo Aguirre's 1,697 round-1 ICSARA observations could have been caught before filing, and how does that compare with ST5? | [gold-kimal-icsara1.md](gold-kimal-icsara1.md) |
| How this repo models SEIA data (Project/Expediente/Typology, territory, repositories, the import runner, the generated kernel), and what the committed seed snapshot contains | [kernel-data-model.md](kernel-data-model.md) |
| Which days are holidays in 2021-2027, under which law, and how días hábiles are counted around them | [holidays.md](holidays.md) |

Traps: deadlines are **días hábiles**; Ley 21.850 (published 2026-10-17, in force 2026-11-01) changed the law and the regulation has
not caught up (judicial review: 20 días in the law, 30 in the regulation; new RSEIA due by 2027-10-17); there is
**no SEIA API**. Each SEA diagram appears twice: redrawn as Mermaid (searchable, diffable) and as SEA's original image in `images/`, with attribution.
