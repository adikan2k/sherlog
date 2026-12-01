"""The one door to the model (decision D-033).

Every model call goes through `complete(schema, system, user, step=...)`, which:
  - answers from an on-disk cache when the same call was made before. The key includes
    the run number, so three runs of a case are three real samples, not one reused;
  - refuses a call that would push spending past the budget;
  - retries rate limits and dropped connections with backoff, then gives up cleanly;
  - parses the reply into a Pydantic model (structured outputs), and treats a refusal
    or an empty reply as "model unavailable";
  - charges the real cost, computed from the token counts and the prices in
    semantic/models.yaml.
Tests use FakeClient, which plays back scripted replies and never touches the network.
"""

import hashlib
import json
import os
import threading
from pathlib import Path
from typing import Protocol, TypeVar

import openai
import yaml
from pydantic import BaseModel
from tenacity import (
    RetryError,
    Retrying,
    retry_if_exception_type,
    stop_after_attempt,
    wait_random_exponential,
)

from agent.paths import repo_root

T = TypeVar("T", bound=BaseModel)


class BudgetExceeded(RuntimeError):
    """The next call would spend more than this run may."""


class ModelUnavailable(RuntimeError):
    """The model could not give a usable answer: errors after retries, or a refusal."""


class Usage(BaseModel):
    input_tokens: int
    cached_tokens: int
    output_tokens: int
    usd: float  # what the call cost (or would cost again, for a cache hit)
    cached: bool = False  # True when the reply came from the on-disk cache, for free


class Budget:
    """Dollars a run may spend. A run's budget may sit under a total (the whole eval):
    a call must fit both, spending counts against both, and a call the total refuses
    marks the total exhausted, which is how the eval runner knows to stop."""

    def __init__(self, max_usd: float, parent: "Budget | None" = None):
        self.max_usd = max_usd
        self.parent = parent
        self.spent = 0.0
        self.exhausted = False  # set when a call was refused for money
        self.refused_by_parent = False  # the total, not this budget, refused a call (review I4)
        self._lock = threading.Lock()  # runs in parallel share the total (D-060)

    def would_exceed(self, usd: float) -> bool:
        if self.parent is not None and self.parent.would_exceed(usd):
            self.parent.exhausted = True
            self.refused_by_parent = True
            return True
        with self._lock:
            return self.spent + usd > self.max_usd

    def charge(self, usd: float) -> None:
        with self._lock:
            self.spent += usd
        if self.parent is not None:
            self.parent.charge(usd)


def load_prices(path: Path | None = None) -> dict:
    path = path or repo_root() / "semantic" / "models.yaml"
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def cost(prices: dict, input_tokens: int, cached_tokens: int, output_tokens: int) -> float:
    """US dollars for one call. Cached input tokens are billed at the cached price."""
    fresh = input_tokens - cached_tokens
    return (
        fresh * prices["input"]
        + cached_tokens * prices["cached_input"]
        + output_tokens * prices["output"]
    ) / 1_000_000


class LLMClient(Protocol):
    usage: list[Usage]

    def complete(self, schema: type[T], system: str, user: str, *, step: str) -> T: ...


_LOCKS: dict[str, threading.Lock] = {}
_LOCKS_GUARD = threading.Lock()


def _key_lock(key: str) -> threading.Lock:
    """One lock per cached prompt, shared by every client in the process."""
    with _LOCKS_GUARD:
        return _LOCKS.setdefault(key, threading.Lock())


def cache_key(model: str, schema: type[BaseModel], system: str, user: str, run_index: int) -> str:
    """The name a reply is cached under: everything that shapes it, nothing else."""
    payload = json.dumps(
        [model, system, user, schema.model_json_schema(), run_index], sort_keys=True
    )
    return hashlib.sha256(payload.encode()).hexdigest()


class ReplayMiss(RuntimeError):
    """A prompt with no recorded reply: the gate fails rather than call the API (D-067)."""


class ReplayClient:
    """Answers only from recorded replies (the CI gate, D-067); never calls the API."""

    def __init__(self, model: str, cache_dir: Path, run_index: int):
        self.model, self.cache_dir, self.run_index = model, cache_dir, run_index
        self.usage: list[Usage] = []

    def complete(self, schema: type[T], system: str, user: str, *, step: str) -> T:
        path = (
            self.cache_dir / f"{cache_key(self.model, schema, system, user, self.run_index)}.json"
        )
        if not path.is_file():
            raise ReplayMiss(
                f"step {step}: no recorded reply for this prompt; if the change is meant, "
                "re-record with: SHERLOG_RECORD_SMOKE=1 SHERLOG_ALLOW_API=1 "
                "uv run pytest tests/test_smoke_gate.py"
            )
        cached = json.loads(path.read_text(encoding="utf-8"))
        self.usage.append(Usage(**{**cached["usage"], "cached": True}))
        return schema.model_validate(cached["output"])


