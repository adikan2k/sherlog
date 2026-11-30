"""Turns a case file into a database and a company context (decision D-022).

The result is cached in a folder named by a hash of the recipe, the base data's
fingerprint and the rest of the setup (config, context files, template code), so
a case is built once and any change to these rebuilds it. A DONE file, holding
the labels the template produced, is written last; a folder without one is
rebuilt from scratch, and every cache hit re-checks the labels.
"""

import hashlib
import inspect
import json
import random
import shutil
from dataclasses import dataclass
from pathlib import Path

import duckdb
import yaml

from agent.config import DatasetConfig
from evals.recipes import Case, EvalConfig, Labels
from evals.simulate import build_context
from evals.templates import TEMPLATES
from evals.templates.base import Applied, DrawEnv, simple_weeks


class BuildError(RuntimeError):
    """The case cannot be built as written."""


@dataclass(frozen=True)
class BuiltCase:
    db_path: Path
    context_dir: Path


def setup_digest(
    config: DatasetConfig,
    eval_config: EvalConfig,
    context_src: Path,
    template_name: str,
    templates=TEMPLATES,
) -> str:
    """A hash of everything besides the recipe that shapes a built case (final review, 1):
    the dataset and eval config, the committed context files, and the code that plants
    the change and writes the context. Any edit to these rebuilds the case."""
    import evals.simulate
    import evals.templates.base

    digest = hashlib.sha256()
    digest.update(config.model_dump_json().encode())
    digest.update(eval_config.model_dump_json().encode())
    for name in ("owners.yaml", "changelog.jsonl"):
        path = context_src / name
        digest.update(path.read_bytes() if path.is_file() else b"")
    template_file = inspect.getsourcefile(templates[template_name].apply)
    for source in (template_file, evals.templates.base.__file__, evals.simulate.__file__):
        digest.update(Path(source).read_bytes())
    return digest.hexdigest()


def recipe_hash(case: Case, base_fingerprint: str, setup: str = "") -> str:
    """Same recipe on the same base data and setup -> same hash. Id and labels don't count."""
    recipe = case.model_dump(
        mode="json", include={"dataset", "template", "seed", "alert", "params"}
    )
    payload = json.dumps(
        {"recipe": recipe, "base": base_fingerprint, "setup": setup}, sort_keys=True
    )
    return hashlib.sha256(payload.encode()).hexdigest()[:16]


def base_fingerprint(base_db: Path) -> str:
    with duckdb.connect(str(base_db), read_only=True) as con:
        return con.execute("SELECT value FROM _meta WHERE key = 'fingerprint'").fetchone()[0]


def materialise(
    case: Case,
    config: DatasetConfig,
    eval_config: EvalConfig,
    base_db: Path,
    context_src: Path,
    folder: Path,
    templates=TEMPLATES,
) -> tuple[BuiltCase, Applied]:
    """Build a case into folder from scratch and return what the template applied.

    It does not check labels and does not write DONE; the caller decides whether
    the build is kept (build_case after the label check, the generator after the
    self-check).
    """
    built = BuiltCase(db_path=folder / "case.duckdb", context_dir=folder / "context")
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir(parents=True)
    shutil.copy(base_db, built.db_path)

    owners = yaml.safe_load((context_src / "owners.yaml").read_text(encoding="utf-8"))
    template = templates[case.template]
    with (
        duckdb.connect(str(base_db), read_only=True) as base_con,
        duckdb.connect(str(built.db_path)) as con,
    ):
        env = DrawEnv(
            config=config,
            eval_config=eval_config,
            owners=owners,
            base_con=base_con,
            rng=random.Random(f"{case.seed}:apply"),
            weeks=lambda metric: simple_weeks(config, eval_config),
        )
        applied = template.apply(con, case.alert, case.params, env)
        build_context(
            con,
            config,
            context_src,
            built.context_dir,
            seed=eval_config.context_seed,
            extra_changes=applied.extra_changes,
            pipeline_edits=applied.pipeline_edits,
        )
    return built, applied


def build_case(
    case: Case,
    config: DatasetConfig,
    eval_config: EvalConfig,
    base_db: Path,
    context_src: Path,
    out_root: Path,
) -> BuiltCase:
    """Build a case from its file, or reuse the cached build. The labels must match either way.

    DONE holds the labels the template produced, so a cache hit is checked too."""
    setup = setup_digest(config, eval_config, context_src, case.template)
    folder = out_root / recipe_hash(case, base_fingerprint(base_db), setup)
    built = BuiltCase(db_path=folder / "case.duckdb", context_dir=folder / "context")
    if (folder / "DONE").is_file():
        produced = Labels.model_validate_json((folder / "DONE").read_text(encoding="utf-8"))
        _check_labels(case, produced)
        return built
    built, applied = materialise(case, config, eval_config, base_db, context_src, folder)
    _check_labels(case, applied.labels)
    (folder / "DONE").write_text(applied.labels.model_dump_json(), encoding="utf-8")
    return built


def _check_labels(case: Case, produced: Labels) -> None:
    if produced != case.labels:
        raise BuildError(
            f"case {case.id}: the labels the template produced differ from the case file's\n"
            f"  template: {produced.model_dump_json()}\n"
            f"  case:     {case.labels.model_dump_json()}"
        )
