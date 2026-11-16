# Experiment: quarterly clone genealogies of primary-skill repositories

Separate experiment, outside the main pipeline. Specification, plan, and tasks:
`specs/002-primary-skills-quarterly-genealogy/`. Code: `src/dupskills/experiments/primary_quarterly/`;
tests: `tests/experiments/primary_quarterly/`.

**Question.** Did the number of code clones decrease after a repository adopted a skill whose
main purpose is code duplication (`primary`)?

**Design.** Repositories with a `primary` `SKILL.md` copy and a language supported by OmniCCG;
one version per calendar quarter 2025-Q1 … 2026-Q3 (`omniccg --since 2025-01-01 --until
2026-09-30 --period quarterly`); adoption = first commit adding a primary skill; clone metrics per
quarter compared before vs. after adoption (descriptive).

## Running

Prerequisites: main pipeline stages 1–4, OmniCCG `910ea80`+ (`genealogy.omniccg_bin`),
`GITHUB_TOKEN`, and the `primary_quarterly` config section (see `docs/reproduce.md`).

```sh
for s in experiments/primary_quarterly/scripts/1[6-9]_*.py experiments/primary_quarterly/scripts/2[0-2]_*.py; do
  uv run python "$s" $( [[ $s == *20_* ]] && echo --extractor omniccg )
done
```

Outputs: `data/interim/primary_quarterly/` and `data/processed/primary_quarterly/`.

## Result (run of 2026-11-16)

- 14 repositories hold a primary copy; 4 are eligible (Python); 10 use unsupported or unknown
  languages.
- In 3 of the 4, the primary skill was added in the repository's first commit (2026), so there is
  no code before adoption (`no_before_period`).
- Only `wesuuu/runbook` is comparable (one quarter before, one after): clone classes 5 → 16 and
  clone ratio 0.80% → 0.87%, while the code grew from 25k to 64k lines.
- Conclusion: the data cannot answer the question; no statistical test was run (n = 1).
