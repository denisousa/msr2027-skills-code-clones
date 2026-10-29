# Contract: Genealogy Extractor Adapter

The only place where OmniCCG is referenced (FR-018, SC-009). Module: `dupskills.genealogy`.

## Interface

```python
class GenealogyExtractor(Protocol):
    name: str  # "stub" | "omniccg"

    def extract(self, request: GenealogyRequest) -> list[GenealogyObservation]: ...
```

`GenealogyRequest` (immutable):

| Field | Type | Meaning |
|---|---|---|
| repo_path | Path | Local clone |
| repo_full_name | str | |
| language | str | `c`, `cs`, `java`, `py`, `php`, `rb` |
| versions | list[str] | Ordered analyzed merge SHAs (oldest first), already restricted to the window |
| detector | DetectorConfig | name (`nicad`), version, granularity (`functions`), OmniCCG version |
| work_dir | Path | Scratch directory owned by the adapter |

`GenealogyObservation`: one row per clone class × analyzed version, fields as in
[data-model.md](../data-model.md#genealogy-observation).

## Rules

- The adapter MUST NOT choose versions; it analyzes exactly `request.versions`.
- Output MUST be deterministic for the same request and detector configuration.
- Every observation carries `extractor`, `detector`, and `detector_config_hash`.
- Errors raise `GenealogyError(repo, sha, reason)`; the calling stage records the failure and
  continues with the next repository.
- Patterns use the vocabularies in the data model; OmniCCG labels are mapped in the adapter.

## Implementations

- `StubExtractor`: synthetic genealogy reproducing OmniCCG's Figure 1 example (origin, addition,
  inconsistent split, consistent+addition, subtraction+death) over the first five versions;
  used in tests and until OmniCCG is available.
- `OmniCCGExtractor`: writes an OmniCCG JSON config (`local_path`, `from_a_specific_commit` =
  first version, `until` = last version, `merge_commit: true`, `language`, `clone_detector:
  nicad`, `output_path`, `work_dir`), runs `omniccg --config <file>` as a subprocess, and parses
  `ccg_data.xml` and `ccg_metrics.xml` (research R10). Exit code `1` → `GenealogyError`; exit `0`
  without output files → status `no_clones`. Raises `GenealogyError` if OmniCCG's version hashes
  differ from `request.versions`. Unsupported languages (per `omniccg --help`) → status
  `pending_language_support`.

## OmniCCG → observation mapping

| OmniCCG (`ccg_data.xml`) | Observation field |
|---|---|
| `lineage@genealogy` | `genealogy_id` |
| lineage position | `lineage_id` |
| `version@hash` | `merge_sha` |
| `version@date` (committer datetime, ISO 8601 with offset) | `committed_at`, and from it `committed_date`, `committed_time`, `timezone` |
| `version@author` | `commit_author` |
| `version@change` (`None`, `Same`, `Consistent`, `Inconsistent`) | `change_pattern` (`none`, `same`, `consistent`, `inconsistent`) |
| `version@evolution` (`None`, `Same`, `Addition`, `Subtraction`) | `evolution_pattern` |
| `class/source@file,startline,endline,function_name` | `fragments` |
| lineage absent after its last version before the final analyzed version | `state = dead` at the next version |
| `clone_density/point` (`ccg_metrics.xml`) | `clone_density` per version |

OmniCCG merges successive unchanged versions into one; the adapter expands them so every
requested version has its rows (`change_pattern = same`; for expanded versions `committed_at`
comes from Git, since they have no `<version>` element).

**Genealogy output as source of truth**: commit time and Change/Evolution patterns of analyzed
versions are read from OmniCCG's genealogy (`version@date`, `version@change`,
`version@evolution`), never recomputed by later stages. The adapter cross-checks `version@date`
against the committer date of `version@hash` in Git and raises `GenealogyError` on mismatch.
Each observation records `committed_at_source` ∈ {`omniccg`, `git`} (`git` only for expanded
versions and for the stub).

## Acceptance

Contract tests run the same fixture repository through any implementation and check: schema
validity, one origin per genealogy, versions ⊆ request.versions, and stable output across runs.
