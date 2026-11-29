# Atlas Research: v0.2 Project Update and Team Handoff

**Prepared:** November 28, 2026  
**Owner:** Rakin Sarwar  
**Current deliverable:** `Atlas_Control_v0_2.zip`  
**Purpose:** Explain the changes since the original Atlas prototype and give a human or AI team an accurate starting point for continued development.

## 1. The vision remains the same

Atlas is intended to become an owner-directed investment research operation supported by specialized AI agents. The agents will collect evidence, analyze companies, challenge investment cases, test hypotheses, monitor developments, and prepare decisions for the owner to review.

The owner retains authority over capital commitments. Technical implementation choices are delegated to the engineering lead. The business should grow through demonstrated research quality, reliable operations, and sustainable economics.

The original ambition of eventually producing additional income remains a motivation, not a promised result or a monthly trading quota. Neither the original prototype nor v0.2 establishes investment profitability.

The main change is the implementation approach: Atlas now evaluates and reuses existing investment infrastructure instead of developing every component independently.

## 2. The architecture decision

The leading foundation is [virattt/ai-hedge-fund](https://github.com/virattt/ai-hedge-fund), integrated through a narrow, version-pinned bridge.

| Item | Evaluated value |
| --- | --- |
| Repository | `virattt/ai-hedge-fund` |
| Exact commit | `5c553b5222044f6a5527bd377b4104c50ee0ad28` |
| Package version declared at that commit | `2.7.2` |
| License declared there | MIT |
| Atlas integration release | Control v0.2 |

This upstream project already contains assessment, portfolio construction, risk constraints, order sizing, simulated fills, and paper-state infrastructure. Atlas can reuse those capabilities while maintaining its own approval requirements and evaluation standards.

The delivered package does not include the upstream repository. Its setup script downloads the source separately and checks out the evaluated commit. Changing that commit is an integration change requiring review and testing.

Other projects remain candidates for specific needs: TradingAgents for agentic research, FinRobot for research and valuation workflows, and OpenBB for data infrastructure. They are not integrated into v0.2. Combining them is not an immediate development objective.

## 3. What changed from v0.1

| Area | Original v0.1 | Current v0.2 |
| --- | --- | --- |
| Main purpose | Demonstrate an analyst, critic, and synthesis workflow | Demonstrate an approval-controlled paper-book workflow using actual upstream calculations |
| Upstream integration | Reference projects identified | Fixed upstream source integrated for assessment, sizing, risk checks, and simulated fills |
| Research inputs | Fictional evidence with fixed offline responses | Fictional instruments, prices, and fixed analyst signals |
| Approval records | No implemented approval interface | Local records bound to an exact proposal digest |
| Portfolio state | No persistent paper portfolio | SQLite book with revision checks and atomic updates |
| Duplicate protection | Not implemented | Reused proposals and concurrent duplicate recording are blocked |
| Research cache | Not implemented as a persistent Atlas component | Version-sensitive response cache with duplicate-worker protection |
| Cost accounting | Bounded calls in the prototype; no persistent dollar ledger | Reusable monthly reservation and actual-cost accounting, tested with simulated providers |
| Coding-assistant context | Architecture and development documents | Compact `CLAUDE.md` plus current-state, evaluation, and next-step documents |
| Verification | Ten original local tests | Twenty-eight Atlas control/integration tests; a separate subset of 108 upstream tests also passed |

These are successive engineering demonstrations, not a complete replacement of the research workflow by a production trading platform. Live provider access remains unverified.

## 4. What v0.2 actually does

The release has a repeatable synthetic demonstration:

1. Initialize a fictional $10,000 paper book.
2. Use the pinned upstream engine to assess two invented instruments with fixed demonstration signals.
3. Generate hypothetical orders and fills under explicit spread and commission assumptions.
4. Independently validate the proposed accounting and demo portfolio limits.
5. Save the complete preview, its digest, its expiry, and the portfolio version it used.
6. Require an approval record matching that exact preview before recording its result.
7. Update the local book, proposal status, and event journal in one SQLite transaction.

The manual workflow keeps approval and recording separate. The automated demo uses a clearly labeled `SIMULATED_DEMO_OPERATOR` to exercise the sequence without pretending a human approved an investment.

`commit-paper` records the frozen synthetic result already presented. It does not refresh prices, send orders, or communicate with a brokerage.

## 5. Why the approval boundary matters

Inspection of the evaluated upstream source found a confirmation step in the interactive terminal application. Background paper-run paths can advance the simulation without that screen. Atlas's owner-directed design therefore needs an approval record at the point where its own paper state changes.

The Atlas control binds approval to the complete proposal digest. The preview includes the upstream revision, policy version, prior book state, proposed orders, and hypothetical fills.

The wrapper rejects:

- A proposal without its exact approval record.
- An incorrect digest or modified payload.
- An expired proposal or approval.
- A rejected or previously recorded proposal.
- A proposal based on a portfolio version that has since changed.
- Accounting that does not reconcile to its hypothetical fills.
- A proposal violating the fixed synthetic policy.

The default preview lifetime is 15 minutes. An older proposal must be generated and reviewed again.

These controls apply only to Atlas's own workflow. Running the upstream application directly remains outside them. Local operator labels are not authenticated identities or digital signatures. A person or process with sufficient access to the local application and database can bypass or rewrite local records. Production owner authorization remains future work.

## 6. Research caching and token discipline

Atlas now has a persistent response-cache component. Cache identity includes the research role, provider, model, prompt version, policy version, and input hash. The calling application must include all relevant evidence and timing information in that input identity.

An identical completed request can reuse its recorded response. A second concurrent request for work already in progress is blocked rather than starting another worker. Changed inputs or versions produce a different identity.

The demonstration uses a fixed-response worker, calls it once, and then obtains a cache hit for the repeated request. This verifies the mechanism. It does not measure a reduction in a real Claude or OpenAI invoice.

Before enabling paid research, upstream model and data calls must be routed through a single bounded gateway. That integration has not been completed in v0.2.

The included `CLAUDE.md` provides short persistent project context. Detailed documents can be read when relevant. No Claude Code skill has been installed by this package.

## 7. Cost reservations and failure handling

The reusable research ledger can reserve estimated cost before admitting a worker, compare reservations with a configured monthly budget, and record actual cost returned by the worker. Accounting uses integer USD cents.

If a worker fails with an uncertain outcome, its reservation is retained and automatic retry is blocked. If reported cost exceeds the reservation, the actual amount is recorded and the request is marked for reconciliation. These behaviors help prevent silent repeated spending.

A reservation is not a guarantee of a provider's final bill. Paid integration still requires conservative estimates, bounded requests, verified usage records, account-level spending controls, reconciliation, and a rounding policy for very small costs. The current callbacks are trusted application code and simulated providers; they are not an unrestricted agent execution environment.

## 8. Validation evidence

| Verification | Result and scope |
| --- | --- |
| Selected upstream tests | 108 passed, covering risk, paper broker, ledger, paper advancement, backtesting, and timing |
| Atlas tests | 28 passed, including the actual pinned upstream bridge |
| Installation | Setup passed using an isolated Python 3.12 environment on Linux |
| Default source-download path | Fresh upstream download, pinned checkout, tests, and demo passed |
| Demo behavior | Unapproved recording blocked; simulated approval accepted; exact preview recorded |
| Cache behavior | One fixed-response worker call followed by a cache hit |
| Actual model calls during the demo | Zero |
| Paid market-data calls during the demo | Zero |

The upstream tests used network blocking and had API-key environment variables removed for that test process. They were a selected subset, not the entire repository suite or a security audit.

Mac and Windows setup instructions are included, but those operating systems were not tested here. Passing software tests does not establish investment performance or readiness for real capital.

## 9. What is still unfinished

The current release does not provide:

- Automated official-source financial ingestion or licensed live market data.
- Automatic verification that a cited excerpt supports a generated claim.
- Real OpenAI/Claude research comparisons or verified API billing.
- A financial strategy with demonstrated investment advantage.
- Forward paper decisions recorded before future market prices arrive.
- An authenticated owner approval service or protected execution service.
- Broker connectivity, partial-fill handling, or real-account reconciliation.
- An independently anchored audit store.
- A deployed dashboard, scheduler, or unattended investment operation.

Hash-linked local events can reveal some modifications, but an administrator can rebuild or truncate a local history. SQLite atomicity protects local recording, not external broker submission.

The bridge also uses a small private-field restoration shim to initialize upstream simulated holdings. The fixed revision and integration tests guard that compatibility assumption; an upstream upgrade must not be treated as automatically safe.

## 10. Next development sequence

| Priority | Work | Evidence required before expansion |
| --- | --- | --- |
| 1 | Official-source snapshots and provenance | Raw artifacts, source IDs, availability times, and revisions can be reconstructed |
| 2 | Deterministic financial-screen baseline | A documented rule can be tested reproducibly against appropriate comparisons |
| 3 | One metered provider gateway | Every paid path is bounded, recorded, cached appropriately, and reconciled |
| 4 | Independent analyst/critic experiment | Accuracy, dissent, citation support, usefulness, latency, and cost can be compared |
| 5 | Forward paper workflow | Decisions are recorded before outcomes; later executable proposals respect current conditions and renewed approvals |
| 6 | Authenticated approvals and protected execution | Identity, expiry, replay protection, reconciliation, and incident handling are tested |
| 7 | Optional restricted live pilot | Research evidence and explicit funded-execution authorization justify its limits |

Routine engineering choices remain delegated. External spending, account creation, and real capital commitments are separate decisions. No development date or successful synthetic demo automatically authorizes them.

## 11. Getting started with the new package

Keep the original prototype and vision document for reference. Extract `Atlas_Control_v0_2.zip` into a new folder and open a terminal in its `atlas_control` directory.

Mac/Linux:

```bash
python3 setup_atlas.py
```

Windows PowerShell:

```powershell
py setup_atlas.py
```

The setup needs Git, Python 3.11 or newer, and internet access for source/package downloads. It creates an isolated Python environment, fetches the evaluated upstream source, runs Atlas's tests, and produces an offline demonstration. No API keys or brokerage accounts are needed.

For manual approval commands and environment-specific Python paths, follow the included `README.md`.

## 12. Handoff map

| File | Use |
| --- | --- |
| `README.md` | Installation, commands, and release boundaries |
| `CLAUDE.md` | Compact coding-assistant context |
| `control.py` | Approval records, SQLite book, event history, cache, and reservations |
| `policy.py` | Independent synthetic accounting and risk checks |
| `upstream.py` | Source-version checks and upstream simulation bridge |
| `atlas_control.py` | Manual CLI and automated synthetic demo |
| `setup_atlas.py` | Source download and environment verification |
| `docs/CURRENT_STATE.md` | Short current-state handoff |
| `docs/EVALUATION.md` | Inspection findings, validation scope, and limitations |
| `docs/NEXT_STEPS.md` | Ordered engineering backlog |
| `ATLAS_RESEARCH_VISION.md` | Original long-term vision, delivered separately |

This update supersedes the original vision document's implementation-status description where they differ. It does not replace the original company vision. Contributors should use the current code and v0.2 evaluation record for implementation claims, and preserve the distinction between a working engineering demonstration and a validated investment business.
