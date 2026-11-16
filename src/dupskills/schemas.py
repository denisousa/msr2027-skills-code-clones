"""Frictionless Table Schemas documenting every dataset column (Constitution IV, SC-004)."""

import json
from pathlib import Path

from frictionless import Resource, Schema

from dupskills.io import read_jsonl

DICTIONARY_DIR = Path("docs/data-dictionary")

# (column name, frictionless type, description)
Field = tuple[str, str, str]


def table_schema(fields: list[Field], description: str) -> dict:
    return {
        "description": description,
        "fields": [{"name": n, "type": t, "description": d} for n, t, d in fields],
    }


def write_table_schema(
    name: str, fields: list[Field], description: str, out_dir: Path = DICTIONARY_DIR
) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{name}.schema.json"
    path.write_text(json.dumps(table_schema(fields, description), indent=2) + "\n")
    return path


def validate_dataset(path: Path, schema_path: Path) -> list[str]:
    """Return a list of problems (empty when the dataset matches its schema)."""
    descriptor = json.loads(schema_path.read_text())
    expected = [f["name"] for f in descriptor["fields"]]
    if path.suffix == ".jsonl":
        return [
            f"line {i}: columns {sorted(r)} != schema {sorted(expected)}"
            for i, r in enumerate(read_jsonl(path), 1)
            if sorted(r) != sorted(expected)
        ][:5]
    report = Resource(
        path=path.name, basepath=str(path.parent), schema=Schema.from_descriptor(descriptor)
    ).validate()
    return [] if report.valid else [str(e) for e in report.flatten(["type", "note"])][:5]
