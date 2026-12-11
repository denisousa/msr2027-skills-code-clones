"""OmniCCG extractor: the only module that knows OmniCCG's CLI and file formats.

Runs `omniccg --config <file>` and parses `githistory.txt`, `ccg_data.xml`, and
`ccg_metrics.xml` into adapter observations. Two modes:

- 002: NiCad with `since`/`until`/`period` (contracts/genealogy-adapter-period.md);
- 004: MeClonDe with `since`/`until`/`every_days` (OmniCCG commit 7342c36+), or with the
  explicit list of versions (`user_settings.commits`, OmniCCG spec 017), which also keeps each
  lineage's death label, the per-version `meclonde-pairs-<sha7>.json` files and the MeClonDe
  version, threshold and embedding model (contracts/genealogy-adapter-meclonde.md).
"""

import importlib.util
import json
import logging
import os
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

from git import Repo

from dupskills.genealogy.base import (
    GenealogyError,
    GenealogyRequest,
    observation,
    selection_value,
    time_fields,
)

FALLBACK_LANGUAGES = {"java", "py", "cs", "rb"}
_LANG_CHOICES = re.compile(r"--language[^\[]*\[([^\]]+)\]", re.S)


def _help(binary: str) -> str:
    path = shutil.which(binary)
    if not path:
        return ""
    return subprocess.run([path, "--help"], capture_output=True, text=True, timeout=60).stdout


def supported_language_codes(binary: str, log: logging.Logger | None = None) -> set[str]:
    """Language codes accepted by the installed OmniCCG (`--language` choices)."""
    match = _LANG_CHOICES.search(_help(binary))
    if not match:
        (log or logging.getLogger(__name__)).warning(
            "OmniCCG not found or help unreadable; assuming languages %s",
            sorted(FALLBACK_LANGUAGES),
        )
        return set(FALLBACK_LANGUAGES)
    return {c.strip() for c in match.group(1).split("|") if c.strip()}


def omniccg_version(binary: str = "omniccg") -> str:
    """Git SHA of the OmniCCG checkout the binary (or importable package) comes from."""
    candidates = []
    if path := shutil.which(binary):
        candidates.append(Path(path).resolve())
    spec = importlib.util.find_spec("omniccg")
    if spec is not None and spec.origin:
        candidates.append(Path(spec.origin).resolve())
    for candidate in candidates:
        for parent in candidate.parents:
            if (parent / ".git").exists():
                out = subprocess.run(
                    ["git", "-C", str(parent), "rev-parse", "HEAD"], capture_output=True, text=True
                )
                return out.stdout.strip()
    return ""


# --------------------------------------------------------------------------- parsers


def parse_githistory(path: Path, labeled: bool = True) -> list[tuple[str, str]]:
    """`(period_label, sha7)` for each selected commit, in analysis order.

    With `--commits` OmniCCG writes no period label (`labeled=False`): the line starts with the
    SHA, and the label is left empty.
    """
    pairs = []
    for line in path.read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if labeled and len(parts) >= 2:
            pairs.append((parts[0], parts[1]))
        elif not labeled and parts:
            pairs.append(("", parts[0]))
    return pairs


def parse_meclonde_record(path: Path) -> dict[str, str]:
    """MeClonDe version, vendored commit, threshold (and its source) and embedding model from
    OmniCCG's `meclonde-settings.json`; empty strings for what the record lacks."""
    keys = ("meclonde_version", "meclonde_vendored_commit", "meclonde_threshold",
            "threshold_source", "embedding_model", "embedding_digest")  # fmt: skip
    if not path.exists():
        return dict.fromkeys(keys, "")
    record = json.loads(path.read_text(encoding="utf-8"))
    provenance = record.get("threshold_provenance") or {}
    model = record.get("embedding_model") or {}
    threshold = record.get("threshold")
    return {
        "meclonde_version": str(record.get("meclonde_version") or ""),
        "meclonde_vendored_commit": str(record.get("vendored_commit") or ""),
        "meclonde_threshold": "" if threshold is None else repr(float(threshold)),
        "threshold_source": str(provenance.get("source") or "")
        if isinstance(provenance, dict)
        else "",
        "embedding_model": str(model.get("name") or ""),
        "embedding_digest": str(model.get("digest") or ""),
    }


