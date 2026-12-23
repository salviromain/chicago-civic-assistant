"""Runs the whole flow and writes the cited answer. (Day 6)

    answer("How many heat violations were recorded last winter, and what must landlords provide?")
    -> QueryResponse(answer="... 339 heat violations [1] ... at least 68°F ... [2]",
                     route="both", citations=[<table + SQL>, <14X-8-802.2.2>], refused=False)

The steps are a LangGraph graph (GRAPH, built by build_graph):

    router ─┬─ sql_agent ───┬─ write_answer ── check_citations
            └─ search_docs ─┘

1. router: sql, docs or both (both = two sub-questions).
2. sql_agent and/or search_docs, in parallel: rows + notes, and/or 5 chunks.
   (The SQL agent's own repair attempt stays inside app/sql_agent.query_tables.)
3. write_answer: each source gets an id, T1 for the table result, D1..D5 for the
   chunks. Gemini writes the answer from those sources only, citing ids inline ([T1], [D2]).
4. check_citations: code, not the model, builds the citations. Ids that don't exist
   are dropped, the inline ids become [1], [2] in citation order, and an answer that
   cites nothing it was given becomes a refusal.

run(question) returns a Trace with everything (route, SQL, chunk ids) for the evals;
answer(question) returns just the API response.
"""

from __future__ import annotations

import datetime as dt
import json
import operator
import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from pydantic import BaseModel, Field

from app.router import RouteDecision, route_question
from app.schemas import Citation, Passage, QueryResponse, Usage
from app.sql_agent import SqlResult

PREVIEW_ROWS = 50     # rows of a SQL result shown to the answer model
CELL_CHARS = 200      # long text cells (inspector comments) are cut to this
SNIPPET_CHARS = 400   # chunk text kept in a citation (the passage that supports the claim)

DATASETS = {  # table -> (name, portal URL)
    "service_requests_311": ("311 Service Requests", "https://data.cityofchicago.org/d/v6vf-nfxy"),
    "building_violations": ("Building Violations", "https://data.cityofchicago.org/d/22u3-xenr"),
    "building_permits": ("Building Permits", "https://data.cityofchicago.org/d/ydr8-5enu"),
}
REFUSAL = "I can't answer that from the city data and documents I have."


class AnswerDraft(BaseModel):
    answer: str = Field(description="The answer, citing source ids inline like [T1] or [D2].")
    refused: bool = Field(description="True if the sources don't answer the question at all.")


SYSTEM = """You answer questions about Chicago using ONLY the sources given (table results
[T1] and document excerpts [D1], [D2], ...). Never use outside knowledge.

- Cite every claim with the id of the source it comes from, right after it: "... 339 heat
  violations [T1]." Use only ids that appear in the sources.
- Numbers: copy them exactly from the table rows. Don't compute new figures beyond simple
  ones (a sum or difference of numbers shown); never estimate.
- "Which ... the most": if several rows share the top value, it's a tie: name all of them.
- Table results: mention the filters and limits in its notes that change the meaning
  (duplicates excluded, date range, "the data ends on ..."). Prefer the code-checked notes.
  Zero rows means none were recorded in this data, not that none exist.
- If the table source says the tables can't answer, say why in one sentence.
- Documents: say what the section requires and name it ("Section 14X-8-802.2.2").
  Excerpts from the 2027 budget are a PROPOSED budget, not adopted: always say "proposed".
- Building violations cite the old ordinance number 13-196-410 for heat; the current rule
  is 14X-8-802.2.2. Don't name current sections for other old numbers.
- If the sources don't answer the question, set refused=true and say briefly what's missing.
  If the question asks for one specific fact (a number, a temperature, a date, a name) and the
  sources don't state it, that's a refusal too, even if they contain related information.
  If a question has several parts and the sources answer only some, answer those and say
  what's missing.
- Write numbers as people do: thousands separators, and round days and percentages to one
  decimal (6.99 days -> about 7.0 days; a share of 0.3671 -> 36.7%).
- Be brief: 1 to 4 sentences, plain language. Not legal advice; don't add disclaimers.
"""


@dataclass
class Trace:
    question: str
    response: QueryResponse
    decision: RouteDecision | None = None
    sql: SqlResult | None = None
    chunks: list[dict] = field(default_factory=list)
    sources_text: str = ""
    draft: AnswerDraft | None = None
    llm_calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    timings_ms: dict[str, int] = field(default_factory=dict)  # route, sources, answer, waited
    cited: list[str] = field(default_factory=list)  # what the answer cited: "T1" or chunk ids

    @property
    def chunk_ids(self) -> list[str]:
        return [c["id"] for c in self.chunks]


