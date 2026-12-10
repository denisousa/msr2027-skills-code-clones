"""Deterministic synthetic extractor honoring the adapter contract (tests, no OmniCCG needed)."""

from git import Repo

from dupskills.genealogy.base import (
    GenealogyRequest,
    observation,
    selection_value,
    time_fields,
)

# Default clone-class counts per version, cycled: origin, addition, subtraction (Figure 1 shape).
DEFAULT_COUNTS = (1, 2, 2, 1, 1)


class StubExtractor:
    name = "stub"

    def __init__(self):
        self.density: dict[str, float] = {}  # the stub reports no clone density

    def extract(self, request: GenealogyRequest) -> list[dict]:
        repo = Repo(request.repo_path)
        counts = request.stub_counts or tuple(
            DEFAULT_COUNTS[i % len(DEFAULT_COUNTS)] for i in range(len(request.versions))
        )
        if len(counts) < len(request.versions):
            raise ValueError("stub_counts shorter than the list of versions")
        suffix = f".{request.language}"
        rows: list[dict] = []
        active: list[int] = []  # genealogy ids alive after the previous version
        next_id = 1
        for sha, count in zip(request.versions, counts, strict=False):
            commit = repo.commit(sha)
            files = sorted(
                b.path
                for b in commit.tree.traverse()
                if b.type == "blob" and b.path.endswith(suffix) and "test" not in b.name.lower()
            ) or [f"stub{suffix}"]
            common = {
                "repo_full_name": request.repo_full_name,
                "version_sha": sha,
                **time_fields(commit.committed_datetime, request.period_label),
                "committed_at_source": "git",
                "commit_author": commit.author.name,
                "selection": selection_value(request, commit.committed_datetime),
                "language": request.language,
                "detector": request.detector.name,
                "detector_config_hash": request.detector.config_hash(),
                "extractor": self.name,
            }
            for gid in active[count:]:  # classes that disappeared at this version
                rows.append(
                    observation(
                        **common,
                        genealogy_id=str(gid),
                        lineage_id=f"{gid}.1",
                        clone_class_id="",
                        change_pattern="same",
                        evolution_pattern="subtraction",
                        state="dead",
                        fragments=[],
                        n_fragments=0,
                        birth_type="",
                        death_type="Complete-Removal",
                    )
                )
            survivors = active[:count]
            born = list(range(next_id, next_id + count - len(survivors)))
            next_id += len(born)
            for j, gid in enumerate(survivors + born):
                new = gid in born
                fragments = [
                    {
                        "file": files[(2 * j + k) % len(files)],
                        "start_line": 1 + 10 * j,
                        "end_line": 8 + 10 * j,
                        "function": f"f{j}",
                    }
                    for k in range(2)
                ]
                rows.append(
                    observation(
                        **common,
                        genealogy_id=str(gid),
                        lineage_id=f"{gid}.1",
                        clone_class_id=f"{gid}@{sha[:12]}",
                        change_pattern="none" if new else "same",
                        evolution_pattern="none" if new else "same",
                        state="born" if new else "alive",
                        fragments=fragments,
                        n_fragments=len(fragments),
                        birth_type="Unknown" if new else "",
                        death_type="",
                    )
                )
            active = survivors + born
        return _with_meclonde_fields(rows, request) if request.is_meclonde else rows


def _with_meclonde_fields(rows: list[dict], request: GenealogyRequest) -> list[dict]:
    """Add the lineage's death label ("None" while alive) and the threshold to every row."""
    deaths = {r["lineage_id"]: r["death_type"] for r in rows if r["state"] == "dead"}
    return [
        observation(
            request.fields,
            **row,
            death_label=deaths.get(row["lineage_id"], "None"),
            threshold=request.detector.threshold,
        )
        for row in rows
    ]