def pair_files(aggregated: Path) -> dict[str, Path]:
    """`meclonde-pairs-<sha7>.json` files of a run, keyed by the 7-character SHA."""
    return {
        p.stem.removeprefix("meclonde-pairs-"): p
        for p in sorted(aggregated.glob("meclonde-pairs-*.json"))
    }


def parse_clone_density(path: Path, n_versions: int) -> dict[int, float]:
    """Clone density (%) per version number 1..n; OmniCCG drops repeated consecutive values."""
    points = {}
    for point in ET.parse(path).getroot().iter("point"):
        ver, dens = point.findtext("version"), point.findtext("clones_density")
        if ver and dens and point.find("clones_density") is not None:
            points[int(ver)] = float(dens)
    filled, last = {}, None
    for nr in range(1, n_versions + 1):
        last = points.get(nr, last)
        if last is not None:
            filled[nr] = last
    return filled


def _fragments(version: ET.Element) -> list[dict]:
    return [
        {
            "file": s.get("file", ""),
            "start_line": int(s.get("startline", 0)),
            "end_line": int(s.get("endline", 0)),
            "function": s.get("function_name", ""),
        }
        for s in version.iter("source")
    ]


def parse_ccg_data(path: Path) -> list[dict]:
    """Lineages as dicts: genealogy, birth/death labels, and their `<version>` elements."""
    lineages = []
    for lin in ET.parse(path).getroot().iter("lineage"):
        lineages.append(
            {
                "genealogy": lin.get("genealogy", ""),
                "birth": lin.get("birth", ""),
                "death": lin.get("death", "None"),
                "death_hash": lin.get("death_hash", ""),
                "versions": [
                    {
                        "nr": int(v.get("nr")),
                        "hash": v.get("hash", ""),
                        "date": v.get("date", ""),
                        "author": v.get("author", ""),
                        "evolution": (v.get("evolution") or "None").lower(),
                        "change": (v.get("change") or "None").lower(),
                        "fragments": _fragments(v),
                    }
                    for v in lin.findall("version")
                ],
            }
        )
    return lineages