# ---------------------------------------------------------------------------
# Sources -> prompt text


def _number(value) -> str:
    """Numbers as a person writes them: 42462228.9200002 -> 42,462,228.92;
    8.4488 -> 8.449; 0.75834 -> 0.7583 (shares keep 4 significant digits).
    Under 1,000 keeps 3 decimals: the answer rounds to one decimal itself, and rounding
    an already rounded 8.45 gives 8.5 instead of 8.4 (Day 11, q037)."""
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, int):
        return f"{value:,}"
    if abs(value) < 1:
        return f"{value:.4g}"
    decimals = 3 if abs(value) < 1000 else 2
    return f"{value:,.{decimals}f}".rstrip("0").rstrip(".")


def _cell(value) -> str:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return _number(value)
    text = json.dumps(value, ensure_ascii=False) if not isinstance(value, str) else value
    return text if len(text) <= CELL_CHARS else text[:CELL_CHARS] + "…"


def sql_source_text(r: SqlResult) -> str:
    lines = [f"[T1] City data tables. Question asked: {r.question}"]
    if not r.answerable:
        lines.append(f"The tables can't answer this: {r.refusal_reason}")
        return "\n".join(lines)
    if r.error:
        lines.append(f"The query failed: {r.error}. No data.")
        return "\n".join(lines)
    lines.append(f"SQL: {r.sql}")
    lines.append("Columns: " + " | ".join(r.columns))
    for row in r.rows[:PREVIEW_ROWS]:
        lines.append(" | ".join(_cell(v) for v in row))
    shown = min(len(r.rows), PREVIEW_ROWS)
    lines.append(f"({len(r.rows)} rows{'; first ' + str(shown) + ' shown' if shown < len(r.rows) else ''}"
                 f"{'; more rows exist beyond the row limit' if r.truncated else ''})")
    if not r.rows:
        lines.append("(No rows: nothing matched.)")
    for n in r.data_notes:
        lines.append(f"Code-checked note: {n}")
    for n in r.notes:
        lines.append(f"Note from the query writer: {n}")
    return "\n".join(lines)


def doc_label(c: dict) -> str:
    if c.get("kind") == "budget":
        return f"2027 Budget Overview (proposed), page {c['page']}"
    return f"Municipal Code of Chicago, Section {c['section']}" + (f" ({c['title']})" if c.get("title") else "")


def docs_source_text(chunks: list[dict], question: str = "") -> str:
    from app.retrieval import OLD_SECTIONS, SECTION_RE
    lines = [f"Note: section {old} is the old number of today's Section {OLD_SECTIONS[old]}."
             for old in dict.fromkeys(m.upper() for m in SECTION_RE.findall(question))
             if old in OLD_SECTIONS]
    lines += [f"[D{i}] {doc_label(c)}\n{c['text']}" for i, c in enumerate(chunks, 1)]
    return "\n\n".join(lines)


# ---------------------------------------------------------------------------
# Citations


def sql_citation(r: SqlResult) -> Citation:
    tables = [t for t in DATASETS if r.sql and re.search(rf"\b{t}\b", r.sql)]
    names = ", ".join(DATASETS[t][0] for t in tables) or "City data tables"
    url = DATASETS[tables[0]][1] if len(tables) == 1 else None
    return Citation(source=f"Chicago Data Portal: {names}", snippet=r.sql, url=url)


def doc_citation(c: dict, claims: list[str] | None = None, question: str = "") -> Citation:
    """The chunk's passage behind each claim citing it (the claim plus the question),
    with the matching words to highlight. No claims: the chunk's start."""
    from app.excerpt import best_passages
    body = c["text"].split("\n", 1)[-1].strip()   # the first line is the heading
    focuses = [f"{claim} {question}" for claim in claims] if claims else [question]
    excerpts = best_passages(body, focuses, SNIPPET_CHARS)
    highlights = list({w.lower(): w for e in excerpts for w in e.highlights}.values())
    return Citation(source=doc_label(c), snippet="\n\n".join(e.text for e in excerpts) or None,
                    url=c.get("url"), highlights=highlights,
                    passages=[Passage(text=e.text, highlights=e.highlights) for e in excerpts])


def claims_by_id(text: str) -> dict[str, list[str]]:
    """Source id -> the sentences of the answer that cite it, one claim each."""
    claims: dict[str, list[str]] = {}
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        for sid in cited_ids(sentence):
            claims.setdefault(sid, []).append(_ID.sub("", sentence).strip())
    return claims


# A citation: [T1], [D3], or several ids in one bracket: [D1, D4], [T1; D2]
_ID = re.compile(r"\[\s*((?:T|D)\d+(?:\s*[,;]\s*(?:T|D)\d+)*)\s*\]")


