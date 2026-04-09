# Architecture & Design Decisions

## Third Way Health — Call Transcript QA & Self-Improvement System

---

## Table of Contents

1. [System Overview](#1-system-overview)
2. [Layer Architecture](#2-layer-architecture)
3. [File Structure](#3-file-structure)
4. [Design Principles](#4-design-principles)
5. [Component Deep-Dives](#5-component-deep-dives)
   - [Config](#51-config)
   - [Domain Models](#52-domain-models)
   - [LLM Layer](#53-llm-layer)
   - [Repositories](#54-repositories)
   - [Services](#55-services)
   - [Dashboard](#56-dashboard)
6. [Data Flow](#6-data-flow)
7. [Performance Decisions](#7-performance-decisions)
8. [Testing Strategy](#8-testing-strategy)
9. [Trade-offs & What We'd Do Differently at Scale](#9-trade-offs--what-wed-do-differently-at-scale)

---

## 1. System Overview

The system has three components that build on each other:

| Component | Responsibility |
|---|---|
| **QA Evaluation Engine** | Accepts a call transcript, evaluates it against a 5-dimension rubric via Claude, returns a structured `QAEvaluation` |
| **Self-Improvement Loop** | Aggregates per-rep evaluation history, identifies recurring weaknesses, generates personalised coaching via Claude |
| **Admin Dashboard** | Streamlit web UI — lists all evaluations, drills into individual calls, shows rep-level trends, generates coaching on demand |

```
seed_transcripts.json
        │
        ▼
 TranscriptRepository ──► QAEvaluationService ──► EvaluationRepository (SQLite)
                                │                          │
                    LLMClient (Anthropic)          CoachingService
                                │                          │
                          Structured output         CoachingRepository
                         (tool use → Pydantic)             │
                                                    Streamlit Dashboard
```

---

## 2. Layer Architecture

The codebase is organised into five dependency layers. **Each layer may only import from layers below it** — never upward.

```
┌──────────────────────────────────────────┐
│              Dashboard                   │  ← Presentation
│  (app.py, state.py, pages/)              │
├──────────────────────────────────────────┤
│              Services                    │  ← Application / Use Cases
│  (qa_engine, coaching_service,           │
│   data_generator)                        │
├──────────────────────────────────────────┤
│    Repositories       LLM Layer          │  ← Infrastructure
│  (evaluation_repo,    (client.py,        │
│   transcript_repo,     prompts/)         │
│   coaching_repo)                         │
├──────────────────────────────────────────┤
│           Utils              DB          │  ← Support
│  (scoring, formatter, logger) (setup.py) │
├──────────────────────────────────────────┤
│     Models          Config               │  ← Domain / Foundation
│  (transcript,       (config.py)          │
│   evaluation,                            │
│   coaching)                              │
└──────────────────────────────────────────┘
```

| Layer | May import from | Must NOT import from |
|---|---|---|
| `models/` | stdlib, pydantic | everything above |
| `config.py` | stdlib, dotenv | everything above |
| `utils/` | models, config | services, repos, llm, dashboard |
| `db/` | config, utils | services, llm, dashboard |
| `llm/` | models, utils, config | services, repos, dashboard |
| `repositories/` | models, db, config | services, llm, dashboard |
| `services/` | models, utils, llm, repos | dashboard |
| `dashboard/` | everything above | — (top layer) |

This means:
- You can change the LLM provider by only touching `llm/client.py`.
- You can swap SQLite for Postgres by replacing the repository implementations.
- Neither change touches services, models, or the dashboard.

---

## 3. File Structure

```
src/
├── config.py                        # Single source of truth for all constants
│
├── models/                          # Domain — pure Pydantic, zero business logic
│   ├── transcript.py                # Utterance, CallTranscript, GroundTruthQA
│   ├── evaluation.py                # DimensionScore, QAEvaluation
│   └── coaching.py                  # RepPerformance, CoachingSummary
│
├── utils/                           # Pure functions — no side effects
│   ├── scoring.py                   # calculate_weighted_score, score_label, score_color
│   ├── transcript_formatter.py      # format_transcript_for_prompt
│   └── logger.py                    # get_logger()
│
├── db/
│   └── setup.py                     # init_db() — table creation, idempotent
│
├── repositories/                    # Data access
│   ├── base.py                      # Abstract BaseRepository[T]
│   ├── evaluation_repository.py     # SQLite — QAEvaluation persistence
│   ├── transcript_repository.py     # JSON file — CallTranscript cache
│   └── coaching_repository.py       # SQLite — CoachingSummary persistence
│
├── llm/
│   ├── client.py                    # LLMClient — single Anthropic entry point
│   └── prompts/
│       ├── qa_prompt.py             # build_qa_system_prompt, build_qa_user_prompt
│       ├── coaching_prompt.py       # build_coaching_system_prompt, build_coaching_user_prompt
│       └── generation_prompt.py    # build_generation_system_prompt, build_generation_user_prompt
│
├── services/                        # Business logic / use cases
│   ├── qa_engine.py                 # QAEvaluationService
│   ├── coaching_service.py          # CoachingService
│   └── data_generator.py            # SyntheticDataService
│
└── dashboard/
    ├── state.py                     # @st.cache_resource service singletons
    ├── app.py                       # Entry point, lazy page dispatch
    └── pages/
        ├── evaluations_list.py      # Paginated table, auto-evaluate on first load
        ├── evaluation_detail.py     # Per-call drilldown, GT vs AI comparison
        ├── rep_summary.py           # Rep trends and dimension averages
        └── coaching_panel.py        # Coaching generation with @st.fragment

tests/
├── conftest.py                      # Shared fixtures and make_evaluation factory
├── test_config.py
├── models/                          # model validation and field constraint tests
├── utils/                           # scoring maths, formatter output tests
├── db/                              # table creation, idempotency
├── repositories/                    # full CRUD round-trips with real in-memory SQLite
├── llm/                             # client retry, tool-use extraction, prompt content
└── services/                        # service logic with mocked LLM
```

---

## 4. Design Principles

### SOLID

| Principle | How it's applied |
|---|---|
| **S** Single Responsibility | `QAEvaluationService` only evaluates. `CoachingService` only coaches. `LLMClient` only talks to Anthropic. Repositories only persist. |
| **O** Open/Closed | New call types are added in `config.CALL_TYPE_PROTOCOLS` — no service code changes. New storage backends implement `BaseRepository` without touching existing code. |
| **L** Liskov Substitution | `EvaluationRepository`, `CoachingRepository`, and `TranscriptRepository` all honour the `BaseRepository` contract — any can be swapped via the same interface. |
| **I** Interface Segregation | `BaseRepository[T]` exposes only `save`, `get_by_id`, and `list_all`. Concrete repos add extra methods (e.g. `list_by_rep`) only where needed. |
| **D** Dependency Inversion | Services receive repositories via constructor injection. They depend on the abstract `BaseRepository`, not on SQLite. |

### KISS

- **SQLite over Postgres** — no server to spin up; `sqlite_utils` handles everything needed for a prototype.
- **Streamlit over React** — functional dashboard in ~400 lines, zero build tooling.
- **No ORM** — `sqlite_utils` table access is explicit and readable without Alembic migrations.
- **No async** — synchronous code throughout; ThreadPoolExecutor only for the parallel LLM batch path.

### DRY

| What could be duplicated | Where it lives instead |
|---|---|
| Rubric weights and descriptions | `config.RUBRIC` — imported wherever needed |
| Weighted score formula | `utils/scoring.calculate_weighted_score` |
| Protocol steps per call type | `config.CALL_TYPE_PROTOCOLS` — fed into both QA prompts and generation prompts |
| Anthropic SDK import | Only in `llm/client.py` — never imported directly in services or pages |
| Service instantiation | `dashboard/state.py` — all `@st.cache_resource` getters in one place |

---

## 5. Component Deep-Dives

### 5.1 Config

`src/config.py` is the only file that knows about weights, model names, paths, and protocols. Every other module reads from it.

**Decision: `@dataclass(frozen=True)` for `RubricDimension`**

A frozen dataclass is immutable after construction, making it safe to use as a module-level constant. It communicates clearly that `display_name`, `description`, and `weight` are not meant to change at runtime.

```python
@dataclass(frozen=True)
class RubricDimension:
    display_name: str
    description: str
    weight: float

RUBRIC: dict[str, RubricDimension] = {
    "greeting_identity_verification": RubricDimension(weight=0.15, ...),
    ...
}
```

**Decision: weights verified by a test, not by runtime assertion**

`tests/test_config.py` asserts `sum(weights) == 1.0`. This is caught in CI rather than raising at import time, which would be surprising for a config file.

---

### 5.2 Domain Models

All models are pure Pydantic v2 `BaseModel` subclasses. They have no methods that call external systems — only helper methods that operate on their own data (e.g. `QAEvaluation.scores_dict()`, `QAEvaluation.get_dimension()`).

**Decision: separate `GroundTruthQA` from `QAEvaluation`**

`GroundTruthQA` lives on `CallTranscript` (it comes from the source data). `QAEvaluation` is produced by the system. Keeping them in separate models makes the source of each score unambiguous and prevents accidental overwrites.

**Decision: `Literal["rep", "patient"]` for `Utterance.speaker`**

Pydantic validates the literal at parse time. This prevents silent bugs where a generated transcript has an unexpected speaker role (e.g. `"admin"`, `"system"`). The `SyntheticDataService._generate_one` method has a fallback that defaults unknown speakers to `"rep"`.

---

### 5.3 LLM Layer

#### `LLMClient`

All Claude calls in the codebase go through a single `LLMClient` instance. No module imports `anthropic` directly except `llm/client.py`.

**Decision: structured output via tool use, not JSON parsing**

Claude's tool use forces the model to populate a specific schema, rather than asking it to "return valid JSON" and then parsing a string. Tool use with `tool_choice: {type: "tool", name: "respond"}` gives three guarantees:
1. The response is always in `block.input` — no JSON extraction needed.
2. Schema validation happens at the API level before we even see the response.
3. Pydantic's `model_validate(block.input)` then validates field types and constraints.

```python
tool_def = {
    "name": "respond",
    "description": "Submit your structured response using this tool.",
    "input_schema": response_model.model_json_schema(),
}
response = client.messages.create(..., tools=[tool_def],
    tool_choice={"type": "tool", "name": "respond"})
```

**Decision: tenacity retry with exponential backoff**

Network calls to the Anthropic API can fail transiently (rate limits, timeouts). Tenacity retries up to 3 times with exponential backoff (2s → 4s → 8s) and re-raises after the third attempt. This is applied to both `complete()` and `complete_structured()` at the decorator level — service code never needs to handle retries.

#### Prompt Templates

All prompt text lives in `llm/prompts/`, separated from business logic. Each builder is a pure function: same inputs → same output, no side effects, no imports from services.

**Decision: per-call-type protocol injected into prompts**

The QA evaluation prompt includes the expected protocol steps for the transcript's call type. This means the model doesn't need to infer what "good" looks like for a `clinical_triage` call vs a `billing_inquiry` — it's told explicitly. This is especially important for safety-critical calls where escalation protocol violations should be scored harshly.

---

### 5.4 Repositories

`BaseRepository[T]` is an abstract generic class with three required methods: `save`, `get_by_id`, `list_all`. Concrete implementations add domain-specific queries (e.g. `list_by_rep`, `list_rep_ids`).

**Decision: repository pattern over direct DB access in services**

Services are unaware of SQLite. They call `repo.save(evaluation)` and `repo.list_by_rep(rep_id)`. This means:
- Unit tests inject an in-memory SQLite repo — no mocking of DB calls.
- Swapping to a real database requires only a new repository class.

**Decision: `check_same_thread=False` on the SQLite connection**

Streamlit serves page renders from multiple OS threads. `@st.cache_resource` stores a single `sqlite_utils.Database` object whose underlying `sqlite3.Connection` is thread-affine by default. Passing `check_same_thread=False` to `sqlite3.connect()` opts into cross-thread sharing, which is safe because all writes go through sequential service calls (no concurrent writers).

**Decision: `upsert` for evaluations, `insert` for coaching summaries**

Evaluations are keyed by `call_id` (unique per call). Re-evaluating the same call should overwrite, not duplicate — hence `upsert`. Coaching summaries are historical records — multiple sessions for the same rep are valuable — hence `insert` with auto-increment `id`.

**Decision: `TranscriptRepository` is in-memory with JSON-file backing**

Transcripts are read-heavy and relatively small. Loading them all into a dict at startup gives O(1) access by `call_id`. Generated synthetic transcripts are written to a separate JSON file rather than modifying the seed, preserving the original data.

---

### 5.5 Services

#### `QAEvaluationService`

**Decision: idempotent `evaluate()` — cache-before-call pattern**

Before hitting the LLM, `evaluate()` checks the repository for an existing evaluation. If found, it returns the cached result. This means re-running the dashboard on existing seed data is instant and doesn't burn API credits.

**Decision: parallel `evaluate_batch()` with sequential DB writes**

The updated `evaluate_batch()` uses `ThreadPoolExecutor` to run LLM calls concurrently (pure I/O — safe to parallelise), then writes results to SQLite sequentially in the calling thread. This prevents SQLite write-lock contention while still getting the throughput benefit of parallel network calls.

```python
with ThreadPoolExecutor(max_workers=min(5, len(to_evaluate))) as pool:
    futures = {pool.submit(self._build_evaluation, t): t for t in to_evaluate}
    for future in as_completed(futures):
        evaluation = future.result()
        self._repo.save(evaluation)   # sequential — in calling thread
```

**Decision: internal `_LLMEvaluationResponse` schema**

The LLM response model is a private class (`_LLMEvaluationResponse`) inside `qa_engine.py`. It only exists to receive data from Claude — it's never a return type of any public method. Services expose clean domain types (`QAEvaluation`) to the rest of the system.

#### `CoachingService`

**Decision: trend computed by comparing halves, not by timestamp diff**

Evaluations are already stored newest-first. Splitting the list in half gives a simple "recent vs older" comparison without needing to parse timestamps or set arbitrary time windows. This is robust enough for a prototype and easy to reason about.

```python
half = len(evals) // 2
recent_avg = mean(evals[:half])   # newest half
older_avg  = mean(evals[half:])   # oldest half
# diff > 0.2 → improving, < -0.2 → declining, else stable
```

#### `SyntheticDataService`

**Decision: quality-weighted random sampling**

Quality levels are not uniformly distributed: `excellent=20%`, `good=30%`, `average=25%`, `poor=15%`, `critical_failure=10%`. This mirrors a realistic call center distribution and ensures the dataset has variety for meaningful coaching without an unrealistic number of perfect calls.

---

### 5.6 Dashboard

#### `state.py` — Singleton service factory

All services are constructed once per app process via `@st.cache_resource`. Pages import getter functions from `state.py` rather than accepting services as function arguments. This avoids circular imports between `app.py` and pages, and ensures every page uses the same instances.

```python
@st.cache_resource
def get_qa_service() -> QAEvaluationService:
    return QAEvaluationService(llm=get_llm(), repo=get_eval_repo())
```

#### `app.py` — Lazy page dispatch

Pages are imported inside conditional branches, not at the top of the file. Python caches module imports, so the first navigation to a page pays the import cost; subsequent navigations are instant. This also means a syntax error in an unused page doesn't crash the entire app on startup.

```python
if module_name == "evaluations_list":
    from src.dashboard.pages.evaluations_list import render  # imported on demand
render()
```

#### Performance techniques

| Technique | Where | What it does |
|---|---|---|
| `@st.cache_resource` | `state.py` | Services and DB connections created once per process; not per user, not per render |
| `@st.cache_data(ttl=300)` | Every `_fetch_*` function in pages | Data reads are memoised for 5 minutes; all sessions in the same process share the cache |
| `@st.fragment` | `coaching_panel._coaching_generator` | Clicking "Generate" only re-runs that function, not the entire page |
| Hashable-only args to `@st.cache_data` chart builders | `_build_radar`, `_build_trend_chart` | Pydantic models and dicts are not hashable; functions take `tuple[tuple[str,int],...]` so Streamlit can key the cache correctly |
| `st.expander` (collapsed by default) | Evidence quotes, transcript, coaching history | Content inside a collapsed expander is not rendered by Streamlit's diffing engine until opened — equivalent to lazy DOM mounting |
| Pagination (`PAGE_SIZE = 10`) | `evaluations_list` | Only 10 rows are rendered per render cycle; the rest are not touched by Streamlit |
| Auto-evaluate on first load | `evaluations_list.render()` | If the DB is empty the page runs evaluation automatically; no manual action required |
| `st.session_state.nav_page` | `evaluations_list` → `evaluation_detail` | Clicking "View" sets both `selected_call_id` and `nav_page` then calls `st.rerun()` — navigation happens in a single rerun without a second click |

---

## 6. Data Flow

### Evaluating seed transcripts (happy path)

```
1.  Dashboard renders evaluations_list
2.  _fetch_evaluations() hits @st.cache_data — cache miss on first run
3.  EvaluationRepository.list_all() → empty list
4.  Auto-evaluate triggers: QAEvaluationService.evaluate_batch(seed_transcripts)
5.    For each transcript:
6.      EvaluationRepository.get_by_id() → None (cache miss)
7.      build_qa_user_prompt(transcript)  ← CALL_TYPE_PROTOCOLS injected here
8.      LLMClient.complete_structured()   ← tool-use call to Claude
9.        Claude returns _LLMEvaluationResponse via "respond" tool
10.     calculate_weighted_score(scores)  ← utils/scoring.py
11.     QAEvaluation constructed
12.     EvaluationRepository.save(evaluation) → SQLite upsert
13. st.cache_data.clear() + st.rerun()
14. _fetch_evaluations() re-runs → returns 5 evaluations from SQLite
15. Table renders with AI Score, GT Score, Δ columns
```

### GT vs AI comparison (evaluation_detail page)

```
1.  User clicks "View" → session_state.selected_call_id set, nav_page = "Evaluation Detail"
2.  st.rerun() → app.py dispatches to evaluation_detail.render()
3.  _fetch_evaluation(call_id) → QAEvaluation from SQLite (cached)
4.  _fetch_transcript(call_id) → CallTranscript from JSON repo (cached)
5.  transcript.ground_truth_qa.dimension_scores extracted
6.  Per-dimension delta computed: ai_score - gt_score for each rubric dimension
7.  alignment_pct = (dims where |delta| <= 1) / 5 × 100
8.  Comparison table rendered (dimension · human · AI · Δ badge · agreement label)
9.  _build_radar(ai_scores=tuple(...), gt_scores=tuple(...)) → Plotly figure (cached)
10. Evidence/suggestion expanders rendered collapsed (lazy)
11. Full transcript expander rendered collapsed (lazy)
```

### Coaching generation

```
1.  User selects rep and clicks "Generate Personalised Coaching"
2.  @st.fragment re-runs only the _coaching_generator section
3.  CoachingService.get_rep_performance(rep_id)
4.    EvaluationRepository.list_by_rep(rep_id) → list of QAEvaluation
5.    Per-dimension averages computed
6.    Weakest/strongest dimensions identified by sorting avg_dimension_scores
7.    Trend computed: recent-half avg vs older-half avg
8.  build_coaching_user_prompt(performance, call_summaries) constructed
9.  LLMClient.complete_structured() → _LLMCoachingContent via tool use
10. CoachingSummary constructed with rep_id + generated_at added by the service
11. CoachingRepository.save(summary) → SQLite insert
12. _fetch_coaching_history.clear() → cache busted so history table updates
13. _display_coaching_summary(summary) renders inline
```

---

## 7. Performance Decisions

### Why not async?

The LLM calls are network I/O and could benefit from `asyncio`. We chose `ThreadPoolExecutor` for the batch path because:
1. `streamlit` is synchronous — mixing `asyncio` event loops requires `asyncio.run()` gymnastics that add complexity without benefit at this scale.
2. `sqlite_utils` is synchronous — async wrappers would be pure overhead.
3. 5 seed transcripts complete fast enough without async. For hundreds of transcripts, a task queue (Celery, RQ) would be the right tool.

### Why `@st.cache_data` and not `functools.lru_cache`?

`functools.lru_cache` caches per Python process and does not respect Streamlit's lifecycle (e.g. it can't be cleared on demand with `.clear()`). `@st.cache_data` integrates with Streamlit's session and cache management, supports TTL, and can be cleared imperatively after a write operation.

### Why return `list[dict]` from cached fetch functions?

`@st.cache_data` serialises its return value with pickle and stores it in a shared in-process cache. Pydantic models are picklable, but returning plain dicts is more explicit and makes the cache boundary visible: data crosses the boundary as serialisable dicts, and pages reconstruct models on the other side.

---

## 8. Testing Strategy

**170 tests, 0 failures. No real API calls.**

| Layer | Strategy | Why |
|---|---|---|
| `models` | Pydantic validation boundary tests | Confirms field constraints (score 1–5, speaker literal) are enforced |
| `utils` | Pure function assertions with known inputs/outputs | Deterministic — no mocking needed |
| `config` | Integrity checks (weights sum to 1.0, all call types present) | Catches configuration drift before it reaches the LLM |
| `db` | Real SQLite via `tmp_path` fixture | Tests actual table creation; not a mock that could diverge from SQLite behaviour |
| `repositories` | Real SQLite via `tmp_path` fixture | Full CRUD round-trips; verifies ordering, filtering, and upsert semantics |
| `llm/client` | Anthropic SDK mocked with `unittest.mock` | Verifies retry count, tool_choice args, ValueError on missing tool response |
| `llm/prompts` | String content assertions | Prompts are pure functions — assert key content is present (rep_id, protocol steps, escalation text) |
| `services` | Mocked `LLMClient`, real SQLite repos | Mocking only the I/O boundary; all aggregation maths and repo writes use real implementations |

**Key fixture decisions:**

- `make_evaluation` factory in `conftest.py` — eliminates boilerplate across 3 service test files and keeps test data explicit.
- `tmp_path`-scoped SQLite for all repo and service tests — tests are fully isolated; no shared state between tests.
- `mock_llm` is an unconfigured `MagicMock` — each test configures `.complete_structured.return_value` individually to document exactly what the LLM would return in that scenario.

---

## 9. Trade-offs & What We'd Do Differently at Scale

| Decision | Chosen for prototype | Would change at scale |
|---|---|---|
| **SQLite** | Zero config, single file | PostgreSQL or DynamoDB; connection pooling; migrations via Alembic |
| **In-memory transcript cache** | O(1) reads, simple | Database-backed with pagination; transcripts too large for memory |
| **Synchronous LLM calls** | Simple, readable | Async with `httpx` + `asyncio`, or a task queue (Celery/RQ) for batch jobs |
| **Streamlit dashboard** | Fast to build, functional | React + FastAPI for richer interactivity, real-time updates via WebSocket |
| **`check_same_thread=False`** | Works for single-process Streamlit | Multiple Gunicorn workers would need connection pooling per worker |
| **Prompt templates as Python strings** | Easy to iterate on | Versioned prompt files in a prompt management system; A/B testing framework |
| **No authentication** | Not needed for prototype | OAuth / RBAC — QA managers should only see their reps' data |
| **Private `_LLM*` response models** | Keeps internals hidden | Expose in a `schemas/` module for documentation and cross-service reuse |
| **Trend as half-split comparison** | Simple, no time dependency | Rolling 7-day or 30-day window average with explicit timestamp range |
| **Synthetic data generated on demand** | Sufficient for demonstration | Pre-generated and version-controlled dataset; deterministic seed for reproducibility |
