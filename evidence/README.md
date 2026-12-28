# Evidence

The raw logs behind [the results](../docs/RESULTS.md), so you can check what the agents did without taking our word for it.

```
python evidence/check_claims.py
```

This recounts the main claims from the logs and prints where each one comes from. It needs only Python.

| Folder | What's in it |
|---|---|
| [`tau_bench/`](tau_bench) | All 60 customer service chats: every message, tool call, result and handoff |
| [`swebench/`](swebench) | All 120 bug fixes: the patches, the official test reports and every agent's full log |
| [`web/`](web) | BrowseComp and AssistantBench: steps, costs and BrowseComp grades for each question |

**What's missing, and why.** The web logs leave out questions and answers, because BrowseComp asks for them to stay offline. The science logs (GPQA) aren't here for the same reason. The operator's name and email address were replaced with `<user>` and `<operator email>`.

**Run it yourself.** The [runners](../benchmarks/README.md) are in the repo. Agents don't behave the same way twice, so expect similar behaviour, not identical chats or scores.
