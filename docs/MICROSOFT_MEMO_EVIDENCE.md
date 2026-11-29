# Microsoft research memo evidence requirements

Draft for the first offline end-to-end memo. The question is what Microsoft's filings support about annual net income, asset growth and net income relative to average assets, and which periods or comparisons the evidence leaves unresolved.

## Evidence to pin

| Evidence | Requirement |
|---|---|
| Issuer and cutoff | Microsoft, CIK `0000789019`, ticker MSFT as recorded at retrieval. Use `2026-11-29T04:30:00+00:00` for the first reproducible run. Record both retrieval times and carry the coverage warning. |
| Baseline | Use spec 0.2 and Microsoft snapshot `d8672f42114703fef5ca444c027c95fa6506ee568f5a893fc822909ebbe81465`. Pin the accepted screen commit and the report SHA-256 before a final memo. Until acceptance, label the baseline and any draft interpretation provisional. |
| Primary filings | Retain filing references for every material claim. Start with E2 for the latest annual values, E5 and E6a/E6b for eligibility and changed availability, and E8 for later repeats and a common anchor. Use original 10-K and 10-K/A statements and, for a flag explanation, cite the excluded disclosure separately. |
| Citation record | For each input record accession, form, statement or table, line item, unit, period dates, filing and availability times, source URL, and content hash where retained. Tie numerical claims to the exact JSON metric and include the common anchor for each ratio. |
| Coverage | Report annual-period counts, available counts per metric, unavailable reasons, and material flags. Explain missing balances and inconsistent vintage, with examples. Include the scope limitation of parent net income divided by consolidated assets where noncontrolling interests are material. |
| Context beyond the screen | Any claim about segments, business drivers, cash flow or accounting changes needs a precise filing passage or a separately pinned dataset available by the cutoff. Omit claims with missing evidence or label them as open questions. |

## Memo acceptance checks

1. Reproduce the machine-readable report from the pinned raw evidence and preserve its hash and run arguments. Carry availability reasons, coverage warnings and reconstruction warnings where applicable.
2. Trace every material quantitative claim to its input and original filing. Check units, sign, fiscal dates, cutoff, and shared anchor. Independently recompute quoted ratios and any comparison used in the memo.
3. Label reported facts, calculations and interpretations. For each material interpretation, cite its evidence, give a plausible alternative where supported, and state what evidence would resolve uncertainty. Record disagreements and unsupported claims in the review notes.
4. Review the memo for cutoff leakage and unsupported causal, valuation or investment-performance claims. Keep the output research-only, with no recommendations, orders or capital approvals. Produce the first draft and review offline with retained evidence and manual or simulated steps. Paid calls and trading remain outside this work.
