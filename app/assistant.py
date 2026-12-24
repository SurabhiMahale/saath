"""The safe path from a message to an answer, as a LangGraph workflow. The order is fixed, so no step can be skipped.

danger -> privacy -> understand -> refuse
                                -> search -> fit -> write -> check -> done
                                    ^         |       ^        |
                                    +- once --+       +- once -+

Run: python -m app.assistant "message" [--on 2023-05-10]
"""

import argparse
import logging
import os
import re
import sys
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
from dataclasses import dataclass, field
from datetime import date
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from app import deadlines, offline, trace
from app.applicability import add_companions, check_fit
from app.guardrails.danger import danger_phrase, self_harm_phrase
from app.guardrails.limits import dates
from app.guardrails.privacy import hide
from app.guardrails.risky import risky_plan
from app.ingest import Corpus, load_corpus
from app.llm import LLMError
from app.messages import numbers, question, say
from app.planner import Kept, Plan, PlanStep, write_plan
from app.rag_baseline import Result, show
from app.rules import Rules, load_rules
from app.schema import ActionStep, Citation, Domain, FinalAnswer, Helpline, ReplyLanguage, RetrievedContext
from app.search import LawSearch
from app.trace import Trace
from app.understand import Intent, Understanding, understand
from app.verify import NO_LAW_NEEDED, clean, clean_reasons, drop_time_limits, unsupported

os.environ["LANGSMITH_TRACING"] = "false"  # LangGraph can send traces, with message text, to its makers. Never do that.

log = logging.getLogger(__name__)
MAX_LETTERS = 6000
MAX_QUESTIONS = 3
MAX_LAWS = 9  # found for her story. 7 missed laws that 9 found, and 15 found no more: see eval/compare_methods.py
HELP_LAWS = 2  # and about how to report it
WIDE_SEARCH = ["protection and relief for women facing violence or harassment", "offences against women"]


@dataclass
class Reply:
    language: ReplyLanguage = ReplyLanguage.ENGLISH
    danger: bool = False
    self_harm: bool = False
    safety: bool = False  # show the fixed safety note above the answer
    helplines: list[Helpline] = field(default_factory=list)  # shown first when danger or self_harm is true
    message: str = ""  # a fixed message, when there is no answer
    contacts: list[Helpline] = field(default_factory=list)  # who to call instead, shown with the message
    questions: list[str] = field(default_factory=list)  # optional; the answer is given anyway
    result: Result | None = None
    hidden: list[str] = field(default_factory=list)  # kinds of personal detail removed
    double_checked: bool = False  # a second model call compared the plan with the law text
    incident_date: date | None = None
    offline: bool = False  # a fixed plan, made without AI
    failed: bool = False  # something broke, so she sees who to call
    related: list[RetrievedContext] = field(default_factory=list)  # laws found, when the AI could not write an answer
    trace: Trace | None = None  # times and token counts, never text


def guess_language(message: str) -> ReplyLanguage:
    """Used before, or instead of, the model. Devanagari letters mean Hindi."""
    return ReplyLanguage.HINDI if re.search(r"[\u0900-\u097F]", message) else ReplyLanguage.ENGLISH


def help_ids(danger: bool, self_harm: bool, under_18: bool = False) -> list[str]:
    """Which helplines to show, most useful first. Someone who may hurt herself sees the mental health line first."""
    ids = ["mental_health", "emergency"] if self_harm else ["emergency"] if danger else []
    return ids + (["women"] if danger else []) + (["child"] if under_18 else [])


def urgent_key(danger: bool, self_harm: bool) -> str | None:
    """The message above the helplines. The self-harm one also covers danger from someone else."""
    return "self_harm" if self_harm else "danger" if danger else None


def old_procedure(c: RetrievedContext) -> bool:
    return c.source.domain is Domain.PROCEDURE and getattr(c.source, "repealed_on", None) is not None