def cited_ids(text: str) -> list[str]:
    """Source ids cited in the text, in order of first use."""
    ids: list[str] = []
    for group in _ID.findall(text):
        for sid in re.split(r"\s*[,;]\s*", group):
            if sid not in ids:
                ids.append(sid)
    return ids


def link_citations(text: str, available: dict[str, Citation]) -> tuple[str, list[Citation]]:
    """[T1]/[D3] (or [D1, D4]) in the answer -> [1]/[2] in order of first use, plus the
    citation list. Ids that weren't given to the model are removed."""
    order = [sid for sid in cited_ids(text) if sid in available]
    number = {sid: i for i, sid in enumerate(order, 1)}

    def swap(m: re.Match) -> str:
        ids = [s for s in re.split(r"\s*[,;]\s*", m.group(1)) if s in number]
        return "".join(f"[{number[s]}]" for s in ids)
    text = _ID.sub(swap, text)
    text = re.sub(r"\]\s+\[", "][", text)        # "[1] [2]" -> "[1][2]"
    text = re.sub(r"[ \t]+([.,;:])", r"\1", text)  # space left before punctuation by a removed id
    text = re.sub(r"[ \t]{2,}", " ", text).strip()
    return text, [available[sid] for sid in order]


# ---------------------------------------------------------------------------
# The graph (LangGraph)
#
# Each node is a function that reads the shared state and returns only the keys it
# changes; LangGraph merges them in. Keys marked with a reducer (operator.add,
# _merge) are combined instead of replaced, so token counts from every node add up.


def _merge(a: dict, b: dict) -> dict:
    return {**a, **b}


@dataclass(frozen=True)
class Deps:
    """What the nodes call, given for each run (tests pass fakes)."""
    generate: Callable
    query_tables: Callable
    search: Callable
    model: str | None
    today: dt.date


class State(TypedDict, total=False):
    question: str
    started: float                 # time.perf_counter() at the start
    routed: float                  # ... when the router finished
    decision: RouteDecision
    sql: SqlResult
    chunks: list[dict]
    sources_text: str
    available: dict[str, Citation]  # source id (T1, D1..) -> its citation
    draft: AnswerDraft
    cited: list[str]
    response: QueryResponse
    llm_calls: Annotated[int, operator.add]
    input_tokens: Annotated[int, operator.add]
    output_tokens: Annotated[int, operator.add]
    waited_ms: Annotated[int, operator.add]    # router and answer calls waiting on the rate limit
    timings_ms: Annotated[dict[str, int], _merge]


def _ms(seconds: float) -> int:
    return round(seconds * 1000)


def _usage(reply) -> dict:
    """An LLM reply's counts, as a state update."""
    return {"llm_calls": 0 if reply.cached else 1, "input_tokens": reply.input_tokens,
            "output_tokens": reply.output_tokens + reply.thinking_tokens,
            "waited_ms": getattr(reply, "waited_ms", 0)}


def router(state: State, runtime: Runtime[Deps]) -> dict:
    deps = runtime.context
    decision, reply = route_question(state["question"], model=deps.model, generate=deps.generate)
    now = time.perf_counter()
    return {"decision": decision, "routed": now,
            "timings_ms": {"route": _ms(now - state["started"])}, **_usage(reply)}


def pick_sources(state: State) -> list[str]:
    """After the router: the sources to fetch. Two names = both run at the same time."""
    d = state["decision"]
    nodes = (["sql_agent"] if d.sql_question else []) + (["search_docs"] if d.docs_question else [])
    return nodes or ["write_answer"]


def sql_agent(state: State, runtime: Runtime[Deps]) -> dict:
    deps = runtime.context
    r = deps.query_tables(state["decision"].sql_question, deps.today, model=deps.model)
    return {"sql": r, "llm_calls": r.llm_calls, "input_tokens": r.input_tokens,
            "output_tokens": r.output_tokens}


def search_docs(state: State, runtime: Runtime[Deps]) -> dict:
    return {"chunks": runtime.context.search(state["decision"].docs_question)}


