"""The investigation record: what every stage reads and adds to.

Only the Evidence part exists so far. The rest arrives with the baseline stage.
"""

from typing import Any

from pydantic import BaseModel


class Evidence(BaseModel):
    """How one reported number was produced, so it can be produced again.

    Either `queries` holds one SQL statement whose result is the number, or it
    holds the input queries and `function` names the pure Python function that
    turned their results into the number.
    """

    label: str
    queries: list[str]  # complete SQL text, dates written in, runnable as is
    function: str | None = None  # dotted name, for example "agent.stats.robust_band"
    result: Any = None
