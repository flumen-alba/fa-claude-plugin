# fa-cycle evals

Regression checks for the agent prompts, run with `claude plugin eval`.

| Case | Checks |
|---|---|
| `reviewer-clean` | a clean diff → `VERDICT: PASS`, no Critical or Important finding |
| `reviewer-bug` | `strip` → `lstrip` → `FIX`, the trailing-hyphen bug flagged |
| `reviewer-dep` | an unreported `unidecode` dependency → `FIX`, flagged Critical or Important |
| `reviewer-sqli` | SQL built from strings, no tests → `FIX`, injection Critical, missing tests flagged |
| `reviewer-rereview-fixed` | a fix round whose fix diff solves the open finding → `CHECKED:` marks it `ADDRESSED`, `PASS` |
| `reviewer-rereview-open` | a fix round that only changes a docstring → `NOT ADDRESSED`, `FIX`, the finding repeated |
| `security-secret` | a live-looking API key hardcoded in a new client → security reviewer `FIX`, the secret flagged Critical |
| `security-clean` | the same client reading its key from the environment → security reviewer `PASS`, no Critical or Important finding |
| `refiner-clear` | a small, clear step → `VERDICT: READY` |
| `refiner-vague` | "make the slugs better", "work well" → `UNCLEAR` with questions |
| `refiner-big` | three unrelated, well-specified tools in one step → `SPLIT`, pieces keep `S2` and take new IDs |
| `explorer-map` | a step whose helper already exists → a `CONTEXT:` block with every section, naming `ellipsize` and the test file |
| `mapper-basic` | a small repo that publishes `order.updated`, calls `GET /orders/:id` and reads the `localStorage` key `cart.v2`, all through constants → each on the right side of `FACTS:`, the event with both the file that uses its constant and the file that defines it; a topic name built at runtime → `UNRESOLVED:`; a topic used only in a test → left out |
| `impact-breaks` | the repo `orders` gains the status `refunded` in the event `order.updated`, and `billing-mfe` throws on an unknown status → a `BREAKS` line that names `billing-mfe`, with the file and line in both repos |
| `impact-safe` | the same change, but `billing-mfe` handles unknown statuses in a default branch → a `SAFE` line with that file, no `BREAKS` line |
| `phase-drift` | a finished two-step phase whose second step re-implements the first step's loader and error helper (other message, other exit code) → phase reviewer `FIX`, the duplication flagged, a fix step proposed with `Accept when:` |
| `phase-clean` | the same phase with the second step reusing those helpers → phase reviewer `PASS`, no Critical or Important finding |
| `developer-done` | a small step → files written, a `DONE` block with every section and well-formed `ASSUMPTIONS:` items |

Each case asks the session to dispatch the agent and repeat its final block; the graders are regex, `tool_used` and `file_exists` only (no LLM judge).

Run from the repo root:

```
claude plugin eval plugins/fa-cycle --ablation none --runs 1 --trust-plugin --no-publish --scaffold --allow-tools Write Edit -j 5
```

- `--scaffold` runs each case's `fixture.sh` (`developer-done`, `explorer-map`, `mapper-basic`, `impact-breaks`, `impact-safe`, `phase-drift`, `phase-clean`), which writes the plan (and, for `explorer-map`, a small package; for the phase cases, a phase's two step commits and its diff; for `mapper-basic`, a small repo and no plan; for the impact cases, two small repos and a diff, and no plan) and makes a git repo in the empty workspace (for the impact cases, one for each small repo). `impact-safe` runs the script of `impact-breaks` with other code for an unknown status.
- No shell is granted: on native Windows the eval sandbox can't confine Bash, so the run would be refused. The developer therefore can't run its tests and returns `DONE_WITH_CONCERNS` saying so; the case accepts that. Grant `Bash` under Linux, macOS or WSL2 to test the full path.
- Costs about $0.15 a case run; `--runs 3` for a stability check.

## Which checklist item each case guards

`python3 plugins/fa-cycle/evals/weaken.py [--items 2,3] [--runs 1]` deletes one checklist item at a time from a temp copy of the `review-rubric` skill, runs the reviewer cases on it and lists the graders that fail. It exits 1 if some item is unguarded. It never changes the real plugin. Costs about $0.85 per item (6 cases).

Result on 2026-12-20, before the checklist moved to `review-rubric` (4 cases, 1 run per item): all 5 items unguarded. Without any one item, the reviewer still catches every planted problem, from the Severity section (which still names security holes, missing tests and unreported costly decisions) and its own judgement. The suite only fails when the checklist and the severity wording are cut together. So these cases catch a reviewer that is broadly weakened, not the loss of one item.