def write_answer(state: State, runtime: Runtime[Deps]) -> dict:
    deps = runtime.context
    start = time.perf_counter()
    sql, chunks, question = state.get("sql"), state.get("chunks", []), state["question"]
    available: dict[str, Citation] = {}
    parts = []
    if sql:
        parts.append(sql_source_text(sql))
        if sql.ok:  # a refusal or a failed query isn't something to cite
            available["T1"] = sql_citation(sql)
    if chunks:
        parts.append(docs_source_text(chunks, question))
        available.update({f"D{i}": doc_citation(c) for i, c in enumerate(chunks, 1)})
    sources_text = "\n\n".join(parts)

    prompt = f"Today is {deps.today.isoformat()}.\nQuestion: {question}\n\nSources:\n\n{sources_text}"
    reply = deps.generate(prompt, system=SYSTEM, schema=AnswerDraft, model=deps.model)
    return {"sources_text": sources_text, "available": available, "draft": reply.parsed,
            "timings_ms": {"sources": _ms(start - state["routed"]),
                           "answer": _ms(time.perf_counter() - start)},
            **_usage(reply)}


def check_citations(state: State) -> dict:
    """Code, not the model: checks the cited ids and builds the response."""
    draft, chunks, sql, question = state["draft"], state.get("chunks", []), state.get("sql"), state["question"]
    available = dict(state["available"])
    # Each cited excerpt shows the passage behind the claim, not just the chunk's start
    claims = claims_by_id(draft.answer)
    for i, c in enumerate(chunks, 1):
        if f"D{i}" in claims and f"D{i}" in available:
            available[f"D{i}"] = doc_citation(c, claims[f"D{i}"], question)
    text, citations = link_citations(draft.answer, available)
    ids = {"T1": "T1", **{f"D{i}": c["id"] for i, c in enumerate(chunks, 1)}}
    cited = [ids[sid] for sid in cited_ids(draft.answer) if sid in available]
    refused = draft.refused
    if not refused and not citations:
        # An answer that cites nothing it was given can't be checked: refuse instead,
        # with the SQL agent's reason when it gave one (e.g. "no ward column")
        reason = sql.refusal_reason if sql and not sql.answerable else None
        text, refused = (f"{REFUSAL} {reason}" if reason else REFUSAL), True
    response = QueryResponse(
        answer=text or REFUSAL, route=state["decision"].route, citations=citations, refused=refused,
        latency_ms=_ms(time.perf_counter() - state["started"]),
        usage=Usage(llm_calls=state["llm_calls"], input_tokens=state["input_tokens"],
                    output_tokens=state["output_tokens"]),
        cost_usd=estimate_cost(state["input_tokens"], state["output_tokens"]))
    return {"response": response, "cited": cited}


def build_graph():
    g = StateGraph(State, context_schema=Deps)
    g.add_node("router", router)
    g.add_node("sql_agent", sql_agent)
    g.add_node("search_docs", search_docs)
    g.add_node("write_answer", write_answer)
    g.add_node("check_citations", check_citations)
    g.add_edge(START, "router")
    g.add_conditional_edges("router", pick_sources, ["sql_agent", "search_docs", "write_answer"])
    # Both sources finish in the same step, so write_answer runs once, after both
    g.add_edge("sql_agent", "write_answer")
    g.add_edge("search_docs", "write_answer")
    g.add_edge("write_answer", "check_citations")
    g.add_edge("check_citations", END)
    return g.compile()


GRAPH = build_graph()


def run(question: str, today: dt.date | None = None, *, model: str | None = None,
        generate=None, query_tables=None, search=None) -> Trace:
    """The whole pipeline. generate, query_tables and search can be replaced in tests."""
    from app.llm import generate as default_generate
    if query_tables is None:
        from app.sql_agent import query_tables
    if search is None:
        from app.retrieval import search
    deps = Deps(generate=generate or default_generate, query_tables=query_tables, search=search,
                model=model, today=today or dt.date.today())
    s = GRAPH.invoke({"question": question, "started": time.perf_counter(), "llm_calls": 0,
                      "input_tokens": 0, "output_tokens": 0, "waited_ms": 0, "timings_ms": {}},
                     context=deps)
    return Trace(question=question, response=s["response"], decision=s["decision"],
                 sql=s.get("sql"), chunks=s.get("chunks", []), sources_text=s["sources_text"],
                 draft=s["draft"], llm_calls=s["llm_calls"], input_tokens=s["input_tokens"],
                 output_tokens=s["output_tokens"], cited=s["cited"],
                 timings_ms={**s["timings_ms"], "waited": s["waited_ms"]})


def estimate_cost(input_tokens: int, output_tokens: int) -> float:
    """US$ from token counts and the configured list prices (the free tier isn't billed).
    Counts every token sent, cached replies included: what the request would cost
    without the cache. Embeddings (one short question) are left out: a few tokens."""
    from app.config import get_settings
    s = get_settings()
    return round((input_tokens * s.llm_usd_per_m_input + output_tokens * s.llm_usd_per_m_output) / 1e6, 6)


def answer(question: str) -> QueryResponse:
    return run(question).response
