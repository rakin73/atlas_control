// Structural validation of an imported report. It fails closed: anything the spec 0.2 output
// would not contain is rejected. It checks shape and internal consistency only. It recalculates
// no metric and cannot show that values, hashes or origins are genuine.
import {
  COMPANY_REASONS,
  METRIC_FLAGS,
  METRICS,
  PERIOD_FLAGS,
  REASONS,
  SPEC_VERSION,
  WARNINGS,
  type Report,
} from "./types";

export class ReportError extends Error {}

type Fields = Record<string, unknown>;

const SHA256 = /^[0-9a-f]{64}$/;
const ACCESSION = /^\d{10}-\d{2}-\d{6}$/;
const CIK = /^\d{10}$/;
const DECIMAL = /^-?\d{1,64}(\.\d{1,64})?$/;
const DATE = /^\d{4}-\d{2}-\d{2}$/;
const TIME = /^(\d{4}-\d{2}-\d{2})T([01]\d|2[0-3]):[0-5]\d:[0-5]\d(\.\d{1,6})?(Z|[+-]\d{2}:\d{2})$/;
const ELIGIBLE_FORMS = ["10-K", "10-K/A"];
const ANNUAL_DAYS = [350, 380];

function fail(path: string, problem: string): never {
  throw new ReportError(`${path || "report"} ${problem}`);
}

/** Quote untrusted text inside an error message, bounded so a hostile file cannot flood the page. */
function quote(value: unknown): string {
  const text = typeof value === "string" ? value : (JSON.stringify(value) ?? String(value));
  return `"${text.length > 60 ? `${text.slice(0, 60)}…` : text}"`;
}

