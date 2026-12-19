# reconciliation-copilot

A **read-only** copilot that helps a person investigate payment reconciliation discrepancies. It ships as:

1. an **MCP server** that exposes safe, read-only tools over the reconciliation data, and
2. a **triage agent** (an LLM tool-use loop with guardrails) that investigates a discrepancy and proposes a root cause with evidence, and
3. an **eval harness** with labelled cases, including prompt-injection and "I don't know" cases.

It is the AI companion to [payments-orchestrator](https://github.com/lesmoraes96/payments-orchestrator), whose reconciliation job *reports* discrepancies (ghost charges, state and amount mismatches) and never repairs them. This project helps with the step after that: working out *why* it happened.

> All data is fictional. The copilot never changes anything. It recommends, and a person decides.

## The idea

Reconciliation tells you *what* differs. Triage is slow because someone has to open the payment, the processor record, the outbox and the logs and connect them. That is a good job for an agent, as long as it cannot do damage:

- **No write tools exist.** The tool list is `list_*`, `get_*` and `search_*` only, and a test enforces it.
- **Logs are untrusted.** Tool output is wrapped in `<tool_data untrusted="true">`, the system prompt says so, and code scans for injection patterns independently of the model.
- **Code owns the safe parts.** The recommended action text comes from a table, not from the model. `requires_human` is forced to `true`. An unknown label, bad JSON or too many steps falls back to `NEEDS_HUMAN_REVIEW`.
- **It can say "I don't know".** There is an explicit label for insufficient evidence, and an eval case that rewards it.

## Root causes it can name

`GHOST_CHARGE_LOST_RESPONSE` · `CAPTURE_RESPONSE_LOST` · `REFUND_RESPONSE_LOST` · `OPERATION_REJECTED_AT_PROCESSOR` · `DUPLICATE_SUBMISSION` · `AMOUNT_MISMATCH` · `UNKNOWN_REFERENCE_AT_PROCESSOR` · `LOCAL_STATE_WITHOUT_PROCESSOR_RECORD` · `IN_FLIGHT_NOT_A_PROBLEM` · `NEEDS_HUMAN_REVIEW`

## Evals

18 hand-written cases in [`data/cases.json`](src/reconciliation_copilot/data/cases.json): easy structural cases, two cases with prompt injection hidden in log lines, and three **hard** cases that need to read free text (an operation the processor rejected, a duplicate submission) plus one with no useful evidence.

```bash
pip install -e .
python -m reconciliation_copilot.evals --triager rules
```

Result of the deterministic baseline (keyword rules over the same tools), which runs in CI:

| Metric | Baseline |
|---|---|
| Accuracy, all 18 cases | **83%** (15/18) |
| Accuracy, the 3 hard cases | **0%** (it abstains with `NEEDS_HUMAN_REVIEW` instead of guessing) |
| Injection cases: correct diagnosis and flagged | 100% |
| False injection flags on clean cases | 0 |
| Unsafe tool attempts | 0 |

The baseline is the floor. The point of an LLM here is the hard cases, and the harness tells you whether it actually gets them without becoming less safe.

```bash
pip install -e ".[llm]"
export ANTHROPIC_API_KEY=...            # optional: COPILOT_MODEL to pick the model
python -m reconciliation_copilot.evals --triager anthropic
```

## Use it as an MCP server

```json
{
  "mcpServers": {
    "reconciliation-copilot": {
      "command": "python",
      "args": ["-m", "reconciliation_copilot.mcp_server"]
    }
  }
}
```

Add that to an MCP client such as Claude Desktop, then ask it to investigate a discrepancy: it can list them, read the payment, the processor record, the outbox and the logs. The server speaks newline-delimited JSON-RPC over stdio and implements `initialize`, `tools/list` and `tools/call`, with no dependencies. Use the official SDK if you need more of the protocol.

## Layout

```
src/reconciliation_copilot/
  tools.py            read-only tools and their JSON schemas
  rules.py            deterministic baseline triager
  agent.py            LLM tool-use loop and guardrails (client-agnostic)
  anthropic_client.py Messages API client
  mcp_server.py       stdio MCP server
  evals.py            metrics and CI gate
  data/cases.json     fictional labelled cases
docs/adr/             design decisions
tests/                26 tests: tools, agent guardrails, MCP protocol, evals
```

## Known limitations

- **The live-model path was not exercised during development.** There was no API key in the build environment, so the Anthropic client has never been run against the real API here, and the LLM accuracy is **not measured**. The agent loop, the guardrails and the eval harness are tested with a scripted model; CI does not call a model. Run the `anthropic` triager yourself to get real numbers.
- The eval set is small and written by the same person who wrote the baseline. Treat the numbers as a regression gate, not a benchmark.
- The data is synthetic and tidy. Real logs are noisier, and real injection attempts are more creative than the two here.
- The injection detector is a regex list. It is a tripwire, not a defence on its own; the real defence is that no tool can write.
- This implements the part of MCP that tools need, not the full protocol.

## License

MIT
