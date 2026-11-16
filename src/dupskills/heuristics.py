"""Versioned regex heuristics for skills and commit messages (research R3)."""

import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass(frozen=True)
class Term:
    id: str
    regex: re.Pattern
    strength: str | None = None


@dataclass(frozen=True)
class TermSet:
    version: str
    terms: tuple[Term, ...]
    noncode: tuple[Term, ...]
    snippet_chars: int


@dataclass(frozen=True)
class Match:
    terms: list[str]
    fields: list[str]
    snippets: list[str]
    strength: str | None
    noncode_flags: list[str]


@dataclass(frozen=True)
class Hit:
    term: str
    field: str
    text: str  # the exact text the regex matched


def _compile(entry: dict) -> Term:
    flags = 0 if entry.get("case_sensitive") else re.IGNORECASE
    return Term(entry["id"], re.compile(entry["pattern"], flags | re.DOTALL), entry.get("strength"))


def load_terms(path: Path) -> TermSet:
    spec = yaml.safe_load(Path(path).read_text())
    return TermSet(
        version=spec["version"],
        terms=tuple(_compile(e) for e in spec["terms"]),
        noncode=tuple(_compile(e) for e in spec.get("noncode_flags", [])),
        snippet_chars=spec.get("snippet_chars", 80),
    )


def _snippet(text: str, match: re.Match, width: int) -> str:
    start, end = max(match.start() - width, 0), min(match.end() + width, len(text))
    return " ".join(text[start:end].split())


def match_text(termset: TermSet, fields: Mapping[str, str | None]) -> Match:
    """Match every term against every field; order follows the YAML and the given fields."""
    terms, hit_fields, snippets = [], [], []
    for term in termset.terms:
        for field, text in fields.items():
            if text and (m := term.regex.search(text)):
                if term.id not in terms:
                    terms.append(term.id)
                    snippets.append(_snippet(text, m, termset.snippet_chars))
                if field not in hit_fields:
                    hit_fields.append(field)
    strengths = {t.strength for t in termset.terms if t.id in terms}
    strength = "strong" if "strong" in strengths else ("weak" if terms else None)
    noncode = [
        flag.id
        for flag in termset.noncode
        if any(text and flag.regex.search(text) for text in fields.values())
    ]
    order = list(fields)
    return Match(terms, sorted(hit_fields, key=order.index), snippets, strength, noncode)


def find_hits(termset: TermSet, fields: Mapping[str, str | None]) -> list[Hit]:
    """First hit of each matching term (same order as match_text), for reviewers."""
    hits = []
    for term in termset.terms:
        for field, text in fields.items():
            if text and (m := term.regex.search(text)):
                hits.append(Hit(term.id, field, " ".join(m.group().split())))
                break
    return hits


def selection_reason(match: Match) -> str:
    return f"matched {', '.join(match.terms)} in {', '.join(match.fields)}"