def expand_lineages(
    lineages: list[dict], request: GenealogyRequest, repo: Repo, extractor: str
) -> list[dict]:
    """One observation per clone class x analyzed version (merged unchanged versions expanded)."""
    versions = request.versions
    seen, rows = set(), []
    per_genealogy: dict[str, int] = {}
    common = {
        "repo_full_name": request.repo_full_name,
        "language": request.language,
        "detector": request.detector.name,
        "detector_config_hash": request.detector.config_hash(),
        "extractor": extractor,
    }
    for lin in lineages:
        gid = lin["genealogy"]
        per_genealogy[gid] = per_genealogy.get(gid, 0) + 1
        lineage_id = f"{gid}.{per_genealogy[gid]}"
        elements = lin["versions"]
        if not elements:
            continue
        for el in elements:
            if not 1 <= el["nr"] <= len(versions) or versions[el["nr"] - 1] != el["hash"]:
                raise GenealogyError(
                    request.repo_full_name, el["hash"], f"version nr {el['nr']} not requested"
                )
        first_nr, last_nr = elements[0]["nr"], elements[-1]["nr"]
        for k in range(first_nr, last_nr + 1):
            sha = versions[k - 1]
            el = next(e for e in elements if e["nr"] >= k)
            explicit = el["nr"] == k
            key = (gid, k, tuple(sorted(tuple(f.values()) for f in el["fragments"])))
            if key in seen:
                continue  # version shared with another lineage of the genealogy (before a split)
            seen.add(key)
            commit = repo.commit(sha)
            if explicit and el["date"]:
                omni = datetime.fromisoformat(el["date"])
                if omni != commit.committed_datetime:
                    raise GenealogyError(request.repo_full_name, sha, "version@date != git date")
            origin = k == first_nr
            rows.append(
                observation(
                    request.fields,
                    **common,
                    **_extra(request, lin, commit),
                    genealogy_id=gid,
                    lineage_id=lineage_id,
                    clone_class_id=f"{lineage_id}@{sha[:12]}",
                    version_sha=sha,
                    **time_fields(commit.committed_datetime, request.period_label),
                    committed_at_source="omniccg" if explicit else "git",
                    commit_author=el["author"] if explicit else commit.author.name,
                    change_pattern=el["change"] if explicit else "same",
                    evolution_pattern=el["evolution"] if explicit else "same",
                    state="born" if origin else "alive",
                    fragments=el["fragments"],
                    n_fragments=len(el["fragments"]),
                    birth_type=lin["birth"] if origin else "",
                    death_type="",
                )
            )
        if lin["death"] not in ("", "None") and last_nr < len(versions):
            sha = versions[last_nr]
            commit = repo.commit(sha)
            rows.append(
                observation(
                    request.fields,
                    **common,
                    **_extra(request, lin, commit),
                    genealogy_id=gid,
                    lineage_id=lineage_id,
                    clone_class_id="",
                    version_sha=sha,
                    **time_fields(commit.committed_datetime, request.period_label),
                    committed_at_source="git",
                    commit_author=commit.author.name,
                    change_pattern="same",
                    evolution_pattern="subtraction",
                    state="dead",
                    fragments=[],
                    n_fragments=0,
                    birth_type="",
                    death_type=lin["death"],
                )
            )
    order = {sha: i for i, sha in enumerate(versions)}
    rows.sort(key=lambda r: (order[r["version_sha"]], int(r["genealogy_id"] or 0), r["lineage_id"]))
    return rows


def _extra(request: GenealogyRequest, lineage: dict, commit) -> dict:
    """`selection`, plus the MeClonDe fields (death label, threshold) for 004 runs."""
    extra = {"selection": selection_value(request, commit.committed_datetime)}
    if request.is_meclonde:
        extra |= {
            "death_label": lineage["death"] or "None",
            "threshold": request.detector.threshold,
        }
    return extra


# --------------------------------------------------------------------------- extractor


