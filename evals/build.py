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

from agent import paths
from agent.config import DatasetConfig, load_config
from agent.period import check_start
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
    config_dir: Path  # this case's dataset.yaml and metrics.yaml (D-028)
    dashboards_dir: Path  # this case's dashboard queries


def _built(folder: Path) -> BuiltCase:
    return BuiltCase(
        db_path=folder / "case.duckdb",
        context_dir=folder / "context",
        config_dir=folder / "semantic",
        dashboards_dir=folder / "dashboards",
    )


def _sources(dataset: str, config_src: Path | None, dashboards_src: Path | None):
    return (
        config_src or paths.dataset_dir(dataset),
        dashboards_src or paths.dashboards_dir(dataset),
    )


def _copy_config(config_src: Path, dashboards_src: Path, built: BuiltCase, patch: dict) -> None:
    """Copy the dataset's config and dashboard queries into the case, then apply the patch."""
    built.config_dir.mkdir(parents=True, exist_ok=True)
    for name in ("dataset.yaml", "metrics.yaml"):
        if (config_src / name).is_file():
            shutil.copy(config_src / name, built.config_dir / name)
    built.dashboards_dir.mkdir(parents=True, exist_ok=True)
    if dashboards_src.is_dir():
        for sql in sorted(dashboards_src.glob("*.sql")):
            shutil.copy(sql, built.dashboards_dir / sql.name)
    metric_patch = patch.get("metrics", {})
    if metric_patch:
        path = built.config_dir / "metrics.yaml"
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
        for name, change in metric_patch.items():
            metric = doc["metrics"][name]
            metric["versions"] = metric.get("versions", []) + change.get("versions", [])
        path.write_text(yaml.safe_dump(doc, sort_keys=False), encoding="utf-8")
    for metric, sql in patch.get("dashboards", {}).items():
        (built.dashboards_dir / f"{metric}.sql").write_text(sql, encoding="utf-8")


def setup_digest(
    config: DatasetConfig,
    eval_config: EvalConfig,
    context_src: Path,
    template_name: str,
    templates=TEMPLATES,
    dashboards_src: Path | None = None,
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
    if dashboards_src is not None and dashboards_src.is_dir():
        for sql in sorted(dashboards_src.glob("*.sql")):
            digest.update(sql.name.encode())
            digest.update(sql.read_bytes())
    corpus = paths.repo_root() / "corpus" / config.dataset  # the world's documents (D-056)
    for doc in sorted(corpus.glob("*.md")) if corpus.is_dir() else []:
        digest.update(doc.name.encode())
        digest.update(doc.read_bytes())
    import agent.corpus
    import agent.retrieve

    template_file = inspect.getsourcefile(templates[template_name].apply)
    sources = (template_file, evals.templates.base.__file__, evals.simulate.__file__)
    for source in (*sources, agent.corpus.__file__, agent.retrieve.__file__):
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
    config_src: Path | None = None,
    dashboards_src: Path | None = None,
) -> tuple[BuiltCase, Applied]:
    """Build a case into folder from scratch and return what the template applied.

    It does not check labels and does not write DONE; the caller decides whether
    the build is kept (build_case after the label check, the generator after the
    self-check).
    """
    built = _built(folder)
    config_src, dashboards_src = _sources(case.dataset, config_src, dashboards_src)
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
        # the case's own config first: its definitions are the ones indexed (D-056)
        _copy_config(config_src, dashboards_src, built, applied.config_patch)
        build_context(
            con,
            config,
            context_src,
            built.context_dir,
            seed=eval_config.context_seed,
            extra_changes=applied.extra_changes,
            pipeline_edits=applied.pipeline_edits,
            index_config=load_config(built.config_dir),
        )
    return built, applied


def build_case(
    case: Case,
    config: DatasetConfig,
    eval_config: EvalConfig,
    base_db: Path,
    context_src: Path,
    out_root: Path,
    config_src: Path | None = None,
    dashboards_src: Path | None = None,
) -> BuiltCase:
    """Build a case from its file, or reuse the cached build. The labels must match either way.

    DONE holds the labels the template produced, so a cache hit is checked too."""
    if problem := check_start(config.grain, case.alert.week_start):
        raise BuildError(f"case {case.id}: {problem}")
    config_src, dashboards_src = _sources(case.dataset, config_src, dashboards_src)
    setup = setup_digest(
        config, eval_config, context_src, case.template, dashboards_src=dashboards_src
    )
    folder = out_root / recipe_hash(case, base_fingerprint(base_db), setup)
    built = _built(folder)
    if (folder / "DONE").is_file():
        produced = Labels.model_validate_json((folder / "DONE").read_text(encoding="utf-8"))
        _check_labels(case, produced)
        return built
    built, applied = materialise(
        case,
        config,
        eval_config,
        base_db,
        context_src,
        folder,
        config_src=config_src,
        dashboards_src=dashboards_src,
    )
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
