# Ordered development backlog

1. Official financial-source ingestion. Offline schema, raw/normalized storage, availability and retrieval times, content hashes and fixture tests exist. Microsoft and Apple `Assets`/`NetIncomeLoss` responses are validated, with regression tests from extracts. Remaining: wider company, concept and filer coverage; older submissions pages; first-observed time and change reporting across retrievals. Add licensed market-data access only after its cost and terms are established.
2. A prespecified, deterministic financial-screen baseline. Implemented per `FINANCIAL_SCREEN_SPEC.md`; reports stay provisional until checked against filings. Compare the agent workflow against this baseline; do not assume more agents improve decisions.
3. One metered provider gateway: reserve conservative call cost, limit input/output, cache exact versioned evidence, record vendor usage and actual cost, and fail closed on uncertain outcomes. Route every paid model/data path through it before enabling paid mode.
4. Independent analyst/critic experiment with identical evidence and bounded synthesis. Evaluate citation entailment, unsupported claims, dissent, cost and latency. Use a static fixture for automated regression tests and a separately labeled current-data evaluation.
5. Forward paper workflow: timestamp research before future prices arrive, then form a new time-limited executable proposal at known quotes. Any changed action, policy, evidence, account state or quote condition requires an appropriate renewed approval. The frozen synthetic receipt in v0.2 is not this forward system.
6. Authenticated owner approval service, protected execution service, independent audit anchoring, reconciliation and incident exercises. Local CLI labels are insufficient for real account authorization.
7. Only after evidence and explicit funded-execution authorization: consider a restricted live pilot. No development date or positive toy test authorizes it.

Routine implementation choices are delegated. External spending, account creation and real capital commitments are not authorized by these backlog items.
