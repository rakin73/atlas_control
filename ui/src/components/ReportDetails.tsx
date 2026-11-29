import { useState } from "react";
import type { Entry } from "../report/library";
import { readableTime } from "../report/format";
import { Field, SourceUrl } from "./shared";

export function ReportDetails({ entry }: { entry: Entry }) {
  const { company, loaded } = entry;
  const { report } = loaded;
  const [showRaw, setShowRaw] = useState(false);
  return (
    <>
      <section aria-labelledby="sources-heading">
        <h3 id="sources-heading">Retained source responses</h3>
        <div className="inputs">
          {company.sources.map((source) => (
            <article className="card" key={source.role} aria-label={source.role}>
              <h4>{source.role}</h4>
              <dl>
                <Field name="Origin">
                  {source.origin === "sec_live" ? "Retrieved from the SEC" : "Test fixture"} (
                  <code>{source.origin}</code>)
                </Field>
                <Field name="Retrieved">
                  {readableTime(source.retrieved_at)} <code>{source.retrieved_at}</code>
                </Field>
                <Field name="Original URL">
                  <SourceUrl url={source.url} />
                </Field>
                <Field name="SHA-256">
                  <code>{source.sha256}</code>
                </Field>
              </dl>
            </article>
          ))}
        </div>
      </section>

      <section className="card" aria-labelledby="report-heading">
        <h3 id="report-heading">Report details</h3>
        <dl>
          <Field name="File">
            <code>{loaded.fileName}</code>
          </Field>
          <Field name="Status">
            <strong>{report.report_status}</strong>: {report.provisional_reason}
          </Field>
          <Field name="Cutoff (as_of)">
            <code>{report.as_of}</code>
          </Field>
          <Field name="Observed by cutoff">
            {company.observed_by_as_of
              ? "Yes, the report marks the data as retrieved by the cutoff"
              : "No, this is a reconstruction from a later retrieval"}
          </Field>
          <Field name="Specification">
            <code>{report.spec_version}</code>
          </Field>
          <Field name="Snapshot hash">
            <code>{company.snapshot_hash}</code>
          </Field>
          <Field name="Eligible forms">{report.configuration.eligible_forms.join(", ")}</Field>
          <Field name="Annual period length">
            {report.configuration.annual_period_days.join(" to ")} days
          </Field>
          <Field name="Stale after">
            {report.configuration.stale_after_months} months (research heuristic)
          </Field>
        </dl>
        <h4>Notices in the report</h4>
        <ul>
          {report.notices.map((notice, i) => (
            <li key={i}>{notice}</li>
          ))}
        </ul>
      </section>

      <section className="card" aria-labelledby="identity-heading">
        <h3 id="identity-heading">Company identity</h3>
        <p className="muted">As reported at retrieval, not historical.</p>
        <dl>
          <Field name="Name">{company.entity_name}</Field>
          <Field name="Ticker">{company.ticker}</Field>
          <Field name="Exchange">{company.exchange ?? "Not reported"}</Field>
          <Field name="CIK">
            <code>{company.cik}</code>
          </Field>
          <Field name="Observed">{readableTime(company.identity_observed_at)}</Field>
        </dl>
      </section>

      <details className="card" onToggle={(e) => setShowRaw(e.currentTarget.open)}>
        <summary>Exact report file contents</summary>
        {showRaw && (
          <pre tabIndex={0} aria-label="Report JSON">
            {loaded.contents}
          </pre>
        )}
      </details>
    </>
  );
}

export function Assessment({ entry }: { entry: Entry }) {
  return (
    <section className="card empty" aria-labelledby="assessment-heading">
      <h3 id="assessment-heading">No AI assessment exists yet</h3>
      <p>
        No analyst or critic has reviewed {entry.company.entity_name}. This report is a
        deterministic calculation. It contains no opinion, score or recommendation.
      </p>
      <p>
        Planned, not built: an independent analyst and critic comparison over the same evidence,
        after a metered model gateway exists and paid use is separately authorized.
      </p>
    </section>
  );
}
