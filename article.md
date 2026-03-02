# Concept Tagging: Giving AI Coding Agents a Map of Your Codebase

**Abstract.** AI coding agents waste 30–70% of their tool-call budget navigating unfamiliar codebases — grepping, globbing, reading wrong files, backtracking. We built *concept-index*, a system that pre-generates a structured semantic map of a codebase and embeds navigational tags directly in source file headers. Over three experiments on InvenTree (a 300K-line Django/React application), we iterated from a simple JSON index to a production system combining a top-down concept map with in-file `@concept`/`@related` annotations. Each design iteration measurably improved performance: the JSON-only index cut navigation effort by 57%, and adding source file tags pushed that to 72%. On code generation tasks, the full system halved exploration effort (49% fewer tool calls, p=0.008) — but code quality remained statistically unchanged (p=0.698). We present the complete development journey, detailed agent transcripts showing the behavioral differences, and argue that navigation and architectural reasoning are independent bottlenecks.

---

## 1. Introduction

When you point an AI coding agent at a 300K-line repository and ask it to fix a bug, the first thing it does is search. It runs `Glob **/*permission*`, reads a promising file, realizes it's the wrong one, tries `Grep "class Permission"`, reads another file, backtracks again. For a task that takes a human developer 30 seconds of navigation (because they know the codebase), the agent spends 15–35 tool calls just *finding the right files*.

This is expensive. Each tool call costs tokens, adds latency, and risks sending the agent down an unproductive path. And the problem scales with codebase size — a 300K-line repo with 1,500 files has far more hiding places than the agent can efficiently search.

We asked: **what if we gave the agent the same mental model a senior developer carries?** A map that says "permissions live in `users/permissions.py` and `InvenTree/permissions.py`, and they're related to the authentication and role-management concepts."

This paper describes concept-index, a system we built to answer that question, and three experiments that measure whether it works. The story is also one of iterative development — our first attempt failed, our second partially worked, and our third produced the system we now use in production.

---

## 2. The Problem: Agent Navigation in Large Codebases

To make the navigation overhead concrete, here is the actual tool-call sequence from an agent (Claude Sonnet 4.6) asked to "find all files that define or enforce permission and access-control rules" in the InvenTree codebase:

```
 1. [ 8.3s] Task    → spawn Explore subagent
 2. [ 9.3s] Glob    → **/*permission*
 3. [ 9.4s] Glob    → **/*access*
 4. [ 9.7s] Glob    → **/*auth*
 5. [ 9.7s] Glob    → **/*role*
 6. [ 9.9s] Glob    → **/*acl*
 7. [10.0s] Glob    → **/*policy*
 8. [10.2s] Glob    → **/*guard*              ← 7 speculative globs
 9. [12.6s] Grep    → "permission|access_control|authorize|ACL"
10. [13.1s] Grep    → "@.*permission|@.*access"
11. [13.5s] Grep    → "class.*Permission|class.*Access"
12. [15.3s] Grep    → "def check_permission|def has_permission"
13. [15.8s] Grep    → "permission_required|permission_classes"
14. [16.2s] Grep    → "ruleset|rule|policy"   ← 6 grep patterns
15. [18.4s] Read    → InvenTree/permissions.py ← first target found!
16. [18.6s] Read    → users/permissions.py     ← second target found!
17. [18.9s] Read    → users/ruleset.py
18. [20.7s] Grep    → "middleware|auth|login|token"
19. [21.3s] Read    → InvenTree/middleware.py
20. [21.6s] Read    → users/models.py
    ... 14 more tool calls exploring auth, SSO, frontend...
```

**34 tool calls, 72 seconds, $0.17.** The agent finds the target files at steps 15–16 but doesn't know when to stop. It keeps exploring auth overrides, OAuth scopes, SSO configuration, frontend permission tests — because without a map, it can't tell what's relevant and what's tangential.

This is the navigation problem. The agent's search strategy is fundamentally speculative: cast a wide net (7 filename globs, 6 content greps), read everything that matches, hope you've covered enough. It works — 100% success rate — but it's slow and wasteful.

---

## 3. The Concept Index System

### 3.1 Two Components

The concept index has two components, and the distinction between them matters:

**Component 1: A JSON index file** (`.concept-index.json`) at the repo root — a lookup table mapping domain concepts to files:

```json
{
  "version": 2,
  "concepts": {
    "user-auth": {
      "description": "User authentication, permissions, roles, and access control",
      "files": [
        {"path": "src/backend/InvenTree/users/permissions.py", "role": "permissions"},
        {"path": "src/backend/InvenTree/users/ruleset.py", "role": "role-definitions"},
        {"path": "src/backend/InvenTree/InvenTree/permissions.py", "role": "base-permissions"}
      ],
      "related": ["api-framework", "plugin-system"]
    }
  },
  "file_index": {
    "src/backend/InvenTree/users/permissions.py": ["user-auth"]
  }
}
```

**Component 2: Source file tags** — `@concept`, `@related`, and `@docs` annotations injected into source file headers:

```python
# @concept: user-auth
# @related: api-framework, plugin-system
# @docs: docs/docs/settings/permissions.md

"""Custom permission classes for InvenTree API."""
```

The JSON index gives the agent a top-level map: "to find permission code, look at user-auth." The source file tags give it *breadcrumbs*: every file the agent reads tells it what concept it belongs to and what related concepts exist nearby. This creates a navigable graph throughout the codebase.

### 3.2 Why Tags Matter (Not Just Documentation)

A JSON index alone is documentation — it's a reference the agent *might* consult. The agent has to know to read it, remember its contents, and look up concepts as needed. This is exactly what happened in our first experiments: agents with JSON-only indexes sometimes forgot to check the index, or checked it but then fell back to speculative search anyway.

