# Reading the example coordination trace

The repository-root file `example-trace.jsonl` is a synthetic JSONL event trace used by the Rust trace analyzer. It illustrates two agents working from the same workspace version and then attempting concurrent changes to the same key.

## Run the analyzer

From the repository root, with the Rust toolchain installed:

```bash
cargo run -p cerbere-cohort-trace -- example-trace.jsonl
```

The analyzer reports aggregate counts. It does not replay the workspace or perform a merge.

## Expected outcome

Read the final events in chronological order:

1. `agent_marketing` and `agent_logistique` create separate branches from version `v2`.
2. `agent_marketing` records a successful `workspace.commit` as version `v3`.
3. `agent_logistique` then records a `coordination.conflict` on the key `lieu`, with reason `concurrent_write`.
4. The `change-venue-l` branch is recorded as `coordination.aborted`: `lieu` remains unresolved and the reason is `no_resolver`.

In short: the first commit is accepted; the second branch is not committed and requires an explicit resolution for `lieu`. The trace contains no later successful commit for that second branch.

This is an example event history, not a live multi-agent integration test. The analyzer counts events; the expected coordination outcome above is read from the event sequence and payloads.

## Aggregate counts for this fixture

The current trace contains:

- 13 events from 2 agents
- 3 `workspace.commit` events
- 1 aborted commit attempt
- 4 branch-creation events
- 1 conflict event
- 2 lease acquisitions and 2 lease releases

The analyzer's conflict rate is 25%: one conflict divided by four recorded commit outcomes (three commits and one abort). This is a fixture-specific metric, not a product-wide reliability measurement.
