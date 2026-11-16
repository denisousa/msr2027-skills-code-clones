from pathlib import Path

import pytest

from dupskills.heuristics import find_hits, load_terms, match_text, selection_reason

TERMS = load_terms(Path(__file__).parents[2] / "config/heuristics/skill_terms_v1.yaml")


@pytest.mark.parametrize(
    ("text", "term"),
    [
        ("Avoid code duplication at all costs", "code_duplication"),
        ("extract duplicated code into helpers", "duplicated_code"),
        ("no duplicate-code allowed", "duplicate_code"),
        ("detect code clones", "code_clone"),
        ("run clone detection tools", "clone_detection"),
        ("refactor repeated code", "repeated_code"),
        ("Don't Repeat Yourself", "dont_repeat_yourself"),
        ("dont repeat yourself", "dont_repeat_yourself"),
        ("remove the duplicated logic", "remove_duplication"),
        ("reduce code duplication", "reduce_duplication"),
        ("eliminate duplicates", "eliminate_duplication"),
        ("refactor the handlers to share the repeated blocks", "refactor_dup_or_repeated"),
        ("keep it DRY", "dry_acronym"),
    ],
)
def test_positive_examples(text, term):
    assert term in match_text(TERMS, {"content": text}).terms


@pytest.mark.parametrize(
    "text",
    ["the towel is dry", "duplicate", "remove the file", "repeat the request", "clone the repo"],
)
def test_negative_examples(text):
    assert not match_text(TERMS, {"content": text}).terms


def test_fields_snippets_and_strength():
    m = match_text(
        TERMS,
        {
            "name": "dedup",
            "description": "Keep it DRY",
            "content": "x" * 200 + " avoid code duplication " + "y" * 200,
        },
    )
    assert m.terms == ["code_duplication", "dry_acronym"]
    assert m.fields == ["description", "content"]
    assert m.strength == "strong"
    assert all(len(s) <= len(" avoid code duplication ") + 2 * 80 + 10 for s in m.snippets)
    assert "code duplication" in m.snippets[0]


def test_weak_only_and_noncode_flags():
    m = match_text(TERMS, {"content": "Remove duplicate rows before loading. Use a dry run."})
    assert m.terms == ["remove_duplication"]
    assert m.strength == "weak"
    assert m.noncode_flags == ["data_dedup_context", "dry_run_context"]


def test_selection_reason():
    m = match_text(TERMS, {"content": "code clones and DRY"})
    assert selection_reason(m) == "matched code_clone, dry_acronym in content"
    assert TERMS.version == "skill_terms_v1"


def test_hits_report_the_exact_matched_text():
    fields = {"name": "x", "content": "# Rules\n\nKeep it DRY.\nRemove  duplicated\nlogic."}
    hits = find_hits(TERMS, fields)
    assert [h.term for h in hits] == match_text(TERMS, fields).terms
    assert {(h.field, h.text) for h in hits} >= {("content", "DRY")}
