import { groupDigits, percent, secLink } from "../report/format";
import type { Metric, MetricFlag, PeriodFlag } from "../report/types";
import { FLAG_TEXT, REASON_TEXT, ROLE_TEXT, type Meaning } from "../report/vocabulary";

export function reasonLabel({ code, input }: Metric["reasons"][number]): string {
  const name = REASON_TEXT[code].short;
  return input ? `${name} (${ROLE_TEXT[input].toLowerCase()})` : name;
}

/** A formatted value, or why there is none. Never a stand-in zero. */
export function MetricValue({ metric }: { metric: Metric }) {
  if (metric.value === undefined) {
    return (
      <span className="unavailable">
        <strong>Unavailable</strong>
        {metric.reasons.map((reason) => (
          <small key={`${reason.code}-${reason.input}`}>{reasonLabel(reason)}</small>
        ))}
      </span>
    );
  }
  return (
    <span className="number">
      {metric.unit === "USD" ? groupDigits(metric.value) : percent(metric.value)}
    </span>
  );
}

export function FlagChips({ flags }: { flags: (PeriodFlag | MetricFlag)[] }) {
  if (!flags.length) return <span className="muted">None</span>;
  return (
    <ul className="chips">
      {flags.map((flag) => (
        <li key={flag} title={FLAG_TEXT[flag].detail}>
          {FLAG_TEXT[flag].short}
        </li>
      ))}
    </ul>
  );
}

export function Meanings({ items }: { items: [string, Meaning][] }) {
  return (
    <dl className="meanings">
      {items.map(([code, meaning]) => (
        <div key={code}>
          <dt>
            {meaning.short} <code>{code}</code>
          </dt>
          <dd>{meaning.detail}</dd>
        </div>
      ))}
    </dl>
  );
}

export function SourceUrl({ url }: { url: string }) {
  const href = secLink(url);
  if (!href) {
    return (
      <span>
        <code>{url}</code> <span className="muted">(shown as text, not a web link)</span>
      </span>
    );
  }
  return (
    <a href={href} target="_blank" rel="noopener noreferrer" referrerPolicy="no-referrer">
      {url}
    </a>
  );
}

export function Field({ name, children }: { name: string; children: React.ReactNode }) {
  return (
    <div className="field">
      <dt>{name}</dt>
      <dd>{children}</dd>
    </div>
  );
}

export const periodKey = (period: { period_start: string; period_end: string }) =>
  `${period.period_start}_${period.period_end}`;