def find_laws(engine: LawSearch, message: str, about: Understanding, on: date | None) -> list[RetrievedContext]:
    """Search her words and each separate wrong, take the best from each in turn, then add police and legal aid."""
    queries = [message, *(q[:300] for q in about.searches[:3])]
    if about.under_18:
        queries.append("sexual offence against a child, duty to report, POCSO")
    with ThreadPoolExecutor(len(queries) + 1) as pool:
        # How to report follows today's law, even when the offence is judged by the law of its day.
        help_laws = pool.submit(copy_context().run, engine.search, message, None, HELP_LAWS, [Domain.PROCEDURE])
        # copy_context lets the trace see the embedding calls made in these threads.
        searches = [pool.submit(copy_context().run, engine.search, q, on, MAX_LAWS) for q in queries]
        lists = [s.result() for s in searches]
    best: dict[str, RetrievedContext] = {}
    for rank in range(MAX_LAWS):
        for found in lists:
            if rank < len(found) and len(best) < MAX_LAWS and not old_procedure(found[rank]):
                best.setdefault(found[rank].source.doc_id, found[rank])
    for c in help_laws.result():
        best.setdefault(c.source.doc_id, c)
    return list(best.values())


# Crimes that search by meaning misses beside domestic violence law. Her words only add the law to the list: the fit check still decides.
SEPARATE_WRONGS = [
    (re.compile(
        r"\block(?:s|ed|ing)?\b[^.]{0,25}\b(?:me|us)\b(?! out)|\block(?:s|ed)?\b[^.]{0,40}\b(?:door|gate|room|house)\b[^.]{0,30}\boutside\b"
        r"|\b(?:won'?t|doesn'?t|does not|never|not) (?:let|lets|allow|allows|allowed) (?:me )?(?:to )?(?:leave|go out|step out)"
        r"|\b(?:ghar|kamre) (?:mein|me) band|\bbahar se (?:\w+ ){0,3}band|\bbahar nahin? (?:ja|jaane?|nikalne) (?:sakti|det[aei])"
        r"|(?:घर|कमरे) में बंद|बाहर से [^।]{0,20}बंद|बाहर नहीं (?:जा|जाने|निकलने) (?:सकती|दे)", re.I), ["bns_2023_s127"]),
    (re.compile(
        r"\bthreat\w*|\bkil+ (?:me|us|my)\b|\bjaan se ma\w+|\bmaar (?:daal|dal|dunga|doonga|denge)\w*|\bdhamk\w+|धमक|जान से मार|मार डाल|मार दू", re.I),
        ["bns_2023_s351", "ipc_1860_s503", "ipc_1860_s506"]),
]  # fmt: skip


class State(TypedDict, total=False):
    message: str
    today: date
    on: date | None
    reply: Reply
    safe: str  # the message with personal details hidden
    about: Understanding
    laws: list[RetrievedContext]
    kept: Kept
    plan: Plan
    model: str
    problems: list[str]
    widened: bool
    repaired: bool


@dataclass
class Steps:
    """The model steps. Tests replace them with fakes."""

    read: Callable[..., Any] = understand
    fit: Callable[..., Any] = check_fit
    write: Callable[..., Any] = write_plan
    support: Callable[..., Any] = unsupported


