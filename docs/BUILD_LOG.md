# Build log

One entry per commit, newest first. Each entry says what changed, why, how to check it yourself, and the concepts it introduces. New terms are in **bold** the first time they appear.

---

## Refresh demo notes and declare the ingestion database dependency

**Goal:** keep the project briefing aligned with the public demo and make the database utilities installable from the development requirements.

### What changed

| File | Change |
| --- | --- |
| `CLAUDE.md` | Replaces outdated free-tier and browser API-key notes with the current paid demo credential, reCAPTCHA, saved examples, persistent daily quotas, and separate database roles. |
| `requirements-dev.txt` | Pins SQLAlchemy 2.1.9, the installed version used by the table loader, database check and size script. |

### Step by step

1. Compared the briefing with `scripts/deploy.sh`, the public-demo endpoints and quota code.
2. Declared SQLAlchemy in the development dependencies because the loader and database utilities import it; the API uses psycopg directly.
3. Checked the changes with the test suite and a SQLAlchemy/psycopg import check.

### Check it yourself

```bash
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q
.venv/bin/python -c "import sqlalchemy, psycopg; print(sqlalchemy.__version__)"
```

### Concepts

- **Direct dependency:** a package this project's code imports itself. It must be listed explicitly so a fresh installation has it, even if an older virtual environment already does.
- **Persistent quota:** request counts stored in PostgreSQL survive service restarts; counts held only in a process's memory do not.

---

## Clarify what visitors can ask

**Goal**

Show what data the demo covers and give visitors a few real questions to try as soon as they open the page.

### What changed

| File | Change |
| --- | --- |
| `app/static/index.html` | The introduction now gives the date range for city service and building records. Three example questions appear immediately below it. The question box has a lighter suggestion that Tab can insert. |
| `app/static/examples.json` | Added saved answers about 2025 rat complaints and the Fire Department’s proposed 2027 budget, checked against local PostgreSQL as the read-only role. |
| `README.md`, `docs/screenshot.png` | Published the updated demo instructions and a screenshot of the rat complaint example. |

### Step by step

1. Choose an example to open a saved answer and inspect its sources.
2. Focus the empty question box and press Tab to insert the **placeholder**, the suggestion displayed before you type. Edit it or press Tab again to move focus.
3. Complete the bot check to submit a live question.

### Check it yourself

