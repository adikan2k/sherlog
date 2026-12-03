"""The airline dataset's config (D-082): real flights, simulated owners, a calendar and notes
that each say when they became public. No raw data is needed for these checks."""

from datetime import date

import yaml

from agent.calendar import load_events
from agent.config import load_config
from agent.corpus import load_corpus
from agent.paths import repo_root

ROOT = repo_root()
CONFIG = load_config(ROOT / "semantic" / "airline")
OWNERS = yaml.safe_load((ROOT / "context" / "airline" / "owners.yaml").read_text(encoding="utf-8"))
WINDOW_END = date(2023, 1, 10)


def test_the_airline_config_loads():
    assert CONFIG.grain == "day"
    assert set(CONFIG.metrics) == {"flights", "cancellation_rate", "late_arrival_rate"}
    for m in CONFIG.metrics.values():
        assert set(m.dimensions) == {"airline", "origin_region", "departure_time", "distance"}
    assert CONFIG.replay.table == "ontime"
    assert CONFIG.tables["ontime"].source == "landing"
    assert CONFIG.tables["ontime"].primary_key == ["flight_id"]


def test_every_owner_is_a_listed_team():
    teams = set(OWNERS["teams"])
    named = [*OWNERS["metrics"].values(), *OWNERS["tables"].values(), *OWNERS["pipelines"].values()]
    named += [*OWNERS["dimensions"].values()]
    named += [t for seg in OWNERS["segments"].values() for t in seg.values()]
    assert set(named) <= teams
    assert set(OWNERS["metrics"].values()) == {"operations-desk"}
    assert OWNERS["segments"]["airline"]["WN"] == "wn-desk"


def test_every_event_and_note_has_a_source_and_a_public_date():
    events = load_events(ROOT / "context" / "airline")
    assert events and all(e.source for e in events)
    storm = [e for e in events if "storm" in e.id]
    assert len(storm) == 1 and storm[0].public_from is not None
    notes = load_corpus(ROOT / "corpus" / "airline")
    assert notes and all((n.published or n.valid_from) for n in notes)
    assert all("http" in n.body for n in notes if not n.simulated)


def test_a_note_published_after_the_window_exists():
    notes = load_corpus(ROOT / "corpus" / "airline")
    assert any((n.published or n.valid_from) > WINDOW_END for n in notes)


def test_the_calibration_periods_end_in_november():
    ev = yaml.safe_load((ROOT / "evals" / "datasets" / "airline.yaml").read_text(encoding="utf-8"))
    assert ev["periods"] and all(p["end"] <= date(2022, 11, 30) for p in ev["periods"])
