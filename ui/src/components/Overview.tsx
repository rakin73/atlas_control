import type { Entry } from "../report/library";
import { readableTime } from "../report/format";
import { METRICS, type MetricId, type Period } from "../report/types";
import {
  COMPANY_REASON_TEXT,
  FLAG_TEXT,
  REASON_TEXT,
  type Meaning,
} from "../report/vocabulary";
import { FlagChips, Meanings, MetricValue, periodKey } from "./shared";

type OpenEvidence = (period: string, metric: MetricId, returnTo: string) => void;

const allFlags = (period: Period) => [
  ...new Set([...period.flags, ...period.metrics.flatMap((metric) => metric.flags)]),
];

function Knowledge({ entry }: { entry: Entry }) {
  const { company, loaded } = entry;
  const { periods } = company;
  const complete = periods.filter((p) => p.metrics.every((m) => m.status === "available")).length;
  return (
    <div className="knowledge">
      <section className="card" aria-labelledby="knows">
        <h3 id="knows">What this report shows</h3>
        <ul>
          {periods.length ? (
            <>
              <li>
                {periods.length} annual period{periods.length === 1 ? "" : "s"}, ending{" "}
                {periods[0].period_end} to {periods.at(-1)!.period_end}.
              </li>
              <li>
                All three metrics are available for {complete} of {periods.length}. The others say
                why.
              </li>
              <li>
                Select any result to see its input values, SEC accession numbers and source hashes.
              </li>
            </>
          ) : (
            <li>No annual results. See the reason below.</li>
          )}
        </ul>
      </section>
      <section className="card limits" aria-labelledby="cannot">
        <h3 id="cannot">What Atlas cannot do yet</h3>
        <ul>
          <li>No AI analyst or critic assessment exists.</li>
          <li>No recommendation, score, price, investment return or performance result.</li>
          <li>No live data. The report stops at its cutoff, {readableTime(loaded.report.as_of)}.</li>
          <li>Not verified: {loaded.report.provisional_reason}</li>
          {loaded.kind === "example" && (
            <li>
              Open as of 2026-11-29: human filing review and backup-retention confirmation.
            </li>
          )}
          <li>No trading, approvals or broker actions from this screen.</li>
        </ul>
      </section>
    </div>
  );
}

export function Overview({ entry, onOpen }: { entry: Entry; onOpen: OpenEvidence }) {
  const { company, loaded } = entry;
  const latest = company.periods.at(-1);
  const months = loaded.report.configuration.stale_after_months;
  const newestFirst = [...company.periods].reverse();
  const flagCodes = [...new Set(company.periods.flatMap(allFlags))].sort();
  const reasonCodes = [
    ...new Set(
      company.periods.flatMap((p) => p.metrics.flatMap((m) => m.reasons.map((r) => r.code))),
    ),
  ].sort();

  return (
    <>
      <Knowledge entry={entry} />

      {!latest ? (
        <section className="card empty" aria-labelledby="no-periods">
          <h3 id="no-periods">No annual results</h3>
          <Meanings items={company.reasons.map((code) => [code, COMPANY_REASON_TEXT[code]])} />
        </section>
      ) : (
        <>
          <section aria-labelledby="latest">
            <h3 id="latest">Latest annual period</h3>
            <p className="muted">
              {latest.period_start} to {latest.period_end} · {latest.period_days} days. At the
              cutoff it was{" "}
              {latest.flags.includes("STALE_PERIOD") ? <strong>stale</strong> : "not stale"} (
              {months}-month threshold). Freshness is not re-checked against today.
            </p>
            <div className="tiles">
              {METRICS.map((spec, i) => {
                const metric = latest.metrics[i];
                const id = `tile-${spec.id}`;
                return (
                  <button
                    key={spec.id}
                    id={id}
                    type="button"
                    className="tile"
                    onClick={() => onOpen(periodKey(latest), spec.id, id)}
                  >
                    <span className="tile-name">
                      {spec.short}
                      {spec.unit === "USD" ? " (USD)" : ""}
                    </span>
                    <MetricValue metric={metric} />
                    {metric.value !== undefined && spec.unit === "fraction" && (
                      <span className="raw">exact {metric.value}</span>
                    )}
                    <span className="tile-link">View evidence</span>
                  </button>
                );
              })}
            </div>
          </section>

          <section aria-labelledby="annual">
            <h3 id="annual">Annual periods</h3>
            <p className="muted">
              Newest first. NetIncomeLoss is in USD. Percentages are rounded for display; evidence
              shows the exact value. NetIncomeLoss / average Assets is not a shareholder return.
            </p>
            <table className="periods" role="table">
              <thead role="rowgroup">
                <tr role="row">
                  <th role="columnheader" scope="col">
                    Period ending
                  </th>
                  {METRICS.map((spec) => (
                    <th role="columnheader" scope="col" key={spec.id} className="figure">
                      {spec.short}
                      {spec.unit === "USD" ? " (USD)" : ""}
                    </th>
                  ))}
                  <th role="columnheader" scope="col">
                    Flags
                  </th>
                </tr>
              </thead>
              <tbody role="rowgroup">
                {newestFirst.map((period) => {
                  const key = periodKey(period);
                  return (
                    <tr role="row" key={key}>
                      <th role="rowheader" scope="row">
                        <span className="number">{period.period_end}</span>
                        <small>
                          from {period.period_start} · {period.period_days} days
                        </small>
                      </th>
                      {METRICS.map((spec, i) => {
                        const metric = period.metrics[i];
                        const id = `value-${key}-${spec.id}`;
                        return (
                          <td role="cell" key={spec.id} className="figure" data-label={spec.short}>
                            <button
                              type="button"
                              id={id}
                              className="cell"
                              onClick={() => onOpen(key, spec.id, id)}
                            >
                              <span className="sr-only">
                                {spec.short}, period ending {period.period_end}:{" "}
                              </span>
                              <MetricValue metric={metric} />
                              <span className="sr-only">. View evidence</span>
                            </button>
                          </td>
                        );
                      })}
                      <td role="cell" data-label="Flags">
                        <FlagChips flags={allFlags(period)} />
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
            {(flagCodes.length > 0 || reasonCodes.length > 0) && (
              <details className="card">
                <summary>What the flags and unavailable reasons mean</summary>
                <Meanings
                  items={[
                    ...reasonCodes.map((code): [string, Meaning] => [code, REASON_TEXT[code]]),
                    ...flagCodes.map((code): [string, Meaning] => [code, FLAG_TEXT[code]]),
                  ]}
                />
              </details>
            )}
          </section>
        </>
      )}
    </>
  );
}