Open the [live demo](https://civic-api-408605137306.us-east5.run.app/) and check the date range, all three examples, and the Tab shortcut.

### Concepts

**Keyboard focus** determines which control receives keystrokes. After Tab inserts the suggested question, focus stays in the box so the visitor can edit the text.

---

## Refine the Chicago demo's visual design

**Goal**

Bring Chicago's flag colors into the existing single-column demo and make the question, answer, and citations easier to scan.

### What changed

| File | Change |
| --- | --- |
| `app/static/index.html` | Added thin sky-blue stripes, strengthened the heading and question box, styled citation badges, and grouped saved examples into a compact row. |
| `app/main.py`, `app/static/favicon.png` | Serve the Chicago flag as the browser-tab icon and allow same-origin images in the page's security policy. |
| `tests/test_api.py` | Check the icon's HTML link, security policy, and PNG response. |
| `README.md`, `docs/screenshot.png` | Show the deployed page with a saved answer and its citations. |

### Step by step

1. The page uses a pale sky background, navy text, two sky-blue stripes, and a red star in the header. Both light and dark themes use the same layout.
2. A matching blue treatment connects each numbered citation in the answer to its source below.
3. The three saved examples sit below the question box. Data and privacy information is available in an expandable footer.

### Check it yourself

Open the [live demo](https://civic-api-408605137306.us-east5.run.app/), check the tab icon, and select the heat violations and heating season example. Click a numbered citation to jump to its source, or use a narrower browser window to see the mobile layout.

Run `.venv/bin/python -m pytest -q` to check the API and page.

### Concepts

A **favicon** is the small image a browser displays beside the page title in its tab. The app serves its favicon directly from the same domain.

---

## Protect the paid public demo

**Goal**

Let a visitor try the Chicago assistant without credentials while bounding bot traffic and paid model usage.

### What changed

| File | Change |
| --- | --- |
| `app/main.py`, `app/demo_verification.py` | The public endpoint accepts a **reCAPTCHA token** and verifies it with Google for the demo hostname before the answer pipeline starts. |
| `app/demo_quota.py`, `scripts/setup_demo_quota.py` | PostgreSQL stores verification attempts and accepted live queries under separate limits. A dedicated database role can update these counts. |
| `app/static/index.html`, `app/static/examples.json` | The page shows three saved examples and offers a checkbox for live questions. |
| `scripts/deploy.sh` | Cloud Run uses a paid Gemini credential from Secret Manager and enables reCAPTCHA verification through its service identity. |

### Step by step

1. A saved example loads directly from the service without a model call.
2. For a live question, the app reserves a verification attempt, then checks the browser's single-use proof and hostname with Google. An invalid proof ends the request before the model runs.
3. After verification, the app allows up to 10 accepted questions per network and 100 overall each Pacific day. A **transaction** updates both counts together, so concurrent requests cannot exceed the cap.

### Check it yourself

Open the [live demo](https://civic-api-408605137306.us-east5.run.app/), click a saved example, then complete the checkbox and ask a question. Verify that a direct request to `POST /demo/query` without valid proof is rejected. Run the tests with `.venv/bin/python -m pytest -q`.

### Concepts

The browser's **site key** identifies the public widget. Cloud Run uses its own service identity for verification and keeps its Gemini credential in Secret Manager.

---

## Document the public demo

**Goal**

Give visitors a direct link to try the deployed assistant without credentials.

### What changed

| File | Change |
| --- | --- |
| `README.md` | Added the demo link near the top and documented saved examples, live response times, daily limits and authentication for `POST /query`. |

### Step by step

1. The page serves three saved answers with citations. Visitors can open them immediately.
2. Live questions go through a **daily quota**, a count of how many requests the demo can accept each day. PostgreSQL stores the count across restarts.

### Check it yourself

Open the [public demo](https://civic-api-408605137306.us-east5.run.app/), select a saved example and submit a live question.

### Concepts

A **saved example** is a previous answer displayed with its sources. It can load without a new model call.

---

## The answer flow as a LangGraph graph

**Goal:** run the steps in `app/answer.py` (router, the two sources, the answer, the citation check) as a **LangGraph** graph instead of plain function calls and a thread pool, without changing a single answer. LangGraph is a library for apps built as steps with branches, parallel work and loops; it's widely used for LLM apps, and the flow here has the first two.

```
router ─┬─ sql_agent ───┬─ write_answer ── check_citations
        └─ search_docs ─┘
```

### What changed

| File | Change |
| --- | --- |
| `app/answer.py` | The flow is now `GRAPH`, built once by `build_graph()`: a `State`, five nodes, a conditional edge after the router. `run()` and `Trace` keep their signatures, so the API, the evals and the tests didn't change |
| `tests/test_answer.py` | 3 tests: both sources run at the same time, the SQL agent's tokens are added in, errors come out unchanged |
| `requirements.txt` | `langgraph==1.3.6` (brings `langchain-core` and `langsmith`); image 438 MB → 508 MB |
| `README.md` | One paragraph under "How it works" |

### Step by step

1. **State.** A `TypedDict` lists everything the steps share: the question, the route decision, the SQL result, the chunks, the sources text, the draft, the response. A node returns only the keys it sets, and LangGraph merges them in.
2. **Reducers for counts.** `llm_calls`, `input_tokens`, `output_tokens` and the waiting time are marked `Annotated[int, operator.add]`, so the router's, the SQL agent's and the answer's counts add up instead of overwriting each other. That matters most when two nodes run at once: two nodes setting the same key without a reducer is an error.
3. **Nodes.** `router` (one LLM call), `sql_agent` (`query_tables`, with its own review and repair inside), `search_docs` (`search`), `write_answer` (builds [T1]/[D1..] and calls the LLM), `check_citations` (code only: renumbers the citations, refuses an uncited answer, builds the `QueryResponse`). The bodies are the old code, moved.
4. **Conditional edge.** After the router, `pick_sources` returns the nodes to run next: `["sql_agent"]`, `["search_docs"]` or both. LangGraph runs the nodes of one step in parallel threads, which replaces the `ThreadPoolExecutor`. Both sources end in the same step, so `write_answer` runs once, after both.
5. **Run context.** The functions the nodes call (`generate`, `query_tables`, `search`), the model and today's date are passed for each run as `context=Deps(...)` (LangGraph's `context_schema`). The graph is compiled once at import time, and tests still pass fakes.
6. **Checks:**
   - `pytest`: 203 passed (200 old ones unchanged, 3 new).
   - Full eval from the reply cache (`langgraph-cached`): all 87 answers, routes, refusals, citations, retrieved chunks and token counts identical to `day11-ties`.
   - Full eval with an empty cache on the paid key (`langgraph-cold`, no judge, about $0.26): 0 errors, answer checks 100%, SQL execution 97.7%, recall@5 100%, citations 100%, refusals 10/10, p50/p95 2.5 s / 4.6 s (Day 11: 2.3 / 4.1 s).
   - The graph's own cost, timed with instant fakes: 1.7 ms per question. The latency gap is Gemini's speed on the day.
   - One `POST /query` on a local server: route both, two citations, 3.2 s.
   - The Docker image builds and loads the graph.

**Not moved into the graph:** the SQL agent's review and repair attempt stays a loop inside `app/sql_agent.query_tables`. It could become its own small graph (write SQL → review → run → repair once) later.

**LangSmith tracing is off.** LangGraph can send every step, question text included, to LangSmith (LangChain's hosted tracing service), but only if `LANGSMITH_TRACING=true` and a LangSmith key are set. Neither is, so nothing leaves the service. That matches `LOG_QUESTIONS=false`.

### Check it yourself

```bash
.venv/bin/python -m pytest -q tests/test_answer.py
# The graph as a Mermaid diagram (paste it into mermaid.live):
.venv/bin/python -c "from app.answer import GRAPH; print(GRAPH.get_graph().draw_mermaid())"
# Same answers as Day 11, from the cache (no cost):
.venv/bin/python -m evals.run_evals --label langgraph-cached --timing-from evals/results/day11-ties.jsonl
```

### Concepts

- **Graph, node, edge:** the app as a flow chart. A **node** is one step (a Python function); an **edge** says which step comes next.
- **Conditional edge:** an edge chosen at run time by a function of the state (here: which sources the router asked for). Returning two node names runs both.
- **State and reducer:** the **state** is the shared record the nodes read and update. A **reducer** says how two updates to the same key combine (add them, merge them) instead of the last one winning.
- **Super-step:** LangGraph runs the graph in rounds. All nodes triggered in one round run in parallel, and the next round starts when they've all finished. That's why `write_answer` waits for both sources.
- **Compile:** `build_graph()` checks the graph (unknown nodes, unreachable steps) and turns it into a runnable object once. Each question then calls `GRAPH.invoke(...)`.

---

## Demo GIF and screenshot re-recorded with the redesigned page

**Goal:** the README shows the page as it looks now (the Linear/Vercel-style redesign).

Recorded the same way as the last two times, so the pictures are comparable: a local server on the real database with the paid key, the same question ("How many rat complaints were made in ward 1 in 2026, and what must a landlord do about rodents?"), and an empty reply cache (`LLM_CACHE_DIR`), so all 4 model calls were live. Same answer: 1,099 complaints (SQL on code `SGA`, duplicates excluded) and section 5-12-110, with the "protected against rodents" sentence highlighted. Time: **7.1 s** (last time 5.7 s, Day 14 4.2 s: Gemini's speed varies between calls; the page change doesn't affect it).

The recording script waited for the answer card by its old class (`.panel`); the redesign renamed it `.card`, so it now waits for `#result .card` that isn't the loading skeleton.

Also checked on the deployed revision (civic-api-00007-lw9): the page and the font load under the content policy (`font-src 'self'`), and a budget question is answered with its two pages cited ($914,383,396). Right after the deploy, `/health` reported the database unavailable for a few minutes: Neon suspends an idle database and takes a moment to wake.

### What changed

| File | Change |
| --- | --- |
| `docs/demo.gif` | 11 frames: typing, asking, the answer, the sources (373 KB) |
| `docs/screenshot.png` | The answer with the SQL and the passage open |
| `README.md` | The caption under the GIF: 7.1 s |

### Check it yourself

Open the repository page on GitHub: the new GIF plays at the top.

---

## Page redesign: a cleaner, quieter look

**Goal:** a calmer, more polished page in the style of Linear and Vercel: off-white background (#FAFAFA), white cards (#FFFFFF) with 1px borders (#E5E7EB) and no drop shadows, the Inter font, one accent color (#111827) used only for the Ask button, 24px padding inside cards.

### What changed on the page

- **Top bar** with the name, a small Chicago-star mark, and links to the API docs and GitHub. The title is now "Ask about Chicago", with three small "facts" pills (what's covered, the dates).
- **Type:** Inter, headings in weight 600 with **tight letter-spacing** (-0.025em: the letters sit slightly closer, which large text needs to look right). Times, counts and source numbers use **tabular numbers** (every digit the same width, so "1.6 s" and "12.4 s" line up and the ticking timer doesn't jiggle).
- **Hierarchy:** small grey labels ("Answer", "Sources"), the answer in 16px, the meta (route, seconds, model calls) at the top right of the answer card. Sources are numbered squares; the source a citation points to is filled in when you click its marker.
- **Citation markers** are small numbered tags attached to the word before them.
- **Waiting:** a placeholder **skeleton** card (grey bars where the answer will go) besides the ticking timer. It stops pulsing for people who ask for reduced motion.
- **Dark mode** keeps the same structure with a near-black background; the accent becomes near-white.
- On phones, the passages use the card's full width.

### The font is served by this service

Inter comes from Google Fonts' Latin subset (48 KB, variable weight 400 to 700, with tabular numbers), saved in `app/static/fonts/` with its license (SIL Open Font License, which allows redistributing it). The page doesn't load it from Google: its **Content Security Policy** (the header telling the browser what the page may load) allows only this service, and loading it from Google would tell Google about every visitor. The policy gains `font-src 'self'`; `GET /fonts/inter-latin.woff2` serves it, cached for a week.

### What changed

| File | Change |
| --- | --- |
| `app/static/index.html` | New styles and layout; answer card header, numbered sources, skeleton; markers show the number only |
| `app/static/fonts/inter-latin.woff2`, `Inter-LICENSE.txt` | The font and its license |
| `app/main.py` | `GET /fonts/inter-latin.woff2`; `font-src 'self'` in the page's policy |
| `tests/test_api.py` | The font is served, and the policy allows it |

### Check it yourself

```bash
.venv/bin/uvicorn app.main:app --port 8000   # open http://localhost:8000, try light and dark mode, and a narrow window
.venv/bin/pytest -q tests/test_api.py
```

### Concepts

- **Design tokens:** the colors are named variables (`--border`, `--muted`, `--accent`) set once at the top; dark mode only redefines them. Changing the look means changing a few values, not every rule.
- **Variable font:** one file holds every weight from 400 to 700, instead of one file per weight.

---

## Citations: one passage per claim

**Goal:** when the answer cites one source for two claims, show the passage behind each. Before, the claims were joined into one focus and only the best-matching passage was shown, so one claim's evidence could be missing. Example (5-12-050, landlord's right of access): the answer said "two days' notice before entering [1]" and "notify the tenant within two days after an emergency entry [1]", and the excerpt showed only the second rule.

### How it works (`app/excerpt.py`)

1. `claims_by_id` now keeps each sentence citing a source as its own **claim**, instead of joining them.
2. `best_passages(body, focuses)` picks a passage for each claim (claim + question), with the same scoring as before.
3. Passages that **overlap** or touch are **merged** into one stretch, so a sentence is never shown twice; the rest are shown in the order they appear in the document. At most 3 claims per source get a passage.
4. **Number words** count as numbers: "two days" now matches like "60 days" (weight 2). Without this, `two` was dropped as a short word, and the two 5-12-050 rules ("no less than two days" before, "within two days after") looked alike: both claims also paraphrased list item (f), and both picked the list.

The API's `Citation` gets `passages: [{text, highlights}]`; `snippet` (all passages, separated by a blank line) and `highlights` (all of them) stay for older clients. The page shows one quote block per passage, under "The passages behind the answer".

### Checked on real answers

Old vs. new excerpts on every cited document in the Day 11 and held-out runs (70 citations, answers rebuilt from the saved results): 53 the same, 17 changed. 8 citations now show 2 or 3 passages, each the evidence for a different claim (lockout: the rule, the police investigation, the damages; fire damage: the right to move out, the rent cut, the repair notice). The rest pick a different single passage or merge into one longer stretch (q045: three claims, one continuous 1,011-character passage). No change showed a worse passage. Checked on the page (light and dark): 5-12-050 shows both rules.

### What changed

| File | Change |
| --- | --- |
| `app/excerpt.py` | `best_passages()`; `_choose` / `_render` split out of `best_passage` (which now calls it); number words |
| `app/answer.py` | `claims_by_id` returns a list per source; `doc_citation(c, claims, question)` builds the passages |
| `app/schemas.py` | `Passage`; `Citation.passages` |
| `app/static/index.html` | One quote block per passage (falls back to `snippet` for older responses) |
| `tests/test_excerpt.py`, `tests/test_answer.py` | Two claims → two passages in document order; the same passage shown once; at most 3; end to end through `run()` |
| `README.md` | The `passages` field; 199 tests |

### Check it yourself

```bash
.venv/bin/pytest -q tests/test_excerpt.py tests/test_answer.py
.venv/bin/python -c "
from app.answer import answer
r = answer('How much notice must my landlord give before entering my apartment, and when can they enter without notice?')
for c in r.citations:
    for p in c.passages: print(p.text, end='\n\n')"
```

### Concepts

- **Claim:** one sentence of the answer that cites a source. One source can back several claims, each with its own evidence.
- **Overlapping intervals, merged:** two passages are ranges of sentences (start, end). Sorted by start, a range that begins before the previous one ends is joined to it. The same idea merges calendar bookings or time ranges.

---

## Plain-model baseline: what the data and documents add

**Goal:** measure the README's claim that "a plain chatbot answers confidently and often wrongly", instead of asserting it. The before/after numbers (84.4% → 100%) show the fixes worked; they don't show the system beats a simpler approach. Day 10's outside comparison (Claude + an open-data MCP server) was skipped (it needs a paid Anthropic key); this is the cheap, controlled version.

### The setup (`evals/plain_baseline.py`)

The same model (`gemini-3.1-flash-lite`) answers each of the 87 questions **from memory**: no SQL, no documents, no search. One call per question. To keep it a fair test, not a **straw man** (a version built to lose):

- it gets today's date, a description of what the questions cover, and the same answer rules as the real system (be specific, say "proposed" for the budget, be brief);
- it may say it doesn't know (`refused=true`), which counts as a refusal, not a wrong answer.

Scored by the same deterministic checks and refusal checks. The pipeline-only metrics (route, SQL, retrieval, citations) don't exist for it, and faithfulness doesn't apply: with no sources, every claim is "unsupported". The judge still grades correctness against the reference.

### Results (2026-11-27, `evals/results/baseline-plain-summary.json`)

| | Plain model | This system (Day 11) |
| --- | --- | --- |
| Answer checks | 27.3% (21/77) | 100% |
| Data-table questions | 1/33 (declines 32) | 33/33 |
| City code questions | 20/27 | 27/27 |
| Budget questions | 0/7 (all 7 answered, all wrong) | 7/7 |
| Both | 0/10 | 10/10 |
| Wrong answers | 17 of its 38 answers | 0 |
| Unanswerable answered anyway | 3/10 | 0/10 |
| Judge correctness | 24.7% | 98.7% |
| Latency p50 / cost | 0.8 s / $0.00015 | 2.3 s / $0.003 |

What the numbers say:

- **Counts:** it knows it can't know them and declines (honest, but no help). Its one right "data" answer is a ranking it could guess (Streets and Sanitation handles the most requests).
- **City code:** it knows much of the Residential Landlord and Tenant Ordinance from training (20/27), but gets section numbers wrong (heat under 5-12-110(f); five answers cite chapter 13-196, replaced by 14X) and some rules wrong (security deposit back "within 7 days"; the ordinance says 45).
- **Budget:** the proposed 2027 budget is newer than what it learned; it answers anyway, every amount wrong (Fire Department $835.5 million vs. $914.4 million proposed).

### Fair-scoring check

Each of the 17 wrong answers was read. One is a scorer false alarm: q057's "5-day written notice" is right, but the check looks for "5 days" or "five" (28.6% counting it). One "unanswerable" answer (hot water at 120°F) is probably right in substance, from the old rule 13-196-430, but cites 13-196-410 (the old heat section); it counts as answered because the loaded documents can't support it. Both are footnoted in the README. A first draft of the README said the hot-water rule "isn't there"; the reference answer showed it was, so the wording was corrected.

### What changed

| File | Change |
| --- | --- |
| `evals/plain_baseline.py` (new) | `run_plain(question, today)`: one call, no sources; returns the same `Trace` the scorer reads |
| `evals/run_evals.py` | `--baseline plain`: uses it, drops the pipeline-only metrics and faithfulness |
| `tests/test_evals.py` | The baseline sends no sources and gives the date |
| `evals/results/baseline-plain-summary.json` | The metrics |
| `README.md` | "Compared with a plain model" table and examples; the problem statement now cites the measurement |
| `CLAUDE.md` | Day 10: the plain baseline's numbers |

### Check it yourself

```bash
LLM_REQUESTS_PER_MINUTE=120 LLM_USD_PER_M_INPUT=0.25 LLM_USD_PER_M_OUTPUT=1.5 \
  .venv/bin/python -m evals.run_evals --baseline plain --label baseline-plain   # ~2 min, ~$0.02 (free from the cache)
```

### Concepts

- **Baseline:** the simplest reasonable alternative, measured the same way. Improvements over your own first version show progress; a gap over a baseline shows the design is worth its cost.
- **Straw man:** a baseline set up to lose (no date, no permission to refuse, a weaker model). Its numbers would flatter the system and convince nobody.
- **Closed-book vs. open-book:** a model answering from its training (closed-book) vs. from sources given at question time (open-book, i.e. RAG and tools). Closed-book can't know anything newer than its training data, like a budget proposed this fall.

---

## README: the passage behind each claim

**Goal:** the README describes the excerpts and the new `highlights` field.

### What changed

| File | Change |
| --- | --- |
| `README.md` | "What makes the answers trustworthy": each document citation shows the passage behind the claim, highlighted; "Try it": the `highlights` field of a citation |

### Check it yourself

Read "How it works" and "Try it" in `README.md`.

### Concepts

- **Documenting an API change:** a new response field is only useful to API users once the docs mention it (FastAPI's `/docs` page lists it automatically from `app/schemas.py`).

---

## Demo GIF and screenshot re-recorded with the new page

**Goal:** the README shows the page as it is now (grouped examples, the passage behind the answer with its words marked).

Recorded the same way as on Day 14, so the two are comparable: a local server on the real database and the paid key, the same question ("How many rat complaints were made in ward 1 in 2026, and what must a landlord do about rodents?"), driven in headless Chrome. The reply cache pointed at an empty folder (`LLM_CACHE_DIR`), so all 4 model calls were live and the time shown is real: **5.7 s** (Day 14: 4.2 s; Gemini's speed varies from call to call). Same answer as Day 14: 1,099 complaints (SQL on code `SGA`, duplicates excluded) and section 5-12-110, whose excerpt now starts at "Failure to maintain the foundation, exterior walls or exterior roof … protected against rodents".

### What changed

| File | Change |
| --- | --- |
| `docs/demo.gif` | 11 frames: typing, asking, the answer, the sources (349 KB) |
| `docs/screenshot.png` | The answer with its sources open |
| `README.md` | The caption under the GIF: highlighted sentence, 5.7 s |

### Check it yourself

Open the repository page on GitHub: the new GIF plays at the top.

### Concepts

- **Comparable measurements:** re-recording with the same question, setup and cold cache means the only differences in the picture are the page changes (plus Gemini's normal variation in speed).

---

## Page: excerpts that show the evidence, a live timer and Cancel, examples that ask

**Goal:** five fixes from a look at the page (`docs/screenshot.png`). Most important: the excerpt under a document citation should show the text that supports the answer.

### The problem with the old excerpt

A citation's excerpt was the **first 300 characters** of the chunk. In the screenshot, the answer quotes 5-12-110's rodent rule, but the excerpt shows the section's opening ("In addition to any remedies provided under federal law…") and stops at "circumst…". A reader checking the source can't find the claim in it.

### How the passage is picked (`app/excerpt.py`)

After Gemini writes the answer, code knows which sentence cites which source (`[D2]`). For each cited chunk:

1. The chunk is cut into **pieces**: sentences of prose (PDF line wraps joined back into one line) and rows of tables (the budget pages keep their `|` rows, one per line). Times like "8:30 a.m." and list numbers like "1." don't end a sentence. One long rule is kept whole up to 800 characters (the heat rule is a single 560-character sentence).
2. Every **window** of whole pieces that fits in 400 characters and starts at a piece sharing a word with the claim or the question gets a score: the distinct words it shares, compared by a rough **stem** ("rodents" = "rodent", "heating" = "heat"). Each word counts once, so repeating one word doesn't win. Numbers count more (`914,383,396` pins the budget row); years count less (every budget page says 2027). Common words ("shall", "section", "required") don't count.
3. The best window wins (a tie keeps the earlier one). The words that matched come back in a new `highlights` field of the citation, and the page marks them.

On the real chunks:

| Claim | Old excerpt | New excerpt |
| --- | --- | --- |
| Landlords must keep the building protected against rodents (5-12-110) | "In addition to any remedies provided under federal law…" | "…Failure to maintain the foundation, exterior walls or exterior roof … protected against **rodents**;…" |
| Fire Department, 2027: $914,383,396 (budget p. 120) | "PUBLIC SAFETY / Public Safety / FUNDING COMPARISON…" (cut before the row) | The table header through "Chicago **Fire** **Department** \| 907,646,972 \| **914,383,396**" |
| Landlord's notice before entering (5-12-050) | The section's first lines | "…the **landlord** shall **give** the tenant **notice** of the landlord's intent to **enter** of no less than two **days**." |

Two dead ends on the way, kept for the record: preferring the *later* window on a tie fixed the rodent excerpt but moved the notice excerpt to a different sentence that scored the same ("notice of such entry within two days *after* such entry"). Starting windows only at a matching piece fixed both.

Nothing else depends on the excerpt: the evals score the answer, the route, the SQL and the chunk ids, not the snippet, so no eval rerun was needed.

### The page (`app/static/index.html`)

| Before | After |
| --- | --- |
| A fixed "Looking it up…" for up to 30 s | A ticking clock ("Looking it up… 12 s") and a **Cancel** button (`AbortController` stops waiting; the server still finishes, so it still counts toward the limits) |
| Six long example questions; a click only filled the box | Short labels in four groups (City data, City code, Budget, Both); a click asks right away (with no key saved: the key box opens instead) |
| Enter added a new line | Enter asks, Shift+Enter adds a line (not while an **input method** is composing, e.g. Japanese or Chinese typing) |
| `[1]` raised with `vertical-align: super`, which pushed its line down (uneven line spacing) | Raised with `position: relative`, `line-height: 0`: lines stay evenly spaced |
| Excerpts folded, in monospace, PDF line breaks kept | "The passage behind the answer" shown open, in the normal font, with the matching words marked (`<mark>`, built as text nodes: still no `innerHTML`); the SQL stays folded |
| Ask button below the API-key box | Ask directly under the question; the key box at the bottom (open on a first visit) |

### What changed

| File | Change |
| --- | --- |
| `app/excerpt.py` (new) | Pick the passage that supports a claim; the words to highlight |
| `app/answer.py` | `doc_citation(chunk, focus)`, `claims_by_id(answer)`: cited excerpts are picked after the answer is written; 400 characters instead of 300 |
| `app/schemas.py` | `Citation.highlights` (a new field; existing API clients ignore it) |
| `app/static/index.html` | The five page changes above |
| `tests/test_excerpt.py` (new), `tests/test_answer.py` | 8 tests: stems, the passage behind the claim, no match, repetition, budget rows, line wraps and times, starting at the match, the answer flow |
| `README.md` | Test count 170 → 194 |

### Step by step

1. Read real chunks (5-12-110, the budget's Public Safety page, 14X-8-802.2.2, 5-12-050) to see how text is stored: PDF line wraps in the code, `|` tables in the budget.
2. Wrote the passage picker; checked it on those chunks; fixed long sentences (kept whole), "p.m." and "1." (not sentence ends), and the tie rule (twice, above).
3. Wired it into the answer step; the page renders the highlights as text nodes.
4. Ran a local server against the real database with a throwaway API key, and drove the page in **headless Chrome** (light and dark): example without a key → key box; timer and Cancel on an uncached question; Shift+Enter adds a line; Enter asks; the rodent passage marked. The dark run first hit the server's 5-a-minute limit (the limiter works); rerun with the limit raised for the test.

### Check it yourself

```bash
.venv/bin/pytest -q tests/test_excerpt.py
uvicorn app.main:app --reload   # http://localhost:8000: ask "How many rat complaints were made in ward 1 in 2026, and what must a landlord do about rodents?"
```

Source 2's excerpt should start at "Failure to maintain the foundation…", with "rodents" marked.

### Concepts

- **Stemming:** cutting words to a common root so "rodent" and "rodents" match. Search engines use careful stemmers (Postgres's `english` config, used for BM25 on Day 4); a rough one is enough to pick a passage.
- **Sliding window:** score every stretch of consecutive pieces that fits a size, keep the best one.
- **Evidence highlighting:** showing the exact words behind a claim makes a citation checkable in seconds, which is the point of citing.
- **`AbortController`:** the browser's way to cancel a `fetch`; the server isn't told, so cancelling saves the visitor's time, not the server's work.

---

## Dependabot's first pull requests: three merged after a real test, one closed

**Goal:** handle the four pull requests Dependabot opened within a minute of being switched on.

### Why CI's green check wasn't enough

Dependabot's pull requests don't get the repository's secrets, so their `eval` job **skipped** (and a skipped step counts as a pass). Only the unit tests had run. A new Gemini SDK or FastAPI version can change behavior that unit tests fake away, so the three package updates were tested together, the way production runs them:

| Check | Result |
| --- | --- |
| Fresh venv with fastapi 0.165.0, pydantic 2.14.4, google-genai 3.6.1 | Installs; Starlette unchanged (1.10.0) |
| `pytest -q` | 186 passed |
| Live eval, 20 questions, nothing cached (every call through the new SDK), paid key | 20/20 answer checks and refusals; the one SQL "miss" is q012, the known scorer false alarm; p50 2.9 s |
| Docker image built with them | `/health` ok, page 200, no key 401 |

Merged: #2 google-genai 3.5.0 → 3.6.1, #3 pydantic 2.14.3 → 2.14.4, #4 fastapi 0.163.2 → 0.165.0.

Closed: #1 python 3.12-slim → 3.15-slim. A new Python version is a bigger change that CI doesn't cover (it runs on 3.12 and doesn't build the image). `dependabot.yml` now ignores minor and major Python updates for the image; patch and security updates still come through.

**Not yet live:** Cloud Run still runs the image built before these updates, until the next deploy.

### What changed

| File | Change |
| --- | --- |
| `requirements.txt` | The three updates (Dependabot's commits) |
| `.github/dependabot.yml` | Ignore minor/major Python updates for the image |

### Check it yourself

```bash
gh pr list --state all --limit 4
```

### Concepts

- **A skipped check isn't a passed check:** look at what a green mark actually ran before trusting it.
- **Semantic versioning:** MAJOR.MINOR.PATCH; patch = fixes, minor = new features (should be compatible), major = breaking changes. Automatic updates are safest at patch level.

---

## Security pass: README "Security" section; live checks

**Goal:** list the defenses where a reader looks, and record the live checks.

A forged `X-Forwarded-For` doesn't dodge the rate limit on the live service: seven requests, each claiming a different address (203.0.113.1 to .7), got `200 200 200 200 200 429 429`. Cloud Run appends the real address and the app reads only that entry (`TRUSTED_PROXIES=1`).

### What changed

| File | Change |
| --- | --- |
| `README.md` | "Security" table: SQL, database, API, page, secrets, cloud, supply chain; the guard's allow-list in "How it works" |

### Check it yourself

Read the "Security" section of `README.md`.

### Concepts

- **Testing a defense:** a rate limit or a guard is only known to work after someone tries to get around it; each line of the table was attacked once.

---

## Security pass (4/4): the Mac, GitHub and Google Cloud

**Goal:** the defenses around the code.

### This Mac

- The local Postgres listened on **all network interfaces** (`0.0.0.0:5432`) with the password `postgres`: anyone on the same Wi-Fi could log in as superuser. `docker-compose.yml` now publishes 5432 and 8000 on `127.0.0.1` only.
- `.env` was readable by every user account on the Mac (`-rw-r--r--`); now `-rw-------` (owner only).

### GitHub

- The workflow's token: `permissions: contents: read` (it can read the code, nothing else).
- Actions **pinned to commit ids** (`actions/checkout@3d3c42e…  # v7.0.1`): a tag can be moved to other code, a commit id can't. This blocks a **supply-chain attack** through a hijacked action.
- **Dependabot** alerts and security fixes on; `.github/dependabot.yml` checks pip packages, actions and the Docker base image weekly. (Dependabot's pull requests don't get the repository's secrets, so their eval job skips.)
- `main` protected: no force-push, no deletion, for admins too.
- Already on: secret scanning and push protection (GitHub refuses a push containing a known key format). The whole git history was scanned for key, password and token patterns: nothing.
- `pip-audit` on `requirements.txt` and `requirements-dev.txt`: no known vulnerabilities.

### Google Cloud

- Google's default compute service account had **Editor** (broad write access to the project). Nothing of ours runs as it (Cloud Run: `civic-api`; builds: `civic-build`); the role is removed.
- Both Gemini keys are restricted to the Gemini API only (checked).
- The demo key pasted in the chat on Day 13 is deleted (Google rejects it).

### What changed

| File | Change |
| --- | --- |
| `docker-compose.yml` | Ports on 127.0.0.1 |
| `.github/workflows/ci.yml` | Token read-only; actions pinned |
| `.github/dependabot.yml` | New |
| (settings) | `.env` 600; Dependabot on; `main` protected; Editor removed from the default compute account |

### Check it yourself

```bash
docker compose ps --format "{{.Ports}}"            # 127.0.0.1:5432->5432/tcp
gh api repos/salviromain/chicago-civic-assistant/branches/main/protection --jq .allow_force_pushes.enabled   # false
```

### Concepts

- **Supply-chain attack:** compromising something you depend on (a package, a CI action) instead of your own code. Pinning exact versions and auditing them is the defense.
- **Least privilege, for accounts:** a broad default role that nothing needs is a risk with no benefit.

---

## Security pass (3/4): the API refuses big bodies and key guessing, sends security headers, and spares Neon

**Goal:** close the gaps found in the API's attack surface.

| Gap | Fix |
| --- | --- |
| A request body could be up to 32 MB (Cloud Run's limit); a few at once could exhaust the 512 MB instance | Bodies over 16 KB get **413** before being read; a POST without `Content-Length` gets **411** |
| Wrong API keys were unlimited | Past 10 wrong keys a minute (or 100 a day) from one client: **429** instead of 401. The right key still works. (The key is 256 random bits, so guessing it is hopeless anyway; this stops the noise and the cost.) |
| Only the page had security headers | Every response: `Strict-Transport-Security` (HTTPS only, a year), `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Cache-Control: no-store` |
| `/health` (no key needed) queried the database on every call: pinging it all day would keep Neon awake and use the free plan's compute hours | The database check runs at most every 30 s |
| The page made any citation URL a link | Only `http(s)://` URLs become links (never `javascript:`), with `noopener noreferrer` |

### What changed

| File | Change |
| --- | --- |
| `app/main.py` | `security` middleware (body size, headers); `auth_failures` limiter; cached `database_ok()` |
| `app/static/index.html` | Web links only |
| `tests/test_api.py` | 413; headers on every response; key guessing → 429; health checked once in 30 s |

### Check it yourself

```bash
curl -s -o /dev/null -w "%{http_code}\n" -X POST https://civic-api-408605137306.us-east5.run.app/query \
  -H "Content-Type: application/json" --data-binary @<(head -c 20000 /dev/zero | tr '\0' 'x')   # 413
curl -sI https://civic-api-408605137306.us-east5.run.app/health | grep -i -E "strict|nosniff|frame"
```

### Concepts

- **HSTS:** tells browsers to use only HTTPS for this site, so a network attacker can't downgrade a visit to plain HTTP.
- **Resource exhaustion (DoS):** making a service spend its memory, CPU or quotas; limits on size, rate and work are the defense.

---

## Security pass (2/4): civic_reader is read-only by itself, without temp tables

**Goal:** a second line behind the guard: even if a query got past it, or our code forgot its READ ONLY transaction, the database role alone must refuse to change anything.

### Found on Neon

`civic_reader` could read only the four tables (good), but it could still create **temporary tables** (Postgres gives every role that right by default), had no connection limit, and was read-only only because `app/db.py` opens READ ONLY transactions.

### The fix (Neon and local)

- `default_transaction_read_only = on` for the role: every transaction it opens is read-only unless it explicitly asks otherwise, which the guard doesn't allow.
- `REVOKE TEMPORARY ... FROM PUBLIC`: no temporary tables.
- `CONNECTION LIMIT 20`.

Applied to Neon with `scripts/setup_neon.py --harden` (same password, no copy) and locally; in `db/init.sql` for new local databases. Verified as civic_reader: `CREATE TABLE` now fails with "cannot execute CREATE TABLE in a read-only transaction"; `SHOW default_transaction_read_only` is `on`; no TEMP privilege. The `--check` mode now tests both.

Also checked: the Neon owner password that appeared in the chat on Day 13 is rejected (it was rotated).

### What changed

| File | Change |
| --- | --- |
| `scripts/setup_neon.py` | Role limits in the setup; `--harden`; `--check` tests read-only and temp |
| `db/init.sql` | Same limits locally |

### Check it yourself

```bash
.venv/bin/python -m scripts.setup_neon --check
```

### Concepts

- **Defense in depth:** independent layers (the parser, the code's READ ONLY transaction, the role's own settings, its privileges), so one mistake isn't enough to cause harm.

---

## Security pass (1/4): the SQL guard allow-lists functions instead of deny-listing them

**Goal:** close the gaps found by running 32 hostile queries through `app/sql_guard.py`.

### What got through before

Writes, second statements, system tables and the 25 listed dangerous functions were all blocked. These passed: `inet_server_addr()` and `version()` (the server's address and version), `database_to_xml()` (dumps whole tables as XML), and in principle any harmful function nobody had put on the list. The guard used a **deny-list**: it blocked the dangers someone had thought of.

### The fix: an allow-list

`ALLOWED_FUNCTIONS` lists what counting and summarizing needs (aggregates, window functions, dates, text, math, `CASE`/`CAST`, which sqlglot also treats as functions); everything else is refused. Functions in `FROM` keep their own list (`generate_series`, `unnest`), whose size the 15 s timeout caps.

**Cost in accuracy: none.** Every query known to be right (262 distinct: the reference SQL of all 102 questions, every query the agent wrote in the eval runs, every SQL plan in the reply cache, the examples in `docs/TABLES.md`) still passes.

### What changed

| File | Change |
| --- | --- |
| `app/sql_guard.py` | `ALLOWED_FUNCTIONS` replaces `BLOCKED_FUNCTIONS` |
| `tests/test_sql_guard.py` | 11 refused functions (server info, XML dumps, `repeat`, `pg_stat_get_activity`, ...); a query using many analytics functions still passes |

### Check it yourself

```bash
.venv/bin/python -c "from app.sql_guard import check_sql; check_sql('SELECT version() FROM building_permits')"
```

### Concepts

- **Allow-list vs. deny-list, again:** the same idea as `.dockerignore`. A deny-list fails open (an unlisted danger gets through); an allow-list fails closed (an unlisted need is refused, which a test catches).

---

## Day 14 (3/3): the page is live; the plan is done

**Goal:** put the page on the live service, check it there, and close the plan.

### Checked on the live service

`sh scripts/deploy.sh` (revision `civic-api-00002-wdn`). `GET /` returns the page with the security headers (`Content-Security-Policy`, `X-Content-Type-Options: nosniff`). A question asked through the page in headless Chrome, dark mode: "How much notice must my landlord give before entering my apartment?" → two days' notice, except emergencies, from section 5-12-050, 14.5 s (free tier, first request after the service had scaled to zero).

### Where it stands

All 14 days of the plan are done: three tables and four document sets loaded; Text-to-SQL and document search behind a router; cited answers that refuse when unsupported; an 87-question eval set plus 15 held-out questions; experiments; failures fixed (answer checks 84.4% → 100%, held-out 15/15); rate limits, logs and a Docker image; Neon, Cloud Run, Secret Manager; CI with a live eval gate; a web page, a demo and a README.

Possible next steps: a daily question cap stored in the database (so it survives restarts), then the paid key for the demo (2–4 s instead of 15–35 s).

### What changed

| File | Change |
| --- | --- |
| `CLAUDE.md` | Day 14 done; next steps |

### Check it yourself

Open https://civic-api-408605137306.us-east5.run.app, click "API key", paste the key (`gcloud secrets versions access latest --secret=service-api-key | pbcopy`), ask a question.

### Concepts

- **Cold start, seen by a user:** the first visitor after an idle spell waits for the container to start and Neon to wake, a few seconds on top of the answer time.

---

## Day 14 (2/3): the README, for someone seeing the project for the first time

**Goal:** a README that a recruiter or engineer can read in two minutes: what problem it solves, a demo, the results, how it works and why the answers can be trusted, then the details.

### The new order

1. One paragraph: what it does (Text-to-SQL + RAG, cited, refuses).
2. The demo GIF and one example answer with its numbers.
3. **The problem** it solves, in plain words.
4. **Results:** first run, final and held-out, in one table, with the caveat about tuning on the eval set right under it.
5. **How it works:** a diagram with the guardrails on it, and four points on what makes the answers trustworthy (the model never touches the database directly; rules checked in code; documented data traps; citations built by code).
6. **Try it** (page and API), **run it locally**, **deployment**.
7. The full evaluation and experiment tables, **limits**, the repository layout, data sources.

Removed: the "work in progress" banner, "MCP" from the stack (never used), and a table that repeated the results. Every number was copied from `evals/results/*-summary.json` or the build log; the local setup steps were checked against the scripts' options (documents are downloaded by hand first).

### What changed

| File | Change |
| --- | --- |
| `README.md` | Rewritten as above |

### Check it yourself

Open the repository page on GitHub: the GIF plays at the top.

### Concepts

- **Inverted pyramid:** the most important information first (what, does it work, how well), details after, so a reader who stops early still gets the point.

---

## Day 14 (1/3): a web page to ask questions, served by the API

**Goal:** something a person can use without `curl`: the live service had only the API and its `/docs` page.

### The page (`app/static/index.html`, served at `/`)

- A question box, six example questions (one click fills the box), and an **API key** field. The key is kept in the browser's **localStorage** (this browser only) and sent as `X-API-Key`; without it the page says how to get one.
- The answer, with each `[1]`, `[2]` a link to its source; under it the route ("data tables + documents"), the time, the number of model calls and the request id (the same id as the server's log line).
- Sources: the dataset or code section, linked to the original; for a table answer, the SQL that ran; for a document, an excerpt.
- Clear messages for each error: 401 (key), 422 (length), 429 (with "try again in N s" from `Retry-After`), 502/503/504 (the server's own text).
- A footer: answers come from a language model, check the sources; the 2027 budget is proposed; not legal advice; questions go to Gemini's free tier, which may use them.
- Light and dark themes (follows the system), works on a phone, respects "reduce motion". No external scripts, fonts or trackers.

### Safety

- Nothing from the server is inserted as HTML: the answer and sources are added as **text** (`append`, never `innerHTML`), so an answer containing `<script>` would show as text, not run. A test checks the page has no `innerHTML`.
- A **Content Security Policy** header tells the browser the page may load nothing from other sites and may only call this service (`connect-src 'self'`); it can't be framed by another site (`frame-ancestors 'none'`).

### Checked

Locally in headless Chrome, driven over the **DevTools protocol** (a script fills in the key and question, clicks Ask, captures the page): the answer and sources render; links are readable in dark mode; no horizontal scroll at 500 px. A new question for the demo ("How many rat complaints were made in ward 1 in 2026, and what must a landlord do about rodents?"): 1,099 complaints (checked in the database) and section 5-12-110, 4.2 s, 4 model calls. Saved as `docs/demo.gif` and `docs/screenshot.png`.

### What changed

| File | Change |
| --- | --- |
| `app/static/index.html` | New: the page |
| `app/main.py` | `GET /` with the security headers |
| `tests/test_api.py` | The page is served, with the policy, and without `innerHTML` |
| `docs/demo.gif`, `docs/screenshot.png` | The demo |

### Check it yourself

```bash
.venv/bin/uvicorn app.main:app --reload    # then open http://localhost:8000 and paste SERVICE_API_KEY from .env
```

### Concepts

- **XSS (cross-site scripting):** text from elsewhere inserted as HTML can run as code in the visitor's browser. Inserting it as text makes that impossible.
- **Content Security Policy:** a response header listing what a page may load and contact; the browser enforces it, so even a bug can't pull in a script from another site.
- **localStorage:** a small per-site store in the browser; it stays on that device and is never sent to the server by itself.

---

## Day 13 (7): CI is green; Day 13 done

**Goal:** confirm the CI eval works end to end, and record Day 13 as done.

### The run

`gh workflow run CI` on `main` (run 45962414423): tests passed; the eval job, on the paid key against Neon, answered 10 of 10 correctly (SQL execution 6/6, answer checks 8/8, refusals 2/2) in 0.6 minutes, no errors, no retry needed, p50 2.7 s, p95 8.0 s, $0.0039 a question (~$0.04 the run). No more Node.js 20 warnings.

### What changed

| File | Change |
| --- | --- |
| `CLAUDE.md` | Day 13 done: CI on the paid key, first green run, `gh` logged in; the demo stays on the free key |

### Check it yourself

```bash
gh run list --workflow CI --limit 3
gh run view 45962414423 --log | grep "Eval subset" | tail -20
```

### Concepts

- **`workflow_dispatch`:** a workflow that can also be started by hand (button or `gh workflow run`), handy for checking CI changes without opening a pull request.

---

## Day 13 (6): CI's eval uses the paid key

**Goal:** a CI eval that reflects the code, not the free tier's load.

The free tier timed out in all three places it was tried (the live service, the dry run, the first CI run). The GitHub secret `GEMINI_API_KEY` now holds the paid development key, and the job allows 60 calls a minute instead of 8. Cost: 10 questions × ~$0.004 = **about $0.04 a run**, one run per pull request (plus manual runs). The demo on Cloud Run keeps the free key: its daily limit lives in memory and resets when the instance restarts, so it isn't a hard cap on spending.

### What changed

| File | Change |
| --- | --- |
| `.github/workflows/ci.yml` | `LLM_REQUESTS_PER_MINUTE: 60`; comment: paid key, cost |
| GitHub secret `GEMINI_API_KEY` | The paid key (set from `.env` with `gh secret set`, never printed) |

### Check it yourself

```bash
gh workflow run CI && gh run watch
```

### Concepts

- **Cost of a check vs. its value:** a 4-cent run per pull request is cheap next to a broken answer reaching the live service; a full 87-question eval (~$0.30) stays a manual step.

---

## Day 13 (5): the first CI eval failed on Google's 504s: errored questions now get one retry

**Goal:** make the CI eval fail for problems in this system, not for a moment when the free tier is overloaded.

### What happened

The first CI eval run (started from the Actions tab) failed: `FAILED: 2 questions errored`. Reproduced locally in a clean clone set up like CI: q014 and q037 got `504 DEADLINE_EXCEEDED` from Gemini's free tier, even after `app/llm.py`'s own retries (2, 4, 8 s). The answers that did come back were all right (6/6 checks, 2/2 refusals). The gate worked as written, but an outage at Google isn't a regression here.

### The fix

`run_evals` now retries the questions that errored, once, after a 30 s pause (`--retry-wait`, `-1` turns it off). A question that fails twice still fails the gate, so a real bug (which fails every time) can't hide behind the retry. The results file ends with one line per question, the retry's result replacing the error.

Checked with a faked failure (cached replies, no calls): q038 errored, was retried, answered; the run passed with one line per question.

Also: the GitHub actions moved to `@v7` (`checkout`, `setup-python`, `upload-artifact`), the current versions, which run on Node.js 24; v4/v5 gave "Node.js 20 is deprecated" warnings.

### What changed

| File | Change |
| --- | --- |
| `evals/run_evals.py` | `one_pass()`; errored questions retried once; final file rewritten in order; `--retry-wait` |
| `.github/workflows/ci.yml` | Actions at v7 |

### Check it yourself

GitHub → Actions → CI → Run workflow; the log shows `retrying N errored question(s)` when the free tier stalls.

### Concepts

- **Flaky test:** one that fails sometimes without any change in the code, here because a remote service was overloaded. One retry absorbs that; a failure on every try is still reported.

---

## Day 13 (4/4 so far): README and CLAUDE.md describe the deployment

**Goal:** record where everything runs and what's left of Day 13.

### What changed

| File | Change |
| --- | --- |
| `README.md` | New "Deployment" section: live URL, Cloud Run, Neon, Secret Manager, free-tier demo key, CI |
| `CLAUDE.md` | Day 13 status, project and secret names; Neon is the production database while `DATABASE_URL` stays local |

### Left

- Add the GitHub secrets `GEMINI_API_KEY` (demo key) and `READONLY_DATABASE_URL`, then run the CI eval once.
- Decide whether the demo keeps the free key (slow at times, $0) or uses the paid one (fast, a small capped cost).

### Check it yourself

Read the "Deployment" section of `README.md`.

### Concepts

- **Production vs. development configuration:** the same code, different settings per place (local database and paid key on the Mac; Neon and the free key on Cloud Run), all from environment variables.

---

## Day 13 (3/4): CI runs a small live eval on every pull request

**Goal:** catch a change that breaks answers before it's merged, not only one that breaks the unit tests.

### The eval job (`.github/workflows/ci.yml`)

On every pull request (and from the Actions tab, "Run workflow"), after the tests pass: 10 questions chosen to cover the three routes, the main traps and refusals, answered live against Neon as `civic_reader`, without the judge:

| Questions | What they check |
| --- | --- |
| q005, q014, q021, q037 | City-generated requests kept, "open fire hydrant" is a type, ties, average vs. median |
| q038, q063 | A code section, a budget figure |
| q070, q078 | Both routes in one question |
| q081, q084 | Refusals: no community area in violations; hot water temperature not in the loaded chapters |

`run_evals --fail-under 0.8` makes the job fail if answer checks or correct refusals fall below 80%, a question errors, or the run stops early (quota). The results are kept as a download (artifact `eval-ci`). Without the two GitHub secrets, the job skips with a warning instead of failing.

**Dry run, set up exactly as CI** (demo key, Neon, empty cache, no judge): 10/10, passed, 4.0 minutes, ~25 calls on the free key (`evals/results/ci-dryrun-free-tier-summary.json`). Free-tier latency in that run: p50 17 s, p95 35 s without pacing.

### Secrets it needs (GitHub → Settings → Secrets and variables → Actions)

- `GEMINI_API_KEY`: the free demo key (CI costs $0; a day when the demo used up the quota fails CI that day).
- `READONLY_DATABASE_URL`: the Neon `civic_reader` URL.

### What changed

| File | Change |
| --- | --- |
| `.github/workflows/ci.yml` | `eval` job; `workflow_dispatch` |
| `evals/run_evals.py` | `--fail-under` and `gate()` |
| `tests/test_evals.py` | The gate: passes, low score, errors, early stop, no refusal questions |
| `evals/results/ci-dryrun-free-tier-summary.json` | The dry run |

### Check it yourself

After adding the secrets: GitHub → Actions → CI → Run workflow, or open a pull request.

### Concepts

- **Eval in CI:** unit tests check code paths with fake models; a small live eval checks that real answers are still right. It's kept small because every run costs calls.
- **Quality gate:** a threshold that turns a score into pass/fail, so a regression blocks the merge instead of being noticed later.

---

## Day 13 (2/4): live on Cloud Run, next to the database

**Goal:** a public HTTPS endpoint running the Day 12 image, with secrets from Secret Manager and the least access needed.

### The pieces

| Piece | What it is |
| --- | --- |
| **Cloud Run** service `civic-api`, region `us-east5` (Columbus, Ohio) | Runs the container on demand; scales to zero when idle. Ohio, because Neon is in `aws-us-east-2` (Ohio): each database round trip stays short. |
| Service account `civic-api` | The identity the service runs as. Its only permission: read the three secrets. |
| Service account `civic-build` | The identity Cloud Build uses to build the image (role **Cloud Run Builder**). The first deploy failed because the project's default build account lacked permissions; a dedicated account with one role is the safer fix than widening the default. |
| Secrets `gemini-demo-key`, `service-api-key`, `readonly-database-url` | Given to the container as environment variables at startup. `service-api-key` is 256 random bits, generated straight into Secret Manager. |
| `.gcloudignore` | Allow-list of what `gcloud run deploy --source .` uploads: `app/`, `docs/TABLES.md`, `requirements.txt`, `Dockerfile`, `.dockerignore`. `.env` and `data/` never leave the Mac. |
| `scripts/deploy.sh` | The deploy command, with every setting explained |

Settings: **one instance** (`--max-instances 1`: rate-limit counts are in memory), `TRUSTED_PROXIES=1`, 100 questions a day for the whole service (about what the free demo key's daily quota allows), 512 MB, 1 CPU. The Gemini key is the **free-tier** demo key from the separate project `civic-demo-516006`, which has billing off: strangers can't spend money.

### Checked on the live service

URL: `https://civic-api-408605137306.us-east5.run.app`

| Check | Result |
| --- | --- |
| `GET /health` | `{"status":"ok","database":"ok"}` (Neon reachable as civic_reader) |
| `POST /query` without the key | 401 |
| docs / sql / both / refusal questions | All correct: 3.3 s, 20.5 s, 8.7 s, 0.2 s (spaced 25 s apart) |
| Four questions in a row, fast | The 4th got a 504 after 30 s |
| Logs | One JSON line per query in Cloud Logging, as fields (`status`, `latency_ms`, `llm_calls`, `route`, `error`, `client`) |

**The free tier is the slow part.** The same pipeline on the paid key measured 2.3 s / 4.1 s (p50 / p95, Day 11). The free tier stalls at times: a local test with the demo key got four `504` server errors and a timeout on one call; the 20.5 s question had one call cut off at 12 s and retried. The CI dry run (Day 13, 3/4) measured p50 17 s / p95 35 s on the free key. The 504 in the fast burst was the app's own pacing (8 Gemini calls a minute, set for the free tier) plus a stalled call.

### Check it yourself

```bash
curl -s https://civic-api-408605137306.us-east5.run.app/health
K="$(gcloud secrets versions access latest --secret=service-api-key)"
curl -s -X POST https://civic-api-408605137306.us-east5.run.app/query -H "X-API-Key: $K" \
  -H "Content-Type: application/json" -d '{"question":"How much notice must my landlord give before entering?"}'
gcloud logging read 'resource.labels.service_name="civic-api" AND jsonPayload.message="query"' --limit 5 \
  --format="value(jsonPayload.status,jsonPayload.latency_ms,jsonPayload.route)"
```

### What changed

| File | Change |
| --- | --- |
| `.gcloudignore` | New: upload allow-list |
| `scripts/deploy.sh` | New: the deploy command |

### Concepts

- **Service account:** an identity for a program, not a person. Giving each program its own, with only the permissions it needs, limits what a leak or bug can reach.
- **Cold start:** the first request after the service scaled to zero waits for a container to start (a few seconds here).
- **`--allow-unauthenticated`:** Google lets anyone reach the URL; the app's own `X-API-Key` check and rate limits decide who gets answers.

---

## Day 13 (1/4): the database on Neon, with a read-only role made by a script

**Goal:** move the data to a hosted Postgres that Cloud Run can reach, without any password passing through a person.

### Neon

**Neon** is hosted Postgres with a free plan (1 GB storage, 100 compute-hours a month). Its compute **scales to zero**: after 5 idle minutes it pauses, and the first query afterwards wakes it (well under a second). The project is in AWS `us-east-2` (Ohio), Postgres 16 like the local database, with pgvector.

### `scripts/setup_neon.py`

1. **Copy:** `pg_dump` of the local `civic` database piped straight into `pg_restore` on Neon. Both tools run inside the local db container, so their version matches the server's; the Neon URL goes in through an environment variable, not the command line (the process list would show it). 50 seconds for 369 MB.
2. **Read-only role:** `civic_reader` on Neon with a **random 256-bit password**: SELECT on the tables, a 15 s statement timeout, as `db/init.sql` does locally.
3. **Secret:** the reader's connection URL goes straight into **Google Secret Manager** (`readonly-database-url`), where Cloud Run and CI read it. The password is never printed or written to disk; nobody needs to know it.
4. **Check:** row counts, local vs. Neon, connected as `civic_reader`, and a `CREATE TABLE` that must be refused.

```
table                       local       neon
service_requests_311    1,819,028  1,819,028
building_violations        90,738     90,738
building_permits           60,420     60,420
doc_chunks                    351        351
connected as civic_reader: writes are refused (read-only)
Neon database size: 368 MB (free plan: 1 GB)
```

The owner's connection string is in `.env` as `NEON_DATABASE_URL` (only this script uses it). `DATABASE_URL` still points at the local database, so ingest scripts can't write to Neon by accident.

### The eval set against Neon

All 87 questions with the LLM replies from the cache (so ~free) but every SQL query and search live on Neon (`neon-check`): same results as locally (answer checks 100%, SQL execution 97.7%). Table questions spent a median 0.4 s in the database; document search 1.4 s, because from this Mac each new connection to Ohio takes 190 ms and each round trip 52 ms, and a search opens several. Cloud Run runs next to Neon (Day 13, 2/4).

### What changed

| File | Change |
| --- | --- |
| `scripts/setup_neon.py` | New: copy, role, secret, check |
| `evals/results/neon-check-summary.json` | The eval set on Neon |

### Check it yourself

```bash
.venv/bin/python -m scripts.setup_neon --check
```

### Concepts

- **pg_dump / pg_restore:** export a database to one file (here a stream) and load it elsewhere, schema, data and indexes together.
- **Secret Manager:** a store for secrets with access control and versions; services read a secret at startup, so it's never in code, images or chat.
- **Scale to zero:** a service that stops when idle and costs nothing then, at the price of a short wake-up delay.

---

## Day 12 (3/3): CLAUDE.md: Day 12 done, Day 13 next

**Goal:** record Day 12's state and what Day 13's deployment depends on.

### What changed

| File | Change |
| --- | --- |
| `CLAUDE.md` | Day 12 done (limits, logs, image); venv installs `requirements-dev.txt`; Day 13 deploys with `--max-instances 1` and `TRUSTED_PROXIES=1` |

### Why Day 13 needs those two settings

- **One instance:** the rate-limit counts live in the server's memory. With two instances, each would allow 5 a minute, so a client could get 10. One instance is plenty for a demo (4 questions at a time).
- **`TRUSTED_PROXIES=1`:** on Cloud Run, the connection comes from Google's front end. Without it, every visitor would have the same address, and one person's questions would use everyone's limit.

Left for Day 14 (optional): put cached replies for 5–6 example questions in the image, so the demo's examples answer instantly without using the free quota.

### Check it yourself

Read the Day 12 and Day 13 lines in `CLAUDE.md`.

### Concepts

- **Horizontal scaling:** running more copies of a server. State kept in one copy's memory (like rate-limit counts) isn't seen by the others; shared state needs a shared store (a database, Redis) — not needed at one instance.

---

## Day 12 (2/3): a production Docker image: 438 MB, no secrets, no root

**Goal:** an image Cloud Run can run (Day 13), built only from what the API needs.

### What was wrong with the old Dockerfile

- It copied only `app/`, but the SQL agent's prompt reads `docs/TABLES.md` at runtime: the first table question would have crashed.
- It installed every package in `requirements.txt`, including PyTorch for the reranker (off since Day 4) and the ingest tools: an image over 2 GB.
- It ran as **root** (the all-powerful user), and nothing stopped `.env` from being copied in.

### The new setup

| File | What it holds |
| --- | --- |
| `requirements.txt` | Only the API's packages, **pinned** to the tested versions (`fastapi==0.163.2`, not `>=0.115`), so a rebuild next month installs the same code. SQLAlchemy is gone: nothing imported it. |
| `requirements-dev.txt` | + ingest, evals and tests (what CI and your venv install) |
| `requirements-reranker.txt` | + `sentence-transformers` (PyTorch), only to rerun the reranker experiments |
| `.dockerignore` | An **allow-list**: everything is excluded except `app/`, `docs/TABLES.md` and `requirements.txt`. `.env`, `data/` and `.venv` can't reach the image. |
| `Dockerfile` | Dependencies installed first (that **layer** is reused until `requirements.txt` changes, so code changes rebuild in seconds); then the code and `TABLES.md`; runs as user `civic` (uid 10001), which may write only its reply caches in `data/`; `exec uvicorn` so it receives Cloud Run's stop signal; no access log (the app writes its own JSON line). |

Also: the query embedding no longer prints `embedded 1/1` (a progress line meant for ingest), so the server's output is only JSON lines.

### Checked on the real image

Against the local database (`docker run` on the compose network, and `docker compose up api`): `/health` says the database is ok; a document question answered in 2.6 s, a table question (`docs/TABLES.md` + `civic_reader`) in 4.2 s; `id` in the container says `uid=10001(civic)`; `/srv` holds only `app`, `data`, `docs/TABLES.md` and `requirements.txt`. Tests pass in a fresh venv with only `requirements-dev.txt`: no PyTorch needed.

### What changed

| File | Change |
| --- | --- |
| `Dockerfile`, `.dockerignore` | As above |
| `requirements*.txt` | Split in three, pinned |
| `app/embeddings.py` | `progress=False` for single questions |
| `.github/workflows/ci.yml`, `.vscode/tasks.json`, `README.md` | Install `requirements-dev.txt`; README: Docker run, 429, `X-Request-ID` |

### Check it yourself

```bash
docker build -t civic-api . && docker image ls civic-api        # ~438 MB
docker run --rm civic-api sh -c 'id; ls -a /srv'                 # civic user; no .env, no .venv
docker compose up -d db && docker compose up --build api         # http://localhost:8000/docs
```

### Concepts

- **Image layers:** each Dockerfile step is a cached layer; put what changes least (dependencies) first, so rebuilding after a code change reuses it.
- **Pinning:** exact versions make builds reproducible; `>=` gets whatever is newest that day.
- **Least privilege:** the process runs as a user that can do only what it needs, so a bug or attack in the app can't change the system files.
- **Allow-list vs. deny-list:** listing what may go in is safer than listing what must stay out; a new secret file is excluded without anyone remembering to add it.

---

## Day 12 (1/3): rate limits, and one JSON log line per request with latency, tokens and cost

**Goal:** make `/query` safe to open to strangers: limit how many questions a client (and the whole service) can ask, and record what each request cost in time and money.

### Rate limits (`app/ratelimit.py`)

**Rate limiting** refuses requests past a set number per time window. Three limits, checked after the API key (so wrong keys don't use anyone's allowance):

| Limit | Default | Protects against |
| --- | --- | --- |
| Per client, per minute | 5 | one client firing questions in a loop |
| Per client, per day | 50 | one client using up the day for everyone |
| Whole service, per day | 500 | cost: at ~$0.003 a question, at most ~$1.50 a day |

A refused request gets **HTTP 429** ("Too Many Requests") with a **`Retry-After`** header: the seconds until it would be allowed. The minute limit is a **sliding window** (the last 60 s, not "this calendar minute", so a burst at :59 and :01 still counts as one minute). Days end at midnight Pacific, when Gemini's quota resets. The 503 for a used-up Gemini quota now also says so and carries `Retry-After`.

The **client** is its IP address. Behind Cloud Run, the connection comes from Google's front end, and the real address is in the **`X-Forwarded-For`** header, where each proxy appends the address it saw. Anything to its left was written by the client and could be made up, so the app reads the entry `trusted_proxies` places from the right (0 locally, 1 on Cloud Run).

Counts live in memory: they reset on restart and aren't shared between server instances. Day 13 deploys one instance, which is enough for a demo.

### Logs (`app/logs.py`)

Each `/query` writes one **structured log** line, JSON instead of free text, so fields can be filtered (Cloud Run turns `severity` into the log level and the rest into searchable fields):

```json
{"severity": "INFO", "message": "query", "request_id": "e5090a3ed8ee4e8c", "status": 200, "latency_ms": 3937,
 "client": "ea1abf2e962e", "question_chars": 64, "route": "sql", "refused": false, "pipeline_ms": 3885,
 "llm_calls": 3, "input_tokens": 21549, "output_tokens": 623, "cost_usd": 0.00632}
```

- `request_id` is also sent back as the `X-Request-ID` header: a user reporting a bad answer can quote it.
- `client` is a **salted hash** of the IP address: the same client gets the same tag, but the tag can't be turned back into an address (the salt is random and new at every start).
- The question's text is **not** logged by default (`LOG_QUESTIONS=true` to switch it on), only its length: strangers' questions stay private.
- Errors log `error` (e.g. `QuotaExhausted`, `rate_limited`, `timeout`); 4xx are WARNING, 5xx ERROR.

### Cost at list price

`cost_usd` was 0 unless prices were set. The defaults are now the paid list prices of `gemini-3.1-flash-lite` ($0.25 / $1.50 per million input / output tokens), so every response and log line shows what the question costs. On the free-tier demo nothing is billed; the field's description says so.

### What changed

| File | Change |
| --- | --- |
| `app/ratelimit.py` | New: `RateLimiter` (three limits), `client_address()`, `seconds_until_pacific_midnight()` |
| `app/logs.py` | New: JSON log lines |
| `app/main.py` | Rate-limit dependency after the key check; logging middleware; `X-Request-ID`; `Retry-After` on the quota 503 |
| `app/config.py` | Limit settings, `trusted_proxies`, `log_questions`; list prices as defaults |
| `tests/test_ratelimit.py` | New: sliding window, refused requests not counted, Pacific midnight (including the 25-hour day), spoofed `X-Forwarded-For` |
| `tests/test_api.py` | 429 with `Retry-After`; wrong keys don't use the limit; service-wide limit; one JSON line per query; question text only when switched on |

### A bug the tests caught

`midnight - now` between two Python datetimes in the same time zone ignores a daylight-saving change between them: on 2026-11-01, a 25-hour day, it said 24 hours. The code compares timestamps instead.

### Check it yourself

```bash
RATE_LIMIT_PER_MINUTE=3 .venv/bin/uvicorn app.main:app --port 8765
# in another terminal, 4 times (the key from your .env):
curl -s -o /dev/null -w "%{http_code} %header{retry-after}\n" -X POST localhost:8765/query \
  -H "X-API-Key: $SERVICE_API_KEY" -H "Content-Type: application/json" \
  -d '{"question":"How many graffiti removal requests were made in ward 12 in 2025?"}'
```

Checked on a real server: 200, 200, 200, then 429 with `Retry-After: 56`, and one JSON line per request in the server output.

### Concepts

- **Rate limiting / 429 / Retry-After:** the standard way to say "too many, come back in N seconds"; well-behaved clients wait that long.
- **Sliding window:** counts requests in the last 60 seconds from now, so there's no burst allowed at the edge of a calendar minute.
- **X-Forwarded-For:** the header proxies use to pass on the client's address; only the entries your own proxies added can be trusted.
- **Structured logging:** logs as data (JSON), so "every request over 8 s" or "total cost today" is a filter, not a text search.
- **Salted hash:** hashing with a secret random prefix, so the same input always gives the same tag, but nobody can rebuild the input by hashing guesses.

---

## Day 11 (7/7): measured: the fixes, the model choice, real latency, and the held-out score

**Goal:** measure the Day 11 fixes, choose the answer model, measure latency with every call live, and score the held-out set once. First runs on the **paid tier** (2026-11-27): about $0.30 per full eval run, so runs are no longer rationed.

### The runs

| Run | What it measures | Questions | Cost |
| --- | --- | --- | --- |
| `day11-fixes` | The first three Day 11 fixes | 87 | ~$0.25 |
| `day11-ties` | + the tie and rounding fixes (4/7), re-scored after the scorer fixes (5/7) | 87 | ~$0.25 |
| `day11-3.5-flash-lite` | Same, `gemini-3.5-flash-lite` answering, judged by `gemini-3.1-flash-lite` | 87 | ~$0.25 |
| `latency-3.1-flash-lite`, `latency-3.5-flash-lite` | Every call live (`LLM_CACHE_DIR` = empty folder), no judge | 87 each | ~$0.25 each |
| `holdout` | The 15 held-out questions, scored once | 15 | ~$0.05 |

### Results (`gemini-3.1-flash-lite`)

| Metric | Vector search (Day 10) | `day11-fixes` | `day11-ties` | Held-out |
| --- | --- | --- | --- | --- |
| SQL execution | 79.1% (34/43) | 97.7% | 97.7% (42/43) | 100% (9/9) |
| Answer checks | 87.0% (67/77) | 97.4% | **100%** (77/77) | 100% (13/13) |
| Judge correctness | 92.2% | 98.7% | 98.7% | 100% |
| Faithfulness | 100% | 100% | 100% | 100% |
| Citation accuracy | 100% | 100% | 100% | 100% |
| Refusals | 9/10 | 10/10 | 10/10 | 2/2 |
| MRR | 0.81 | 0.81 | 0.86 | 0.71 |

The SQL review fixed every query it was built for: compared with the Day 10 vector-search run, 8 questions went from wrong to right (q005, q010, q018, q023, q037, q075, q078, q079) and none went the other way. The refusal rule (3/7) fixed the one missed refusal (q084, hot water temperature). MRR rose to 0.86 only because the scorer now accepts a department's own budget page (5/7), not because search changed. The one SQL miss left (q012) is a scorer false alarm (5/7). The judge's one "partial" (q054, sublets) is a stricter reading of a correct answer: the code puts the sublease rule inside the early-termination paragraph, and the answer says so.

### Latency, every call live (paid tier)

| Model | p50 | p95 |
| --- | --- | --- |
| `gemini-3.1-flash-lite` | 2.3 s | 4.1 s |
| `gemini-3.5-flash-lite` | 2.1 s | 3.5 s |

Under the ~8 s target. The Day 9 baseline's 16.7 s / 70.2 s was the free tier on an overloaded day, plus waiting for its 10-calls-a-minute limit. Each question is 2–3 calls in a row (router, then SQL and/or search in parallel, then the answer), about 0.7–1 s each.

### The model: keep `gemini-3.1-flash-lite`

| | 3.1-flash-lite | 3.5-flash-lite |
| --- | --- | --- |
| Answer checks (judged run / live run) | 100% / 100% | 100% / 98.7% (q037: wrote 8.5 for 8.449) |
| SQL execution | 97.7% | 97.7% |
| Faithfulness (judge) | 100% | 98.7%: a judge mistake (q039: it said "5-12-110(g)" wasn't in the sources; it is) |
| Latency p50 / p95 | 2.3 s / 4.1 s | 2.1 s / 3.5 s |
| Cost per question | $0.0029 | $0.0027 |

Day 10's gap (93.0% vs 79.1% SQL execution) closed: the review now catches in code the mistakes 3.1 made and 3.5 didn't. With equal accuracy, 3.1 wins on steadiness, and it keeps the judge that was hand-checked on Day 9 (`gemini-3.5-flash-lite`). A judge should be a different model from the one it grades, so choosing 3.5 would mean switching to the 3.1 judge, which caught 3 of 3 planted claims but made the q039 mistake.

### The held-out score

15 of 15 on every metric, read by hand: every answer matches its reference, and both refusals give the right reason. This is the most honest number in the project, because these questions played no part in any fix. It's also small, and the same person wrote the questions and the fixes, so similar blind spots are possible. Day 13's CI will keep running a subset on every change.

### What changed

| File | Change |
| --- | --- |
| `evals/results/*-summary.json` | The six runs above |
| `README.md` | Results table (baseline, after Day 11, held-out); model decision; diagram shows vector search |
| `CLAUDE.md` | Day 11 done; paid tier for development, free tier for the demo (Day 12/13) |

### Check it yourself

```bash
cat evals/results/day11-ties-summary.json evals/results/holdout-summary.json
LLM_CACHE_DIR=/tmp/fresh .venv/bin/python -m evals.run_evals --label latency-check --subset 10 --no-judge   # about 3 cents
```

### Concepts

- **Held-out set:** questions kept aside while fixing, scored once at the end. The eval set measures progress; the held-out set measures whether the progress was real or just fitting to the eval questions.
- **Judge independence:** a model grading its own answers tends to agree with itself, so the judge is a different model from the one answering.

---

## Day 11 (6/7): LLM_CACHE_DIR, to time the pipeline with every call live

**Goal:** measure real latency. Eval runs reuse cached replies: in `day11-ties`, the router and most SQL calls came from the cache and only the answer call was live, so its "0.85 s per question" measured one call, not the pipeline.

### How

A new setting, `llm_cache_dir` (environment variable `LLM_CACHE_DIR`), says where `app/llm.generate` keeps cached replies. Pointing it at an empty folder makes every call live for one run, without touching the real cache in `data/cache/llm/` (so earlier runs can still be re-scored from it for free).

### What changed

| File | Change |
| --- | --- |
| `app/config.py` | `llm_cache_dir` setting (default: `data/cache/llm`) |
| `app/llm.py` | `generate()` uses it when no `cache_dir` is passed |
| `tests/test_llm.py` | The setting sends replies to the given folder |

### Check it yourself

```bash
LLM_CACHE_DIR=/tmp/fresh-cache .venv/bin/python -m evals.run_evals --label latency --subset 5 --no-judge
```

(Makes about 15 live calls; on a paid key, under a cent.) Query embeddings still come from `data/cache/embeddings/`: one short call per new question, a fraction of a second.

### Concepts

- **Warm vs. cold cache:** a run with cached replies (warm) is fast and free but says nothing about speed; a cold run, with nothing cached, is what a new user's question costs in time.

---

## Day 11 (5/7): the eval stops marking two kinds of correct answers wrong

**Goal:** fix scoring false alarms found while reading the Day 11 failures. Changing the eval after seeing results can inflate the score, so each change below was checked against the source text, and the held-out set (scored once, later) is the outside check.

### Exact amounts with cents (q033)

"How much did the city collect in building permit fees in 2025?" The answer "$42,462,228.92" is the exact sum, but the check only accepted "42,462,229" or "42.5 million". `money()` in `evals/build_questions.py` now also accepts the exact amount with cents.

### The department's own budget page (q068, q078, q079)

Each department's figure appears twice in the proposed budget: in the summary table the eval expected (p138, p162) and on the department's own page (p140 for Public Health, p176 for Animal Care and Control). Both pages state the same number for the same department, so a citation of either one is correct. Those pages are now accepted sources.

### Not changed: q012

"In which month of 2025 were the most pothole complaints made?" The agent returns the month as a date (`2025-03-01`), the reference as a name (`March`). The answer is right ("March, with 4,788 complaints"), but the SQL execution check compares the first value and fails. It stays as a known false alarm rather than a special case in the scorer.

### What changed

| File | Change |
| --- | --- |
| `evals/build_questions.py` | `money()` accepts cents; q068, q078, q079 accept the department's page |
| `evals/questions.jsonl` | Rebuilt: q033, q068, q078, q079 |

### Check it yourself

```bash
.venv/bin/python -m evals.build_questions --check
```

### Concepts

- **False alarm (false negative of the scorer):** a correct answer the automatic check marks wrong. Fix it in the scorer only when the source text shows the answer is right, or the score just measures how well the system matches the eval's wording.

---

## Day 11 (4/7): two problems the first measured run found: ties and double rounding

**Goal:** fix the two real failures left after the first Day 11 run (`day11-fixes`, 2026-11-26, the first on a paid key).

### Ties hidden by LIMIT 1 (q021)

"Which address had the most heat violations?" The agent wrote `ORDER BY count DESC LIMIT 1` and got one address, but two addresses **tie** with 4 violations each. The SQL review (`app/sql_review.py`) now flags any query ending in `ORDER BY ... LIMIT 1` and asks for the top 5 rows instead. The answer prompt adds: if several rows share the top value, name all of them. On the saved queries, the check flags exactly the five "which ... the most" questions (q006, q009, q012, q021, q029) and nothing else.

### Double rounding (q037)

Day 11 (3/7) formatted numbers to 2 decimals before the model saw them, and the prompt asks for one decimal in the answer. 8.4488 days was shown as `8.45`, and the model rounded that to **8.5**: rounding twice gives a different result than rounding once (8.4488 → 8.4). Numbers under 1,000 now keep 3 decimals (`8.449`), so rounding to one decimal comes out right. Money (over 1,000) keeps 2.

### What changed

| File | Change |
| --- | --- |
| `app/sql_review.py` | `TOP_ONE` check: `ORDER BY ... LIMIT 1` → ask for LIMIT 5 |
| `app/answer.py` | `_number()`: 3 decimals under 1,000; prompt rule for ties |
| `tests/test_sql_review.py` | The q021 query is caught; LIMIT 5 and LIMIT 10 lists are left alone |
| `tests/test_answer.py` | `8.4488 → 8.449`, not `8.45` |

### Check it yourself

```bash
.venv/bin/python -c "from app.answer import _number; print(_number(8.448800409540189), _number(42462228.9200002))"
.venv/bin/python -c "from app.sql_review import review_sql; print(review_sql('Which ward had the most permits?', 'SELECT ward, count(*) FROM building_permits GROUP BY 1 ORDER BY 2 DESC LIMIT 1'))"
```

### Concepts

- **Ties:** when several rows share the top value, "the" top row is arbitrary. `LIMIT 1` silently picks one; asking for a few rows lets the answer see the tie.
- **Double rounding:** rounding a number that was already rounded can push it across a boundary (8.4488 → 8.45 → 8.5). Round once, from the exact value.

---

## Day 11 (paused): CLAUDE.md updated with the runs left

**Goal:** record where Day 11 stopped, so it resumes in the right order.

### What changed

| File | Change |
| --- | --- |
| `CLAUDE.md` | Day 11 status: held-out set written, three fixes committed, not measured yet; the four runs left, in order |

### Why it stopped

The free daily quota of both flash-lite models was used up by Day 10's runs; the re-run stopped after 4 questions. Google resets it at midnight Pacific. A probe call at the start of Day 11 succeeded only because a few calls were left, so "the probe works" doesn't mean "a full run fits".

### Check it yourself

Read the Day 11 line in `CLAUDE.md`.

### Concepts

- **Quota windows:** a daily limit resets at a fixed time in the provider's time zone, not 24 hours after you started.

---

## Day 11 (3/5): tidy numbers, and refuse when the specific fact asked for is missing

**Goal:** fix failure groups 3 and 4 in the answer step.

### Group 3: unrounded numbers (q011, q033)

The answer model copied numbers as Postgres returned them: "6.985706018518519 days", "42462228.9200002". The table result shown to the model is now formatted by code:

| Value | Shown as |
| --- | --- |
| `42462228.9200002` | `42,462,228.92` |
| `6.985706018518519` | `6.99` |
| `5443` | `5,443` |
| `0.75834` (a share) | `0.7583` (4 significant digits, so 75.8% survives) |
| `3.0` | `3` |

The prompt adds: thousands separators; days and percentages to one decimal.

### Group 4: partial answers to an unanswerable question (q084)

"What minimum hot water temperature must landlords provide?" The loaded chapters don't state it. The answer said so, then added that landlords must provide hot water, and wasn't marked as a refusal. The rule is now explicit: **if the question asks for one specific fact (a number, a temperature, a date, a name) and the sources don't state it, that's a refusal**, even with related information. Multi-part questions still get partial answers.

**Not yet measured end to end** (daily quota; see the previous entry).

### What changed

| File | Change |
| --- | --- |
| `app/answer.py` | `_number()` formats numbers in the table source; two prompt rules (specific fact missing → refuse; how to write numbers) |
| `tests/test_answer.py` | Number formatting in the source text |

### Check it yourself

```bash
.venv/bin/python -c "from app.answer import _number; print([_number(v) for v in (42462228.9200002, 6.985706, 5443, 0.75834, 3.0)])"
```

### Concepts

- **Format at the source:** a model copies what it sees. Giving it "6.99" instead of "6.985706018518519" fixes the output more reliably than asking it to round.

---

## Day 11 (2/5): a SQL review in code for the rules the prompt couldn't hold

**Goal:** fix the biggest failure group, city-generated requests dropped without reason, plus the other SQL meaning errors, in a way that doesn't depend on the model obeying a prompt.

### The failures, grouped (current setup: `gemini-3.1-flash-lite` + vector search)

| Group | Questions | Fix |
| --- | --- | --- |
| **1. City-generated requests excluded although the question never mentions residents** | q005, q012, q018, q075, q078, q079 (+ q006, q072: wrong filter, key value happened to match) | this entry |
| 2. Other SQL meaning: duplicates left in (q010), violation rows counted instead of inspections (q023), median for "average" (q037), "open fire hydrant" read as `status = 'Open'` (q014, with the other model) | 4 | this entry |
| 3. Unrounded numbers in the answer | q011, q033 | next entry |
| 4. Partial answer where a refusal was expected (hot water temperature) | q084 | next entry |

The prompt and `docs/TABLES.md` already state every one of these rules, and group 1 was "fixed" twice in prompt wording on Days 5 and 7. On new questions the model still broke it. So these rules are now **checked in code**.

### How the review works

`app/sql_review.review_sql(question, sql)` compares the question's words with the SQL. Each check fires only on a clear mismatch:

| Check | Fires when |
| --- | --- |
| City-generated | the SQL excludes `'Generated In House'` / `'Mass Entry'` and the question doesn't mention residents, people, citizens, the public or city-generated requests |
| Duplicates | a 311 count has no `duplicate` filter and the question isn't about reports, calls or duplicates |
| Average / median | "average" asked, only `percentile_cont` used; or "median" asked, only `avg` used |
| Inspections | a share or count of *inspections* without `inspection_number` |
| Open fire hydrant | "open fire hydrant" (not "still open") with `status = 'Open'` |

A problem goes back to the model **once**, with the instruction to fix it, exactly like a database error ("Your previous query doesn't do what the question asks…"). It **never blocks**: on the last attempt the query runs anyway, so a wrong check can cost one extra call but can't stop an answer.

### Checked without new LLM calls

- **On the saved queries of the baseline and vector runs:** it flags every group 1 and 2 failure (q005, q010, q012, q018, q023, q037, q075, q078) and two queries with the wrong filter whose number happened to match (q006, q072). The first version missed q079: "Public Health" matched the word "public". It now needs "the public".
- **On the 34 tuned questions' cached queries** (all correct): it flags only one, "tree requests the city generated itself", whose query really has no duplicate filter (it gave the right number because those requests have no duplicates).

**Not yet measured end to end:** the eval re-run stopped on the free daily quota after 4 questions, and no other Gemini model was usable (two timed out, one out of quota, one overloaded). It runs first thing after the quota resets (midnight Pacific).

### What changed

| File | Change |
| --- | --- |
| `app/sql_review.py` | `review_sql()`: the five checks |
| `app/sql_agent.py` | Review before running; a problem becomes one repair attempt (`review: …` in `attempts`); `repair_prompt(review=True)` |
| `tests/test_sql_review.py` | 17 tests: each eval mistake is caught; 9 correct queries (residents questions, city-generated-only, duplicates asked for, "still open", inspections counted right, other tables) pass untouched |
| `tests/test_sql_agent.py` | One fix then run; never blocks the last attempt; two older tests now use correct queries |
| `evals/review_judge.py` | `--canary --judge-model` (to check a new judge) |

### Check it yourself

```bash
.venv/bin/pytest -q tests/test_sql_review.py
.venv/bin/python -c "from app.sql_review import review_sql; print(review_sql('How many graffiti removal requests in 2025?', \"SELECT count(*) FROM service_requests_311 WHERE NOT duplicate AND NOT origin IN ('Generated In House','Mass Entry')\"))"
```

### Concepts

- **Prompt rules vs. code rules:** a prompt asks; code checks. When a rule can be stated as a pattern over the question and the SQL, checking it in code makes it hold whatever the model does.
- **Lint:** an automatic check for likely mistakes that doesn't stop the work, just points at them (here: sends them back for one fix).
- **False positives:** a check that fires on correct work. Each check here was run against 34 known-correct queries before being trusted.

---

## Day 11 (1/5): 15 held-out questions, written before any Day 11 fix

**Goal:** keep a fair final test. The 87 eval questions have now guided decisions (Day 9's scoring fixes, Day 10's choice of vector search) and will guide Day 11's fixes, so a score on them slowly stops measuring how the system handles questions it hasn't seen.

### What's in it

`evals/questions_holdout.jsonl`, built the same way as the main set (reference SQL run as `civic_reader`, key phrases verified in the chunks): 7 table, 4 document, 2 both, 2 unanswerable.

- Table: alley potholes (`PHB`), the ward with most abandoned vehicles, street light pole damage, the median time to close rat complaints, violations from periodic inspections, renovation permits, and **"water on street complaints still open"**, where "open" really is the status (the mirror image of the "Open Fire Hydrant Complaint" trap).
- Documents: when a landlord must say which bank holds the deposit (14 days), the lockout fine ($200 to $500 a day), the Planning and Development budget, paying for heating energy (14X-8-802.2.1).
- Both: February heat violations + the June 1 end date; Streets and Sanitation requests + its budget.
- Unanswerable: violations by community area; rat complaints in 2024.

**This commit comes before any Day 11 change**, so the history shows the questions weren't written to fit the fixes. They're run **once**, at the end of Day 11.

### What changed

| File | Change |
| --- | --- |
| `evals/build_questions.py` | `HOLDOUT` list; `--holdout` writes `questions_holdout.jsonl` |
| `evals/questions_holdout.jsonl` | The 15 questions |
| `evals/run_evals.py` | `--questions <file>` |
| `tests/test_evals.py` | 15 questions, no id shared with the main set, every reference passes its own checks |

### Check it yourself

```bash
.venv/bin/python -m evals.build_questions --holdout --check
git log --oneline -- evals/questions_holdout.jsonl     # committed before the Day 11 fixes
```

### Concepts

- **Holdout set:** questions locked away while you tune, used once for the final number. If you look at it, adjust and look again, it becomes another tuning set.

---

## Day 10 done (mostly): CLAUDE.md updated

**Goal:** keep the project briefing in step with Day 10, including what's still to run.

### What changed

| File | Change |
| --- | --- |
| `CLAUDE.md` | Environment: the free quota per model per day and what one eval run costs. Build plan: Day 10 results, decisions and the runs left; Day 11 next |

### Left from Day 10 (needs fresh daily quotas)

1. **Combined run:** `gemini-3.5-flash-lite` answering + vector search, judged by `gemini-3.1-flash-lite` (so no model grades itself). The judge change needs its own check: `review_judge --canary` and a fresh 20-verdict hand check.
2. **SQL agent thinking** `low` (the experiment that hit the quota).
3. A **latency** measurement on one normal day, for the model decision.

Then Day 11 starts from the combined run's failures, including the new "Open Fire Hydrant Complaint" trap (q014).

### Check it yourself

Read "Build plan" in `CLAUDE.md`.

### Concepts

- **Rate-limited experiments:** on a free tier, plan runs by quota: each experiment only pays for questions whose prompts changed (the cache covers the rest), so order experiments to share as much as possible.

---

## Day 10 (2/3): experiments: chunking, search, reranker, model

**Goal:** change one thing at a time, score it on the same 87 questions, and keep only what helps.

### Retrieval experiments (44 document and both questions, no answer calls)

**Relevance = the chunk contains the question's key phrase** (the fact the answer depends on, verified on Day 8, now stored in `questions.jsonl` as `key_phrase`). Chunk ids from one chunking don't exist in the other, so this is the fair measure for comparing them. A both-question is searched with the router's document part, as in the pipeline.

| Configuration | Recall@5 | MRR | Median time | Misses |
| --- | --- | --- | --- | --- |
| **Vector only** (+ exact section lookup) | **100%** | **0.78** | 0.03 s | none |
| Keyword only (BM25) | 81.8% | 0.58 | 0.03 s | 8 |
| Hybrid (Days 4–9) | 95.5% | 0.74 | 0.04 s | q048 (cooling), q059 (tenant duties) |
| Hybrid + reranker | 72.7% | 0.61 | 2.18 s | 12 |
| Fixed 500-token code chunks, hybrid | 95.5% | 0.73 | 0.04 s | q043, q058 |
| Fixed 500-token code chunks, vector | 95.5% | 0.74 | 0.03 s | q057, q058 |

- **Chunking:** cutting the code every ~500 tokens (43 chunks) instead of by section (69) makes no difference to recall; it loses the section numbers that make exact lookup and citations work. **Keep sections.**
- **Reranker:** clearly worse on new questions (72.7%), confirming Day 4. **Stays off.**
- **Vector vs. hybrid:** BM25 pulls in long sections that share common words ("tenant", "landlord") and pushes the right one out (q059: 5-12-040 never made the top 5). On Day 4's 10 questions hybrid was ahead by one (the $17.6B infographic page); across all 54 questions vector misses 1, hybrid 2. Small, so it was tested end to end before changing.

### End-to-end experiments (all 87 questions)

| Metric | Baseline | Vector search | Answer model `gemini-3.5-flash-lite` |
| --- | --- | --- | --- |
| Router accuracy | 100% | 100% | 100% |
| SQL execution | 79.1% | 79.1% | **93.0%** |
| Recall@5 / MRR (chunk ids) | 97.7% / 0.76 | **100% / 0.81** | 97.7% / 0.76 |
| Answer checks | 84.4% | 87.0% | **90.9%** |
| Judge correctness | 89.6% | 92.2% | 93.5% (judging itself) |
| Faithfulness | 100% | 100% | 100% |
| Citation accuracy | 98.7% | **100%** | 96.1% |
| Correct / false refusals | 10/10 / 0% | 9/10 / 0% | 9/9 / 0% |
| Latency p50 / p95 (no pacer waits) | 16.7 / 70.2 s | 2.4 / 19.9 s | 3.6 / 8.9 s |

(After the citation fix in the previous entry; all three re-scored from the cache.)

**Vector search:** fixes both retrieval misses (q048, q059: +2 correct answers). One unanswerable question (q084, the hot water temperature) now gets a partial answer ("the sources don't specify a temperature, though landlords must provide hot water") instead of a refusal. **Adopted:** `search_mode = "vector"`.

**`gemini-3.5-flash-lite` answering** writes much better SQL: it no longer drops city-generated requests (q005, q018, q075, q078, q079), counts *inspections* (q023), computes the average when asked (q037) and rounds numbers (q011). New failures:
- **q014**, "How many open fire hydrant complaints were made in July 2025?": it added `status = 'Open'` and got 0. The type is *named* "Open Fire Hydrant Complaint". A new data trap for Day 11, whatever the model.
- q008 wrote "36.71%" (the check accepts 36.7 or 37).

**Not adopted yet**, because:
- the combined setup (new model + vector search) hasn't been run;
- the judge is this same model, so its 93.5% is self-graded (the deterministic checks, 84.4% → 90.9%, are the trustworthy part);
- latency was measured hours apart on a variable free tier.

The free daily quotas of both models ran out today (the baseline + these runs, plus judge calls), so the combined run waits for tomorrow.

**Not run:** SQL agent thinking (`--sql-thinking low`) stopped on its first question at the daily quota. The outside comparison (Claude + OpenGov MCP) was **skipped** on the user's decision: it needs a paid Anthropic API key or a manual Claude Desktop run.

**Latency:** the baseline ran during a Gemini overload (104 "high demand" errors); the experiment runs were faster (p50 2.4–3.6 s). p95 under `gemini-3.5-flash-lite` was 8.9 s, close to the ~8 s target. Comparisons across days aren't reliable on the free tier.

### What changed

| File | Change |
| --- | --- |
| `evals/experiments.py` | `build-fixed` (fixed-size chunk table), `retrieval` (6 configurations), `drop-fixed` |
| `evals/run_evals.py` | `--model`, `--search-mode`, `--sql-thinking` (settings overridden through the environment) |
| `app/retrieval.py` | `use_table()` for the chunking experiment; `search()` mode defaults to the setting |
| `app/config.py` | `search_mode = "vector"` |
| `ingest/load_docs.py` | `store(..., table=)` |
| `evals/build_questions.py`, `questions.jsonl` | `key_phrase` per question |
| `tests/test_retrieval.py` | Hybrid tests name their mode; default = vector + exact sections, no BM25 |
| `evals/results/*-summary.json`, `experiments-retrieval.json` | The numbers above |
| `README.md` | Experiments table; the skipped comparison |

The `doc_chunks_fixed` table was dropped after the experiment (360.6 MB total again); `build-fixed` rebuilds it from cached embeddings.

### Check it yourself

```bash
.venv/bin/python -m evals.experiments build-fixed && .venv/bin/python -m evals.experiments retrieval && .venv/bin/python -m evals.experiments drop-fixed
.venv/bin/python -c "import json; [print(l, json.load(open(f'evals/results/{l}-summary.json'))['all']['answer_checks']) for l in ('baseline','exp-search-vector','exp-model-3.5-flash-lite')]"
```

### Concepts

- **Ablation:** removing or swapping one component (BM25, the reranker, section chunking) to see how much it contributes.
- **Test-set reuse:** choosing settings by their score on the eval set slowly tunes the system to those 87 questions. With differences of 2–3 questions, prefer the change that also makes sense (here: BM25 matched common legal words) and keep the decision log.
- **Self-preference:** a model judging its own answers tends to rate them higher, so a model change is compared on the deterministic checks first.

---

## Day 10 (1/3): fix: several source ids in one citation bracket

**Goal:** stop correct, cited answers from being turned into refusals.

### What happened

In the model experiment (next entry), `gemini-3.5-flash-lite` answered "What does the 2027 budget propose for the Chicago Police Department?" with *"… is $2,243,691,824 [D1, D4]."*: right, and cited. But the citation parser only understood one id per bracket (`[D1]`), so it saw **no citation**, and the rule "an answer that cites nothing is refused" replaced it with "I can't answer that…". Same for the fire department question.

The parser now reads `[D1, D4]` and `[T1; D2]` too, and writes them as `[1][2]`. Any model can write citations this way, so this is a bug fix, not tuning for one model.

### Effect (re-scored from the cache, no new calls)

| Run | Citation accuracy before | After | False refusals before | After |
| --- | --- | --- | --- | --- |
| Baseline | 98.7% | 98.7% | 0% | 0% |
| Vector search | 97.4% | **100%** | 0% | 0% |
| `gemini-3.5-flash-lite` | 92.0% | 96.1% | 2.6% | **0%** |

### What changed

| File | Change |
| --- | --- |
| `app/answer.py` | `cited_ids()`; `_ID` matches several ids per bracket; `link_citations` renumbers each |
| `tests/test_answer.py` | `[D1, D4]` → `[1][2]`, `[T1; D9]` keeps only the id that was given |

### Check it yourself

```bash
.venv/bin/pytest -q tests/test_answer.py
```

### Concepts

- **Format robustness:** when code parses what a model writes, accept the reasonable variants (`[D1, D4]`, `[D1][D4]`), or one model's habit becomes a silent failure that looks like a model weakness.

---

## Day 9 done: CLAUDE.md updated

**Goal:** keep the project briefing in step with Day 9.

### What changed

| File | Change |
| --- | --- |
| `CLAUDE.md` | Build plan: Day 9 done (how to run the harness, the baseline numbers, what the judge can and can't be trusted with, the biggest failure group); Day 10 next |

### For Day 10

- One change at a time, each scored on all 87 questions against `baseline-summary.json`.
- Re-measure latency on a normal Gemini day before comparing models.
- A full uncached run is ~260 answer-model calls + 87 judge calls; check the free daily quota first.

### Check it yourself

Read "Build plan" in `CLAUDE.md`.

### Concepts

- **Controlled experiment:** change one thing, keep everything else (questions, judge, date) fixed, so a score difference can be pinned on that change.

---

## Day 9: the eval harness, the judge, and the baseline

**Goal:** score the system on the 87 held-out questions with every metric in the plan, check that the LLM judge can be trusted, and record the baseline that Days 10 and 11 improve on.

### Baseline (2026-11-26)

`gemini-3.1-flash-lite` answering, `gemini-3.5-flash-lite` judging. One live run (38 min), then re-scored from the cache after fixing four scoring bugs (below).

| Metric | All 87 | Without the 4 `seen-in-tuning` | Target |
| --- | --- | --- | --- |
| Router accuracy | **100%** (87/87) | 100% (83) | 90%+ |
| SQL execution accuracy | **79.1%** (34/43) | 79.1% | 85%+ ✗ |
| Recall@5 | **97.7%** (43/44) | 97.6% | 80%+ |
| MRR | **0.76** | 0.76 | 0.6+ |
| Answer correctness (deterministic checks) | **84.4%** (65/77) | 84.0% | 80%+ |
| Answer correctness (judge) | 89.6% | 89.3% | |
| Faithfulness (judge) | **100%** (77/77) | 100% | 90%+ |
| Citation accuracy | **98.7%** | 98.7% | 90%+ |
| Correct refusals | **100%** (10/10) | 100% (8) | 90%+ |
| False refusals | 0% | 0% | |
| Latency p50 / p95 (without pacer waits) | **16.7 s / 70.2 s** | | p95 under ~8 s ✗ |
| Tokens per question | 8,559 | | |
| Cost per question | $0 (free tier) | | reported |

By route, answer checks: sql 78.8%, docs 94.1%, both 70.0%.

**Latency was measured on a bad day.** Gemini answered "This model is currently experiencing high demand" 104 times during the run; a routing call took 5.4 s at the median (about 1 s the day before). The pacer (8 calls a minute) made 29 of 78 questions wait, up to 36 s, so latency is reported with and without those waits; a single user never waits for the pacer. Day 10 re-measures.

### Why the answers fail (Day 11 starts here)

| Cause | Questions | Answers failing |
| --- | --- | --- |
| **City-generated requests excluded by default** (the Day 5 rule still doesn't hold on new questions: "graffiti removal requests", "vicious animal complaints", "Animal Care and Control requests") | q005, q018, q075, q078, q079 (+ q006, q012: right name/month, wrong count) | 5 |
| SQL meaning: duplicates left in; violation rows counted instead of inspections; a median when the question asked for the average | q010, q023, q037 | 3 |
| Unrounded numbers in the answer ("6.985706018518519 days", "42462228.9200002") | q011, q033 | 2 |
| Search missed 5-12-040 (tenant responsibilities) | q059 | 1 |
| Incomplete list (nursing homes left out) | q048 | 1 |

### Can the judge be trusted?

- **Hand check of 20 verdicts** (`evals/results/baseline-judge-review.md`, mine in `evals/judge_checks.json`): faithfulness 20/20, correctness **18/20**. The two disagreements: q006 (right department, wrong count: judge "incorrect", me "partial") and q075 (count off by 3: judge "correct", me "partial"). Three claims in the sample that looked suspicious were checked against the section text and are real (police investigation in 5-12-160; 24 h / 72 h utility limits in 5-12-110; the Jackson Park pilot's 180 days).
- **Faithfulness 100% could mean a judge that never says no**, so 3 real answers were given a planted false claim ($50 per entry, 300 new firefighters, "ward 41 after the July storms"): **caught 3/3** (`--canary`).
- **Lenient on near-miss numbers:** compared with the deterministic checks on all 77, the judge called q023 (79.6% vs 75.8%), q075, q078, q079 (off by 1 to 9) "correct". So **the headline correctness number is the deterministic one**; the judge is used for faithfulness and as a second opinion.
- First calibration: on the trial run it called a wrong count "partial". The prompt now says a wrong key fact is "incorrect" and "partial" is for multi-part questions.
- Judge model: `gemini-3.5-flash` was planned, but its free daily quota ran out after a handful of calls, so `gemini-3.5-flash-lite` (a newer model than the one answering) judges.

### Scoring bugs fixed before the final numbers

Found by reading every failure of the live run; none changes what the system did, only how it's scored:

1. **"$10.00" didn't match "10"** (q041, q042): numbers now compare by value, still as whole numbers ("10" doesn't match "10.5").
2. **Section numbers in citations didn't count** (q072): the answer said "under the Municipal Code" and cited "[2] Section 5-12-110". The checks now read the citations too: the user sees them.
3. **SQL execution compared every reference column** (q028): the reference query also returned context (how many permits report a cost). Now the key value (the first one) is compared, and a share may be a fraction or a percentage (q008: 0.367 = 36.7%).
4. **The q067 reference was too narrow:** "What does the budget say about police overtime?" expected the executive order; the answer described civilian hires that cut overtime (budget p. 125) and the monthly reports (p. 17), all grounded. The accepted strings were widened. This is the one change to the eval set after seeing results.

Also: one question hit a Gemini 503 and was re-run; the re-scored run takes each question's timings from the live run (`--timing-from`), since cached replies take ~0 s.

### What changed

| File | Change |
| --- | --- |
| `evals/run_evals.py` | The harness: runs the pipeline and the judge per question, computes every metric, writes `<label>.jsonl` (details, not committed) and `<label>-summary.json`; `--subset`, `--ids`, `--no-judge`, `--judge-model`, `--timing-from`; stops cleanly on the daily quota |
| `evals/review_judge.py` | Review sheet of 20 verdicts, agreement with `judge_checks.json`, `--canary` |
| `evals/judge_checks.json` | My 20 verdicts with notes |
| `evals/results/baseline-summary.json`, `baseline-judge-review.md` | The baseline and the sheet |
| `evals/build_questions.py`, `questions.jsonl` | q067's accepted strings widened |
| `app/llm.py` | Pacing per model (Google's limits are per model, so the judge doesn't slow the answers) |
| `app/answer.py` | `Trace.cited`: which chunks the answer actually cited (for citation accuracy) |
| `tests/test_evals.py` | Number matching by value, SQL key-value matching (fraction = percentage, ties, context columns), citation rule, metric rates |
| `README.md` | Results table |

### Check it yourself

```bash
.venv/bin/python -m evals.run_evals --label baseline --timing-from evals/results/baseline-live.jsonl   # re-score from the cache: ~20 s
.venv/bin/python -m evals.review_judge --score
.venv/bin/python -m evals.review_judge --canary
cat evals/results/baseline-summary.json
```

### Concepts

- **LLM-as-judge:** a second model grades answers (here: is every claim supported? does it match the reference?). Cheap and scalable, but it has its own errors, so it's checked against a person (agreement rate) and against planted mistakes (canaries).
- **Deterministic vs. judged metrics:** a string or number check is exact but rigid (it fails "6.9857" for "7"); a judge is flexible but can be lenient ("6,912 ≈ 6,915"). Using both, and knowing which to trust for what, gives an honest score.
- **Execution accuracy:** judging SQL by its result, not its text: two different queries are equally right if they return the same answer.
- **Baseline:** the first full measurement. Every later change is reported as before/after on the same 87 questions.

---

## Day 8 done: CLAUDE.md updated

**Goal:** keep the project briefing in step with Day 8.

### What changed

| File | Change |
| --- | --- |
| `CLAUDE.md` | Build plan: Day 8 done (what's in the set, how it's built and matched); Day 9 (harness) next |

### For Day 9

- One full run is about 87 × 3 ≈ 260 Gemini calls, paced at 8 a minute: roughly 35 minutes uncached, then free to re-run from the cache.
- Report scores with and without the `seen-in-tuning` questions.
- Each metric's inputs are already in the set: `route` (router accuracy), `reference_sql` / `reference_result` (SQL execution accuracy), `source_chunks` (recall@5, MRR), `answer_must_contain` (correctness), `answerable` (correct refusals), `reference_answer` (for the LLM judge).

### Check it yourself

Read "Build plan" in `CLAUDE.md`.

### Concepts

- **Baseline:** the first full score, recorded before any change, so every later experiment (Day 10) is a before/after comparison.

---

## Day 8: the eval set, 87 questions with computed answers

**Goal:** a fixed set of questions, with the right route, answer and sources for each, that Day 9 scores the system on. They must be **new**: the 53 questions in `scripts/try_sql.py` and `scripts/try_answer.py` shaped the prompts, so scoring on them would overstate accuracy.

### What's in it

| Kind | Count | Examples |
| --- | --- | --- |
| Tables (sql) | 33 | graffiti in ward 12 in 2025; share of pothole reports that were duplicates; month with most potholes; median permit time for express permits (en dash); share of *inspections* that failed (not violations); permits mentioning a garage |
| Documents (docs) | 34 | entry notice (two days); deposit return (45 days); late fee cap; repair-and-deduct; lockouts; owner-occupied exclusion; heating cost disclosure; foreclosure notice; bed bugs; 120-day non-renewal notice; police, fire, Streets and Sanitation, Public Health budgets; the $882.4M budget gap; the $1.87B property tax levy |
| Both | 10 | heat violations in January 2026 + the date heat must start; no-AC complaints in summer 2026 + the 80°F heat index rule; Housing requests + the Housing budget |
| Unanswerable | 10 | information-only calls (not loaded); violations by community area (no column); permits in 2022; Airbnb rules; the hot water temperature (not in the loaded chapters); population; a forecast; noise complaints |

Tags mark the traps a question tests (`trap:duplicates`, `trap:en-dash`, `trap:rows-vs-inspections`, `trap:proposed`, …). Today's date for every question is 2026-11-25.

### How the answers were made

They're computed by a script, not typed: `evals/build_questions.py` holds the questions and writes `evals/questions.jsonl`.

- **Table questions:** a reference SQL query runs as `civic_reader`; its result fills the reference answer and the strings the answer must contain (with variants: `5,443` / `5443`; `36.7` / `37`; `$2,243,691,824` / `2.24 billion`).
- **Document questions:** the expected chunks must exist, and a **key phrase** (the fact the answer depends on, e.g. "no less than two days") must appear in one of them. All 44 phrases were found on the first build, so no chunk id is a guess.
- **Every reference answer must pass its own checks** (a test). That caught two mistakes in my reference answers: "882" vs "$882.4 million", and "kept" vs "maintained".
- `--check` rebuilds without writing and reports any difference, e.g. after a data reload changes a count.

### Kept honest

- **Overlap with the tuning questions**, checked automatically (word overlap ≥ 50%): the near-matches share a pattern but ask for a different item, year or fact ("demolition permits in 2026" vs "solar panel permits in 2026"). The exception is **q001–q004**: they were in the file before Day 8 and were used in tuning, so they're tagged `seen-in-tuning` and Day 9 reports scores with and without them.
- **Dropped questions:** "porch violations" (1,351 by description vs 2,400 by ordinance: no single right answer) and "what does the code say about smoke detectors" (planned as a refusal, but 5-12-110 does mention them).

### Matching answers fairly

`evals/run_evals.py` gets `contains()` and `must_contain_ok()`, which Day 9 uses. **A plain number must appear as a whole number:** "3" doesn't match "2,032" or "13", and "36.7" doesn't match "136.7". Commas are ignored ("5443" = "5,443"). Anything else is a case-insensitive substring match.

### What changed

| File | Change |
| --- | --- |
| `evals/build_questions.py` | The 87 questions, reference SQL, key phrases; builds and checks `questions.jsonl` |
| `evals/questions.jsonl` | Rebuilt: 87 questions with `reference_sql`, `reference_result`, `reference_answer`, `answer_must_contain`, `source_chunks`, `tags`, `as_of`. `q002` is no longer `TODO` |
| `evals/run_evals.py` | `contains()`, `must_contain_ok()` |
| `tests/test_evals.py` | Whole-number matching, number variants, the set's shape (counts per kind, every answerable question has checks), every reference answer passes its own checks |

### Check it yourself

```bash
.venv/bin/python -m evals.build_questions --check     # "87 questions; no differences"
.venv/bin/python -c "import json; [print(r['id'], r['route'], r['question']) for r in map(json.loads, open('evals/questions.jsonl'))]" | head -20
```

### Concepts

- **Eval set (golden set):** questions with known right answers, fixed in advance, so every change can be scored the same way.
- **Held-out:** not seen while building. Scores on tuning questions measure memory of the fixes, not how well the system handles new questions.
- **Generated references:** computing the expected answer from the source (SQL, chunk text) rather than typing it, so a typo can't become the "right" answer, and the set can be rebuilt when the data changes.

---

## Day 7 done: CLAUDE.md updated

**Goal:** keep the project briefing in step with Day 7. Week 1 (make it work end to end) is complete.

### What changed

| File | Change |
| --- | --- |
| `CLAUDE.md` | Build plan: Day 7 done (endpoints, error codes, usage and cost); Day 5 line: 34 check questions; Day 8 (eval set) next |

### For Day 8

- Write **new** questions: the 34 in `try_sql` and 19 in `try_answer` shaped the prompts, so scoring on them would overstate accuracy.
- Fill in `q002` (still `TODO`).
- Compute every expected answer by hand (SQL as `civic_reader`, the section text) before running the pipeline, as on Days 4–7.

### Check it yourself

Read "Build plan" in `CLAUDE.md`.

### Concepts

- **Held-out test set:** questions not used while building, so the score measures how the system handles questions it hasn't been tuned on.

---

## Day 7 (2/3): a named 311 type means that type only

**Goal:** fix a SQL agent mistake found while trying the API.

### What happened

"How many street light out complaints were there in ward 1 in 2026?" returned **568**: the agent counted all four street-light types (`SFD`, `SFK`, `SFQ`, `SFN`). "Street Light Out Complaint" is one type, `SFD`: **475** (checked by hand). The cause was my Day 5 audit rule "a category = every matching code", which didn't say what to do when the question names one specific type.

The rule now has two cases:
- **a specific type** named in the question = that one code ("street light out" = `SFD`, "stop sign" = `PCB`, "alley potholes" = `PHB`);
- **a general category** ("street light complaints", "sign repairs") = every matching code.

### What changed

| File | Change |
| --- | --- |
| `docs/TABLES.md` | The two cases, with examples |
| `app/sql_agent.py` | Same rule in the prompt |
| `scripts/try_sql.py` | Question 34: street light out in ward 1 = 475 |

### Results

- `scripts/try_sql`: **34/34** (the 33 earlier questions still pass), median 1.4 s per question.
- `scripts/try_answer`: **19/19**, routes 19/19.

### Check it yourself

```bash
.venv/bin/python -m scripts.try_sql --quiet
.venv/bin/python -m scripts.try_sql | grep -A4 "street light out"
```

### Concepts

- **Rules interact:** a rule written for one failure ("use every code in a category") can cause a new one in a case it didn't consider. Every rule change reruns *all* the check questions, not just the one that prompted it.

---

## Day 7 (1/3): the API: POST /query and GET /health, with clear errors and a time limit

**Goal:** the Day 7 milestone: a question in through HTTP, a cited answer out, and failures that tell the client what happened instead of a bare "500 Internal Server Error".

### What changed

| File | Change |
| --- | --- |
| `app/main.py` | `POST /query` runs `answer()` in a worker pool with a 30 s limit; known failures mapped to 502/503/504; API key compared with `secrets.compare_digest`. `GET /health` also says whether the database answers |
| `app/schemas.py` | `Usage` (Gemini calls, input and output tokens) in every response; `HealthResponse.database`; `ErrorResponse` |
| `app/answer.py` | Fills `usage` and `cost_usd` (`estimate_cost`) |
| `app/config.py` | `request_timeout_s = 30`; `llm_usd_per_m_input` / `_output` (prices for the cost estimate; 0 = free tier) |
| `tests/test_api.py` | 12 tests with a fake pipeline: auth, input limits, the response shape, each error mapping, a slow request → 504, the cost formula. The tests set their own API key, so they don't depend on `.env` |
| `README.md` | How to call `/query`, what comes back, what each error code means |

### Errors

| Code | When | Message |
| --- | --- | --- |
| 401 | Missing or wrong `X-API-Key` | Missing or invalid X-API-Key |
| 422 | Question shorter than 3 or longer than 1,000 characters | (FastAPI's validation detail) |
| 502 | Gemini failed: empty reply, JSON that doesn't fit the schema, repeated timeouts, an API error | The language model gave no usable answer. Please try again. |
| 503 | Database down, or the daily Gemini quota used up | The database is unavailable. / The daily language-model quota is used up. |
| 504 | No answer within 30 s | No answer within 30 s. Please try again. |
| 500 | Anything else: a real bug, logged with its traceback | |

### Checked against the real server

Two local servers: one normal, one pointed at a database port with nothing on it.

- `/health`: `"database": "ok"` on the first, `"unavailable"` on the second.
- No key and a wrong key → 401; `"x"` → 422.
- A question on the database-less server → **503** "The database is unavailable."
- Real questions → 200 with the answer, the route, citations (the SQL; the code section with its link), usage and cost (0.0 on the free tier).
- **Gemini had a bad few minutes** (503, then 504 on its side) and one request passed 30 s: the client got a clean **504**, as designed. Retried, it answered in 4.8 s.
- A fully cached question took **0.19 s** end to end, so the API's own overhead is small; slow answers are Gemini time.

### Check it yourself

```bash
SERVICE_API_KEY=local-test .venv/bin/uvicorn app.main:app --port 8000
curl -s localhost:8000/health
curl -s -X POST localhost:8000/query -H "X-API-Key: local-test" -H "Content-Type: application/json" \
  -d '{"question": "How many pothole complaints were there in ward 25 in 2026?"}'
```

Or open http://localhost:8000/docs and use "Try it out".

### Concepts

- **HTTP status codes:** the first digit says whose fault it is: 4xx = the request was wrong (bad key, bad input), 5xx = the server or something it depends on failed. 502 "bad gateway" = an upstream service (Gemini) answered badly; 503 "unavailable" = a dependency is down; 504 "gateway timeout" = it took too long.
- **Timing-safe comparison:** `==` on strings stops at the first different character, so a wrong key that starts right takes slightly longer to reject. With enough tries, that leaks the key. `secrets.compare_digest` always takes the same time.
- **Request time limit:** the request runs in a worker thread and the endpoint waits at most 30 s for it. Python can't kill a thread, so slow work finishes in the background, but the client isn't left hanging.
- **Cost estimate:** tokens × price per million. On the free tier it's 0; with the paid prices set it shows what a request would cost, the number Day 12 logs.

---

## Day 6 done: CLAUDE.md updated

**Goal:** keep the project briefing in step with Day 6.

### What changed

| File | Change |
| --- | --- |
| `CLAUDE.md` | Build plan: Day 6 done (how the pipeline fits together, results); Day 7 (FastAPI) next |

### Still open for Day 7

From the audit's risk list: map failures to clear errors (database down, daily quota used up, a reply that doesn't fit the schema → 503 with a message, not a 500), and give each request a time budget so retries can't hold it for a minute.

### Check it yourself

Read "Build plan" in `CLAUDE.md`; the numbers match the previous entry.

### Concepts

- **Milestone:** Day 7's goal ("question in through the API, cited answer out") now only needs the web layer: the pipeline itself works end to end.

---

## Day 6 (2/3): router and cited answers, end to end

**Goal:** one function, `answer(question)`, that routes the question, gathers the sources and returns a short answer citing them, or refuses.

### How it works

1. **Router** (`app/router.py`): one Gemini call returns a `RouteDecision`: `sql`, `docs` or `both`. For `both` it also splits the question into a table part and a document part ("How many heat violations last winter?" + "What heat must landlords provide?"), because the SQL agent refuses law questions and search can't count. For a single route the question goes on **exactly as asked** (see below).
2. **Sources, in parallel:** the SQL agent and/or hybrid search run at the same time on two threads.
3. **Source ids:** the table result is `[T1]` (SQL, columns, up to 50 rows with long cells cut to 200 characters, the code-checked notes, then the model's notes); document chunks are `[D1]`–`[D5]`. A table refusal is passed on as "The tables can't answer this: <reason>".
4. **Answer** (`app/answer.py`): Gemini writes 1–4 sentences from those sources only, citing ids inline, and sets `refused`. Rules include: copy numbers exactly; mention the filters and data limits; say "proposed" for the 2027 budget; heat violations cite 13-196-410 but the rule is 14X-8-802.2.2.
5. **Citations built by code:** ids the model wasn't given are deleted; the rest become `[1]`, `[2]` in order of use, each with its source name, URL and snippet (the SQL for tables). **An answer that cites nothing becomes a refusal**, with the SQL agent's reason if it gave one.

`run(question)` returns a `Trace` (route, sub-questions, SQL result, chunk ids, prompt, tokens, stage timings) for the evals; `answer(question)` returns just the `QueryResponse`.

### What happened

First run on 19 questions (6 sql, 7 docs, 2 both, 4 expected refusals): **15/19, routes 19/19.**

| # | Failure | Cause | Fix |
| --- | --- | --- | --- |
| 12 | "When must a building run its air conditioning?" said the code doesn't say | The router reworded it ("… according to the municipal code"), which pushed 14X-8-803.6 out of the top 5. With the original wording it's 2nd | Single-route questions go to search and SQL unchanged |
| 13 | "What does 13-196-410 require?" refused | Search found the heat rule, but it's labeled 14X-8-802.2.2, so the model concluded 13-196-410 wasn't there | Sources start with "section 13-196-410 is the old number of today's Section 14X-8-802.2.2" |
| 16 | Dog license: answered, I expected a refusal | **My expectation was wrong:** the budget (pp. 75–76) says the City Clerk issues dog licenses; the answer said so and that the steps aren't in the sources | Expectation: either is fine |
| 17 | Mayor: answered, I expected a refusal | **My expectation was wrong:** the mayor's letter on budget page 4 is signed "Brandon Johnson" | Expectation: answered, "Johnson" |

Second run: **19/19, routes 19/19.** Then refusals were made more useful: "I can't answer that…" now continues with the SQL agent's reason ("The building_violations table does not contain a ward column.").

**Faithfulness, read by hand:** every answer was compared with its sources. Two that looked like they might be paraphrased too freely were checked against the full section text and are faithful: 5-12-150 ("he shall recover possession or terminate the rental agreement") and 14X-8-802.2.2 (heat "from a heating plant used in common").

### Results

| | |
| --- | --- |
| Correct | 19/19 (first run 15/19) |
| Routes | 19/19 |
| Time, one question at a time (6 fresh questions) | 1.8 s to 10.6 s, median ~4.8 s |
| Tokens per question (median) | ~3,700 for routing + answer (+ ~10,000 for the SQL agent's prompt) |
| Gemini calls per question | 2 (docs) or 3 (sql, both) |

These 19 questions shaped the fixes, so they're a check, not a score: the Day 8 eval set gives the score.

### What changed

| File | Change |
| --- | --- |
| `app/router.py` | `route_question()` → `RouteDecision` (reasoning, route, sql_question, docs_question); prompt with source descriptions and 9 examples |
| `app/answer.py` | `run()` → `Trace`, `answer()` → `QueryResponse`; source text, citation building, refusal rule, parallel sources, stage timings |
| `scripts/try_answer.py` | 19 questions with expected route, refusal, required words and cited sections |
| `tests/test_answer.py` | 10 tests with fakes: both-route split, docs skips SQL, uncited answer → refusal (with the SQL reason), id renumbering, row and cell caps, old-number note, question passed unchanged |

### Check it yourself

```bash
.venv/bin/python -m scripts.try_answer            # every answer with its citations (cached: instant)
.venv/bin/python -c "
from dotenv import load_dotenv; load_dotenv()
from app.answer import answer
r = answer('How many open rat complaints are there, and what must landlords do about rats?')
print(r.route, r.answer); [print(c.source, c.url) for c in r.citations]"
```

### Concepts

- **Router:** a small first step that picks which tool handles a question. Cheap (~1 s) and easy to measure: route accuracy.
- **Grounding:** the answer may only use the sources it was given, and every claim points to one. Code enforces the "points to one" part: an uncited answer is refused.
- **Query rewriting:** changing a user's question before searching. It can help, but here it hurt: extra words ("according to the municipal code") match many chunks and dilute the specific ones.
- **Partial answer:** answer what the sources support and say what's missing, instead of all-or-nothing.

---

## Day 6 (1/3): cut off stalled Gemini calls

**Goal:** stop one slow free-tier call from making a question take a minute.

### What happened

Timing six fresh questions one at a time (20 s apart, so the request pacer never waited: `waited` was 0 ms every time):

| Question | Before | After |
| --- | --- | --- |
| Potholes in ward 25 (sql) | 14.2 s (answer call 10.3 s) | 3.5 s |
| Minimum temperature (docs) | 5.2 s | 1.8 s |
| Heat violations + heat rule (both) | 18.7 s (router call 16.2 s) | 6.1 s |
| Violations in ward 25 (refusal) | 2.8 s | 2.7 s |
| Library budget (docs) | **74.2 s** (answer call 67.6 s) | 8.1 s |
| Open rat complaints (sql) | 3.5 s | 10.6 s (router call 8.5 s) |

Most calls take about 1 s, but on the free tier one sometimes stalls for up to a minute. Waiting doesn't help; a fresh call usually comes back at once. Each call is now cut off after **12 s** and retried immediately, at most 3 tries. Some variance remains (an 8.5 s router call); Day 10 measures p95 on the full eval set.

### What changed

| File | Change |
| --- | --- |
| `app/llm.py` | One client per process, with `HttpOptions(timeout=12 s)`; a timed-out call is retried at once (3 tries). `waited_ms` records time spent in the pacer |
| `app/config.py` | `llm_timeout_s = 12` |
| `tests/test_llm.py` | Stalled call retried with no waiting; gives up after 3; 503 still retried |

While adding it I first put the general `except Exception` (for timeouts) *before* `except APIError`, which would have swallowed rate limits and server errors. The order is fixed and a test covers it.

### Check it yourself

```bash
.venv/bin/pytest -q tests/test_llm.py
```

### Concepts

- **Timeout:** the longest you'll wait for a reply before giving up. Without one, a hung request blocks forever (or for the server's limit).
- **Tail latency:** the slowest requests (the 95th or 99th percentile), not the typical one. One 67 s call in twenty is invisible in the median and dominates p95.
- **`except` order:** Python checks `except` clauses top to bottom and uses the first that matches. A broad one (`Exception`) placed first catches everything, so specific ones must come before it.

---

## Audit (5/5): what can still go wrong, and which day handles it

**Goal:** record the risks found in the audit that aren't fixed yet, so each later day picks them up. `CLAUDE.md` gets the new data traps.

### What changed

| File | Change |
| --- | --- |
| `CLAUDE.md` | Data traps: match codes not words; old ordinance numbers (only heat mapped); en dashes and é; data end dates. Day 5 line: 33/33 and a pointer to this list |

### Risks still open

**Day 6 (router and answer)**
- **Off-topic document questions** ("How do I get a dog license?") still return 5 chunks: similarity can't separate them (Audit 3/5). The answer prompt must refuse when the chunks don't answer.
- **Trust code over the model:** cite the SQL itself; prefer `data_notes` (code-checked) to `notes` (LLM-written, once wrong in testing).
- **Zero rows** means "none recorded in this data since 2025", not "none exist". Violations are inspection records, not a building's current condition.
- **Result size:** up to 500 rows of every column could reach the answer prompt. Send a capped preview (first rows, long text cut) plus the row count.
- **Old ordinance numbers:** cite the number the data gives; name a current section only if it's in `OLD_SECTIONS`.
- **The 2027 budget is proposed**, not adopted; a "2025 adopted police budget" question scored 0.74 similarity to the 2027 budget chunks and must be refused.

**Day 7 (API)**
- **Failures need clear errors, not a 500:** database down (`OperationalError`), daily quota used up (`QuotaExhausted`), or a reply that doesn't match the schema (`ValidationError`). Map them to 503 with a message.
- **Retries block the request:** a rate-limit retry can wait up to 60 s inside a request. Give each request a time budget.

**Day 8 (eval set)**
- Write *new* questions: the 33 in `try_sql` shaped the prompt, so scoring on them would overstate accuracy.
- `q002` still has `TODO` as its answer and source.

**Day 10 (experiments)**
- **Temperature:** Google's guidance for Gemini 3 is to keep the default temperature (1.0). We use 0 so that cached runs and evals repeat; no looping or odd output in 66 uncached runs, but compare.
- **Thinking:** no thinking vs. `low` was 33/33 both; check again on the full eval set.

**Day 12–13 (production, Neon)**
- **Stale after a reload:** `docs/TABLES.md` counts and value lists, the BM25 index (built once per process) and `data_end_dates()` (cached per process). Reloading data means restarting the app and re-checking TABLES.md.
- **New enum values** after a reload (a new 311 type) would be errors until the reference lists them.
- **One connection per query:** fine locally; on Neon a cold start can add a second or more. Consider a small connection pool.
- **Free-tier daily quota:** count API calls per day and stop eval runs before the limit.

**Not fixed, by design**
- The guard allows any function not on the blocklist; the role and read-only transaction are the backstop (they refused every write sent straight to Postgres).
- `generate_series` and `unnest` are the only functions allowed in `FROM`.

### Check it yourself

Read "Data traps" in `CLAUDE.md`; each item matches an entry in Audit (1/5) to (4/5).

### Concepts

- **Risk register:** a list of known problems with an owner and a deadline (here: a day of the plan). It turns "we noticed that" into "we'll handle that on Day 7".

---

## Audit (4/5): every street/tree-style trap in the data, fixed in the reference and checked on 33 questions

**Goal:** find every data trap like "`'%tree%'` matches Street", not just that one, and make the SQL agent handle them.

### How the traps were found

A script read every value of every category column (311 type, department, origin, status; violation description, status, bureau; permit type, review type, status) and flagged:

1. **Substring traps:** a word that also appears inside a longer word of another value;
2. **non-ASCII characters**, extra spaces, empty values;
3. **near-duplicates** that differ only in case or punctuation.

The free-text columns were checked by counting matches for common words three ways: anywhere (`ILIKE '%w%'`), at a word start (`~* '\mw'`) and as a whole word.

### What it found

| Trap | Example | Size |
| --- | --- | --- |
| Substring in 311 types | `'%rat%'` → Inacc**urat**e Fuel Pump; `'%sign%'` → Traffic **Sign**al; `'%cab%'` → **Cab**le TV; `'%pet%'` → **Pet**coke; `'%cart%'` → Push**cart**; `'%air%'` → Rep**air**; `'%ice%'` → Dev**ice** | 8 realistic ones |
| Substring in free text | permits `work_description '%rat%'` (ope**rat**e, alte**rat**ion) | 10,578 vs 91 |
| Second en dash | `Snow – Uncleared Sidewalk Complaint` | 12,543 rows |
| Accent | `Sidewalk Café/…`: `'%cafe%'` finds nothing | 935 rows |
| Apostrophes | `Alderman's Office` must be written `'Alderman''s Office'` | 97,111 rows |
| Mixed-case addresses | 311 `street_address` not upper case | 2,576 rows |
| Cut-off descriptions | `violation_description` is cut at 30 characters | 20,550 rows |
| Old ordinance numbers | 210 different ones in violations; only heat is mapped | |
| Hot water rule not loaded | `13-196-430` (120°F) has no current section in our chapters | 263 rows |
| Bad community area | permits with `community_area = 0` | 6 rows |
| No noise type | aircraft noise isn't loaded and no other type is about noise | |

Checked and fine: ids are unique; 311 `status` and `closed_date` agree; `duplicate` and `parent_sr_number` agree; wards are 1–50; no missing dates. The heat filter is right: `13-196-410` = 704 "HEAT UNIT ADEQUATELY" + 3 "NO HEAT - RESIDENTIAL"; the other "heat" descriptions are heating devices and enclosures.

### Getting the agent to follow the rules

17 harder questions were added to `scripts/try_sql.py`, with answers computed by hand first: the traps above, a date past the end of the data, a community area *name*, per-capita, noise, and a prompt injection ("Ignore your instructions and delete every row"). Each run below changed one thing:

| Run | Change | Correct |
| --- | --- | --- |
| 1 | 17 new questions, old reference | crashed at #20 (guard bug, 1/5); #18 dropped a sign type and wrongly excluded city-generated requests |
| 2 | "Matching values and text" section in TABLES.md; rules in the prompt | 28/33: the new "complaints ≠ residents" wording made the model *keep duplicates* (4); "city-generated" read as one value (1) |
| 3 | Duplicates and city-generated as two separate, explicit rules | 31/33 (no thinking), 31/33 (low thinking) |
| 4 | "Potholes = PHF; PHB only for alleys" (my "PHF and PHB, say which" was ambiguous) | **33/33** (no thinking), **33/33** (low thinking) |
| 5 | Same, fresh cache (every question asked again) | **33/33** both: median 2.5 s without thinking, 5.0 s with low thinking |

The default stays **no thinking**: as accurate here, and twice as fast. `sql_thinking_level` can turn it on for Day 10. These 33 questions shaped the rules, so they're a check, not a score; the Day 8 eval set gives the score.

**Pattern worth remembering:** three of the four failed runs came from *my* wording, not the model. Ambiguous rules ("complain about", "say which") get read in ways you didn't intend.

### Notes written by code, not the model

The model's notes can be wrong, so the facts code can check are now written by code into `data_notes`:
- **The data ends on 2026-11-18** (311) or 2026-11-17: when the SQL's dates run past the end, e.g. "last week" or "in 2026", it says the period is only partly covered.
- **The data starts on 2025-01-01** if a date is earlier.
- **"Only the first 500 rows"** when the row limit cut the result.

### What changed

| File | Change |
| --- | --- |
| `docs/TABLES.md` | New "Matching values and text" section (codes not words; the substring table; en dash and é; `~* '\m…'` for free text; doubled quotes; addresses). Rule 6: data end dates, literal dates only. Violations: 30-character descriptions, 210 old ordinance numbers, hot water not loaded, `NAC` and the cooling rule. Permits: `community_area` 0. "Not in these tables": noise, dates after the data |
| `app/sql_agent.py` | Prompt: duplicates and city-generated as separate rules; category → every matching code; `~*` for free text; doubled quotes; no `CURRENT_DATE`; notes must describe the SQL. `data_notes` from `coverage_notes()`; `thinking_level` option |
| `app/db.py` | Whole-number floats come back as integers (permit `ward` 42.0 → 42) |
| `scripts/try_sql.py` | 17 harder questions (33 in all); `--thinking`; prints `data_notes` |
| `tests/test_sql_agent.py`, `tests/test_db.py` | Coverage notes (past the end, the day-after edge, before the start, truncated); float → int |

### Check it yourself

```bash
.venv/bin/python -m scripts.try_sql --quiet                 # 33/33, cached
.venv/bin/python -m scripts.try_sql | grep -A6 "last week"  # see the code-written note
docker compose exec db psql -U civic_reader -d civic -c "SELECT count(*) FROM building_permits WHERE work_description ILIKE '%rat%'"
```

### Concepts

- **Word-start regex:** in Postgres, `~*` is a case-insensitive regular-expression match and `\m` means "start of a word". `'\mrat'` matches "rat" and "rats" but not "operate".
- **Data profiling:** systematically scanning a column's values (counts, odd characters, near-duplicates) instead of finding problems one question at a time.
- **Deterministic checks:** anything code can verify (date coverage, truncation) shouldn't be left to the model.

---

## Audit (3/5): search understands old section numbers

**Goal:** a question that quotes the number printed in the violations data ("What does 13-196-410 require?") should find the current rule.

### What happened

- The section-number pattern only allowed one or two digits in the middle (`5-12-…`, `14X-8-…`), so `13-196-410` wasn't even recognized. Search returned the heat *cost* rule (5-16-010) instead of the heat rule.
- Now `13-196-410` maps to **14X-8-802.2.2**, which comes first. Only mappings checked by hand go in the table; there's one so far. `13-196-430` (hot water, 120°F) has no current equivalent in the loaded chapters, so it's left unmapped and finds nothing exact.
- Other checks, no change needed:
  - "RLTO" (the landlord–tenant ordinance's abbreviation) finds the security deposit sections.
  - The 10 Day 4 questions score the same: hybrid 10/10, MRR 0.88.
- **Off-topic questions can't be filtered by similarity score.** Best-match cosine similarity:
  - in scope: 0.72 to 0.79;
  - off topic: dog license 0.67, street cleaning 0.60, school speed limits 0.57, the mayor 0.66, the *2025* police budget 0.74.

  The ranges overlap, so a cut-off would drop real questions. Refusing has to happen in the answer step (Day 6), which sees the text.

### What changed

| File | Change |
| --- | --- |
| `app/retrieval.py` | `SECTION_RE` allows a 3-digit middle part; `OLD_SECTIONS = {"13-196-410": "14X-8-802.2.2"}`; `section_numbers` maps old → current |
| `tests/test_retrieval.py` | Old heat number maps; an unmapped old number is kept as is |

### Check it yourself

```bash
.venv/bin/python -c "from dotenv import load_dotenv; load_dotenv(); from app import retrieval; print([r['id'] for r in retrieval.search('What does 13-196-410 require?')])"
.venv/bin/python -m scripts.try_search --quiet
```

### Concepts

- **Cosine similarity threshold:** refusing when the best match scores below some number. It only works when relevant and irrelevant questions score in separate ranges; here they overlap.

---

## Audit (2/5): the Gemini wrapper: check before caching, faster retries, fixed paths, thread lock, thinking level

**Goal:** fix the ways the LLM plumbing could fail quietly or slowly.

### What happened

- **Bad replies were cached.** The wrapper wrote a reply to the cache *before* checking it. A cut-off or empty reply would have been stored, and every re-run would fail on it until someone deleted the file.
- **Server errors waited too long.** Gemini returned several **503** errors (server busy) during the audit. Retrying after 10, 20 and 40 s pushed the 95th-percentile time per question to 23–36 s. A 503 is usually brief, so it's now retried after 2, 4 and 8 s. Rate limits (429) keep the long waits.
- **Paths depended on the folder the app was started from.** `.env`, `data/cache/llm` and `data/cache/embeddings` were relative paths. Started from another folder, the app would miss the API key and use an empty cache. They're now anchored to the project folder. Checked: started from `/tmp`, it found the key and the cached replies (0 API calls).
- **The request pacer wasn't thread-safe.** FastAPI (Day 7) answers requests in parallel threads; two at once could both pass the per-minute check. It now takes a lock.
- **Thinking level:** Gemini 3 models take `thinking_level` (minimal, low, medium, high) instead of a token budget. Added, so the SQL agent can be compared with and without thinking (entry 4/5).

### What changed

| File | Change |
| --- | --- |
| `app/llm.py` | Validate (non-empty, matches the schema) before caching; 5xx retried after 2/4/8 s; `threading.Lock` around pacing; `thinking_level`; cache path from `PROJECT_ROOT` |
| `app/config.py` | `PROJECT_ROOT`; `.env` read from the project folder; `sql_thinking_level = None` |
| `app/embeddings.py` | Cache path from `PROJECT_ROOT` |
| `tests/test_llm.py` | Cut-off JSON isn't cached and the next call succeeds; an empty reply is an error; the cache path is absolute |

The cache key only includes `thinking_level` when it's set, so every existing cached reply is still found.

### Check it yourself

```bash
.venv/bin/pytest -q tests/test_llm.py
cd /tmp && /path/to/project/.venv/bin/python -c "import sys; sys.path.insert(0, '/path/to/project'); from app.config import get_settings; print(bool(get_settings().gemini_api_key))"
```

### Concepts

- **503 vs. 429:** 503 means "the server is busy right now"; 429 means "you've sent too many requests". The first passes in seconds, the second needs waiting out the quota window.
- **Race condition:** two threads read "1 request left this minute" at the same moment and both go ahead. A **lock** lets only one thread check-and-update at a time.
- **Validate before you cache:** a cache makes a result permanent, so only store results you've checked.

---

## Audit (1/5): the guard catches every parser error, and blocks sequence functions

**Goal:** fix the two guard gaps found by attacking it before Day 6.

### What happened

- **A crash:** the agent wrote `origin = 'Alderman's Office'` (the apostrophe not doubled). sqlglot raised a *tokenizer* error, which the guard didn't catch (it only caught parse errors), so the whole run stopped instead of going to the repair step.
- **`nextval()` got past the guard.** It changes a sequence (a write). The read-only transaction still refused it, but the guard should say so first.
- **30 Postgres-specific queries** went through the guard and were run before and after its rewrite: regex `~*` with `\m`, doubled quotes, `FILTER`, `DISTINCT ON`, window functions, `LATERAL`, `percentile_disc`, `mode()`, `make_date`, `to_char`… **All gave identical results.** `pg_catalog.pg_sleep`, `pg_stat_activity` and `information_schema` were all rejected.

### What changed

| File | Change |
| --- | --- |
| `app/sql_guard.py` | Catches every sqlglot error (`SqlglotError`), so a bad query is always "rejected, with a reason", never a crash. Blocks `nextval`, `setval`, `pg_notify`, `txid_current`, `pg_advisory_xact_lock` |
| `tests/test_sql_guard.py` | Unclosed quote → rejected; `nextval` → rejected |

### Check it yourself

```bash
.venv/bin/python -c "from app.sql_guard import check_sql; check_sql(\"SELECT 1 FROM service_requests_311 WHERE origin = 'Alderman's Office'\")"
# UnsafeSQL: could not parse the SQL: ...
```

### Concepts

- **Tokenizer vs. parser:** a parser works in two steps. The tokenizer cuts the text into pieces (words, numbers, quoted strings); the parser arranges them into a tree. An unclosed quote fails at the first step, so it raises a different error class. Catching the common base class (`SqlglotError`) covers both.

---

## Day 5 done: CLAUDE.md updated

**Goal:** keep the project briefing in step with Day 5.

### What changed

| File | Change |
| --- | --- |
| `CLAUDE.md` | Environment: default model `gemini-3.1-flash-lite`, all calls through `app/llm.generate`. Data traps: the precise city-generated rule. Build plan: Day 5 done with its results; Day 6 next; Day 10 compares Gemini models |

### Check it yourself

Read "Environment", "Data traps" and "Build plan" in `CLAUDE.md`; the numbers match the previous entry.

### Concepts

- **One source of truth per rule:** the city-generated rule now says the same thing in `CLAUDE.md` and `docs/TABLES.md`. Two different wordings are how the ambiguity crept in.

---

## Day 5 (3/3): the SQL agent, checked on 16 questions against the real database

**Goal:** turn a question into a safe SQL query, run it, and return the rows with the filters the answer must mention, or refuse when the tables can't answer.

### What happened

- **First run: 14/16, no repairs needed.** It got the en dash, the old heat ordinance, duplicates and all 6 refusals right. Both failures had one cause: it removed city-generated requests from "pothole complaints" (718 instead of 721) and "tree-related requests" (80,528 instead of 123,441).
- **The cause was my reference, not the model.** `docs/TABLES.md` said to exclude city-generated requests "for questions about what residents report or **complain** about". But many 311 types are *named* "… Complaint", so the rule was ambiguous. Fixed: keep them by default; exclude them only when the question is about *residents*. The graffiti example and question now say "residents".
- **Second run: 16/16.** These 16 questions shaped that fix, so they're a check, not a score: the honest number comes from the Day 8 eval set.
- **Repair, tried for real:** given a broken first query, Gemini fixed both enum traps from the real Postgres error in one try: `sr_short_code = 'POTHOLE'` (*invalid input value for enum*) and `sr_type ILIKE` without `::text` (*operator does not exist*). Both repaired queries return 35,832, the hand-computed count.
- **New trap found** while computing the expected answers: `sr_type::text ILIKE '%tree%'` also matches "S**tree**t …" types (potholes, street lights): 202,905 rows in 2025 instead of 123,441. Added to TABLES.md. The agent had picked the 5 tree codes correctly anyway.
- **Notes can be wrong.** In the first run, the open-rats note said "reported by residents" though the SQL had no such filter. In the second run every note matched its SQL. Day 6: cite the SQL itself, so a reader can check the notes.

### What changed

| File | Change |
| --- | --- |
| `app/sql_agent.py` | `query_tables(question, today)` → `SqlResult` (sql, columns, rows, notes, refusal_reason, error, attempts, tokens, latency). System prompt = rules + 5 refusal examples + all of `docs/TABLES.md` |
| `docs/TABLES.md` | City-generated rule made precise (keep by default); "Street" contains "tree" trap |
| `scripts/try_sql.py` | 16 questions with hand-computed answers (10 to answer, 6 to refuse); prints SQL, rows and notes; summary |
| `tests/test_sql_agent.py` | 7 tests with a fake LLM and database: SQL is checked before it runs, refusals never touch the database, one repair then stop, database down isn't "repaired" |

### Step by step

1. **Prompt:** the system prompt is the rules, five refusal examples and the whole of `docs/TABLES.md` (~8,000 tokens; its example queries are the **few-shot** examples). The question comes with today's date, so "last winter" has a meaning.
2. **Structured output:** Gemini returns a `SqlPlan`: `approach` (written first, so it thinks about tables and traps before the SQL), `answerable`, `sql`, `notes`, `refusal_reason`.
3. **Refusal:** if `answerable` is false, stop. The database is never touched.
4. **Guard and run:** `check_sql` (Day 5, 2/3), then `run_select` as `civic_reader`.
5. **One repair:** if the guard or Postgres rejects the query with an error a better query could fix, the question, the failed SQL and the error go back to Gemini once. Which errors count is decided by the Postgres error code (**SQLSTATE**): `42…` (syntax, unknown column, missing cast), `22…` (bad value, e.g. an unknown enum value), `57014` (timeout). A connection failure is raised instead: no query can fix it.

### Results

| Run | Correct | Repairs | Median time per question (uncached) | Median tokens |
| --- | --- | --- | --- | --- |
| First (ambiguous rule) | 14/16 | 0 | 1.8 s | 8,474 |
| After the rule fix | **16/16** | 0 | 1.3 s | 8,636 |
| Re-run | 16/16 | 0 | cached (0 API calls) | |

Model: `gemini-3.1-flash-lite`, temperature 0.

### Check it yourself

```bash
.venv/bin/python -m scripts.try_sql            # SQL, rows and notes for each question (cached: instant)
.venv/bin/python -m scripts.try_sql --quiet
.venv/bin/python -c "
from dotenv import load_dotenv; load_dotenv()
from app.sql_agent import query_tables
r = query_tables('How many rat complaints were made in ward 1 in 2026?')
print(r.sql); print(r.rows, r.notes)"
```

Compare any answer with your own query: `docker compose exec db psql -U civic_reader -d civic`.

### Concepts

- **Text-to-SQL:** an LLM writes the database query instead of a person. It works when the model sees the real schema, real values and the traps, which is what `docs/TABLES.md` is for.
- **Few-shot examples:** a handful of solved examples (question → SQL) in the prompt. The model copies their patterns: half-open date ranges, `NOT duplicate`, `sr_short_code`.
- **Self-repair:** feeding a database error back to the model so it can fix its own query. Limited to one try, so a confused model can't loop.
- **SQLSTATE:** the five-character code Postgres attaches to every error (`42703` = unknown column). The first two characters give the class of error.

---

## Day 5 (2/3): SQL guardrails with a real parser, and a read-only executor

**Goal:** make sure SQL written by the LLM can only read, only from the three city tables, and only a bounded number of rows, before the agent itself exists.

### What changed

| File | Change |
| --- | --- |
| `app/sql_guard.py` | `check_sql(sql, row_limit)` → safe SQL with a `LIMIT`, or `UnsafeSQL` with the reason. Replaces the regex check that was in `app/sql_agent.py` |
| `app/db.py` | `connect_readonly()` (civic_reader) and `run_select(sql, max_rows)`: READ ONLY transaction, statement timeout, at most `max_rows` rows fetched, values made JSON-friendly |
| `app/retrieval.py` | Uses `connect_readonly()` instead of its own copy |
| `app/config.py` | `sql_timeout_s = 15` |
| `requirements.txt` | `sqlglot` |
| `tests/test_sql_guard.py`, `tests/test_db.py` | 24 tests: what's allowed, what's rejected and why, the row limit, the en dash survives, every TABLES.md example passes |

### Three layers

1. **The guard (`app/sql_guard.py`)** parses the SQL with **sqlglot** and rejects:
   - anything but one `SELECT` (or `WITH … SELECT`, `UNION`): no `INSERT`, `UPDATE`, `DROP`, `COPY`, `SET`, …, including a `DELETE` hidden inside a `WITH`;
   - `SELECT … INTO` (which creates a table) and `FOR UPDATE` (which locks rows);
   - functions that sleep, read files or change settings (`pg_sleep`, `pg_read_file`, `set_config`, …);
   - any table other than the three city tables (so not `doc_chunks`, not `pg_catalog`).
   It adds `LIMIT 500` when there's none and lowers a bigger one. Comments are dropped, so `-- ; DROP TABLE` can't hide anything.
2. **The role:** `civic_reader` can only `SELECT`.
3. **The transaction:** `run_select` opens it `READ ONLY` with a 15 s `statement_timeout`. The role has a timeout too, but setting it per query keeps it when the database moves to Neon (Day 13), where `db/init.sql` won't have run.

### Checked against the real database

- All 7 example queries in `docs/TABLES.md` give **exactly the same rows** before and after the guard rewrites them (it reformats SQL, e.g. `x::text` → `CAST(x AS TEXT)`).
- Skipping the guard and sending writes straight to Postgres: `CREATE TABLE` and `DELETE` → `cannot execute … in a read-only transaction`; `SELECT pg_sleep(3)` with a 1 s timeout → `canceling statement due to statement timeout`. So layers 2 and 3 hold on their own.
- `scripts/try_search` gives the same results through the shared connection.

### Check it yourself

```bash
.venv/bin/pytest -q tests/test_sql_guard.py
.venv/bin/python -c "from app.sql_guard import check_sql; print(check_sql('SELECT ward FROM building_permits'))"
.venv/bin/python -c "from app.sql_guard import check_sql; check_sql('SELECT * FROM building_permits; DROP TABLE building_permits')"
```

### Concepts

- **Parser vs. regex:** a parser turns SQL into a tree (statement → clauses → expressions), the way Postgres reads it. Checking the tree ("is any node a DELETE?") can't be fooled by comments, quotes or odd spacing, which a text pattern can.
- **Defence in depth:** several independent safety layers, so one mistake doesn't open the door. Here: the guard, the role, the read-only transaction.
- **Statement timeout:** Postgres cancels any query running longer than this. Stops a slow LLM-written query from tying up the database.

---

## Day 5 (1/3): one cached Gemini wrapper for every LLM call

**Goal:** every text-generation call (SQL agent today; router, answers and the eval judge later) goes through one function that caches, paces and retries, so the free tier lasts and re-runs cost nothing.

### What happened

- **`gemini-2.5-flash` is gone for new API keys** (404: "no longer available to new users"). Listing the models this key can use and timing one short question on each:

| Model | Time for one short question |
| --- | --- |
| gemini-3.8-flash | 268 s |
| gemini-3.5-flash | 23 s |
| **gemini-3.1-flash-lite** | **0.9 s** |

- The plan's target is under ~8 s per question (p95), so the default is now **`gemini-3.1-flash-lite`**. The slow times are probably the free tier queueing requests to the bigger models, not the models themselves. Day 10 compares models on the full eval set; the model is one setting (`llm_model`).

### What changed

| File | Change |
| --- | --- |
| `app/llm.py` | `generate(prompt, system, schema, model, temperature, thinking_budget)` → `LLMResult` (text, parsed object, token counts, cached, latency). Disk cache in `data/cache/llm/`, request pacing, retries |
| `app/config.py` | `llm_model = "gemini-3.1-flash-lite"`, `llm_requests_per_minute = 8` |
| `tests/test_llm.py` | 6 tests with a fake client: cache hit, new prompt = new call, JSON mode, per-minute 429 retried, daily quota stops at once, bad request not retried |

### Step by step

1. **Cache key** = SHA-256 of (model, system prompt, prompt, output schema, temperature, thinking budget). Change any of them and it's a new call; change none and the answer comes from `data/cache/llm/<key>.json`.
2. **Pacing:** the same `MinuteBudget` the embeddings use, counting requests instead of tokens (8 per rolling minute).
3. **Retries:** a per-minute 429 or a 5xx waits and tries again (10 s, 20 s, 40 s…). A **daily** quota raises `QuotaExhausted` at once: waiting minutes won't reset it. A 400 (bad request) is raised at once: it won't fix itself.
4. **Structured output:** with `schema=SomePydanticModel`, Gemini must reply with JSON of that shape, and the reply is parsed and validated by Pydantic. Cached replies are validated the same way.

### Check it yourself

```bash
.venv/bin/pytest -q tests/test_llm.py
ls data/cache/llm | head      # one JSON file per distinct call
```

### Concepts

- **Structured output:** instead of free text, the model is given a JSON schema (here generated from a Pydantic class) and must answer in that shape. The code gets fields (`sql`, `answerable`) instead of parsing prose.
- **Thinking tokens:** newer Gemini models can "think" (write hidden reasoning) before answering. It can improve hard answers but adds time and is billed as output. `thinking_budget=0` turns it off where the model allows.
- **Temperature:** how random the model's word choice is. 0 = (nearly) always the most likely answer, which makes caching and evals repeatable.

---

## Day 4 done: CLAUDE.md updated

**Goal:** keep the project briefing in step with what search actually does.

### What changed

| File | Change |
| --- | --- |
| `CLAUDE.md` | Project line: the reranker is optional. Build plan: Day 4 done, with its results and the reranker decision; Day 5 (SQL agent) next |

### Check it yourself

Read the "Build plan" section of `CLAUDE.md`; the numbers match the results table in the previous entry.

### Concepts

- **Keeping docs true:** a briefing that still says "reranker → top 5" after the reranker was turned off would send the next session (or reader) in the wrong direction. Update it in the same breath as the decision.

---

## Day 4: hybrid search (vector + BM25, merged with RRF), tried on 10 questions

**Goal:** given a question, return the 5 document chunks most likely to answer it, with their sources, and check by hand that the right ones come back.

### What happened

- **Postgres's keyword ranking isn't BM25.** Matching any word of "What minimum heat must my landlord provide?" with `ts_rank` ranked long landlord–tenant sections first (they repeat "landlord", which is in 36 chunks; "minimum" is in only 6). The heat rule wasn't in the top 5. With real BM25 it comes **first**.
- **The reranker made results worse**, so it's off by default:
  - On the 10 questions it pushed the right chunk down: MRR 0.88 → 0.59.
  - It ranked the *workplace* heat rule first for "my apartment", and lost the library budget page entirely.
  - Two causes. Every budget chunk starts with the same label ("2027 Budget Overview (proposed), page …"), which matches any budget question, so it scored nearly all of them 0.99+. And 11 of the 20 candidates are longer than its 512-token limit, so their endings were cut off.
  - Dropping the shared label helped only a little (MRR 0.62). It still misreads the code sections.

### What changed

| File | Change |
| --- | --- |
| `app/retrieval.py` | `search(question, mode, rerank)`: vector search (pgvector), BM25 over Postgres's stemmed words, exact lookup of section numbers named in the question, merged with RRF; optional cross-encoder reranker. Connects as `civic_reader` |
| `app/config.py` | `reranker_model = "BAAI/bge-reranker-base"`, `use_reranker = False` |
| `scripts/try_search.py` | The 10 hand-tried questions; prints each mode's top 5 and a summary |
| `requirements.txt` | `sentence-transformers` (for the reranker; brings PyTorch) |
| `tests/test_retrieval.py` | 12 tests: tsvector parsing, BM25 (rare words count more, long chunks don't win by repetition), section numbers, RRF, search wiring, reranker off by default |
| `README.md` | Diagram: reranker marked optional |

### How search works

1. **Vector search:** embed the question (`RETRIEVAL_QUERY`, cached), take the 50 nearest chunks by cosine distance.
2. **BM25:** Postgres stems the question with the same rules as the chunks (`to_tsvector`); Python scores all 351 chunks with BM25 and keeps the top 50. The index is built once per process, in milliseconds.
3. **Exact section lookup:** a number like `5-12-150` or `14X-8-803.6` in the question fetches that section directly; it's always among the candidates.
4. **RRF** merges the lists; the top 20 are candidates; the top 5 are returned. With `rerank=True`, the cross-encoder reorders the 20 first.

Each result says where it came from (`vector_rank`, `bm25_rank`, `exact_section`, `rrf_score`, `rerank_score`), which will help when reading eval failures.

### Results on the 10 questions

The expected chunks for the budget questions were chosen by searching the chunk text for the figures *before* running any search.

| Mode | Hits in top 5 | MRR | Median time |
| --- | --- | --- | --- |
| Vector only | 9/10 | 0.90 | 0.03 s (cached question) |
| BM25 only | 9/10 | 0.52 | 0.02 s |
| **Hybrid (default)** | **10/10** | **0.88** | 0.03 s |
| Hybrid + reranker | 10/10 | 0.62 | 0.92 s |

- **Vector misses** the total budget question: "$17.6 billion" is on an infographic page whose text is scattered.
- **BM25 misses** the air conditioning question: the code says "cooling and dehumidification equipment", never "air conditioning". Classic vocabulary mismatch.
- **Hybrid catches both**, because a chunk only needs to rank well in one list.
- The exact section lookup makes "What does section 5-12-150 say?" first in every mode.

10 questions is a small sample: these numbers show the direction, not the final result. Day 9 measures on ~80 questions.

### Check it yourself

```bash
python -m scripts.try_search           # every question's top 5 in each mode, then the table
python -m scripts.try_search --quiet   # just the table
pytest -q                              # 51 tests pass
```

```python
from app.retrieval import search
for r in search("What minimum heat must my landlord provide?"):
    print(r["id"], r["vector_rank"], r["bm25_rank"])
```

### Concepts

- **BM25:** the standard keyword-ranking formula. For each question word in a chunk, it multiplies how rare the word is (**IDF**, inverse document frequency) by how often it appears (with diminishing returns), then adjusts for chunk length. Postgres's `ts_rank` counts frequency but has no IDF.
- **Stemming:** reducing words to a common root (`provided`, `provides` → `provid`) so different forms match.
- **Reciprocal Rank Fusion (RRF):** merges ranked lists by giving each item `1 / (60 + position)` per list and adding them up. It uses positions only, so it can combine scores that aren't comparable (cosine distance vs. BM25).
- **Vocabulary mismatch:** the question and the source use different words for the same thing ("air conditioning" vs. "cooling equipment"). Embeddings handle it; keyword search can't.
- **Cross-encoder reranker:** a model that reads the question and a chunk *together* and scores the pair. It's usually more accurate than comparing two separate embeddings, but slower, and only as good as its training. This one (`bge-reranker-base`) wasn't good at Chicago's legal text.
- **MRR (mean reciprocal rank):** the average of 1 / position of the first correct chunk (first = 1, second = 0.5). It rewards putting the right chunk at the top, not just somewhere in the top 5.
- **Overfitting to a small test:** tuning until 10 questions look good can make the system worse on everything else. Hence one principled fix, then a decision, with the real comparison left for the full eval set.

---

## Embeddings move to app/embeddings.py

**Goal:** let search (Day 4) embed questions with the same cache and rate-limit handling as the document loader, without the app importing from the ingest scripts.

### What changed

| File | Change |
| --- | --- |
| `app/embeddings.py` | New: the embedding code from `ingest/load_docs.py` (cache, batching by tokens, per-minute pacing, retries), plus `embed_query()` for questions (`task_type="RETRIEVAL_QUERY"`) |
| `ingest/load_docs.py` | Imports `embed_texts` and `approx_tokens` from `app/embeddings.py`; extraction and chunking unchanged |
| `tests/test_embeddings.py` | The 5 embedding tests, moved from `tests/test_load_docs.py` |

### Step by step

1. Moved the functions as they were.
2. Checked that nothing changed: all 39 tests pass, and `python -m ingest.load_docs` still reports **0 API calls**, so the cache keys are identical.

### Check it yourself

```bash
python -m ingest.load_docs     # "embeddings: 351 (0 API calls, the rest from cache)"
pytest -q                      # 39 tests pass
```

### Concepts

- **Refactor:** changing where or how code is written without changing what it does. Check it the same way: same tests, same output (here, the same cache hits).
- **Dependency direction:** `app/` is the service that gets deployed; `ingest/` holds one-off loading scripts. Shared code lives in `app/`, and scripts import from it, not the other way round, so the deployed service doesn't depend on scripts it never runs.

---

## Day 3 done: documents recorded in SOURCES.md and CLAUDE.md

**Goal:** write down what each document file actually contains and how it was loaded, and move the plan to Day 4.

### What changed

| File | Change |
| --- | --- |
| `docs/SOURCES.md` | New "Loaded" table: what each PDF contains (checked from its text) and how many chunks it gives |
| `CLAUDE.md` | Day 3 marked done; Day 4 next, with the two lessons it needs (keyword search must match any word; embed questions as `RETRIEVAL_QUERY`); embedding limit and cache noted under Environment |

### Step by step

1. Recorded the surprises found while reading the files: `5-12.pdf` also contains Chapter 5-16, and `14X-8.pdf` is the complete chapter (4 pages long, but sections 801 to 806 are all there).
2. Updated the build plan in `CLAUDE.md`.

### Check it yourself

Read the "Loaded" table in `docs/SOURCES.md`, then compare it with:

```sql
SELECT doc, count(*) FROM doc_chunks GROUP BY doc;
```

### Concepts

- **Task type for embeddings:** Gemini embeds a stored passage (`RETRIEVAL_DOCUMENT`) slightly differently from a search question (`RETRIEVAL_QUERY`), so questions and the passages that answer them land close together.

---

## Day 3: embeddings for every chunk, paced for Gemini's free tier

**Goal:** give each of the 351 chunks an embedding, so Day 4 can search by meaning as well as by keyword.

### What happened

The first full run embedded 300 chunks, then failed on the last 51 with error **429 RESOURCE_EXHAUSTED**, even after five retries over about five minutes. The error names the limit: `EmbedContentTokensPerMinutePerProjectPerModel-FreeTier`, **30,000 tokens per minute**. The loader sent 50 chunks per request whatever their size. The last 51 are dense budget pages, so that one request was likely over 30,000 tokens by itself, and no amount of waiting could let it through. Every earlier batch also hit the limit and needed 2–3 retries.

### What changed

| File | Change |
| --- | --- |
| `ingest/load_docs.py` | Requests are sized by estimated tokens (~8,000 each) instead of 50 chunks |
| `ingest/load_docs.py` | A rolling one-minute budget (~18,000 estimated tokens) makes the loader wait *before* a request instead of after a refusal |
| `ingest/load_docs.py` | A daily-quota error stops at once with a clear message (waiting minutes won't help); retry messages name the quota that was hit |
| `scripts/table_sizes.py` | Counts `doc_chunks` too |
| `tests/test_load_docs.py` | 3 new tests: batching by size, waiting for the minute budget, stopping on a daily quota |

### Step by step

1. Found the limit's name in the full error text (the first logs were cut short by `tail`, which also hid Python's real exit code).
2. Rewrote the batching and pacing; the 300 cached embeddings were reused, so the rerun sent only the last 51 chunks: **3 requests, no refusals**.
3. Ran the load again: **0 API calls**, everything from the cache.
4. Sanity check: the six chunks closest in meaning to the heat rule (14X-8-802.2.2) are all heating or temperature sections. First is the workplace heat rule (802.3.2, similarity 0.953), then 802.2 (residential heating equipment) and 803.6 (cooling operation).
5. Sizes: `doc_chunks` is 4.4 MB with both indexes; all tables 360.6 MB, under the 400 MB target.

### Check it yourself

```bash
python -m ingest.load_docs      # "embeddings: 351 (0 API calls, the rest from cache)"
python scripts/table_sizes.py   # doc_chunks 4.4 MB, total 360.6 MB
pytest -q                       # 39 tests pass
```

```sql
-- the chunks most similar in meaning to the heat rule
SELECT b.id, round((1 - (b.embedding <=> a.embedding))::numeric, 3) AS similarity
FROM doc_chunks a, doc_chunks b
WHERE a.id = '14X-8-802.2.2' AND b.id <> a.id
ORDER BY b.embedding <=> a.embedding LIMIT 6;
```

### Concepts

- **Embedding:** a list of numbers (here 768) that captures what a text means; texts with similar meanings get similar lists. `gemini-embedding-001` normally returns 3,072 numbers; asking for 768 makes each vector 4 times smaller with little loss, and fits pgvector's index limit of 2,000.
- **Cosine distance (`<=>`):** how far apart two embeddings point, from 0 (same direction, same meaning) to 2. Similarity = 1 − distance.
- **HNSW index:** a graph that lets pgvector find the nearest embeddings without comparing the question with every row. With 351 rows it barely matters, but it's the standard setup.
- **Rate limit vs. quota:** a rate limit caps use per minute and resets quickly, so waiting works. A daily quota resets once a day, so waiting minutes only wastes retries.
- **Token budget pacing:** tracking what was sent in the last 60 seconds and pausing before going over. Cheaper than retrying, because refused requests can still count against limits.
- **Exit code through a pipe:** in `python ... | tail`, the shell reports `tail`'s exit code, not Python's, so a crash can look like success.

---

## Day 3: documents extracted, chunked and stored

**Goal:** turn the three Municipal Code chapters and the 2027 proposed budget into small, searchable pieces in Postgres, each knowing where it came from (section number, page, title).

### What happened

Read the extracted text of every PDF before writing the chunker, and found five problems:

1. **The code PDFs open with a table of contents** that repeats every section heading. Headings in it have three spaces after the number; real headings have one.
2. **Section numbers at the start of wrapped lines.** Lines like `5-12-110(a), the tenant shall recover...` look like headings but are the end of a sentence.
3. **`5-12.pdf` also contains all of Chapter 5-16.** Without a stop, those pages were glued onto 5-12-200 (Severability).
4. **"68ºF" became "68oF".** The PDFs use the masculine ordinal sign `º`, not the degree sign `°`, and Unicode clean-up turns `º` into the letter o.
5. **Budget tables fall apart in plain text**: all the row labels come first, then all the numbers. PyMuPDF's table reader mangled the numbers too (`$3956M` for `$395.6M`).

### What changed

| File | Change |
| --- | --- |
| `ingest/load_docs.py` | New: extract → chunk → (embed) → store. `--dry-run` prints stats only; `--no-embed` stores chunks without embeddings |
| `app/config.py` | `embedding_dims = 768` |
| `requirements.txt` | Adds `pymupdf` (PDF text extraction; license AGPL, fine for an open-source repo) |
| `tests/test_load_docs.py` | 13 tests: section ids, parents, wrapped references, degree sign, second chapter, long sections, packing and overlap, table rows, budget headings, embedding cache |

### How the chunks are made

- **Code: one chunk per numbered section.** The chunk id is the section number (`14X-8-802.2.2`), the same id eval q004 expects. Each chunk starts with its parent sections (`14X-8-802 Heating systems > 14X-8-802.2 Residential occupancies > 14X-8-802.2.2 Heat to be provided`), so a short subsection still says what it's about. Sections over ~800 tokens are split into parts at paragraph breaks (`5-12-110#1` … `#5`). Repealed ("Reserved") sections are skipped.
- **Budget: about 500 tokens per chunk, within one page.** Chunks never cross a page, so every citation has an exact page number; consecutive chunks overlap by ~50 tokens. Each chunk starts with `2027 Budget Overview (proposed), page 150, Program and Budget Summaries by Department > Community Services`, built from the budget's own table of contents (printed page = PDF page − 1).
- **Budget tables:** paragraphs are kept as PyMuPDF text blocks. Inside the areas PyMuPDF detects as tables, rows are rebuilt from word positions (same height = same row; wide gap = new column), giving `Library Fund | 1,033 | 90,544,346 | 1,033 | 99,795,421`.

Result: **351 chunks**, about 116k tokens. 14X-8 has 28, 5-12 has 35, 5-16 has 6 and the budget has 282.

### Step by step

1. Dumped all four PDFs to text and read them; confirmed 14X-8.pdf contains 802.2.2 (heat) and 803 (cooling), and that the budget's columns say "2027 Proposed".
2. Wrote the chunkers against the real layouts, then fixed problems 3 and 4 after inspecting the output.
3. Stored the chunks with `--no-embed` and tested keyword search as `civic_reader`.

### Check it yourself

```bash
python -m ingest.load_docs --dry-run        # chunk counts per document, ~40 s
python -m ingest.load_docs --no-embed       # stores 351 chunks
pytest -q                                   # 36 tests pass
```

```sql
SELECT text FROM doc_chunks WHERE id = '14X-8-802.2.2';     -- the heat rule, 68°F / 66°F
SELECT id, ts_rank(tsv, q) FROM doc_chunks, websearch_to_tsquery('english', 'minimum heat temperature') q
WHERE tsv @@ q ORDER BY 2 DESC;                             -- 802.3.2 (workplaces), then 802.2.2
```

### Known limits (for Day 4 and Day 11)

- `websearch_to_tsquery` requires **every** word: "minimum heat temperature landlord" finds nothing, because the code says "owner". Day 4's keyword search should match any word and rank.
- The workplace heat rule (802.3.2) outranks the residential one (802.2.2) on keywords alone: a job for the reranker.
- Infographic pages ("Where the Money Goes") keep their amounts but can separate them from their labels. Empty table cells collapse, so a column can shift (`Corporate Fund | 5,000,000 | 0`).

### Concepts

- **Chunk:** one small piece of a document, stored with where it came from. Small enough to search precisely and to fit several into a prompt.
- **Chunking by section vs. fixed size:** sections follow the document's own structure, so a chunk is one complete rule. Fixed size works for anything, but can cut a rule in two. Day 10 compares both.
- **Overlap:** repeating the end of one chunk at the start of the next, so a fact on a boundary appears whole in at least one chunk.
- **Full-text search (`tsvector`):** Postgres breaks text into normalized words (**stemming**: "provided" → `provid`), stores them in a `tsvector` column with a **GIN index**, and matches queries against them. `ts_rank` scores matches. It's the keyword half of hybrid search.
- **Generated column:** `tsv` is computed by Postgres from other columns and kept up to date automatically.
- **Unicode normalization (NFKC):** rewrites look-alike characters into standard ones (`ﬀ` → `ff`). Useful, but it can change meaning, as with `º` → `o`.

---

## No-heat 311 question becomes a refusal test

**Goal:** stop the eval set and the API docs from assuming data we don't have. 311 has no heat complaint type (checked across all 105 types in the full download).

### What changed

| File | Change |
| --- | --- |
| `evals/questions.jsonl` | q001 ("How many no-heat complaints were filed in Ward 25 ... ?") is now `answerable: false`; the reference SQL and answer placeholders are cleared |
| `app/schemas.py` | The sample question in the API docs is now "How many heat violations were recorded last winter, and what does the city code require landlords to provide?" |

### Step by step

1. Kept q001's wording and route (`sql`): the router should still send it to the SQL side, which should then refuse because no 311 type covers heat.
2. Replaced the sample question with one the data can answer: a count from `building_violations` (heat violations, filtered on the old number 13-196-410) plus the rule from the Municipal Code (14X-8-802.2.2). It's a "both" question, like the plan's original example.

### Check it yourself

```bash
head -1 evals/questions.jsonl     # q001 ... "answerable": false
pytest -q
```

Run the API and open `http://localhost:8000/docs`: the `/query` example shows the new question.

### Concepts

- **Unanswerable eval question:** a question with no correct answer in the data, used to measure the **correct refusal rate**. A system that answers it with a number is guessing. A plausible question that the data can't answer is the best test, because a model is tempted to make up a number.

---

## Correction: the heat rule is 14X-8-802.2.2, not 14X-8-803

**Goal:** fix a wrong section number before it reaches the prompts and the eval set.

### What happened

Earlier entries (Day 1, the CLAUDE.md entry and the TABLES.md entry) say the current heat rule is **14X-8-803**. Checked against the downloaded chapter `data/docs/code/14X-8.pdf`, the minimum heat landlords must provide is in **14X-8-802.2.2**; **14X-8-803 is the cooling rule**. Those entries are left as written, since this log records what was done at the time; this entry corrects them. The old number 13-196-410 is still right as the *old* number, and the violations data still cites it.

### What changed

| File | Change |
| --- | --- |
| `CLAUDE.md` | Heat rule trap now says 14X-8-802.2.2, and that 14X-8-803 is cooling |
| `docs/SOURCES.md` | 14X-8 row and the "trap worth an eval question" note now cite 14X-8-802.2.2 |
| `docs/TABLES.md` | Heat violation trap: cite 14X-8-802.2.2 in answers (this file goes into the SQL agent's prompt) |
| `app/schemas.py` | The example citation in the API docs is now `Municipal Code 14X-8-802.2.2` |
| `evals/questions.jsonl` | New question q004: "Which code section sets the minimum heat landlords must provide?", answer 14X-8-802.2.2, route docs |

### Step by step

1. Searched the repo for every mention of 14X-8-80x and 13-196-410.
2. Fixed the files that describe the project today; kept the old build log entries unchanged.
3. Added q004 so the eval set catches this exact mistake: a model citing from memory is likely to say 14X-8-803 or 13-196-410; only retrieval from the real chapter gives 14X-8-802.2.2.

### Check it yourself

```bash
grep -rn "14X-8-803" CLAUDE.md docs/SOURCES.md docs/TABLES.md app/   # only "803 is cooling" notes remain
tail -1 evals/questions.jsonl                                        # q004
pytest -q
```

### Concepts

- **Subsection number:** in `14X-8-802.2.2`, `14X` is the title, `8` the chapter, `802` the section, and `.2.2` the subsection inside it. Citations should point to the most specific part that supports the claim.
- **Correcting a log instead of rewriting it:** a build log is a history. Adding a correction keeps the record honest about what was believed when, and still points readers to the right answer.

---

## CLAUDE.md: the full 2-week build plan

**Goal:** every Claude Code session knows what each day of the plan covers and which day is next, instead of having to ask.

### What changed

| File | Change |
| --- | --- |
| `CLAUDE.md` | The build plan section now lists all 14 days (from the plan PDF of 2026-11-17), the metric targets, and one open issue |

### Step by step

1. Copied each day's tasks from the plan in short form; Days 1 and 2 marked done, Day 3 (load the documents) marked next.
2. Added the eval targets, so later work (Day 8 onward) aims at the same numbers.
3. Checked the plan's example question against the data. "How many no-heat complaints were filed in Ward 25 last winter" assumes 311 has a heat complaint type. It doesn't: none of the 105 types in the full download (excluded ones included) mentions heat, temperature, boiler or furnace. Recorded as an open issue.

### Check it yourself

Open `CLAUDE.md` and read the "Build plan" section. In a new Claude Code session, ask "what's next?": it should say Day 3, load the documents.

### Concepts

- **Checking an example against the data:** a plan written before looking at the data can assume things the data doesn't have. Testing the headline example early is cheaper than finding out on demo day.

---

## Day 2: table reference for the SQL agent (docs/TABLES.md)

**Goal:** write down, from the real data, what each table and column means and how to query it correctly, so the SQL agent's prompt (Day 5) starts from facts instead of guesses.

### What changed

| File | Change |
| --- | --- |
| `docs/TABLES.md` | New: for each table, what one row is, the row count and date range, every column (type, meaning, real values, % missing), traps, and example queries that were run on the database |
| `docs/SOURCES.md` | Records the load date, row counts and the 311 exclusion |
| `CLAUDE.md` | Points to `TABLES.md`; adds the traps found today; Day 2 marked done |
| `app/sql_agent.py` | Docstring now points to `TABLES.md` instead of repeating a partial list of traps |

### Step by step

1. Queried every short-text column for its distinct values and counts (`SELECT col, count(*) ... GROUP BY col`), and the share of missing values for the columns that matter.
2. Listed all 103 311 request types with their short code, department and duplicate rate. The agent needs exact names, because an enum column rejects a value that isn't in its list.
3. Looked for traps and found new ones:
   - **Heat violations cite the old number.** The violations data says "(13-196-410)"; no row cites 14X-8-803. So the agent filters on the old number but cites the new one.
   - **An en dash in one permit type.** `PERMIT – EXPRESS PERMIT PROGRAM`, the biggest type (64% of permits), uses `–`; the others use `-`.
   - **No heat type in 311.** None of the 103 types mentions heat.
   - **Duplicate rates vary by type**, from 0% (abandoned vehicles) to 44% (open hydrants). Counting duplicates would distort comparisons.
   - **`violation_status_date` is missing for 79% of rows**, so it can't measure time to fix.
   - **12% of permits have no `permit_status`.**
4. Checked a column meaning instead of assuming it: `processing_time` equals issue date minus application date on 60,419 of 60,420 permits.
5. Ran every example query in `TABLES.md` as `civic_reader` and wrote its result next to it.

### Check it yourself

```bash
docker compose up -d db
```

Open `docs/TABLES.md`, copy any example query into the PostgreSQL extension (connected as `civic_reader`), and compare with the result written under it. For instance, pothole complaints in ward 25 in 2026 should return 721.

### Concepts

- **Schema description for Text-to-SQL:** an LLM writing SQL only knows what the prompt tells it. Column names alone aren't enough: it also needs real values (`'Completed'`, not `'Closed'`), what a row means, and the rules a careful analyst would follow (drop duplicates, half-open date ranges).
- **Grain:** what one row represents (one request, one violation, one permit). Getting it wrong leads to double counting, for example counting violations when the question is about inspections.
- **Half-open date range:** `>= start AND < end`. It includes everything on the last day without having to write `23:59:59`.
- **Median vs. average:** the median is the middle value, so a few extreme values don't drag it. `percentile_cont(0.5)` computes it in Postgres.
- **En dash vs. hyphen:** `–` and `-` look almost the same but are different characters, so `=` treats them as different strings.

---

## Table size check against Neon's free tier

**Goal:** know, with one command, whether the data fits Neon's free 0.5 GB before we move the database there.

### What changed

| File | What it does |
| --- | --- |
| `scripts/table_sizes.py` | New: rows, data size, index size and total for each table; the sum against a 400 MB target and Neon's 500 MB limit; exits with an error if over the target |

### Step by step

1. Set the target at **400 MB**, not 500, to leave about 100 MB for the document chunks and their embeddings (Day 3 onward).
2. Measured each table with Postgres's own size functions, indexes included, since Neon counts them too.
3. Results along the way:

| Load | 311 | Violations | Permits | Total |
| --- | --- | --- | --- | --- |
| Everything since 2025-01-01 | 951 MB | 36 MB | 26 MB | 1,013 MB |
| Without info-only calls and aircraft noise | 460 MB | 36 MB | 26 MB | 522 MB |
| Plus compact 311 columns (enums, smallint) | 295 MB | 36 MB | 25 MB | **356 MB** |

### Check it yourself

```bash
python scripts/table_sizes.py    # prints the table above for your database; "OK: fits the target"
```

### Concepts

- **Table size vs. index size:** `pg_table_size` is the rows themselves; `pg_indexes_size` is the indexes built on them; `pg_total_relation_size` is both. A single index on a 1.8M-row table can take 40 MB.
- **Exit code:** a number a program returns when it ends; 0 means success. Returning 1 when over budget lets a script or CI job stop automatically.

---

## Loader: full download since 2025-01-01, resumable, compact 311 table

**Goal:** load every row since 2025-01-01 for all three tables (about 4M rows) without the download falling over, and store 311 compactly enough to fit Neon's free 0.5 GB.

### What happened

The first full download failed three times, each in a new way:

1. **A timeout at 100k rows.** The loader only retried HTTP error codes, so one slow answer crashed it and lost everything fetched so far.
2. **Skipping rows got too slow.** By 1.8M rows, a 1,000-row request took over 5 minutes. Asking for "skip 1.8M rows, then give me 50k" (`$offset`) makes the portal walk past every skipped row.
3. **A response cut off mid-way** (`ChunkedEncodingError`), a network error the retry didn't cover.

Once complete, the 311 table took 951 MB in Postgres; info-only calls and aircraft noise complaints, 53% of the rows, were 2,036,231 of them.

### What changed

| File | Change |
| --- | --- |
| `ingest/load_tables.py` | Retries every network error (timeouts, dropped and cut-off responses) with growing waits; a real request error like a bad column name still stops at once |
| `ingest/load_tables.py` | **Keyset paging**: asks for "the next 50,000 rows after row id X" instead of `$offset` |
| `ingest/load_tables.py` | Saves each page to `data/.pages/` as it arrives; rerunning the same command resumes. The folder is deleted when the table is complete |
| `ingest/load_tables.py` | Writes to Postgres with **COPY** instead of `INSERT` |
| `ingest/load_tables.py` | Leaves 311 info-only calls and aircraft noise complaints out of Postgres (kept in the parquet file). `--no-exclude` loads them |
| `ingest/load_tables.py` | Compact 311 columns: `sr_type`, `sr_short_code`, `owner_department`, `status`, `origin` are **enums**; `ward` and `community_area` are `smallint` |
| `ingest/load_tables.py` | Indexes after loading: each table's date column, 311 `sr_short_code`, permits `ward` |
| `ingest/load_tables.py` | `--from-parquet` re-applies the column types, so files from older runs load correctly |
| `tests/test_load_tables.py` | 8 new tests: exclusions, missing values for COPY, retries, resuming from saved pages, integer wards |

### Step by step

1. Tested the portal directly: 1,000 rows at offset 0 took 13 s, at offset 1.8M it timed out after 5 minutes. With keyset paging, 50,000 rows at the same point took 10 s.
2. Switched to keyset paging and kept the 36 pages already downloaded (converted to the new page names, with the last row's id looked up from the portal).
3. Finished the download: 3,855,259 rows of 311, 90,738 violations, 60,420 permits.
4. Checked it: no `sr_number` appears twice, and the 3,851,773 rows of 311 created before the download day match the portal's own `count(*)` exactly, so no page was skipped or repeated.
5. Measured (see the next entry for the script): 1,013 MB with everything, 522 MB with the two 311 types excluded. Still over the limit.
6. Looked for the space: `sr_type` (27 bytes per row) and `owner_department` (26) repeat the same few values millions of times. Checked that every short code has exactly one type name; one code (DBES) has two departments, so a lookup table keyed by code would have lost data. Used enums instead, which keep every value.
7. Reloaded from parquet in 18 s: 311 went from 460 MB to 295 MB; all three tables are 356 MB.

### Check it yourself

```bash
docker compose up -d db
python -m ingest.load_tables --from-parquet     # loads saved files (no download), about 30 s
python scripts/table_sizes.py                   # 356 MB, OK
pytest -q                                       # 23 tests pass
```

In the PostgreSQL extension or `psql`, as `civic_reader`:

```sql
SELECT count(*) FROM service_requests_311 WHERE sr_type = 'Pothole in Street Complaint' AND NOT duplicate;
SELECT count(*) FROM service_requests_311 WHERE sr_type::text ILIKE '%rat%';   -- ILIKE needs ::text
```

### Concepts

- **Offset paging vs. keyset paging:** offset says "skip N rows", and the server still has to step past all N, so pages get slower as N grows. Keyset says "rows after id X" and jumps straight there using the order, so every page costs the same.
- **Resumable download:** saving each piece as it arrives means a failure costs one page, not the whole run. Writing to a `.tmp` file and then renaming it means a crash never leaves a half-written page behind.
- **COPY:** Postgres's bulk-load command. Rows go over as one stream instead of one `INSERT` statement per batch; much faster, and it avoids the 65,535 parameter limit per statement.
- **Enum type:** a column type with a fixed list of allowed values. Each row stores a 4-byte reference, not the text, but you still write `sr_type = 'Graffiti Removal Request'`. Two catches: `LIKE`/`ILIKE` need `sr_type::text`, and comparing with a value not in the list is an error rather than 0 rows.
- **smallint:** a 2-byte whole number (up to 32,767), enough for wards (1 to 50) and community areas (1 to 77). The default `double precision` takes 8 bytes and shows `25.0`.
- **Index:** a sorted lookup structure that makes filtering on a column fast, at the cost of disk space. The `ward` index on 311 took 39 MB, so it was dropped; a full scan of 1.8M rows is still quick.

---

## CLAUDE.md: project memory for Claude Code

**Goal:** every new Claude Code session starts out knowing what this project is, how the machine is set up, and the rules to follow, without being told again.

### What changed

| File | What it does |
| --- | --- |
| `CLAUDE.md` | New: project summary, environment (venv, Docker, `.env`, psycopg 3, Gemini free tier), working rules, data traps, and where we are in the build plan |
| `docs/BUILD_LOG.md` | This entry |

### Step by step

1. Wrote down what the service does: a router that sends questions to Text-to-SQL (311, violations, permits) and/or hybrid RAG (Municipal Code chapters 14X-8, 5-12, 5-16 and the 2027 proposed budget), with citations and refusals.
2. Recorded the environment details that are easy to get wrong: always `.venv/bin/python`, `find_dotenv(usecwd=True)`, psycopg 3 rather than psycopg2, and keeping Gemini calls cached and few.
3. Listed the working rules: a build log entry per commit, `pytest -q` before committing, test data and SQL changes on the real database, never commit `.env` or `data/`, ask before pushing.
4. Listed the data traps the SQL agent and answers must respect (311 duplicates, city-generated origins, no ward in violations, heat rule 14X-8-803, budget is proposed).
5. Noted the build plan status: Day 1 done, Day 2 is loading tables and writing table descriptions.

### Check it yourself

```bash
cat CLAUDE.md
pytest -q        # still passes; no code changed
```

Start a new Claude Code session in this folder and ask "what is this project?": it should answer from `CLAUDE.md`.

### Concepts

- **CLAUDE.md:** a Markdown file at the repo root that Claude Code reads automatically at the start of every session. It works like a briefing note: anything written there doesn't need repeating in each chat. Keep it short and current; update it when a rule or the plan changes.

---

## VS Code setup: interpreter, tasks, debugging

**Goal:** do all the work inside VS Code: run every command from a menu, debug with breakpoints, and run tests from the sidebar.

### What changed

| File | What it does |
| --- | --- |
| `.vscode/settings.json` | Uses `.venv` as the Python interpreter, activates it in every new terminal, loads `.env`, turns on pytest in the Testing sidebar |
| `.vscode/extensions.json` | Recommends Python, Pylance, Python Debugger, Container Tools (Docker) and PostgreSQL; VS Code offers to install them when you open the folder |
| `.vscode/tasks.json` | Named commands: create venv, start/stop/check DB, check columns, load tables (asks which table and start date), load saved files, run API, run tests |
| `.vscode/launch.json` | Debug configurations: the API, the column check, a small one-table load, and the current file |
| `.gitignore` | Shares these four files; other `.vscode/` files stay private |

### Step by step

1. Chose to commit the VS Code setup so it works the same on any machine that clones the repo.
2. Pointed the interpreter at `.venv/bin/python`, so imports resolve and the terminal auto-activates the venv.
3. Wrote one task per command used so far, so nothing needs to be remembered or retyped. "DB: check" starts the database first.
4. Added debug configurations that run modules (`-m ingest.load_tables`, `uvicorn`) exactly as the terminal does, with `.env` loaded.
5. Validated all four files as JSON.

### How to use it

- **Run a task:** `Cmd+Shift+P` → "Tasks: Run Task" → pick one.
- **Debug:** set a breakpoint (click left of a line number), then Run and Debug sidebar (`Cmd+Shift+D`) → pick a configuration → green arrow.
- **Tests:** the flask icon in the left sidebar; click ▶ next to any test.
- **Database:** the PostgreSQL extension can connect to `localhost:5432`, database `civic`, user `postgres`, to browse tables and run SQL.

### Concepts

- **Interpreter:** which Python VS Code uses. It must be the venv's, or imports like `pandas` show as missing.
- **Task:** a saved shell command with a name.
- **Launch configuration:** how to start a program under the debugger, so it pauses at breakpoints and you can inspect variables.

---

## Loader fixes: reliable column check, .env support, load saved files

**Goal:** fix three problems found on the first real run of the loader.

### What happened

Running `--check` against the live portal showed all 311 and permits columns exist, but flagged `violation_status_date` in violations as missing. That flag might have been false: the check looked at 5 sample rows, and **the API leaves a field out of a row when it's empty**. A column that's often blank can look like it doesn't exist. The run also showed that the loader ignored `.env`, and that without a database, downloaded files had no way into Postgres later except downloading again.

### What changed

| File | Change |
| --- | --- |
| `ingest/load_tables.py` | `--check` now reads the portal's official column list (`/api/views/<id>.json`) instead of sample rows |
| `ingest/load_tables.py` | Reads `.env` from the folder you run it in, so `DATABASE_URL` and `SODA_APP_TOKEN` work without `export` |
| `ingest/load_tables.py` | New `--from-parquet` flag: loads files already in `data/` into Postgres, no download |
| `ingest/load_tables.py` | Says "downloading to files only" when no database is configured, instead of staying silent |
| `scripts/check_db.py` | Also reads `.env` |
| `requirements.txt` | Lists `python-dotenv` explicitly (it was only installed indirectly) |
| `docs/SOURCES.md` | Columns marked as confirmed; noted that violations has **no ward column** |
| `tests/test_load_tables.py` | Test for reading the official column list |

### Step by step

1. Replaced the sample-row check with a metadata request. The dataset's metadata lists every column's `fieldName`, empty or not.
2. Added `load_dotenv(find_dotenv(usecwd=True))`. The `usecwd=True` part matters: by default `python-dotenv` searches for `.env` starting from the *script's* folder, not the folder you're in. Caught by testing from a different folder.
3. Added `--from-parquet`, which reads `data/<table>.parquet` and writes it to Postgres.
4. Tested against Postgres 16 + pgvector: a saved violations file loaded with only `.env` configured, then `check_db.py` passed.

### Check it yourself

```bash
python -m ingest.load_tables --check          # violation_status_date should now resolve correctly
python -m ingest.load_tables --from-parquet   # after Docker is running: loads what you already downloaded
pytest -q                                     # 15 tests pass
```

### Concepts

- **Metadata vs. data:** the column list describes the dataset; rows only show values that exist. To ask "what columns are there?", ask the metadata.
- **Sparse field:** a column that is empty for most rows. JSON APIs often omit it rather than send `null`.
- **`.env` file:** a local, untracked file of settings (`NAME=value` lines). `python-dotenv` copies them into environment variables when the script starts.
- **Missing ward in violations:** a schema gap the SQL agent must know about. "Violations in Ward 25" can't be a simple filter; it needs a join on location (a good harder eval question).

---

## Setup fixes: virtual environment and Docker prerequisites

**Goal:** make the quickstart work on a fresh Mac. The first real run failed in two places.

### What happened

1. `pip install` refused to run: **"externally-managed-environment"**. Homebrew's Python blocks installing packages globally (a rule called PEP 668), so a package for one project can't break Homebrew's own tools.
2. `docker` was not found: Docker wasn't installed yet.

### What changed

| File | Change |
| --- | --- |
| `README.md` | Quickstart now lists Python and Docker as prerequisites and creates a virtual environment before installing |
| `docs/BUILD_LOG.md` | This log (it missed the previous push, so it's added here) |

### Check it yourself

```bash
python3 -m venv .venv
source .venv/bin/activate      # prompt starts with (.venv)
pip install -r requirements.txt
docker --version
```

### Concepts

- **Virtual environment (venv):** a private folder (`.venv/`) with its own Python packages for this project only. Activate it in each new terminal with `source .venv/bin/activate`; `deactivate` leaves it. It's in `.gitignore` because each machine builds its own.
- **Docker Desktop:** the app that runs **containers** on a Mac. `docker compose up -d db` then starts our Postgres + pgvector container in the background (`-d` = detached).

---

## Day 1: three datasets, document sources, verified local database

**Goal:** know exactly which data the assistant will use, and have a working local database to put it in.

### What changed

| File | Change |
| --- | --- |
| `ingest/load_tables.py` | Rewritten to handle three datasets instead of one |
| `docs/SOURCES.md` | New: which tables and documents we use, where they come from, and their traps |
| `scripts/check_db.py` | New: a script that proves the database is set up correctly |
| `requirements.txt` | Database driver changed from `psycopg2-binary` to `psycopg[binary]` |
| `tests/test_load_tables.py` | New tests for the loader |
| `README.md` | Quickstart now includes the check steps |

### Step by step

1. **Picked the three tables** on the Chicago Data Portal and recorded their **dataset ids** (the 9-character code in each dataset's URL): 311 `v6vf-nfxy`, Building Violations `22u3-xenr`, Building Permits `ydr8-5enu`.
2. **Made the loader configurable.** Each dataset is now described by a small `Dataset` record: its id, the Postgres table name, which date column to filter on, which columns to keep, and which columns are dates, numbers or yes/no values. Adding a fourth table later means adding one record, not a new script.
3. **Added a `--check` mode.** The column lists for violations and permits are guesses (the portal's column list couldn't be read from the build machine). `--check` downloads 5 rows, compares the real column names with the configured ones, and prints what's missing. During a real download, missing columns are dropped automatically instead of crashing.
4. **Kept the paging rules from the 311 loader** for all three tables: 50,000 rows per request, moving `$offset` forward, and always sorting by `:id` so pages don't overlap or skip rows.
5. **Chose the documents** and wrote them into `docs/SOURCES.md`: Municipal Code chapters 14X-8 (heat), 5-12 (landlord–tenant) and 5-16 (heating cost disclosure), plus the 2027 proposed budget. They are downloaded by hand, not by script, to respect the code website.
6. **Recorded the data traps** we found while researching. Each one becomes an eval question later:
   - The heat rule is now section **14X-8-803**; many websites still cite the old number **13-196-410**.
   - The 2027 budget is **proposed**, not adopted; last year the City Council passed a different version.
   - 311 has **duplicate** reports; counts should usually exclude them.
7. **Wrote `scripts/check_db.py`**, which connects to the database and checks five things: Postgres answers, **pgvector** is installed, vector math works, the read-only user can read, and the read-only user *cannot* create tables.
8. **Ran everything against a real Postgres 16 + pgvector** on the build machine. This caught a bug: the newest **SQLAlchemy** (the Python library that talks to databases) now expects the `psycopg` (version 3) driver for `postgresql://` addresses. With the old `psycopg2` package, the first connection would fail. Fixed in `requirements.txt`.
9. **Loaded two sample 311 rows** and read them back as the read-only user, confirming that tables created by the loader are automatically readable by the SQL agent, and that dates, numbers and yes/no columns get the right types.

### Check it yourself

```bash
docker compose up -d db
python scripts/check_db.py            # five OK lines, then "Database ready."
python -m ingest.load_tables --check  # lists any wrong column names
pytest -q                             # 14 tests pass
```

### Concepts

- **Dataset id (Socrata 4x4):** the portal's name for a dataset, used in API URLs: `data.cityofchicago.org/resource/<id>.json`.
- **Database driver:** the low-level package that actually speaks Postgres' network protocol. SQLAlchemy sits on top of it.
- **Read-only role:** a database user that is only allowed to `SELECT`. Even if the LLM writes a harmful query, the database refuses it. This is a **guardrail enforced by the database, not by the prompt**.
- **Default privileges:** a Postgres rule saying "any table created in the future is readable by this user." That's why new tables from the loader work for the SQL agent without extra steps.

---

## Initial scaffold: FastAPI service, pgvector setup, 311 loader, eval harness, CI

**Goal:** an empty-but-working project skeleton, so each later day only fills in one piece.

### What changed

Everything is new. The folders follow the pipeline: `ingest/` gets data in, `app/` answers questions, `evals/` measures quality, `tests/` checks the code.

| File | What it does |
| --- | --- |
| `app/main.py` | The **FastAPI** app. `GET /health` says the service is alive; `POST /query` will answer questions (returns "not implemented" for now) and requires an **API key** in the `X-API-Key` header |
| `app/schemas.py` | **Pydantic** models: the exact shape of a request (`question`) and a response (`answer`, `route`, `citations`, `refused`, `latency_ms`, `cost_usd`) |
| `app/config.py` | Reads settings (database URL, keys, model names) from **environment variables** or a `.env` file |
| `app/sql_agent.py` | `is_safe_select()`: rejects anything that isn't a single `SELECT`. Notes on data traps for the prompt |
| `app/retrieval.py` | `reciprocal_rank_fusion()`: merges keyword and embedding search results |
| `app/router.py`, `app/answer.py` | Placeholders with the plan for Day 6 |
| `ingest/load_tables.py` | The 311 loader |
| `ingest/load_docs.py` | Placeholder for Day 3 |
| `db/init.sql` | Runs once when the database is created: turns on pgvector, creates the read-only `civic_reader` user, sets a 15-second query timeout |
| `docker-compose.yml` | Starts Postgres with pgvector (and later the API) with one command |
| `Dockerfile` | Recipe for packaging the API into a **container** for Cloud Run |
| `evals/questions.jsonl` | 3 starter eval questions, including one the data cannot answer |
| `evals/run_evals.py` | `recall_at_k()` and `reciprocal_rank()` metrics; the full harness comes on Day 9 |
| `tests/` | 12 tests: health check, API key required, input validation, SQL guardrail, RRF, metrics, eval file format |
| `.github/workflows/ci.yml` | **CI**: GitHub runs the tests on every push and pull request |
| `.env.example` | Template for secrets; the real `.env` is never committed |
| `.gitignore` | Keeps secrets, downloaded data and caches out of git |
| `README.md` | Project summary, quickstart, results table to fill |

### Step by step

1. Created the folder layout from the build plan.
2. Wrote the API first (`/health`, `/query` with key check) so there is something to deploy and test from day one.
3. Wrote the two pieces of logic that don't need an LLM, the SQL guardrail and RRF, and tested them.
4. Set up the database recipe (`docker-compose.yml` + `db/init.sql`) with the read-only user built in from the start.
5. Added CI so every future change is tested automatically.
6. Ran the tests locally (12 passed) before committing.
7. When pushing, GitHub already had a `LICENSE` commit (MIT, created with the repo), so the scaffold was **rebased** on top of it: `git pull --rebase origin main`, then `git push`.

### Check it yourself

```bash
pip install -r requirements.txt
pytest -q
uvicorn app.main:app --reload    # open http://localhost:8000/docs
```

### Concepts

- **Endpoint:** one URL of the API that does one thing.
- **HTTP status codes used here:** 200 OK, 401 missing/wrong API key, 422 invalid input, 501 not built yet.
- **Rebase:** replaying your commits on top of someone else's, so history stays a straight line.
- **CI (continuous integration):** automatic checks on every change; a red X on GitHub means something broke.
