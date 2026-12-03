"""The document corpus (decision D-055; DESIGN-WEEK3 4.1).

Table notes, calendar events and past incidents are Markdown files with YAML front
matter in corpus/<dataset>/. Metric definitions are not written by hand: they are made
from the dataset config, one per metric version, so a definition document always says
what the code computes. Corpus text is untrusted data: it reaches the model inside
<data>, never as an instruction (CLAUDE.md).
"""

from datetime import date, timedelta
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, ValidationError

from agent.config import DatasetConfig, resolve
from agent.paths import repo_root
from agent.period import Period

Kind = Literal["definition", "table_note", "event", "incident"]


class Doc(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    kind: Kind
    title: str
    valid_from: date | None
    valid_to: date | None
    simulated: bool
    published: date | None = None  # the day it became public, when not valid_from (D-082)
    metric: str | None = None  # definitions only
    body: str


def _parse(path: Path) -> Doc:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        raise ValueError(f"{path.name}: no front matter (a file must start with ---)")
    head, sep, body = text[4:].partition("\n---\n")
    if not sep:
        raise ValueError(f"{path.name}: the front matter has no closing ---")
    try:
        return Doc(**(yaml.safe_load(head) or {}), body=body.strip())
    except (ValidationError, TypeError, yaml.YAMLError) as err:
        raise ValueError(f"{path.name}: {err}") from err


def load_corpus(folder: Path) -> list[Doc]:
    """Every document in `folder` (README.md aside), in file-name order."""
    return [_parse(p) for p in sorted(folder.glob("*.md")) if p.name != "README.md"]


def corpus_docs(config: DatasetConfig) -> list[Doc]:
    """A world's whole corpus: the dataset's files (none for a dataset without a folder)
    and the definitions of this config's metric versions."""
    return load_corpus(repo_root() / "corpus" / config.dataset) + definition_docs(config)


def definition_docs(config: DatasetConfig) -> list[Doc]:
    """One definition per metric version, each ending the day before the next begins."""
    period = Period(config.grain)
    out = []
    for name, m in config.metrics.items():
        starts = [(m.version, m.valid_from)] + [(v.version, v.valid_from) for v in m.versions]
        for i, (version, start) in enumerate(starts):
            end = starts[i + 1][1] - timedelta(days=1) if i + 1 < len(starts) else None
            d = resolve(m, start)
            value = d.numerator if d.denominator is None else f"{d.numerator} / {d.denominator}"
            out.append(
                Doc(
                    id=f"definition-{name}-v{version}",
                    kind="definition",
                    title=f"{name}, definition version {version}",
                    valid_from=start,
                    valid_to=end,
                    simulated=False,
                    metric=name,
                    body=(
                        f"Metric {name}, version {version}, in force from {start}"
                        + (f" to {end}" if end else "")
                        + f". A {d.kind} over the {d.source} view: {value}"
                        + (f", counting only rows where {d.filter}" if d.filter else "")
                        + ". "
                        + period.t("row_belongs", column=d.date_column)
                        + (
                            " Its change is measured in percentage points."
                            if d.change_as == "points"
                            else ""
                        )
                        + f" It can be cut by {', '.join(d.dimensions)}, and is built from the "
                        f"tables {', '.join(d.depends_on)}."
                    ),
                )
            )
    return out