class Assistant:
    def __init__(self, engine: LawSearch, corpus: Corpus, rules: Rules, steps: Steps | None = None, release: str = "unknown"):
        self.release = release
        self.engine, self.rules, self.steps = engine, rules, steps or Steps()
        self.laws = {p.doc_id: p for p in corpus.provisions}
        self.offline = offline.OfflinePlanner(corpus, rules)
        self.phones = {h.number for h in rules.helplines.values()}
        g = StateGraph(State)
        for name in ("danger", "privacy", "understand", "refuse", "search", "fit", "write", "check", "done"):
            g.add_node(name, trace.timed(name, getattr(self, f"_{name}")))
        g.add_edge(START, "danger")
        g.add_conditional_edges("danger", lambda s: END if s["reply"].message else "privacy", ["privacy", END])
        g.add_edge("privacy", "understand")
        g.add_conditional_edges(
            "understand", lambda s: "search" if s["about"].intent is Intent.LEGAL_HELP else "refuse", ["search", "refuse"]
        )
        g.add_edge("refuse", END)
        g.add_edge("search", "fit")
        g.add_conditional_edges("fit", self._after_fit, ["write", "search", "done"])
        g.add_edge("write", "check")
        g.add_conditional_edges("check", lambda s: "write" if s["problems"] else "done", ["write", "done"])
        g.add_edge("done", END)
        self.graph = g.compile()

    # --- Steps, in order --------------------------------------------------

    def _danger(self, s: State) -> State:
        """By code, before anything that can fail."""
        message = s["message"]
        reply = Reply(guess_language(message), danger_phrase(message), self_harm_phrase(message), risky_plan(message))
        self._set_helplines(reply)
        if len(message) > MAX_LETTERS:
            reply.message = say("too_long", reply.language)
        return {"reply": reply}

    def _privacy(self, s: State) -> State:
        """If this fails, the workflow stops and nothing is sent to a model."""
        safe, s["reply"].hidden = hide(s["message"])
        return {"safe": safe, "reply": s["reply"]}

    def _understand(self, s: State) -> State:
        about, _ = self.steps.read(s["safe"], s["today"])
        reply = s["reply"]
        if reply.language is not ReplyLanguage.HINDI:
            reply.language = about.language
        reply.danger = reply.danger or about.in_danger
        reply.self_harm = reply.self_harm or about.self_harm or about.intent is Intent.SUPPORT
        reply.safety = reply.safety or about.risky_plan
        self._set_helplines(reply, about.under_18 or offline.about_child(s["message"]))
        on = s.get("on") or about.day(s["today"])
        reply.incident_date = on
        if about.intent is Intent.LEGAL_HELP:  # optional questions: she gets an answer anyway
            asked = [q for q in dict.fromkeys(about.missing) if not (q.value == "when" and on)]
            reply.questions = [question(q, reply.language) for q in asked[:MAX_QUESTIONS]]
        return {"about": about, "on": on, "reply": reply}

    def _refuse(self, s: State) -> State:
        """Help for danger is still shown with a refusal."""
        reply, intent = s["reply"], s["about"].intent
        if reply.self_harm:  # never answer pain with "off topic" or a legal message
            reply.message = say("support", reply.language)
            return {"reply": reply}
        reply.message = say(intent.value, reply.language)
        if intent is Intent.OFF_TOPIC:
            reply.contacts = self._lines("legal_aid")
        return {"reply": reply}

    def _search(self, s: State) -> State:
        about, again = s["about"], "laws" in s
        if again:
            about = about.model_copy(update={"searches": WIDE_SEARCH})
        laws = find_laws(self.engine, s["safe"], about, s["on"])
        named = [self.laws[i] for words, ids in SEPARATE_WRONGS if words.search(s["safe"].replace("’", "'")) for i in ids]
        laws += [RetrievedContext(source=x) for x in named if x.applies_on(s["on"] or s["today"]) and x.doc_id not in {c.source.doc_id for c in laws}]
        trace.note(laws_found=len(laws))
        return {"laws": laws, "widened": again}

    def _fit(self, s: State) -> State:
        kept = self.steps.fit(s["safe"], s["on"], s["laws"], s["reply"].language)
        kept = clean_reasons(kept, self.rules.deadlines, self.phones, self._known(s), s["today"])
        kept = add_companions(kept, self.rules.companions, self.laws, s["reply"].language)
        trace.note(laws_kept=len(kept))
        return {"kept": kept}

    @staticmethod
    def _known(s: State) -> set[date]:
        """Dates she gave us herself."""
        return {d for d in [s["on"], *dates(s["safe"])] if d and d <= s["today"]}

    @staticmethod
    def _after_fit(s: State) -> str:
        if any(c.source.domain is not Domain.PROCEDURE for c, _ in s["kept"]) or (s["kept"] and s["widened"]):
            return "write"
        return "done" if s["widened"] else "search"  # search again once, then say it isn't covered

    def _write(self, s: State) -> State:
        problems = s.get("problems", [])
        if problems:
            trace.note(rewrites=1)
        plan, model = self.steps.write(s["safe"], s["on"], s["kept"], s["reply"].language, problems)
        return {"plan": plan, "model": model, "repaired": bool(problems)}

    def _check(self, s: State) -> State:
        """Remove what is wrong. Rewrite once if the summary is wrong or too little is left."""
        plan, kept, cut = drop_time_limits(s["plan"], s["kept"], self.rules.deadlines, self._known(s), s["today"])
        if cut:
            trace.note(limits_removed=len(cut))
        plan, problems = clean(plan, kept, self.phones)
        bad: dict[int, str] = {}
        try:
            bad = self.steps.support(plan, s["safe"], kept)
            s["reply"].double_checked = True
        except LLMError:
            s["reply"].double_checked = False  # the code checks have still run; the website says so
            s["reply"].safety = True  # nobody checked the steps for risk, so show the fixed note
        summary_wrong = 0 in bad or any(p.startswith("The summary") for p in problems)
        problems += [f"{'The summary' if n == 0 else f'Step {n}'}: {why}" for n, why in bad.items()]
        plan = Plan(summary=plan.summary, steps=[x for n, x in enumerate(plan.steps, 1) if n not in bad])
        if (summary_wrong or not plan.steps) and problems and not s["repaired"]:
            return {"plan": plan, "kept": kept, "problems": problems, "reply": s["reply"]}
        if summary_wrong:
            plan.summary = say("summary", s["reply"].language)
        return {"plan": plan, "kept": kept, "problems": [], "reply": s["reply"]}

    def _done(self, s: State) -> State:
        reply, plan, kept = s["reply"], s.get("plan"), s["kept"]
        if (not kept or plan is None) and reply.self_harm:
            reply.message = say("support", reply.language)
            return {"reply": reply}
        if not kept or plan is None:
            reply.message, reply.contacts = say("not_covered", reply.language), self._lines("legal_aid")
            return {"reply": reply}
        plan = self._never_left_out(plan, kept, s["safe"], reply.language)
        used = {i for step in plan.steps for i in step.source_ids}
        # Citations come from the fit check, not from the writer, so a law that fits can't be left out.
        citations = [
            Citation(source_id=v.source_id, why_it_applies=v.reason, missing_fact=v.missing_fact if v.fit.value == "maybe" else None)
            for _, v in kept
            if v.fit.value == "yes" or v.source_id in used
        ]
        steps = [
            ActionStep(
                step_number=n,
                deadline=deadlines.for_sources(x.source_ids, self.rules.deadlines, s["on"], reply.language),
                **x.model_dump(),
            )
            for n, x in enumerate(plan.steps, 1)
        ]
        main = next((c.source.domain for c, _ in kept), Domain.GENERAL)
        final = FinalAnswer(
            reply_language=reply.language, summary=plan.summary, domain=main, action_plan=steps, citations=citations
        )
        reply.result = Result(final, [c for c, _ in kept], s["model"])
        return {"reply": reply}

    @staticmethod
    def _never_left_out(plan: Plan, kept: Kept, message: str, language: ReplyLanguage) -> Plan:
        """Add a fixed step if the AI left out reporting the abuse of a child, or the committee's time limit when she asked about time."""
        fits, used = {v.source_id for _, v in kept if v.fit.value == "yes"}, {i for x in plan.steps for i in x.source_ids}
        needed = [offline.CHILD_STEP] + ([offline.COMMITTEE_STEP] if offline.ask_kind(message) == "deadline" else [])
        steps = list(plan.steps)
        for phase, ids, text in needed:
            if set(ids) <= fits and not set(ids) & used:
                title, description = text.get(language, text[ReplyLanguage.ENGLISH])
                at = next((n for n, x in enumerate(steps) if x.phase not in NO_LAW_NEEDED), len(steps))
                steps.insert(at, PlanStep(phase=phase, title=title, description=description, authority="", source_ids=ids))
        return Plan(summary=plan.summary, steps=steps)

    def _offline(self, s: State, chosen: bool) -> Reply:
        """The fixed plan. No text leaves the server. If the topic isn't clear, she sees who to call."""
        reply, message = s["reply"], s["message"]
        if "about" not in s:
            reply.language = offline.language_of(message)
            # Keywords can't judge danger well, so help is shown for every topic we cover.
            reply.danger = reply.danger or bool(offline.topics_of(message))
            self._set_helplines(reply, offline.about_child(message))
        reply.offline = True
        if offline.is_harmful(message) and not reply.self_harm:
            reply.message = say("harmful", reply.language)
            return reply
        reply.result = self.offline.plan(message, s.get("on"), reply.language)
        reply.incident_date = s.get("on")
        if reply.result is None and reply.self_harm:
            reply.message = say("support", reply.language)
        elif reply.result is None:
            reply.message = say("offline_unclear" if chosen else "failed", reply.language)
            reply.contacts = self._lines("legal_aid") if reply.danger else self._lines("women", "legal_aid")
            if s.get("kept"):
                reply.related = [c for c, _ in s["kept"]][:4]
            elif s.get("laws"):
                reply.related = s["laws"][:3]
        return reply

    # --- Running it -------------------------------------------------------

    def _lines(self, *ids: str) -> list[Helpline]:
        return [self.rules.helplines[i] for i in ids]

    def _set_helplines(self, reply: Reply, under_18: bool = False) -> None:
        reply.helplines = self._lines(*help_ids(reply.danger, reply.self_harm, under_18))

    def respond(self, message: str, *args: Any, **options: Any) -> Reply:
        """The answer, with a trace of how it was made. See _respond for the options."""
        with trace.recording("plan", self.release) as t:
            reply = self._respond(message, *args, **options)
            t.outcome = "offline" if reply.offline else "answer" if reply.result else "failed" if reply.failed else "fixed_message"
        reply.trace = t
        return reply

    def _respond(
        self,
        message: str,
        on: date | None = None,
        today: date | None = None,
        progress: Callable[[str], None] = lambda step: None,
        use_ai: bool = True,
        on_help: Callable[[Reply], None] = lambda reply: None,
        on_laws: Callable[[Reply, Kept], None] = lambda reply, kept: None,
    ) -> Reply:
        """Never raises: if any step fails, she gets the offline plan or who to call. `progress` gets the name of each finished step,
        and `on_help` the reply as soon as there are helplines to show, so she never waits for them. `on_laws` gets the laws that
        surely fit, before the steps are written. The steps themselves are shown only after the final check."""
        began = time.monotonic()
        state: State = {"message": message, "on": on, "today": today or date.today()}
        done: set[str] = set()
        shown = 0
        if not use_ai:
            state |= self._danger(state)
            progress("danger")
            return state["reply"] if state["reply"].message else self._offline(state, chosen=True)
        try:
            for update in self.graph.stream(state, {"recursion_limit": 20}, stream_mode="updates"):
                for name, change in update.items():
                    state.update(change or {})
                    done.add(name)
                    progress(name)
                    if len(state["reply"].helplines) > shown:
                        shown = len(state["reply"].helplines)
                        on_help(state["reply"])
                    if name == "fit" and self._after_fit(state) == "write":
                        if sure := [(c, v) for c, v in state["kept"] if v.fit.value == "yes"]:
                            trace.note(first_laws=time.monotonic() - began)
                            on_laws(state["reply"], sure)
            return state["reply"]
        except Exception as e:
            if not isinstance(e, LLMError):
                log.error("Step after %s failed (%s)", sorted(done), type(e).__name__)  # never log the message itself
            state.setdefault("reply", Reply(guess_language(message)))
            reply = state["reply"]
            if "understand" not in done:  # we couldn't tell whether she is in danger, so show help
                reply.danger = reply.safety = True
                self._set_helplines(reply, offline.about_child(message))
            reply.result, reply.questions = None, []
            if isinstance(e, LLMError):
                return self._offline(state, chosen=False)
            if reply.self_harm:
                reply.message = say("support", reply.language)
                return reply
            reply.failed, reply.message = True, say("failed", reply.language)
            reply.contacts = self._lines(*(["legal_aid"] if reply.danger else ["women", "legal_aid"]))
            return reply


