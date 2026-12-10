"""Every produced dataset matches its documented schema (SC-004)."""

import json

import pytest

from dupskills.dictionaries import DATASETS
from dupskills.schemas import DICTIONARY_DIR, table_schema, validate_dataset
from tests.stages import ROOT, run_script


def test_dictionary_files_are_up_to_date():
    for name, (description, fields) in DATASETS.items():
        path = ROOT / DICTIONARY_DIR / f"{name}.schema.json"
        assert json.loads(path.read_text()) == table_schema(fields, description), name


@pytest.fixture(scope="module")
def produced(tmp_path_factory):
    from tests.fixtures.gitskills_db import build_gitskills_db

    tmp = tmp_path_factory.mktemp("contract")
    db, data = build_gitskills_db(tmp / "db.sqlite"), tmp / "data"
    for name in ("1_extract_population", "2_apply_skill_heuristic", "3_build_skill_validation"):
        result = run_script(name, db, data)
        assert result.returncode == 0, result.stderr
    return data


@pytest.mark.parametrize(
    ("dataset", "relative"),
    [
        ("population", "interim/population.csv"),
        ("population_exclusions", "interim/population_exclusions.csv"),
        ("skill_candidates", "interim/skill_candidates.jsonl"),
        ("validation_items", "interim/validation/skills/items.csv"),
        ("reviewer_sheet", "interim/validation/skills/human.csv"),
    ],
)
def test_dataset_matches_schema(produced, dataset, relative):
    schema = ROOT / DICTIONARY_DIR / f"{dataset}.schema.json"
    assert validate_dataset(produced / relative, schema) == []


# Every dataset written by scripts 16-22 (feature 002) has a schema (SC-004); their contents are
# validated against these schemas in tests/integration/test_primary_quarterly.py.
PRIMARY_QUARTERLY_DATASETS = [
    "primary_repositories",
    "primary_repository_funnel",
    "primary_clones",
    "primary_skill_introductions",
    "primary_adoptions",
    "quarterly_versions",
    "genealogies_quarterly",
    "genealogy_runs",
    "quarterly_metrics",
    "adoption_comparison",
    "quarterly_clone_dataset",
    "final_repository_funnel",
]


@pytest.mark.parametrize("dataset", PRIMARY_QUARTERLY_DATASETS)
def test_primary_quarterly_schema_exists(dataset):
    assert dataset in DATASETS
    assert (ROOT / DICTIONARY_DIR / f"{dataset}.schema.json").exists()


def test_adoption_summary_documented():
    assert (ROOT / DICTIONARY_DIR / "adoption_summary.md").exists()


AGENT_LABELING_DATASETS = [
    "agent_error_items",
    "agent_labels",
    "agent_attempts",
    "agent_ledger",
    "rq1_labels",
    "rq1_counts",
    "primary_ranking",
]


@pytest.mark.parametrize("dataset", AGENT_LABELING_DATASETS)
def test_agent_labeling_schema_exists(dataset):
    assert dataset in DATASETS
    assert (ROOT / DICTIONARY_DIR / f"{dataset}.schema.json").exists()


@pytest.mark.parametrize("doc", ["agent_error.md", "run_manifest.md"])
def test_agent_labeling_json_documented(doc):
    assert (ROOT / DICTIONARY_DIR / doc).exists()


CURATION_DATASETS = [
    "manual_exclusions",
    "curation_decisions",
    "curation_reasons",
    "similarity_pairs",
    "near_duplicate_groups",
    "kept_skills",
]


@pytest.mark.parametrize("dataset", CURATION_DATASETS)
def test_curation_schema_exists(dataset):
    assert dataset in DATASETS
    assert (ROOT / DICTIONARY_DIR / f"{dataset}.schema.json").exists()


def test_curation_summary_documented():
    assert (ROOT / DICTIONARY_DIR / "curation_summary.md").exists()


def test_manual_exclusions_file_matches_schema():
    schema = ROOT / DICTIONARY_DIR / "manual_exclusions.schema.json"
    assert validate_dataset(ROOT / "config" / "curation" / "manual_exclusions.csv", schema) == []
