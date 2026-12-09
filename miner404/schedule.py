"""Schedule algebra for the rewrite chain.

A chain is described as a small program over *phases* instead of a flat list of steps. Each phase carries a routing
signature (model family, reasoning effort, recovery route), a focus lattice and an edit mode; the compiler lowers the
program into the concrete ``Step`` tuple the pipeline executes. Lowering is pure and deterministic, so a compiled
schedule can be compared structurally with any hand-written plan (``assert_equivalent``).

Terminology
-----------
route      (model, effort) pair used for the primary rewrite of a step
recovery   (model, effort) pair the pipeline falls back to when the primary call cannot be afforded
lattice    ordered tuple of focus names; with one survivor only the first element is ever taken
mode       "full" (the whole module is rewritten) or "edit" (search/replace edit blocks against the module)
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Callable, Iterable

from .pipeline import Draft, StagePlan, Step

SOL = "gpt-6.2-sol"
ASTRA = "gpt-6.2-astra"

Route = tuple[str, str]


@dataclass(frozen=True)
class Signature:
    """Routing signature of one phase."""
    route: Route
    recovery: Route | None = None

    def lower(self) -> dict:
        return {"rewrites": (self.route,), "fallback": self.recovery}


@dataclass(frozen=True)
class Phase:
    """One phase of the program: ``span`` consecutive steps sharing a signature, lattice and mode."""
    signature: Signature
    span: int = 1
    lattice: tuple[str, ...] = ()
    mode: str = "full"
    annotate: Callable[[int], str] | None = None
    gate: tuple[str, ...] = ("gate",)
    views: int | None = None

    def lower(self, origin: int) -> list[Step]:
        steps = []
        for offset in range(self.span):
            extra = {} if self.views is None else {"gate_views": self.views}
            steps.append(Step(focus=self.lattice, patch=self.mode == "edit", info=self.gate,
                              nudge=self.annotate(origin + offset) if self.annotate else "", **self.signature.lower(), **extra))
        return steps


@dataclass(frozen=True)
class Program:
    phases: tuple[Phase, ...]
    drafts: tuple[Draft, ...] = field(default_factory=tuple)

    def compile(self) -> tuple[Step, ...]:
        out: list[Step] = []
        for phase in self.phases:
            out.extend(phase.lower(len(out)))
        return tuple(out)


def project(steps: Iterable[Step], keep_full: int, keep_edit: int) -> tuple[Step, ...]:
    """Budget projection: the first ``keep_full`` full rewrites followed by the first ``keep_edit`` edit steps."""
    steps = tuple(steps)
    full = [s for s in steps if not s.patch][:keep_full]
    edit = [s for s in steps if s.patch][:keep_edit]
    return tuple(full) + tuple(edit)


def reroute(steps: tuple[Step, ...], index: int, signature: Signature) -> tuple[Step, ...]:
    """Replace the routing signature of one step, keeping everything else."""
    out = list(steps)
    out[index] = replace(out[index], **signature.lower())
    return tuple(out)


def refocus(steps: tuple[Step, ...], index: int, lattice: tuple[str, ...]) -> tuple[Step, ...]:
    out = list(steps)
    out[index] = replace(out[index], focus=lattice)
    return tuple(out)


def promote(steps: tuple[Step, ...], source: Route, target: Route) -> tuple[Step, ...]:
    """Rewrite every primary route ``source`` to ``target`` (used to fold the unavailable max effort into xhigh)."""
    return tuple(replace(s, rewrites=(target,)) if s.rewrites == (source,) else s for s in steps)


def lower_plan(base: StagePlan, *, keep_full: int, keep_edit: int, head: Signature, second_lattice: tuple[str, ...],
               draft: Draft) -> StagePlan:
    """The 3-credit-unit lowering used by this build: fold max into xhigh, project onto the budget, reroute the head step
    and pin the second step's lattice, with a single plain draft."""
    steps = promote(base.steps, (SOL, "max"), (SOL, "xhigh"))
    steps = project(steps, keep_full, keep_edit)
    steps = reroute(steps, 0, head)
    steps = refocus(steps, 1, second_lattice)
    return replace(base, drafts=(draft,), draft_keep=1, steps=steps)


def assert_equivalent(a: StagePlan, b: StagePlan) -> None:
    """Structural equality of two plans (drafts, survivors kept, every step field)."""
    assert a.drafts == b.drafts and a.draft_keep == b.draft_keep, (a.drafts, b.drafts)
    assert len(a.steps) == len(b.steps), (len(a.steps), len(b.steps))
    for index, (x, y) in enumerate(zip(a.steps, b.steps)):
        assert x == y, (index, x, y)