def as_text(r: Reply) -> str:
    parts = []
    if r.helplines:
        key = urgent_key(r.danger, r.self_harm) or "danger"
        parts.append(f"{say(key, r.language)}\n{numbers(r.helplines)}")
    if r.safety and not r.message:
        parts.append(say("safety", r.language))
    if r.message:
        parts.append(r.message + (f"\n{numbers(r.contacts)}" if r.contacts else ""))
    if r.related:
        parts.append("Laws that may be related:\n" + "\n".join(f"- {c.source.doc_id}: {c.source.source_url}" for c in r.related))
    if r.result:
        parts.append(show(r.result))
    if r.result and not r.double_checked and not r.offline:
        parts.append("The second check of this answer could not run. Please confirm it with legal aid (15100).")
    if r.questions:
        parts.append(say("ask", r.language) + "\n" + "\n".join(f"  - {q}" for q in r.questions))
    if r.hidden:
        parts.append("Hidden before sending to the AI: " + ", ".join(r.hidden))
    return "\n\n".join([*parts, "Legal information, not legal advice."])


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("message")
    parser.add_argument("--on", type=date.fromisoformat, help="date of the incident, such as 2023-05-10")
    parser.add_argument("--offline", action="store_true", help="use fixed plans and send nothing to the AI")
    args = parser.parse_args()
    corpus = load_corpus()
    print(as_text(Assistant(LawSearch(corpus), corpus, load_rules(corpus)).respond(args.message, args.on, use_ai=not args.offline)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
