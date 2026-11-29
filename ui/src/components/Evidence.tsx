import type { Entry } from "../report/library";
import { groupDigits, readableTime } from "../report/format";
import { METRICS, type Company, type Input, type Metric, type MetricId } from "../report/types";
import { FLAG_TEXT, REASON_TEXT, ROLE_TEXT } from "../report/vocabulary";
import { Field, Meanings, MetricValue, periodKey, reasonLabel, SourceUrl } from "./shared";

function Accessions({ list, empty }: { list: string[]; empty: string }) {
  if (!list.length) return <span className="muted">{empty}</span>;
  return (
    <ul className="plain">
      {list.map((accession) => (
        <li key={accession}>
          <code>{accession}</code>
        </li>
      ))}
    </ul>
  );
}

function InputCard({ input, company }: { input: Input; company: Company }) {
  const income = input.role === "net_income";
  const title = ROLE_TEXT[input.role];
  const source =
    input.value === undefined ? undefined : company.sources.find((s) => s.url === input.source_url);
  return (
    <article className="card input" aria-label={title}>
      <h4>{title}</h4>
      <p className="input-value">
        {input.value === undefined ? (
          <strong className="unavailable">No value selected</strong>
        ) : (
          <span className="number">
            {groupDigits(input.value)} {input.unit}
          </span>
        )}
      </p>
      <dl>
        <Field name="Concept">
          <code>{input.concept}</code>
        </Field>
        <Field name={income ? "Period" : "Balance date"}>
          {income ? `${input.period_start} to ${input.period_end}` : input.period_end}
        </Field>
        {input.value === undefined ? (
          <Field name="Conflicting filings">
            <Accessions list={input.conflicting_documents} empty="None listed" />
          </Field>
        ) : (
          <>
            <Field name="Exact value">
              <code>{input.value}</code>
            </Field>
            <Field name="Filing (accession)">
              <code>{input.document_id}</code>
            </Field>
            <Field name="Form">{input.form}</Field>
            <Field name="Filed">{input.filed_date}</Field>
            <Field name="Accepted by SEC">
              {input.accepted_at ? readableTime(input.accepted_at) : "Not available"}
            </Field>
            <Field name="Treated as available">{readableTime(input.available_at)}</Field>
            <Field name="Filings tied at that time">
              <Accessions list={input.tied_documents} empty="None" />
            </Field>
            <Field name="Value content hash">
              <code>{input.content_hash}</code>
            </Field>
            <Field name="Original URL">
              <SourceUrl url={input.source_url} />
            </Field>
            {source && (
              <>
                <Field name="Response retrieved">{readableTime(source.retrieved_at)}</Field>
                <Field name="Response SHA-256">
                  <code>{source.sha256}</code>
                </Field>
              </>
            )}
          </>
        )}
      </dl>
    </article>
  );
}

function anchorNote(metric: Metric): string {
  if (metric.inputs.length === 1) return "Not required: this metric has a single input.";
  return "None listed, because the metric is unavailable.";
}

interface Props {
  entry: Entry;
  period: string;
  metric: MetricId;
  onSelect: (period: string, metric: MetricId) => void;
  onBack: () => void;
}

export function Evidence({ entry, period: wanted, metric: metricId, onSelect, onBack }: Props) {
  const { company } = entry;
  const period = company.periods.find((p) => periodKey(p) === wanted) ?? company.periods.at(-1);
  if (!period) {
    return (
      <section className="card empty">
        <h3 id="evidence-heading" tabIndex={-1}>
          No evidence to show
        </h3>
        <p>This report lists no annual period for {company.entity_name}.</p>
      </section>
    );
  }
  const metric = period.metrics.find((m) => m.id === metricId)!;
  const flags = [...period.flags, ...metric.flags];

  return (
    <>
      <div className="controls">
        <button type="button" className="secondary" onClick={onBack}>
          Back to annual results
        </button>
        <label>
          Annual period
          <select value={periodKey(period)} onChange={(e) => onSelect(e.target.value, metricId)}>
            {[...company.periods].reverse().map((p) => (
              <option key={periodKey(p)} value={periodKey(p)}>
                {p.period_start} to {p.period_end}
              </option>
            ))}
          </select>
        </label>
        <label>
          Metric
          <select
            value={metricId}
            onChange={(e) => onSelect(periodKey(period), e.target.value as MetricId)}
          >
            {METRICS.map((spec) => (
              <option key={spec.id} value={spec.id}>
                {spec.short}
              </option>
            ))}
          </select>
        </label>
      </div>

      <section className="card result" aria-labelledby="evidence-heading">
        <h3 id="evidence-heading" tabIndex={-1}>
          {metric.label}
        </h3>
        <p className="muted">
          {company.entity_name} ·{" "}
          <span className="nowrap">
            {period.period_start} to {period.period_end}
          </span>{" "}
          · {period.period_days} days
        </p>
        <p className="headline">
          <MetricValue metric={metric} />
          {metric.value !== undefined && metric.unit === "USD" && <span> USD</span>}
        </p>
        {metric.value !== undefined ? (
          <p>
            Exact value in the report: <code>{metric.value}</code> ({metric.unit})
          </p>
        ) : (
          <>
            <h4>Why it is unavailable</h4>
            <ul className="reasons">
              {metric.reasons.map((reason) => (
                <li key={`${reason.code}-${reason.input}`}>
                  <strong>{reasonLabel(reason)}.</strong> {REASON_TEXT[reason.code].detail}{" "}
                  <code>{reason.code}</code>
                </li>
              ))}
            </ul>
          </>
        )}
        <h4>Common anchor filings</h4>
        <p className="muted">Filings that report every input of a ratio at its selected value.</p>
        <Accessions list={metric.anchors} empty={anchorNote(metric)} />
        <h4>Flags</h4>
        {flags.length ? (
          <Meanings items={flags.map((flag) => [flag, FLAG_TEXT[flag]])} />
        ) : (
          <p className="muted">No flags on this period or metric.</p>
        )}
      </section>

      <section aria-labelledby="inputs-heading">
        <h3 id="inputs-heading">Source inputs</h3>
        <p className="muted">
          Original URLs open the SEC's current response, which may differ from the retained one
          identified by its SHA-256.
        </p>
        <div className="inputs">
          {metric.inputs.map((input) => (
            <InputCard key={input.role} input={input} company={company} />
          ))}
        </div>
      </section>
    </>
  );
}
