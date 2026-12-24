# Superseded designs

Designs built here whose authors have since replaced them. They are kept as a record: they aren't discovered by the harness, benchmarked or counted among the nine.

| Design | Built from | Replaced by |
|---|---|---|
| [planner_worker_judge](planner_worker_judge/README.md) | Cursor, [Scaling long-running autonomous coding](https://cursor.com/blog/scaling-agents), Jan 14, 2026 | [recursive_planners](../patterns/recursive_planners/README.md), from Cursor's Feb 5, 2026 post, which removed the judge |

No published result uses these designs. An early November 2026 pilot on small self-made tasks included `planner_worker_judge`; it is only in git history. SWE-bench runs of `planner_worker_judge` were started and stopped on 2026-12-23 before any task finished.
