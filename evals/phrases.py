"""How simulated business entries name a segment (decision D-063). Eval-side only: the
agent never reads this file, only the entries made from it. The words themselves are the
dataset's (evals/datasets/<dataset>_phrases.yaml); this module only puts them together.

Two forms. *Names* is what B1+'s rule reads (D-062): a state's name, a code written as
words, a price band's code. *Paraphrase* is what a person might write instead; B1+'s rule
cannot read it, and a test checks that for every phrase here. A segment with no
paraphrase is written by name.
"""

import functools
import random
from datetime import timedelta

import yaml

from agent.config import DatasetConfig
from agent.paths import repo_root
from agent.period import Period

# Changes that would cut a segment's business (traces and red herrings).
CUTS = [
    "Ended the free-shipping promotion for",
    "Raised shipping fees for",
    "Paused paid search ads for",
    "Switched the delivery partner for",
    "Removed the discount banner for",
    "Tightened fraud checks on",
]
# Changes that move no number (the background log's business entries).
HARMLESS = [
    "Refreshed product photos for",
    "Ran a customer survey among",
    "Updated the help page for",
    "Assigned a new account manager for",
    "Renewed the partner contract, terms unchanged, for",
    "Started planning next quarter's campaign for",
]


@functools.cache
def _bank(dataset: str) -> dict:
    """The dataset's phrase file (evals/datasets/<dataset>_phrases.yaml); empty if none."""
    path = repo_root() / "evals" / "datasets" / f"{dataset}_phrases.yaml"
    if not path.is_file():
        return {"words": {}, "kinds": {}, "paraphrases": {}}
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def paraphrases(dataset: str) -> dict[tuple[str, str], list[str]]:
    """(kind, segment) -> paraphrases; a kind is a dimension, or a name several share."""
    return {
        (kind, str(segment)): words
        for kind, segments in _bank(dataset)["paraphrases"].items()
        for segment, words in segments.items()
    }


def dimensions_of(dataset: str, kind: str, dimensions: list[str]) -> list[str]:
    """The dimensions a paraphrase kind serves."""
    kinds = _bank(dataset)["kinds"]
    return [d for d in dimensions if kinds.get(d, d) == kind]


def _name(dimension: str, segment: str, config: DatasetConfig) -> str:
    aliases = config.aliases.get(dimension, {}).get(segment)
    if aliases:
        return aliases[0]
    if not any(c.isalpha() for c in segment):  # a code with no letters: as is
        return f"the {segment} band"
    return segment.replace("_", " ")


def phrase(dimension: str, segment: str, form: str, variant: int, config: DatasetConfig) -> str:
    """The words an entry uses for one segment, with who or what it concerns."""
    bank = _bank(config.dataset)
    kind = bank["kinds"].get(dimension, dimension)
    options = paraphrases(config.dataset).get((kind, segment))
    words = (
        options[variant % len(options)]
        if form == "paraphrase" and options
        else _name(dimension, segment, config)
    )
    return bank["words"].get(dimension, "{}").format(words)


def describe(pairs: list[tuple[str, str]], trace: dict, config: DatasetConfig) -> str:
    """One entry's summary: the action, then the segment(s) it concerns."""
    words = [phrase(d, s, trace["form"], trace["variant"], config) for d, s in pairs]
    joined = " and ".join(words) if len({d for d, _ in pairs}) == 1 else ", for ".join(words)
    return f"{trace['action']} {joined}"


def draw_trace(rng: random.Random, actions: list[str] = CUTS) -> dict:
    """The trace's form, action, wording and date, drawn from the case's seed."""
    return {
        "form": rng.choice(["names", "paraphrase"]),
        "action": rng.choice(actions),
        "variant": rng.randrange(2),
        "days_before": rng.randint(0, 6),
    }


def entry(week_start, dimension: str, summary: str, days_before: int, owners: dict) -> dict:
    return {
        "date": (week_start - timedelta(days=days_before)).isoformat(),
        "kind": "business_change",
        "object": f"business:{dimension}",
        "summary": summary,
        "team": owners["dimensions"][dimension],
        "simulated": True,
    }


def _draw_background(config: DatasetConfig, owners: dict, seed: int, n: int = 60):
    """n harmless business entries over the data period, with the form each was drawn in."""
    rng = random.Random(f"{seed}:business")
    dims = sorted({d for m in config.metrics.values() for d in m.dimensions})
    keys = [
        (d, segment)
        for kind, segment in sorted(paraphrases(config.dataset))
        for d in dimensions_of(config.dataset, kind, dims)
    ]
    days = (Period(config.grain).end(config.data_end) - config.data_start).days + 1
    out = []
    for _ in range(n):
        dimension, segment = rng.choice(keys)
        trace = draw_trace(rng, HARMLESS)
        day = config.data_start + timedelta(days=rng.randrange(days))
        summary = describe([(dimension, segment)], trace, config)
        out.append((entry(day, dimension, summary, 0, owners), trace["form"], (dimension, segment)))
    return out


def background_business(config: DatasetConfig, owners: dict, seed: int, n: int = 60) -> list[dict]:
    """n harmless business entries for the background log (D-063)."""
    return [e for e, _, _ in _draw_background(config, owners, seed, n)]


def background_named(config: DatasetConfig, owners: dict, seed: int, n: int = 60):
    """(date, text, dimension, segment) of each harmless business entry: the claim test's
    backtest reads them (D-064)."""
    return [
        (e["date"], e["summary"], *pair) for e, _, pair in _draw_background(config, owners, seed, n)
    ]


# The v2 cases' messy notes (D-086): evals/datasets/<dataset>_v2_phrases.yaml. B1+'s rule
# reads none of them (tests/test_v2_phrases.py), and a note names no dimension and no owner.
MESSY_TEAM = "ops-chat"  # who writes in the chat: never a dimension's owner


@functools.cache
def _messy_bank(dataset: str) -> dict:
    path = repo_root() / "evals" / "datasets" / f"{dataset}_v2_phrases.yaml"
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def messy_words(config: DatasetConfig) -> dict[str, dict[str, list[str]]]:
    """dimension -> segment -> the messy forms a note may use for it."""
    return {
        d: {str(s): forms for s, forms in segments.items()}
        for d, segments in _messy_bank(config.dataset)["messy"].items()
    }


def messy_actions(config: DatasetConfig, kind: str) -> list[str]:
    """The action lines of one kind: "cuts", "reasons" or "loud" ({who}, {when})."""
    return _messy_bank(config.dataset)[kind]


def messy_phrase(dimension: str, segment: str, rng: random.Random, config: DatasetConfig) -> str:
    """One messy form for a segment, drawn from the case's seed; KeyError if it has none."""
    return rng.choice(messy_words(config)[dimension][segment])


def messy_text(action: str, who: str, rng: random.Random, config: DatasetConfig) -> str:
    """The action, about `who`, with a loose date, buried among unrelated chatter."""
    bank = _messy_bank(config.dataset)
    line = action.format(who=who, when=rng.choice(bank["when"]))
    lines = [line, rng.choice(bank["chatter"])]
    rng.shuffle(lines)
    return f"{rng.choice(bank['hello'])}. " + ". ".join(lines)


def messy_note(week_start, text: str, days_before: int) -> dict:
    """A change-log entry for a messy note: no dimension in its object, no owner as its team."""
    return {
        "date": (week_start - timedelta(days=days_before)).isoformat(),
        "kind": "business_change",
        "object": "business:general",
        "summary": text,
        "team": MESSY_TEAM,
        "simulated": True,
    }