class OmniCCGExtractor:
    name = "omniccg"

    def __init__(self, binary: str = "omniccg", timeout_s: int = 21600, token: str | None = None):
        self.binary, self.timeout_s, self.token = binary, timeout_s, token
        self._reset()

    def _reset(self) -> None:
        self.density: dict[str, float] = {}
        self.analyzed: list[tuple[str, str]] = []  # (window label, sha7) from githistory.txt
        self.pair_files: dict[str, Path] = {}  # sha7 -> meclonde-pairs file (004)
        self.provenance: dict[str, str] = {}

    def config(self, request: GenealogyRequest) -> dict:
        # Absolute paths: OmniCCG runs NiCad from NiCad's own directory.
        work = Path(request.work_dir).resolve()
        if request.is_meclonde and request.selection == "commits":
            user = {
                "commits": list(request.versions),
                "language": request.language,
                "clone_detector": "meclonde",
                "merge_commit": False,
            }
        elif request.is_meclonde:
            user = {
                "since": request.since.isoformat(),
                "until": request.until.isoformat(),
                "every_days": request.every_days,
                "language": request.language,
                "clone_detector": "meclonde",
                "merge_commit": False,
            }
        else:
            user = {
                "since": request.since.isoformat(),
                "until": request.until.isoformat(),
                "period": request.period,
                "language": request.language,
                "clone_detector": request.detector.name,
            }
        config = {
            "git_repository": request.git_url,
            "local_path": str(Path(request.repo_path).resolve()),
            "user_settings": user,
            "output_path": str(work / "output"),
            "work_dir": str(work / "work"),
        }
        if request.is_meclonde:
            config["meclonde"] = request.detector.meclonde_section()
        return config

    def _check_mode(self, request: GenealogyRequest) -> None:
        repo_name = request.repo_full_name
        if request.is_meclonde and request.selection == "commits":
            if not request.versions:
                raise GenealogyError(repo_name, "", "MeClonDe runs with commits need versions")
            if "--commits" not in _help(self.binary):
                raise GenealogyError(repo_name, "", "installed OmniCCG lacks --commits")
            return
        if request.is_meclonde:
            if request.selection != "every_days" or not request.every_days or not request.since:
                raise GenealogyError(repo_name, "", "MeClonDe runs need since and every_days")
            if "--every-days" not in _help(self.binary):
                raise GenealogyError(repo_name, "", "installed OmniCCG lacks --every-days")
            return
        if request.selection != "period":
            raise GenealogyError(repo_name, "", "this pipeline runs OmniCCG with --period only")
        if "--period" not in _help(self.binary):
            raise GenealogyError(repo_name, "", "installed OmniCCG lacks --period")

    def _check_threshold(self, request: GenealogyRequest) -> None:
        """The threshold MeClonDe used must be the request's (a calibrated one is not sent)."""
        expected, used = request.detector.threshold, self.provenance.get("meclonde_threshold")
        if expected is None or not used:
            return
        if abs(float(used) - expected) > 1e-9:
            raise GenealogyError(
                request.repo_full_name, "", f"MeClonDe used threshold {used}, expected {expected}"
            )
        source = request.detector.threshold_source
        if source and self.provenance.get("threshold_source") not in ("", source):
            raise GenealogyError(
                request.repo_full_name,
                "",
                f"threshold source {self.provenance['threshold_source']}, expected {source}",
            )

    def extract(self, request: GenealogyRequest) -> list[dict]:
        self._reset()
        repo_name = request.repo_full_name
        self._check_mode(request)
        work = Path(request.work_dir)
        output = work / "output"
        shutil.rmtree(output, ignore_errors=True)
        work.mkdir(parents=True, exist_ok=True)
        config_path = work / "config.json"
        config_path.write_text(json.dumps(self.config(request), indent=2) + "\n")

        env = dict(os.environ)
        if self.token:
            env["GITHUB_TOKEN"] = self.token
        try:
            proc = subprocess.run(
                [shutil.which(self.binary) or self.binary, "--config", str(config_path)],
                capture_output=True,
                text=True,
                timeout=self.timeout_s,
                env=env,
            )
        except subprocess.TimeoutExpired as exc:
            raise GenealogyError(repo_name, "", f"timeout after {self.timeout_s}s") from exc
        (work / "omniccg.log").write_text(proc.stdout + "\n--- stderr ---\n" + proc.stderr)
        if proc.returncode != 0:
            tail = " ".join((proc.stderr or proc.stdout).split())[-300:]
            raise GenealogyError(repo_name, "", f"omniccg exit {proc.returncode}: {tail}")

        base = work / "work" / Path(request.repo_path).name
        history = parse_githistory(base / "githistory.txt", labeled=request.selection != "commits")
        self.analyzed = history
        if [sha7 for _, sha7 in history] != [v[:7] for v in request.versions]:
            raise GenealogyError(repo_name, "", "OmniCCG versions differ from the pipeline replica")
        self.provenance = {"omniccg_commit": omniccg_version(self.binary)}
        if request.is_meclonde:
            self.pair_files = pair_files(base / "aggregated_results")
            self.provenance |= parse_meclonde_record(output / "meclonde-settings.json")
            self._check_threshold(request)

        data = output / "ccg_data.xml"
        if not data.exists():
            return []  # OmniCCG found no clones: the caller records `no_clones`
        density = parse_clone_density(output / "ccg_metrics.xml", len(request.versions))
        self.density = {request.versions[nr - 1]: d for nr, d in density.items()}
        return expand_lineages(parse_ccg_data(data), request, Repo(request.repo_path), self.name)
