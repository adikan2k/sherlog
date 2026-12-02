"""The document corpus (D-055): hand-written table notes, events and incidents, and
definitions generated from the dataset config, one per metric version."""

from datetime import date, timedelta
from itertools import pairwise

import pytest

from agent.calendar import load_events
from agent.config import MetricVersion, load_config
from agent.corpus import Doc, definition_docs, load_corpus
from agent.paths import repo_root

CORPUS = repo_root() / "corpus" / "olist"
CONFIG = load_config(repo_root() / "semantic" / "olist")


# what each real dataset's hand-written corpus holds (olist: DESIGN 4.1; online_retail: D-076)
EXPECTED = {
    "olist": {"docs": (20, 32), "incidents": (8, 10)},
    "online_retail": {"docs": (11, 11), "incidents": (3, 3)},
}


@pytest.fixture(scope="module", params=sorted(EXPECTED))
def dataset(request) -> str:
    return request.param


@pytest.fixture(scope="module")
def docs(dataset) -> list[Doc]:
    return load_corpus(repo_root() / "corpus" / dataset)


def with_version_two(config):
    """The olist config as a definition-change case world sees it: revenue gets a v2."""
    revenue = config.metrics["revenue"]
    v2 = MetricVersion(version=2, valid_from=date(2018, 3, 5), numerator="SUM(price)")
    metrics = {**config.metrics, "revenue": revenue.model_copy(update={"versions": [v2]})}
    return config.model_copy(update={"metrics": metrics})


def test_every_doc_has_valid_front_matter(docs, dataset):
    low, high = EXPECTED[dataset]["docs"]  # olist, with its 4 generated definitions: 25 to 35
    assert low <= len(docs) <= high
    assert len({d.id for d in docs}) == len(docs)
    for d in docs:
        assert d.title and d.body.strip(), d.id
        assert d.kind != "definition", "definitions are generated, not written (D-055)"
        if d.valid_from and d.valid_to:
            assert d.valid_from <= d.valid_to, d.id


def test_missing_field_is_refused(tmp_path):
    (tmp_path / "bad.md").write_text("---\nid: x\nkind: incident\n---\nNo title.\n", "utf-8")
    with pytest.raises(ValueError, match="bad.md"):
        load_corpus(tmp_path)


def test_broken_yaml_names_the_file(tmp_path):
    (tmp_path / "colon.md").write_text("---\ntitle: a: b\n---\nText.\n", "utf-8")
    with pytest.raises(ValueError, match="colon.md"):
        load_corpus(tmp_path)


def test_file_without_front_matter_is_refused(tmp_path):
    (tmp_path / "plain.md").write_text("Just text.\n", "utf-8")
    with pytest.raises(ValueError, match="front matter"):
        load_corpus(tmp_path)


def test_simulated_flag_matches_kind(docs):
    for d in docs:
        if d.kind in ("event", "table_note"):
            assert d.simulated is False, d.id
        if d.kind == "incident":
            assert d.simulated is True, d.id
            assert "simulated" in d.body.splitlines()[0].lower(), d.id  # it says so first


def test_incident_count(docs, dataset):
    low, high = EXPECTED[dataset]["incidents"]
    assert low <= sum(d.kind == "incident" for d in docs) <= high


def test_one_note_per_table_and_view(docs, dataset):
    config = load_config(repo_root() / "semantic" / dataset)
    noted = {d.id.removeprefix("table-") for d in docs if d.kind == "table_note"}
    assert noted == set(config.tables) | set(config.views)


def test_one_doc_per_calendar_event_with_its_dates(docs, dataset):
    events = {e.id: e for e in load_events(repo_root() / "context" / dataset)}
    assert events, dataset
    written = {d.id.removeprefix("event-"): d for d in docs if d.kind == "event"}
    assert set(written) == set(events)
    for key, e in events.items():
        assert (written[key].valid_from, written[key].valid_to) == (e.start, e.end), key


def test_every_metric_version_has_a_definition():
    config = with_version_two(CONFIG)
    defs = definition_docs(config)
    expected = {(name, 1) for name in config.metrics} | {("revenue", 2)}
    assert {(d.metric, int(d.id.rsplit("-v", 1)[1])) for d in defs} == expected
    assert all(d.kind == "definition" and d.simulated is False for d in defs)
    v2 = next(d for d in defs if d.id == "definition-revenue-v2")
    assert "SUM(price)" in v2.body and v2.valid_from == date(2018, 3, 5)


def test_valid_dates_do_not_overlap_for_one_metric():
    defs = definition_docs(with_version_two(CONFIG))
    v1 = next(d for d in defs if d.id == "definition-revenue-v1")
    v2 = next(d for d in defs if d.id == "definition-revenue-v2")
    assert v1.valid_to == v2.valid_from - timedelta(days=1) and v2.valid_to is None
    for name in CONFIG.metrics:
        mine = sorted((d for d in defs if d.metric == name), key=lambda d: d.valid_from)
        for a, b in pairwise(mine):
            assert a.valid_to < b.valid_from, name