Source file tags change the dynamic. The agent doesn't need to actively consult anything — it encounters concept metadata *passively* as it reads code. When it opens `stock/models.py` and sees `# @related: part-catalog, purchasing, notifications`, it immediately knows three other concepts to explore. This turns navigation from an active search problem into a passive graph traversal.

### 3.3 Three Building Strategies

We experimented with three strategies for constructing the index. All use an LLM agent (Claude Sonnet 4.6) with access to file-reading tools:

**Top-Down** — Start from the README and directory structure. Identify 10–20 domain concepts. Drill into each to find key files. Write `.concept-index.json`. *Does not modify source files.*

**Bottom-Up** — Find all source files. Read them to extract classes, functions, and relationships. Cluster related files into concepts. Write `.concept-index.json`. *Does not modify source files.*

**Concept Index v2** — Top-down strategy to build the JSON index, then a second pass that injects `@concept`/`@related`/`@docs` tags into source file headers. *Modifies source files.* This is the production system.

The critical difference: top-down and bottom-up produce **only a JSON file**. Concept Index v2 produces **JSON + embedded tags**. As we'll show, this difference has a measurable impact.

---

## 4. Target Codebase: InvenTree

All experiments use [InvenTree](https://github.com/inventree/InvenTree), an open-source inventory management system pinned at a specific commit for reproducibility.

| Property | Value |
|----------|-------|
| Languages | Python (Django) backend, TypeScript (React) frontend |
| Total lines | ~300,000 |
| Source files | ~1,500 |
| Backend apps | 12+ Django apps: `part`, `stock`, `build`, `order`, `common`, `users`, `plugin`, `report`, ... |
| Frontend | 200+ React components |
| API endpoints | 100+ REST endpoints |
| Architecture | Models → Serializers → Filters → API Views (layered Django pattern) |

InvenTree was chosen because it has the structural complexity of a real production application:

- **Cross-cutting concerns.** Notifications span `common/notifications.py`, `part/tasks.py`, and signal handlers in multiple apps. Permissions live in both `InvenTree/permissions.py` and `users/permissions.py`.
- **Layered architecture.** A feature like "filter parts by stock level" touches `part/models.py` (field definition), `part/filters.py` (filter logic), `part/serializers.py` (API response), and `part/api.py` (queryset annotation).
- **Scale.** Key files like `part/models.py` are 6,000+ lines. The agent can't just "read the file" — it has to search within files too.

---

## 5. Experiment 1: Which Strategy Works?

### 5.1 Design

We tested four conditions on eight navigation questions (2 reps each, 64 total runs). The agent receives a question and must identify the relevant source files using Glob, Grep, Read, and Bash tools.

**Conditions:** Bare (no index), Top-Down (JSON only), Bottom-Up (JSON only), Concept Index v1 (attempted JSON + tags).

**Questions** ranged from trivial single-file lookups to hard multi-file cross-cutting concerns:

| ID | Question | Target Files | Difficulty |
|----|----------|-------------|------------|
| Q1 | Part model class | `part/models.py` | Easy |
| Q2 | Part API + serializer | `part/api.py`, `part/serializers.py` | Medium |
| Q3 | StockItem model | `stock/models.py` | Easy |
| Q4 | Permission rules | `InvenTree/permissions.py`, `users/permissions.py` | Hard |
| Q5 | Notification system | `common/models.py`, `common/notifications.py` | Medium |
| Q6 | Report templates + API | `report/models.py`, `report/api.py` | Hard |
| Q7 | Frontend part detail | `PartDetail.tsx`, `ParametricPartTable.tsx` | Medium |
| Q8 | Plugin system | `plugin/models.py`, `plugin/registry.py`, `plugin/api.py` | Medium |

### 5.2 Index Build Results

Before the navigation runs, each strategy's builder agent was given the codebase and asked to construct its index:

| Strategy | Cost | Time | Tool Calls | Concepts Found | Files Indexed |
|----------|------|------|------------|----------------|---------------|
| Top-Down | $1.11 | 5.8 min | 65 | **19** | **424** |
| Bottom-Up | $4.37 | 21.4 min | 204 | 18 | 556 |
| Concept Index v1 | $2.23 | 7.2 min | 45 | **0 (failed)** | **0** |

Top-down is **4x cheaper** and **4x faster** than bottom-up while producing comparable concept coverage (19 vs 18 concepts). The bottom-up builder exhaustively reads source files (204 tool calls!), finding slightly more files but at much higher cost.

**The v1 concept-index build failed completely** — producing zero concepts and zero indexed files. The combined task (explore the codebase + build JSON index + inject tags into 160+ source files) exceeded what the agent could coordinate in a single session. This was our first major lesson.

### 5.3 Navigation Results

![Strategy comparison and build costs](article_charts/fig1_strategy_comparison.png)

![Per-question breakdown for all 4 strategies](article_charts/fig2_exp1_per_question.png)

| Condition | Mean Tool Calls to 1st Target | Mean Total Tool Calls | Success Rate | Mean Cost |
|-----------|------|------|------|------|
| **Top-Down** | **4.4** | **7.5** | 100% | $0.21 |
| **Bottom-Up** | 5.7 | 10.3 | 94% | $0.15 |
| **Bare** | 8.1 | 17.2 | 100% | $0.14 |
| **Concept Index v1** | 9.4 | 20.5 | 100% | $0.16 |

**Top-down wins decisively.** 46% fewer tool calls to the first target (p=0.024, Cohen's d=0.83), 57% fewer total tool calls (p=0.007). The advantage is strongest on hard questions:

| Question | Bare (tool calls) | Top-Down | Reduction |
|----------|-------------------|----------|-----------|
| Q4 (permissions) | 31.0 | 7.0 | **−77%** |
| Q6 (reports) | 33.5 | 9.0 | **−73%** |
| Q5 (notifications) | 14.0 | 5.5 | −61% |
| Q8 (plugins) | 10.0 | 5.5 | −45% |

**Bottom-up underperformed expectations.** Despite indexing more files (556 vs 424), it organized by code structure rather than domain concepts, making lookups less intuitive. The agent would find `users/permissions.py` in a "user-management" cluster alongside `users/admin.py` and `users/serializers.py`, rather than in a focused "authentication-and-access-control" concept.

**Concept Index v1 was worse than bare.** With 0 concepts built, the agent wasted its first few tool calls reading an empty/malformed `.concept-index.json`, then fell back to speculative search — but now with a couple of wasted calls behind it.

### 5.4 Agent Behavior: Top-Down vs Bare on Q4 (Permissions)

**Top-Down agent — 7 tool calls, 35 seconds:**
```
1. [ 3.6s] Glob  → ".concept-index.json"
2. [ 4.4s] Bash  → ls /
3. [ 7.5s] Read  → .concept-index.json        ← reads the map
4. [14.2s] Read  → users/permissions.py        ← index says "user-auth"
5. [14.8s] Read  → users/ruleset.py            ← index lists this
6. [15.3s] Read  → InvenTree/permissions.py    ← index says "api-framework"
7. [15.8s] Read  → users/oauth2_scopes.py      ← follows related file
```

Straight-line execution. Read the index, go to the listed files. **No speculative search at all.**

**Bare agent — 30 tool calls, 64 seconds:**
```
 1. [ 8.1s] Task   → spawn Explore subagent
 2. [ 9.6s] Glob   → **/*permission*
 3. [ 9.7s] Glob   → **/*access*
 4. [ 9.7s] Glob   → **/*auth*
 5. [ 9.7s] Glob   → **/*rbac*
 6. [10.0s] Glob   → **/*policy*
 7. [10.3s] Glob   → **/*guard*
 8. [10.3s] Glob   → **/*middleware*
 9. [10.3s] Glob   → **/*security*        ← 8 speculative filename globs
10. [13.4s] Grep   → "permission|access_control|acl|authorize|rbac"
11. [13.9s] Grep   → "def has_permission|...|permission_classes"
12. [14.3s] Grep   → "@permission|@authorize|BasePermission"
                     ← 3 grep patterns
13. [16.1s] Read   → InvenTree/permissions.py  ← found it
14. [16.4s] Read   → users/permissions.py      ← found it
15. [16.7s] Read   → users/ruleset.py
    ... 15 more calls: middleware, auth, oauth, models, settings, docs...
```

The bare agent casts a wide net (8 globs for filenames, 3 greps for code patterns), finds the targets, then keeps exploring because it doesn't know what's relevant and what's tangential.

### 5.5 Key Insight

**A JSON index is already highly effective.** Top-down's `.concept-index.json` — a simple lookup table mapping domain concepts to files — cut navigation effort by 57%. The agent reads the index once, finds the relevant concept, and goes directly to the listed files.

But the JSON index has a limitation: the agent must *actively consult it*. If it doesn't read the index first (or forgets the contents), it falls back to speculative search. The bottom-up agent, for example, read its index on Q4 but still spawned an Explore subagent and made 30 tool calls — the index's cluster organization didn't map well to the question.

**What if the navigation hints were embedded in the code itself?**

---

## 6. The v1 Failure and v2 Redesign

### 6.1 Why v1 Failed

The v1 concept-index strategy asked a single agent session to:
1. Explore the codebase structure
2. Identify 10–20 domain concepts
3. Write `.concept-index.json` with a v2 schema (including `file_index`)
4. Edit 160+ source files to inject `@concept` tags

This is too much coordination for one session. The agent explored well (45 tool calls), but by the time it had the concept list ready, it had consumed so much context that it couldn't reliably edit files. It produced a JSON file with 0 concepts.

### 6.2 The v2 Split

We separated the work into two phases:
1. **Build phase:** Top-down exploration → write `.concept-index.json` (same as the winning Experiment 1 strategy)
2. **Tag phase:** Read the JSON index → inject `@concept`/`@related`/`@docs` headers into each indexed source file

The build phase uses Read, Glob, Grep, Bash, and Write tools. The tag phase additionally gets the Edit tool (since it modifies existing files).

This separation means each phase has a focused task: the builder only needs to explore and write JSON; the tagger only needs to read the index and edit files. Neither exceeds what the agent can coordinate in one session.

### 6.3 Build Cost (v2)

The successful v2 build (used for Experiments 2 and 3):

| Metric | Value |
|--------|-------|
| Cost | $5.69 |
| Time | 16.0 min |
| Tool Calls | 57 |
| Concepts | 15 |
| Files Tagged | 162 |

More expensive than top-down alone ($5.69 vs $1.11) because the tagging pass reads and edits 162 files. But this is a one-time cost amortized across all subsequent agent sessions.

---

## 7. Experiment 2: Navigation with the Production System

We re-ran the same eight navigation questions, now comparing bare vs the production concept-index v2 (JSON + source file tags).

### 7.1 How the Agent Is Prompted

The system prompt varies by condition:

**Bare:** *"Search the codebase to find the answer."*

**Concept Index v2:** *"There is a `.concept-index.json` file in the repo root — read it FIRST to understand the domain concepts and find relevant files quickly. Source files may have `@concept` tags in their headers indicating which domain concept they belong to. Follow `@related` references to find connected files."*

### 7.2 Results

![Navigation comparison: bare vs concept-index v2](article_charts/fig3_exp2_navigation.png)

| Metric | Bare | Concept Index v2 | Change |
|--------|------|-------------------|--------|
| Mean tool calls | 17.8 | **5.0** | **−72%** |
| Mean wall clock | 49.5s | **35.4s** | **−29%** |

Every single question showed improvement. The per-question breakdown:

| Question | Bare | Concept Index v2 | Reduction |
|----------|------|-------------------|-----------|
| Q4 (permissions) | 34 | **6** | −82% |
| Q6 (reports) | 35 | **5** | −86% |
| Q5 (notifications) | 21 | **5** | −76% |
| Q8 (plugins) | 9 | **3** | −67% |
| Q2 (part API) | 14 | **5** | −64% |
| Q7 (frontend) | 20 | **6** | −70% |
| Q1 (part model) | 3 | **4** | +33% |
| Q3 (stock) | 7 | **6** | −14% |

### 7.3 The Improvement Over JSON-Only

Comparing across experiments:

| System | Mean Tool Calls | vs Bare |
|--------|----------------|---------|
| Bare | 17.2 – 17.8 | — |
| Top-Down (JSON only) | 7.5 | **−57%** |
| Concept Index v2 (JSON + tags) | 5.0 | **−72%** |

The tags provide an incremental but meaningful improvement over JSON alone: **5.0 vs 7.5 mean tool calls** (a further 33% reduction on top of the JSON-only baseline).

### 7.4 Agent Behavior: Concept Index v2 on Q4 (Permissions)

```
1. [ 4.3s] Read  → .concept-index.json       ← reads the map
2. [10.9s] Read  → users/permissions.py       ← index → "user-auth" concept
3. [11.3s] Read  → users/ruleset.py           ← listed in concept
4. [11.6s] Read  → InvenTree/permissions.py   ← index → "api-framework"
5. [12.0s] Read  → users/oauth2_scopes.py     ← follows @related
6. [16.1s] Grep  → "class RuleSet" in users/models.py  ← one verification
```

**6 tool calls, 34 seconds, $0.23.** Even more efficient than the top-down agent (7 calls), because the `@related` tags in `users/permissions.py` pointed directly to `oauth2_scopes.py` without needing to return to the JSON index.

### 7.5 Concept Index v2 on Q6 (Reports) — The 86% Reduction

The most dramatic improvement. The bare agent spent **35 tool calls and 93 seconds** on Q6:

```
 1. [ 8.3s] Task   → spawn Explore subagent
 2. [10.4s] Glob   → **/*label*
 3. [10.5s] Glob   → **/*report*
 4. [10.7s] Glob   → **/*template*
 5-7.       Bash   → find + grep combinations
 8. [16.8s] Read   → report/models.py         ← found it
 9. [17.1s] Read   → report/api.py            ← found it
10. [17.5s] Read   → report/serializers.py
11-35.      ...    → re-reads, grep for mixins, ls templates/, grep for
                     urlpatterns, read admin.py, read tasks.py, grep
                     for InvenTreeReportMixin in part/, stock/, build/...
```

The agent finds the main files quickly (steps 8–10) but then spends 25 more calls mapping the mixin inheritance tree, template directories, and cross-app references.

**Concept Index v2 — 5 tool calls, 40 seconds:**
```
1. [ 4.5s] Read  → .concept-index.json
2. [12.4s] Read  → report/models.py
3. [12.8s] Glob  → "src/backend/InvenTree/report/*.py"
4. [13.1s] Read  → report/serializers.py
5. [16.1s] Read  → report/api.py
```

The index tells the agent exactly which files matter for the "reporting" concept. No mixin hunting, no template traversal, no cross-app grepping.

---

## 8. Experiment 3: Does Navigation Help Code Generation?

### 8.1 Motivation

Experiments 1 and 2 showed the concept index dramatically improves file-finding. But does faster navigation translate into better code? If the agent finds the right files in 5 calls instead of 35, does the saved effort produce better modifications?

### 8.2 Task Design: Forcing Exploration

Our first code tasks (in an earlier iteration, not shown) named the exact target file: *"In `src/backend/InvenTree/part/models.py`, add a check for negative minimum stock."* This let the agent skip navigation entirely — the concept index added cost without benefit. **This was a benchmark design failure, not a concept-index failure.**

We redesigned all tasks to describe the *problem* without revealing *where* to fix it:

| ID | Type | Prompt (abbreviated) | Files Involved |
|----|------|---------------------|----------------|
| CT1 | Bug fix | "Users can set negative minimum stock levels through the API. The frontend catches this but the backend doesn't." | `part/models.py` or `part/serializers.py` |
| CT2 | Bug fix | "Staff can enter negative purchase prices. This corrupts inventory valuations." | `stock/models.py` |
| CT3 | Feature | "Product managers need to filter parts by minimum stock level — find all parts where minimum_stock >= 10." | `part/api.py`, `part/filters.py` |
| CT4 | Feature | "Warehouse managers want days since last inventory count on each stock item." | `stock/serializers.py` |
| CT5 | Feature | "When stock drops below minimum, notify users who starred that part. Use existing notification system." | Cross-cutting: 5 files, 3 apps |
| CT6 | Feature | "Add a boolean for whether each part has active build orders to the parts API." | Cross-cutting: 4 files, 2 apps |

**CT5 and CT6 are deliberately cross-cutting** — the agent must discover how multiple subsystems connect:

- **CT5** requires discovering: how stock quantities change (`stock/models.py`), where `minimum_stock` lives (`part/models.py`), the notification system (`common/notifications.py` with `trigger_notification()`), how "starred" parts work (`PartStar` in `part/models.py`), and task scheduling (`part/tasks.py`).

- **CT6** requires discovering: the `Build` model and status codes (`build/models.py`, `build/status_codes.py`), how part API annotations work (`part/filters.py`), the serializer field registration (`part/serializers.py`), and how to wire annotation → serializer → API response.

### 8.3 Evaluation

Each solution is evaluated on three dimensions by an LLM judge (Claude):
- **Correctness** (weight 0.4): Does the code correctly implement the requested behavior?
- **Completeness** (weight 0.3): Are all aspects of the requirement addressed?
- **Code Quality** (weight 0.3): Is the code idiomatic, well-structured, following codebase conventions?

The judge sees the task description, the agent's diff, and the surrounding code context. It scores each dimension 0–1, and the weighted average produces the final judge score. Each solution is scored independently — the judge never sees both conditions' outputs.

### 8.4 Results: Exploration Efficiency

![Code task tool calls](article_charts/fig4_code_tool_calls.png)

![Code task time and cost](article_charts/fig5_code_time_cost.png)

| Metric | Bare | Concept Index v2 | Change | p-value | Cohen's d |
|--------|------|-------------------|--------|---------|-----------|
| **Tool calls** | 55.8 | **28.7** | **−49%** | **0.008** | **1.94** |
| Wall clock | 190.5s | 130.7s | −31% | 0.257 | 0.70 |
| Cost | $0.77 | $0.65 | −17% | 0.483 | 0.42 |

The tool-call reduction is the most statistically robust finding in the entire study: **49% fewer tool calls, p=0.008, Cohen's d=1.94** (a "large" effect by conventional thresholds). Even with n=6 tasks, the effect is strong enough to reach high significance.

### 8.5 Results: Code Quality

![LLM judge scores](article_charts/fig6_judge_scores.png)

Despite navigating twice as efficiently, the concept index agent **did not produce measurably better code**:

| Metric | Bare | Concept Index v2 | Change | p-value |
|--------|------|-------------------|--------|---------|
| Judge score | 0.58 | 0.51 | −13% | 0.698 |
| Correctness | 0.53 | 0.44 | −16% | 0.667 |
| Completeness | 0.52 | 0.46 | −12% | — |
| Code quality | 0.72 | 0.64 | −10% | — |

None of these differences are statistically significant. The p=0.698 for judge scores means there is a 70% probability that this difference is due to chance alone.

![Judge score breakdown](article_charts/fig7_judge_breakdown.png)

### 8.6 Per-Task Breakdown

The per-task data tells a richer story than the aggregates:

| Task | Type | Bare Tools | CI Tools | Reduction | Bare Judge | CI Judge | Winner |
|------|------|-----------|----------|-----------|------------|----------|--------|
| CT1 | Bug fix | 60 | **14** | −77% | 0.43 | 0.43 | Tie |
| CT2 | Bug fix | 63 | **58** | −8% | 0.31 | **0.57** | CI |
| CT3 | Feature | 36 | **26** | −28% | 0.80 | **0.81** | Tie |
| CT4 | Feature | 51 | **17** | −67% | 0.90 | **0.92** | CI |
| CT5 | Feature | 71 | **25** | −65% | **0.21** | 0.00 | Bare |
| CT6 | Feature | 54 | **32** | −41% | **0.85** | 0.32 | Bare |

**CT4 is the poster child.** The concept index agent found `stock/serializers.py` in 7 tool calls (via the index), then spent 10 more calls reading the existing patterns and writing the feature. Result: 0.92 judge score in 17 tool calls. The bare agent reached the same quality (0.90) but needed 51 tool calls — 3x the effort for essentially the same output.

**CT5 and CT6 show the limits.** Both are cross-cutting tasks requiring multi-file architectural reasoning. The concept index reduced tool calls dramatically (71→25 for CT5, 54→32 for CT6), but quality was *worse*. More on this in Section 9.

![Efficiency vs quality scatter](article_charts/fig8_efficiency_scatter.png)

The scatter plot captures the full story. Blue diamonds (concept index) cluster on the left — fewer tool calls. Gray circles (bare) cluster on the right. But vertically, there's no systematic separation. **Navigation effort and code quality are independent dimensions.**

---

## 9. Agent Behavior Deep Dives

### 9.1 CT1: Same Solution, 4x Fewer Steps

Both agents produced the same fix for CT1 (negative minimum stock validation): adding `min_value=0` to the serializer field. Both received the same judge score (0.43 — partial credit because the rubric wanted model-level validation in `Part.clean()`). But the paths were dramatically different.

**Bare agent — 60 tool calls, 122 seconds:**
```
 1-6.  Bash: ls inventree/, ls src/, ls src/backend/InvenTree/,
       ls part/, ls stock/, find -maxdepth 2
       ← 6 calls just to locate the part/ directory
 7.    Glob: InvenTree/part/*.py
 8.    Read: part/models.py (first 150 lines)
 9.    Read: stock/models.py (first 150 lines)  ← wrong file
10-11. Grep: "class.*Stock", "class Part" in models
12-16. Read: part/models.py at offsets 0, 1000, 2000, 3000
       ← binary-searching through a 6,000-line file
17-21. Bash: find, grep validators, read pyproject.toml
22-29. Read: part/models.py at offsets 3500, 4000, 4500, 5000
       ← still hunting for the right section
30-36. Bash: grep for "minimum_stock" across files
37-46. Read: test files, API files, check migrations
47-53. Grep: more minimum_stock searches
54-58. Read: part/serializers.py at multiple offsets
59.    Edit: part/serializers.py (add min_value=0)  ← finally!
60.    Read: part/serializers.py (verify)
```

The bare agent reads `part/models.py` at **7+ different offsets**, guessing where `minimum_stock` might be. It reads `stock/models.py` (wrong file), `pyproject.toml` (irrelevant), and test files. It takes 58 tool calls before it's confident enough to make a single edit.

**Concept Index agent — 14 tool calls, 49 seconds:**
```
 1. [ 5.5s] Read  → .concept-index.json       ← loads the map
 2-7.        Bash  → ls to orient (setup)
 8. [23.4s] Grep  → "minimum_stock" in part/models.py
                    ← knows exactly where to search
 9. [27.7s] Read  → part/models.py (offset for minimum_stock)
                    ← precise offset, not guessing
10. [28.6s] Grep  → "minimum_stock" in part/serializers.py
11-12.       Read  → part/serializers.py (two reads to find field)
13. [39.6s] Edit  → part/serializers.py (add min_value=0)
14. [43.4s] Read  → part/serializers.py (verify)
```

The concept index agent knows from the index that `minimum_stock` lives in the "part-catalog" concept. It greps directly in `part/models.py` (no guessing which file), reads the precise offset, finds the serializer field, and edits. **Same solution, 4x fewer steps.**

### 9.2 CT4: The Quality Match

CT4 (add `days_since_stocktake` to stock API) is the cleanest comparison — both conditions produced near-perfect code.

**Concept Index agent — 17 tool calls, 69 seconds, judge score 0.915:**
```
 1.     Read  → .concept-index.json
 2-7.   Bash  → ls orientation
 8.     Grep  → "stocktake|last_stocktake" in stock/models.py
 9.     Grep  → "stocktake" in stock/serializers.py
10.     Grep  → "class StockItemSerializer"
11-13.  Read  → stock/serializers.py (3 reads to understand existing pattern)
14.     Edit  → stock/serializers.py (add field + method)
15.     Edit  → stock/serializers.py (add to fields list)
16.     Grep  → "days_since_stocktake" (verify)
17.     Read  → stock/serializers.py (verify)
```

The LLM judge's reasoning:

> *"Meets all 4 rubric criteria: (1) `days_since_stocktake` defined as `SerializerMethodField`, (2) `get_days_since_stocktake` computes day difference using `InvenTree.helpers.current_date()`, (3) returns `None` when `stocktake_date is None`, (4) field added to serializer's fields list. Code quality excellent: uses InvenTree's idiomatic `current_date()` helper, includes `@extend_schema_field` for OpenAPI docs, proper i18n with `_()`, docstring, `read_only=True`, and appropriate label/help_text."*

**Bare agent — 51 tool calls, 127 seconds, judge score 0.895:**

The bare agent produced equally idiomatic code but spent 3x more calls getting there. Its first 41 tool calls were pure navigation:

```
 1-11. Bash/Glob: find stock directory, list files, read README
12-13. Read: stock/models.py, stock/serializers.py (first 150 lines)
14.    Read: part/stocktake.py
15-29. Read/Bash/Grep: models at various offsets, grep for class names,
       read api.py, read part/serializers.py for comparison
30-41. Bash/Grep: grep for class names, urlpatterns, property definitions,
       wc -l, find README, ls InvenTree/
42.    Grep: "stocktake_date|days_since" in serializers  ← finally ready
43-45. Read: stock/serializers.py at offsets
46.    Edit: add field + method
47.    Edit: add to fields list
48-51. Read/Grep: verify
```

Same quality. Triple the cost.

### 9.3 CT5: Cross-Cutting Failure

CT5 (low-stock notifications) was the hardest task, requiring synthesis across 5 files in 3 Django apps. **Neither condition succeeded.**

**Bare agent — 71 tool calls, 388 seconds, judge 0.21:**

The bare agent spent 6.5 minutes and $1.26 reading extensively — `part/models.py` at 7+ offsets, `stock/models.py` at 5+ offsets, `common/notifications.py` twice, `part/tasks.py`, `stock/events.py`, `part/events.py`. It even looked at git history and tried to run Django tests. Its final edit? **A one-character typo fix** (`part.active` → `p.active`) in an existing function — not the requested feature at all.

```
55. [224.3s] Bash  → git log --oneline -20
56. [225.7s] Grep  → "notify_low_stock"
57. [232.6s] Read  → stock/tests.py
58. [233.6s] Bash  → git diff HEAD~1 HEAD --stat
...
68. [314.8s] Bash  → python manage.py test stock.tests...  ← tried running tests!
69. [361.7s] Read  → part/tasks.py
70. [375.4s] Edit  → part/tasks.py (fix part.active → p.active)  ← a typo fix
```

**Concept Index agent — 25 tool calls, 173 seconds, judge 0.00:**

The concept index agent navigated far more efficiently — it went straight to `common/notifications.py` (the index mapped it), found `part/tasks.py` (existing notification logic), and even discovered `test_notification_stale.py` (showing the existing notification pattern). But it **produced zero code changes**:

```
11. [39.1s] Read  → common/notifications.py
12. [42.8s] Bash  → grep "minimum_stock|starred|star" part/models.py
15. [50.6s] Read  → part/tasks.py
16. [55.4s] Bash  → grep "post_save|notify_low_stock" stock/models.py
19. [95.2s] Read  → part/test_notification_stale.py  ← found the pattern!
...
25. [173.3s] Read → stock/models.py (offset)          ← ran out of turns
```

The agent understood the architecture but couldn't synthesize a solution. It found all the puzzle pieces — the notification function, the star model, the signal pattern, the task scheduler — but never assembled them into working code. The judge:

> *"No new trigger/signal/method override added. No `trigger_notification()` call. No PartStar-based targeting. Zero files changed."*

### 9.4 CT6: The Exploration Paradox

![Cross-cutting task deep dive](article_charts/fig10_cross_cutting.png)

CT6 (active build orders) showed a surprising reversal: bare scored **0.845** while concept index scored **0.32**.

**Bare agent — 54 tool calls, 174 seconds, judge 0.845:**
The bare agent's extensive exploration (reading `build/models.py`, `build/status_codes.py`, `part/filters.py`, `part/api.py`, multiple serializer offsets) gave it a thorough understanding of the annotation → serializer → API pipeline. It produced a complete implementation:
- `annotate_active_build_orders()` function in `part/filters.py`
- `BooleanField(read_only=True)` in `part/serializers.py`
- Wired into the queryset annotation pipeline

**Concept Index agent — 32 tool calls, 189 seconds, judge 0.32:**
The concept index agent found the right files quickly (9 tool calls to get to `part/serializers.py` and `build/models.py`). But it wrote only the annotation function in `part/filters.py` — **and never wired it to the serializer or API**. The result was dead code.

```
29. [171.2s] TodoWrite → 2 todos (!)  ← created a todo list instead of editing
30. [176.6s] Edit      → part/filters.py (add annotation function)
31. [180.1s] Edit      → part/filters.py (add Exists import)
32. [188.5s] Edit      → part/filters.py (add BuildStatus import)
                         ← session ended without touching serializer
```

The concept index agent even used the TodoWrite tool to note "add serializer field" and "add API filter" as follow-up tasks — and then ran out of turns before completing them.

**Hypothesis:** The bare agent's forced exploration of `part/serializers.py`, `part/api.py`, and `part/filters.py` at multiple offsets gave it a deeper understanding of the annotation pipeline. The concept index agent's efficient navigation shortcut this incidental learning. **Some exploration is genuinely useful context-building, not just wasted effort.**

---

## 10. Development Journey: Summary

![Development journey](article_charts/fig9_development_journey.png)

The three experiments trace an iterative development cycle:

| Phase | What We Built | What We Learned | Improvement |
|-------|--------------|-----------------|-------------|
| **Exp 1** | Three index strategies | Top-down wins; combined build fails; bottom-up is overengineered | JSON index: **−57%** tool calls |
| **v1→v2** | Split build + tag phases | Separate concerns = reliable builds | Fixed the 0-concept failure |
| **Exp 2** | Production concept-index (JSON + tags) | Tags add incremental value beyond JSON alone | JSON + tags: **−72%** tool calls |
| **Exp 3** | Code generation benchmark | Navigation savings carry forward; quality unchanged | Code tasks: **−49%** tool calls |

Each iteration addressed a specific failure from the previous round:
- v1 failed → split into build + tag phases
- Early code tasks were too easy → redesigned to require exploration
- JSON-only index was good → tags made it great

---

## 11. Evaluation Limitations

### 11.1 LLM Judge Calibration

The quality scores should be interpreted with significant caveats:

1. **No grounding.** A score of 0.58 doesn't mean "58% correct." It means the judge, seeing the code in isolation, assigned 0.58 on its rubric. Without a reference implementation or passing test suite, the judge scores against its own understanding.

2. **No paired comparison.** The judge never sees both conditions' outputs side by side. A paired design — "which of these two diffs better addresses the requirement?" — would be more reliable for quality comparison.

3. **Absolute scoring is noisy.** Differences of ~0.2 on a 0–1 scale are within typical LLM-as-judge variance without calibration. The 0.58 vs 0.51 gap could easily flip on re-evaluation.

What we *can* say: the concept index doesn't produce *dramatically* better or worse code. Both conditions span the full quality range (0.00 to 0.92).

### 11.2 Verification Infrastructure Bug

All automated verification scripts failed with `[Errno 2] No such file or directory` because the runner executed scripts with `cwd=repo_path` (the cloned InvenTree) but scripts lived in `benchmarks/verification/` in the project root. This was fixed post-experiment (scripts now receive the repo path via `REPO_DIR` environment variable), but means we have no automated correctness signal for this run. All judge-based evaluation is the primary quality signal.

### 11.3 Diff Contamination (Earlier Run)

In an earlier code-task run, the concept index's file tags were captured in the agent's `git diff`. The judge saw 112K characters of tag noise alongside the actual 1K code change and penalized: *"massive unrelated changes — adding @concept annotations to 100+ files."* We fixed this by committing a git baseline after condition setup so diffs only capture agent changes, and built a `rejudge.py` tool to strip tag-only diff hunks.

### 11.4 Sample Size

Most per-task comparisons are n=1. The aggregate tool-call result is robust (n=6 tasks, p=0.008), but individual task effects (especially CT6's reversal) need replication before drawing conclusions.

### 11.5 Untested Comparison

We never tested **top-down JSON + tags** against **top-down JSON only** on the same experiment. The Experiment 2 comparison (bare vs concept-index v2) conflates two variables: the improved v2 JSON schema and the source file tags. The 72% reduction could be partly attributable to the richer JSON schema rather than the tags alone.

---

## 12. Infrastructure

### 12.1 Experiment Runner

The system orchestrates end-to-end benchmark runs:

1. **Clone & pin** the target repo at a specific commit
2. **Build indexes** for each non-bare condition
3. **Run navigation tasks** — spawn agent sessions with Read/Glob/Grep/Bash tools
4. **Run code tasks** — spawn agents with additional Write/Edit tools, capture diffs, run verification scripts, run LLM judge
5. **Compute statistics** — paired t-tests, Cohen's d, 95% CIs

Agent sessions use the Claude Agent SDK:

```python
options = ClaudeAgentOptions(
    model="claude-sonnet-4-6",
    max_turns=200,
    cwd=str(repo_path),
    permission_mode="bypassPermissions",
    allowed_tools=["Read", "Glob", "Grep", "Bash"],  # + Write, Edit for code tasks
)
```

### 12.2 Verification Scripts

Each code task has a verification script performing static analysis:

```python
# CT1: Check for minimum_stock validation in Part.clean()
def check():
    source = MODEL_FILE.read_text()
    clean_source = get_method_source(source, "Part", "clean")
    if "minimum_stock" not in clean_source:
        return False
    has_check = re.search(r"if.*minimum_stock", clean_source)
    has_error = re.search(r"raise.*ValidationError", clean_source)
    return bool(has_check and has_error)
```

Scripts use AST parsing and regex to verify structural properties without executing the code — avoiding the complexity of Django setup, migrations, and test data.

### 12.3 Live Dashboard

The experiment runner includes a Rich-based live dashboard showing active agent sessions, tool counts, and elapsed time. We hit an issue: Rich's `Live` display uses ANSI cursor-movement escape codes to redraw in place, but calling `dashboard.refresh()` on every event (every tool call, every text response) caused frame stacking in terminals that don't fully support cursor repositioning. The fix: let Rich's built-in auto-refresh at 4fps handle redraws rather than forcing immediate updates.

---

## 13. Cost Analysis

| Component | Cost |
|-----------|------|
| **Index builds** | |
| Top-down (Experiment 1) | $1.11 |
| Bottom-up (Experiment 1) | $4.37 |
| Concept Index v1 (Experiment 1, failed) | $2.23 |
| Concept Index v2 (Experiments 2/3) | $5.69 |
| **Navigation runs** | |
| Experiment 1: 64 runs (4 conditions × 8 questions × 2 reps) | ~$8.20 |
| Experiment 2: 16 runs (2 conditions × 8 questions × 1 rep) | ~$2.91 |
| **Code task runs** | |
| Experiment 3: 12 runs (2 conditions × 6 tasks × 1 rep) | ~$8.51 |
| **LLM judge scoring** | ~$1.00 |
| **Total across all experiments** | **~$34.02** |

The concept index's per-task savings ($0.77 → $0.65, or $0.12/task) mean the $5.69 build cost pays for itself after ~47 code task runs. For navigation-only usage ($0.17 → $0.23 but 72% fewer calls), the payback is faster if you value developer wait time.

---

## 14. Discussion

### 14.1 Navigation and Reasoning Are Independent Bottlenecks

The central finding is that the concept index reliably accelerates navigation (49–72% fewer tool calls) but doesn't improve code quality. This suggests two independent bottlenecks:

**Navigation** = finding the right files. The concept index solves this. The agent goes from speculative search (7 globs, 6 greps, hoping for matches) to directed lookup (read index, go to file, follow `@related` tags).

**Reasoning** = understanding the code and writing the correct modification. This requires comprehending Django's model-serializer-view pattern, understanding how signals and notifications interact, writing idiomatic code that matches conventions. Knowing *where* the code is doesn't help with *what* to write.

### 14.2 More Exploration Can Sometimes Help

CT6's reversal (bare 0.845 vs CI 0.32) suggests that the navigation shortcut can *harm* quality on tasks requiring deep context. The bare agent, forced to read `part/filters.py`, `part/serializers.py`, and `part/api.py` extensively, built a thorough mental model of the annotation pipeline. The concept index agent found the right files quickly but missed the context it would have gained from broader reading.

This creates a tension: the concept index makes navigation efficient by reducing exploration, but **some exploration is genuinely useful for context-building**. The optimal amount of navigation may not be "as little as possible."

### 14.3 Cross-Cutting Tasks Are the Frontier

CT5 and CT6 — requiring coordination across 3–5 files spanning multiple Django apps — produced the weakest results in both conditions. The concept index reduced tool calls on CT5 from 71 to 25, but neither agent produced a working solution. The agent that navigated efficiently (25 calls) actually performed worse (0.00 vs 0.21) because it understood the architecture but couldn't synthesize a multi-file change.

The next frontier isn't better navigation — it's better **architectural reasoning**: understanding not just where files are, but how subsystems interact and how to introduce new behavior spanning module boundaries.

---

## 15. Related Work

**Repository maps** (aider's repo-map, Cursor's codebase indexing) generate file-level summaries using tree-sitter or AST parsing. These provide structural information but not semantic domain concepts or cross-file relationships.

**RAG over code** (embedding-based retrieval) indexes code chunks and retrieves relevant fragments for a query. This helps with finding similar code but doesn't provide the relational graph (concept A → concept B) that our approach uses.

**Static analysis + IDE integration** (LSP, go-to-definition, find-references) provides precise navigation for known symbols but requires the agent to already know what it's looking for. Our concept index helps when the agent doesn't yet know the right class name.

Our approach is closest to **architectural documentation** — giving the agent the same system overview that architecture docs provide to human developers, but in a machine-readable format with embedded source-file tags.

---

## 16. Future Work

**Pattern knowledge.** The index maps concepts to files but doesn't describe *patterns* — how to add a filter, how to wire a serializer field, how to register a signal handler. Adding pattern documentation could bridge the navigation–quality gap.

**Adaptive exploration depth.** Rather than always using the index shortcut, the agent could decide when to explore broadly (for context) vs narrowly (when it knows what to modify). The index could be a starting point rather than a complete navigation replacement.

**Paired evaluation.** The LLM judge should see both solutions side-by-side and pick the better one, eliminating calibration noise.

**Top-down + tags isolation.** Run the top-down JSON-only strategy on Experiment 2's questions to isolate the tag contribution vs JSON-only.

**More repetitions.** Most per-task comparisons are n=1. Individual task effects need replication.

**Larger codebases.** The navigation benefit should grow with codebase size as bare search becomes more expensive.

---

## 17. Conclusion

![Results summary](article_charts/fig11_summary.png)

We built and evaluated a concept index system that gives AI coding agents a structured semantic map of large codebases. Over three experiments and multiple design iterations:

1. **Top-down indexing** produces the best concept map — 57% fewer navigation tool calls at $1.11 build cost.
2. **Source file tags** (`@concept`, `@related`) provide meaningful additional value — reducing navigation effort from −57% to −72% over bare.
3. **The combined system (JSON + tags)** is the production concept-index v2, cutting code-task exploration by 49% (p=0.008).
4. **Code quality is unaffected** — judge scores are statistically indistinguishable (p=0.698). Navigation and reasoning are independent bottlenecks.
5. **Cross-cutting tasks remain unsolved** — multi-file architectural reasoning produces weak results regardless of navigation support.
6. **More exploration can help** — the navigation shortcut occasionally harms quality on context-heavy tasks (CT6), suggesting the optimal exploration level is not always "minimum."

The concept index solves the navigation problem it was designed to solve. The harder problem — helping agents reason about multi-file architectural changes — remains open.

---

*All experiment code, benchmark configurations, raw results, and analysis scripts are available in the `concept-tagging-2` repository.*