function isObject(value: unknown): value is Fields {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function object(value: unknown, path: string, keys: readonly string[]): Fields {
  if (!isObject(value)) fail(path, "must be an object");
  for (const key of keys) {
    if (!Object.hasOwn(value, key)) fail(path ? `${path}.${key}` : key, "is missing");
  }
  for (const key of Object.keys(value)) {
    if (!keys.includes(key)) fail(path, `has an unexpected field ${quote(key)}`);
  }
  return value;
}

function list(value: unknown, path: string, min = 0, max = 1000): unknown[] {
  if (!Array.isArray(value)) fail(path, "must be a list");
  if (value.length < min || value.length > max) {
    fail(path, `must have ${min === max ? min : `${min} to ${max}`} entries, found ${value.length}`);
  }
  return value;
}

function text(value: unknown, path: string, max = 2000): string {
  if (typeof value !== "string" || !value.trim()) fail(path, "must be non-empty text");
  if (value.length > max) fail(path, `is longer than ${max} characters`);
  return value;
}

function match(value: unknown, path: string, pattern: RegExp, expected: string): string {
  if (typeof value !== "string" || !pattern.test(value)) {
    fail(path, `must be ${expected}, found ${quote(value)}`);
  }
  return value;
}

function oneOf<T extends string>(value: unknown, path: string, allowed: readonly T[]): T {
  if (!allowed.includes(value as T)) {
    fail(path, `must be one of ${allowed.join(", ")}; found ${quote(value)}`);
  }
  return value as T;
}

function codes<T extends string>(value: unknown, path: string, allowed: readonly T[]): T[] {
  const found = list(value, path).map((item, i) => oneOf(item, `${path}[${i}]`, allowed));
  if (new Set(found).size !== found.length) fail(path, "repeats a code");
  return found;
}

function realDate(day: string): boolean {
  const parsed = new Date(`${day}T00:00:00Z`);
  return !Number.isNaN(parsed.getTime()) && parsed.toISOString().startsWith(day);
}

function date(value: unknown, path: string): string {
  const day = match(value, path, DATE, "a YYYY-MM-DD date");
  if (!realDate(day)) fail(path, `is not a real date: ${quote(day)}`);
  return day;
}

function dayNumber(day: string): number {
  // Parse validated calendar dates at UTC midnight so local daylight saving cannot change the count.
  return Date.parse(`${day}T00:00:00Z`) / 86_400_000;
}

function time(value: unknown, path: string): string {
  const moment = match(value, path, TIME, "a timestamp with a timezone");
  if (!realDate(moment.slice(0, 10))) fail(path, `is not a real date: ${quote(moment)}`);
  return moment;
}

function accessions(value: unknown, path: string, min = 0): string[] {
  return list(value, path, min).map((item, i) =>
    match(item, `${path}[${i}]`, ACCESSION, "an SEC accession number"),
  );
}

function checkInput(
  value: unknown,
  path: string,
  role: string,
  period: { start: string; end: string },
  sourceUrls: Set<string>,
): Fields {
  if (!isObject(value)) fail(path, "must be an object");
  const base = ["role", "concept", "unit", "period_start", "period_end"];
  const selected = Object.hasOwn(value, "value");
  const input = object(
    value,
    path,
    selected
      ? [
          ...base,
          "value",
          "document_id",
          "form",
          "filed_date",
          "accepted_at",
          "available_at",
          "content_hash",
          "source_url",
          "tied_documents",
        ]
      : [...base, "conflicting_documents"],
  );
  oneOf(input.role, `${path}.role`, [role]);
  const income = role === "net_income";
  oneOf(input.concept, `${path}.concept`, [income ? "us-gaap:NetIncomeLoss" : "us-gaap:Assets"]);
  oneOf(input.unit, `${path}.unit`, ["USD"]);
  const end = date(input.period_end, `${path}.period_end`);
  // Evidence must belong to the period it is shown under.
  if (role === "beginning_assets" ? dayNumber(period.start) - dayNumber(end) !== 1 : end !== period.end) {
    fail(`${path}.period_end`, `does not belong to the period ${period.start} to ${period.end}`);
  }
  if (income) {
    if (input.period_start !== period.start) {
      fail(`${path}.period_start`, "does not match the annual period start");
    }
  } else if (input.period_start !== null) {
    fail(`${path}.period_start`, "must be null for a balance");
  }
  if (!selected) {
    accessions(input.conflicting_documents, `${path}.conflicting_documents`);
    return input;
  }
  match(input.value, `${path}.value`, DECIMAL, "an exact decimal in text form");
  const cited = match(input.document_id, `${path}.document_id`, ACCESSION, "an SEC accession number");
  oneOf(input.form, `${path}.form`, ELIGIBLE_FORMS);
  date(input.filed_date, `${path}.filed_date`);
  if (input.accepted_at !== null) time(input.accepted_at, `${path}.accepted_at`);
  time(input.available_at, `${path}.available_at`);
  match(input.content_hash, `${path}.content_hash`, SHA256, "a SHA-256 hash");
  if (!accessions(input.tied_documents, `${path}.tied_documents`, 1).includes(cited)) {
    fail(`${path}.tied_documents`, "does not include the cited filing");
  }
  if (!sourceUrls.has(input.source_url as string)) {
    fail(`${path}.source_url`, "is not one of this company's listed sources");
  }
  return input;
}

function checkPeriod(value: unknown, path: string, sourceUrls: Set<string>): Fields {
  const period = object(value, path, ["period_start", "period_end", "period_days", "flags", "metrics"]);
  const start = date(period.period_start, `${path}.period_start`);
  const end = date(period.period_end, `${path}.period_end`);
  if (start > end) fail(path, "starts after it ends");
  if (!Number.isInteger(period.period_days) || (period.period_days as number) < 1) {
    fail(`${path}.period_days`, "must be a positive whole number");
  }
  const days = dayNumber(end) - dayNumber(start) + 1;
  if (period.period_days !== days) {
    fail(`${path}.period_days`, "does not match the inclusive count of its dates");
  }
  if (days < ANNUAL_DAYS[0] || days > ANNUAL_DAYS[1]) {
    fail(path, `must span ${ANNUAL_DAYS.join(" to ")} days for an annual period`);
  }
  codes(period.flags, `${path}.flags`, PERIOD_FLAGS);
  const inputsByRole = new Map<string, string>();
  list(period.metrics, `${path}.metrics`, METRICS.length, METRICS.length).forEach((item, i) => {
    const spec = METRICS[i];
    const at = `${path}.metrics[${i}]`;
    if (!isObject(item)) fail(at, "must be an object");
    const status = oneOf(item.status, `${at}.status`, ["available", "unavailable"]);
    const available = status === "available";
    if (!available && Object.hasOwn(item, "value")) {
      fail(at, "is unavailable but carries a value");
    }
    const metric = object(item, at, [
      "id",
      "label",
      "unit",
      "status",
      "reasons",
      "flags",
      "anchors",
      "inputs",
      ...(available ? ["value"] : []),
    ]);
    oneOf(metric.id, `${at}.id`, [spec.id]);
    oneOf(metric.label, `${at}.label`, [spec.label]);
    oneOf(metric.unit, `${at}.unit`, [spec.unit]);
    codes(metric.flags, `${at}.flags`, METRIC_FLAGS);
    const anchors = accessions(metric.anchors, `${at}.anchors`);
    const reasons = list(metric.reasons, `${at}.reasons`).map((entry, j) => {
      const reason = object(entry, `${at}.reasons[${j}]`, ["code", "input"]);
      oneOf(reason.code, `${at}.reasons[${j}].code`, REASONS);
      if (reason.input !== null) {
        oneOf(reason.input, `${at}.reasons[${j}].input`, spec.roles);
      }
      return reason;
    });
    const inputs = list(metric.inputs, `${at}.inputs`, spec.roles.length, spec.roles.length).map(
      (entry, j) => checkInput(entry, `${at}.inputs[${j}]`, spec.roles[j], { start, end }, sourceUrls),
    );
    for (const input of inputs) {
      const role = input.role as string;
      const same = JSON.stringify(input, Object.keys(input).sort());
      if (inputsByRole.has(role) && inputsByRole.get(role) !== same) {
        fail(`${at}.inputs`, `shows different ${role} evidence from another metric in this period`);
      }
      inputsByRole.set(role, same);
    }
    if (!available) {
      if (!reasons.length) fail(`${at}.reasons`, "must explain why the metric is unavailable");
      if (anchors.length) fail(`${at}.anchors`, "must be empty for an unavailable metric");
      return;
    }
    match(metric.value, `${at}.value`, DECIMAL, "an exact decimal in text form");
    if (reasons.length) fail(`${at}.reasons`, "must be empty for an available metric");
    if (inputs.some((input) => !Object.hasOwn(input, "value"))) {
      fail(`${at}.inputs`, "must all have values for an available metric");
    }
    if (spec.roles.length > 1 && !anchors.length) {
      fail(`${at}.anchors`, "must name a common filing for an available ratio");
    }
    if (spec.roles.length === 1 && metric.value !== inputs[0].value) {
      fail(`${at}.value`, "differs from its only input");
    }
  });
  return period;
}

function checkCompany(value: unknown, path: string): string {
  const company = object(value, path, [
    "cik",
    "entity_name",
    "ticker",
    "exchange",
    "identity_observed_at",
    "snapshot_hash",
    "sources",
    "observed_by_as_of",
    "latest_annual_period_end",
    "warnings",
    "reasons",
    "periods",
  ]);
  const cik = match(company.cik, `${path}.cik`, CIK, "a 10-digit CIK");
  text(company.entity_name, `${path}.entity_name`, 200);
  text(company.ticker, `${path}.ticker`, 20);
  if (company.exchange !== null) text(company.exchange, `${path}.exchange`, 60);
  time(company.identity_observed_at, `${path}.identity_observed_at`);
  match(company.snapshot_hash, `${path}.snapshot_hash`, SHA256, "a SHA-256 hash");

  const roles = ["companyfacts", "submissions"] as const;
  const sources = list(company.sources, `${path}.sources`, 2, 2).map((item, i) => {
    const at = `${path}.sources[${i}]`;
    const source = object(item, at, ["role", "origin", "url", "sha256", "retrieved_at"]);
    oneOf(source.role, `${at}.role`, [roles[i]]);
    const origin = oneOf(source.origin, `${at}.origin`, ["fixture", "sec_live"]);
    const url = text(source.url, `${at}.url`, 500);
    const expected =
      roles[i] === "companyfacts"
        ? `https://data.sec.gov/api/xbrl/companyfacts/CIK${cik}.json`
        : `https://data.sec.gov/submissions/CIK${cik}.json`;
    if (origin === "sec_live" ? url !== expected : !url.startsWith("fixture://")) {
      fail(`${at}.url`, `does not match its origin ${origin}: ${quote(url)}`);
    }
    match(source.sha256, `${at}.sha256`, SHA256, "a SHA-256 hash");
    time(source.retrieved_at, `${at}.retrieved_at`);
    return source;
  });
  if (typeof company.observed_by_as_of !== "boolean") {
    fail(`${path}.observed_by_as_of`, "must be true or false");
  }
  const warnings = codes(company.warnings, `${path}.warnings`, WARNINGS);
  const reasons = codes(company.reasons, `${path}.reasons`, COMPANY_REASONS);
  const sourceUrls = new Set(sources.map((source) => source.url as string));
  const periods = list(company.periods, `${path}.periods`, 0, 200).map((item, i) =>
    checkPeriod(item, `${path}.periods[${i}]`, sourceUrls),
  );

  const order = periods.map((p) => `${p.period_end as string} ${p.period_start as string}`);
  if (order.some((key, i) => i > 0 && key <= order[i - 1])) {
    fail(`${path}.periods`, "must be unique and ordered by end date");
  }
  const latest = periods.at(-1);
  if (company.latest_annual_period_end !== (latest ? latest.period_end : null)) {
    fail(`${path}.latest_annual_period_end`, "does not match the listed periods");
  }
  if (Boolean(latest) === reasons.length > 0) {
    fail(`${path}.reasons`, "must explain an empty period list, and only that");
  }
  // These two warnings follow directly from other fields, so a report may not omit or invent them.
  const fixture = sources.some((source) => source.origin === "fixture");
  if (warnings.includes("NOT_LIVE_SOURCE") !== fixture) {
    fail(`${path}.warnings`, "disagrees with the source origins about NOT_LIVE_SOURCE");
  }
  const stale = Boolean(latest && (latest.flags as string[]).includes("STALE_PERIOD"));
  if (warnings.includes("LATEST_ANNUAL_PERIOD_STALE") !== stale) {
    fail(`${path}.warnings`, "disagrees with the latest period about LATEST_ANNUAL_PERIOD_STALE");
  }
  return cik;
}

export function validateReport(data: unknown): Report {
  if (!isObject(data)) fail("", "must be a JSON object");
  if (Object.hasOwn(data, "schema_version")) {
    throw new ReportError(
      "This looks like a source snapshot, not a screen report. Create a report with screen_report.py --format json.",
    );
  }
  if (!Object.hasOwn(data, "spec_version")) {
    throw new ReportError("This is not a screen report: spec_version is missing.");
  }
  if (data.spec_version !== SPEC_VERSION) {
    throw new ReportError(
      `Unsupported spec version ${quote(data.spec_version)}. This app reads ${SPEC_VERSION} only.`,
    );
  }
  const report = object(data, "", [
    "spec_version",
    "report_status",
    "provisional_reason",
    "as_of",
    "configuration",
    "notices",
    "companies",
  ]);
  oneOf(report.report_status, "report_status", ["PROVISIONAL"]);
  text(report.provisional_reason, "provisional_reason");
  time(report.as_of, "as_of");
  const configuration = object(report.configuration, "configuration", [
    "eligible_forms",
    "annual_period_days",
    "stale_after_months",
  ]);
  if (JSON.stringify(configuration.eligible_forms) !== JSON.stringify(ELIGIBLE_FORMS)) {
    fail("configuration.eligible_forms", `must be ${ELIGIBLE_FORMS.join(", ")}`);
  }
  if (JSON.stringify(configuration.annual_period_days) !== JSON.stringify(ANNUAL_DAYS)) {
    fail("configuration.annual_period_days", `must be ${ANNUAL_DAYS.join(" to ")}`);
  }
  const months = configuration.stale_after_months;
  if (!Number.isInteger(months) || (months as number) < 1 || (months as number) > 1200) {
    fail("configuration.stale_after_months", "must be a whole number from 1 to 1200");
  }
  list(report.notices, "notices", 1, 20).forEach((notice, i) => text(notice, `notices[${i}]`));
  const ciks = list(report.companies, "companies", 1, 20).map((company, i) =>
    checkCompany(company, `companies[${i}]`),
  );
  if (new Set(ciks).size !== ciks.length) fail("companies", "lists a company more than once");
  return data as unknown as Report;
}

export const MAX_REPORT_BYTES = 5 * 1024 * 1024;

export function parseReport(contents: string): Report {
  const trimmed = contents.trim();
  if (!trimmed) throw new ReportError("The file is empty.");
  if (trimmed.startsWith("# Financial screen report")) {
    throw new ReportError("This is the Markdown report. Create it again with --format json.");
  }
  let data: unknown;
  try {
    data = JSON.parse(trimmed);
  } catch {
    throw new ReportError("The file is not valid JSON. It may be truncated or not saved as UTF-8.");
  }
  return validateReport(data);
}
