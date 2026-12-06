"""Deterministic merge of N independent round-1 evaluations (switch ``--consensus N``, HIF-147).

Observations are clustered greedily, run by run in order: an observation joins the most similar
cluster with the same chapter (matched by the definition's chapter-name prefixes) and category that holds no observation of its own run yet, if the
similarity of their summaries reaches ``SIMILARITY_THRESHOLD``; otherwise it opens a cluster.
Similarity is the Dice coefficient of the summaries' content words, cut to their first
``STEM_CHARACTERS`` letters so that Spanish inflections ("generador", "generadores") match.

A cluster is kept only when it holds observations from at least ``MIN_AGREEING_RUNS`` runs;
merging fewer than ``MIN_AGREEING_RUNS`` runs raises ``InsufficientConsensusRunsError``. Each kept
cluster gives its most central member (highest total similarity to the others; then the higher
confidence, so ``alta`` only breaks ties; then the earliest run). Kept observations go in the order
of the definition's chapters, then by position within their run, numbered 1..n here. The ICSARA
summary is that of the first successful run.
"""

import re
from collections import Counter
from dataclasses import dataclass, field

from platform_api.services.seia_evaluator.evaluation_contracts import Confidence, Observation, RoundOneEvaluation
from platform_api.services.seia_evaluator.mandatory_checks import normalize

SIMILARITY_THRESHOLD = 0.4
STEM_CHARACTERS = 6
# Shorter words ("de", "la", "los", "una") are function words.
MIN_WORD_CHARACTERS = 4
MIN_AGREEING_RUNS = 2
# The SEA's voice repeats these in every observation; they say nothing about the topic.
_STOPWORDS = frozenset(
    {
        *("solicita", "solicitar", "solicitamos", "titular", "proyecto", "presentar", "presente", "indicar"),
        *("aclarar", "detallar", "justificar", "respecto", "segun", "sobre", "para", "como", "entre", "desde"),
        *("cada", "este", "esta", "estos", "estas", "dicho", "dicha", "forma", "mismo", "misma", "debe"),
        *("debera", "deberan", "donde", "cual", "cuales", "tambien", "ademas", "parte", "capitulo"),
        *("presentacion", "declaracion"),
    }
)
# The 11 DIA ICSARA chapters of the definition (section 6), as normalized prefixes, in order.
CHAPTER_ORDER = (
    "descripcion de proyecto",
    "normativa ambiental",
    "permisos ambientales",
    "antecedentes que justifiquen",
    "plan de prevencion",
    "ficha resumen",
    "relacion con los planes",
    "relacion con las politicas",
    "compatibilidad territorial",
    "compromisos voluntarios",
    "otras consideraciones",
)
_CONFIDENCE_RANK = {Confidence.HIGH: 0, Confidence.MEDIUM: 1, Confidence.LOW: 2}


@dataclass(frozen=True)
class ConsensusStats:
    """Per-run counts and cluster stats, for the run metadata (no observation text)."""

    runs_requested: int
    runs_ok: int
    runs_failed: int
    observations_per_run: list[int]
    clusters: int
    kept: int
    kept_by_agreement: int
    kept_by_confidence_only: int
    cluster_sizes: dict[int, int]
    min_agreeing_runs: int
    similarity_threshold: float = SIMILARITY_THRESHOLD


@dataclass
class _Member:
    run: int
    position: float
    observation: Observation
    words: frozenset[str]


@dataclass
class _Cluster:
    key: tuple[str, str]
    members: list[_Member] = field(default_factory=list)

    @property
    def runs(self) -> set[int]:
        return {member.run for member in self.members}


def content_words(text: str) -> frozenset[str]:
    words = re.findall(r"[a-z0-9]+", normalize(text))
    return frozenset(w[:STEM_CHARACTERS] for w in words if len(w) >= MIN_WORD_CHARACTERS and w not in _STOPWORDS)


def similarity(a: frozenset[str], b: frozenset[str]) -> float:
    """Dice coefficient of two word sets: 1 when equal, 0 when disjoint or both empty."""
    return 2 * len(a & b) / (len(a) + len(b)) if a or b else 0.0


def chapter_rank(chapter: str) -> int:
    key = normalize(chapter)
    return next((i for i, prefix in enumerate(CHAPTER_ORDER) if key.startswith(prefix)), len(CHAPTER_ORDER))


def _key(observation: Observation) -> tuple[str, str]:
    """The chapter (its definition number, or its name when it is none of the 11) and the category."""
    rank = chapter_rank(observation.chapter)
    chapter = str(rank) if rank < len(CHAPTER_ORDER) else normalize(observation.chapter)
    return chapter, str(observation.category)


def _cluster(evaluations: list[RoundOneEvaluation]) -> list[_Cluster]:
    clusters: list[_Cluster] = []
    for run, evaluation in enumerate(evaluations):
        total = max(len(evaluation.observations), 1)
        for index, observation in enumerate(evaluation.observations):
            member = _Member(run, index / total, observation, content_words(observation.summary))
            candidates = [
                (max(similarity(member.words, other.words) for other in cluster.members), cluster)
                for cluster in clusters
                if cluster.key == _key(observation) and run not in cluster.runs
            ]
            best = max(candidates, key=lambda candidate: candidate[0], default=None)
            if best is not None and best[0] >= SIMILARITY_THRESHOLD:
                best[1].members.append(member)
            else:
                clusters.append(_Cluster(_key(observation), [member]))
    return clusters


def _representative(cluster: _Cluster) -> _Member:
    def centrality(member: _Member) -> tuple[float, int, int]:
        total = sum(similarity(member.words, other.words) for other in cluster.members if other is not member)
        return -total, _CONFIDENCE_RANK[member.observation.confidence], member.run

    return min(cluster.members, key=centrality)


class InsufficientConsensusRunsError(ValueError):
    """Fewer than ``MIN_AGREEING_RUNS`` runs succeeded, so real agreement across runs is impossible."""


def merge_by_consensus(
    evaluations: list[RoundOneEvaluation], *, runs_requested: int
) -> tuple[RoundOneEvaluation, ConsensusStats]:
    """One evaluation from at least ``MIN_AGREEING_RUNS`` runs' evaluations, and the stats of the merge."""
    if len(evaluations) < MIN_AGREEING_RUNS:
        raise InsufficientConsensusRunsError(
            f"consensus requires at least {MIN_AGREEING_RUNS} successful runs, "
            f"got {len(evaluations)} of {runs_requested}"
        )
    clusters = _cluster(evaluations)
    chosen = [_representative(cluster) for cluster in clusters if len(cluster.runs) >= MIN_AGREEING_RUNS]
    chosen.sort(key=lambda m: (chapter_rank(m.observation.chapter), m.position, m.run))
    observations = [m.observation.model_copy(update={"number": n}) for n, m in enumerate(chosen, start=1)]
    kept = len(chosen)
    stats = ConsensusStats(
        runs_requested=runs_requested,
        runs_ok=len(evaluations),
        runs_failed=runs_requested - len(evaluations),
        observations_per_run=[len(e.observations) for e in evaluations],
        clusters=len(clusters),
        kept=kept,
        kept_by_agreement=kept,
        kept_by_confidence_only=0,
        cluster_sizes=dict(sorted(Counter(len(c.members) for c in clusters).items())),
        min_agreeing_runs=MIN_AGREEING_RUNS,
    )
    return RoundOneEvaluation(summary=evaluations[0].summary, observations=observations), stats