class OpenAIClient:
    def __init__(
        self,
        model: str,
        prices: dict,
        cache_dir: Path,
        run_index: int,
        budget: Budget,
        sdk=None,
        tracer=None,
        retry_on: tuple[type[BaseException], ...] | None = None,
        max_attempts: int = 5,
        wait_max: float = 30.0,
    ):
        if sdk is None:
            if os.environ.get("SHERLOG_ALLOW_API") != "1":
                raise ModelUnavailable(
                    "real API calls are off; set SHERLOG_ALLOW_API=1 for an eval run"
                )
            import openai

            sdk = openai.OpenAI()
        if retry_on is None:
            import openai

            retry_on = (openai.RateLimitError, openai.APITimeoutError, openai.APIConnectionError)
        self.model, self.prices, self.cache_dir = model, prices, cache_dir
        self.run_index, self.budget, self.sdk, self.tracer = run_index, budget, sdk, tracer
        self.retry_on, self.max_attempts, self.wait_max = retry_on, max_attempts, wait_max
        self.usage: list[Usage] = []
        cache_dir.mkdir(parents=True, exist_ok=True)

    def _key(self, schema: type[BaseModel], system: str, user: str) -> str:
        return cache_key(self.model, schema, system, user, self.run_index)

    def _estimate(self, system: str, user: str) -> float:
        return cost(self.prices, (len(system) + len(user)) // 4, 0, 1000)

    def complete(self, schema: type[T], system: str, user: str, *, step: str) -> T:
        path = self.cache_dir / f"{self._key(schema, system, user)}.json"
        # one call per prompt even when runs share it in parallel (review I3): the second
        # thread waits, then reads the first one's reply from the cache
        with _key_lock(str(path)):
            return self._complete(path, schema, system, user, step)

    def _complete(self, path: Path, schema: type[T], system: str, user: str, step: str) -> T:
        if path.is_file():
            cached = json.loads(path.read_text(encoding="utf-8"))
            self.usage.append(Usage(**{**cached["usage"], "cached": True}))
            return schema.model_validate(cached["output"])

        if self.budget.would_exceed(self._estimate(system, user)):
            self.budget.exhausted = True
            raise BudgetExceeded(
                f"step {step}: the next call would pass the ${self.budget.max_usd:.2f} budget"
            )
        try:
            for attempt in Retrying(
                retry=retry_if_exception_type(self.retry_on),
                wait=wait_random_exponential(min=0, max=self.wait_max),
                stop=stop_after_attempt(self.max_attempts),
                reraise=False,
            ):
                with attempt:
                    response = self.sdk.responses.parse(
                        model=self.model,
                        input=[
                            {"role": "system", "content": system},
                            {"role": "user", "content": user},
                        ],
                        text_format=schema,
                    )
        except RetryError as error:
            raise ModelUnavailable(f"step {step}: {error.last_attempt.exception()}") from error
        except (openai.OpenAIError, ValueError) as error:
            # a server error, a refused request, a cut-off reply or one that fails its schema:
            # the step ends as "model unavailable", never as a crash (final review I4)
            raise ModelUnavailable(f"step {step}: {type(error).__name__}: {error}") from error

        parsed = response.output_parsed
        if parsed is None:
            raise ModelUnavailable(f"step {step}: the model refused or returned nothing")
        u = response.usage
        cached_tokens = getattr(getattr(u, "input_tokens_details", None), "cached_tokens", 0) or 0
        usd = cost(self.prices, u.input_tokens, cached_tokens, u.output_tokens)
        usage = Usage(
            input_tokens=u.input_tokens,
            cached_tokens=cached_tokens,
            output_tokens=u.output_tokens,
            usd=usd,
        )
        self.budget.charge(usd)
        self.usage.append(usage)
        partial = path.with_suffix(f".{threading.get_ident()}.tmp")
        partial.write_text(
            json.dumps({"output": parsed.model_dump(mode="json"), "usage": usage.model_dump()}),
            encoding="utf-8",
        )
        os.replace(partial, path)  # a reader never sees half a file (review I3)
        return parsed


class FakeClient:
    """Plays back scripted replies per step. An Exception in the script is raised instead."""

    def __init__(self, script: dict[str, list]):
        self.script = {step: list(replies) for step, replies in script.items()}
        self.calls: list[dict] = []
        self.usage: list[Usage] = []

    def complete(self, schema: type[T], system: str, user: str, *, step: str) -> T:
        self.calls.append({"step": step, "system": system, "user": user})
        replies = self.script.get(step) or []
        if not replies:
            raise ModelUnavailable(f"the fake client has no reply scripted for step {step}")
        reply = replies.pop(0)
        if isinstance(reply, BaseException):
            raise reply
        self.usage.append(Usage(input_tokens=0, cached_tokens=0, output_tokens=0, usd=0.0))
        return reply
