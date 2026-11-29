# Simulated research gateway

`research_gateway.py` is the bounded request/receipt layer over `Journal.research` in `control.py`. The synthetic `atlas_control.py demo` now uses it. This is a prerequisite implementation for later agent research, not a paid-provider integration or a completed analyst/critic system.

## Implemented contract

1. `ResearchGateway.run` accepts an analyst, critic or synthesis role, a prompt, JSON evidence, a timezone-aware cutoff, and explicit prompt/policy versions. It freezes the serialized request before invoking the handler. A cutoff labels and versions the request; it does not prove the evidence was available then or that claims are true.
2. Admission checks the input UTF-8 byte limit and conservative per-call reservation before running the handler. The existing SQLite transaction reserves against the configured UTC-month budget before leaving the transaction. Missing budgets block even free fixture calls.
3. The only adapter is `SimulatedAdapter`. Its input-token convention is **one serialized UTF-8 byte per fixture input token**. This is not a Claude/OpenAI tokenizer or an estimate of their prices. Output-token usage is supplied by the trusted fixture handler; no real model enforces that limit. The handler receives the declared output-token cap, and the gateway rejects reported over-limit output, including zero-cost calls.
4. The rate card uses invented integer USD cents per million tokens. Reservation uses the known fixture input count plus the maximum output tokens. Rated cost uses reported input/output usage, rounding the combined amount upward once to whole cents. Each response receipt records usage, rates in its identity, reservation, fixture request ID, status and response hash. These are simulated rated costs, not a vendor invoice.
5. Cache identity includes actual serialized prompt/evidence/cutoff, role, provider/model, prompt/policy/gateway/adapter/tokenizer versions, complete rate values and all limits. A version label alone cannot hide changed prompts, rates or limits. Equivalent JSON key order and equivalent UTC cutoffs reuse the cache. Exact immutable evidence can reuse a receipt across months; cache reuse charges zero new call cost and retains the original receipt/cost.
6. A missing or unusable usage receipt, exception or interruption leaves the reservation `UNCERTAIN` in the journal and blocks automatic retry of that identity. Other requests still undergo the existing monthly-budget check; this is not an account-wide vendor shutdown switch.
7. If usage can be rated but the result is oversized, invalid JSON, over the reported token limit, has an invalid request ID or mismatched fixture input count, the receipt records the reason and cost without returning or caching the rejected response body. A rejected receipt is retained and repeat requests remain rejected without another handler call. A journal row marked `DONE` means accounting completed, not that the gateway accepted its output; inspect the receipt status too.
8. A cost above its reservation is recorded as `OVERRUN` by the journal and blocked. No failed or uncertain outcome automatically reruns a request or increases a budget. There is no reconciliation mutation in this gateway; manual investigation and a separately reviewed reconciliation procedure are needed.

The journal is a local SQLite record. It is not an authenticated or independently anchored audit trail. Handlers are trusted application code: this module does not sandbox Python, deny arbitrary networking by injected callbacks, preempt a hung callback, authenticate usage, or validate financial claims. The demonstration CLI blocks sockets; tests also deny socket connections. No vendor SDK, endpoint, secret, paid mode, upstream inference path or frontend API route is added. Existing upstream paid paths are **not** covered by this gateway and must remain disabled.

## Run it

From a configured Python checkout, run the existing synthetic demo:

```bash
.venv/bin/python atlas_control.py demo --out runs
```

It creates a new local journal and summary, invokes one free fixed-response fixture, then reuses its receipt. The summary includes `gateway_receipt`, `fixture_worker_calls: 1`, `second_request_cached: true`, and `real_model_calls: 0`. The receipt is labeled `SIMULATED`; it is not a Microsoft memo. No real bill is generated. The demo's budget is fictional and grants no spending authority.

Run gateway tests or the full suite:

```bash
.venv/bin/python -m unittest discover -s tests -p 'test_research_gateway.py' -v
.venv/bin/python -m unittest discover -s tests -v
```

## Next acceptance gates

- Human E1–E8 filing verification and owner backup-retention confirmation remain open. Keep financial-screen reports PROVISIONAL.
- Produce the first offline Microsoft draft against [the memo evidence contract](MICROSOFT_MEMO_EVIDENCE.md), with claim-level citations, independently calculated ratios, explicit unresolved questions and a separately recorded review. Do not manufacture an analyst/critic assessment from the fixed-response demo.
- Before any paid mode: separately authorize the provider/account/budget; implement vendor token counting and bounded SDK requests/timeouts, verified usage and invoice reconciliation, immutable adapter/request settings, conservative current pricing including any extra billable categories, and route every billable path through that reviewed boundary. Do not reuse fixture byte counts or invented rates for a vendor.
- Before independent-agent evaluation: pin identical evidence, separate initial analyst/critic conclusions, preserve dissent, evaluate citation entailment and unsupported claims, and expose genuine run receipts in React. The deployed UI has no gateway/backend connection yet.
