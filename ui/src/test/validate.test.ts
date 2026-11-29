import { describe, expect, it } from "vitest";
import aaplText from "../../../examples/screen/aapl.json?raw";
import msftText from "../../../examples/screen/msft.json?raw";
import { loadExamples, readImport } from "../report/library";
import { MAX_REPORT_BYTES, parseReport } from "../report/validate";
import edgeText from "./fixtures/edge-cases.json?raw";
import emptyText from "./fixtures/no-annual-period.json?raw";

/* eslint-disable @typescript-eslint/no-explicit-any */
type Mutable = any;

function rejects(change: (report: Mutable) => void, message: RegExp, base = msftText) {
  const report = JSON.parse(base);
  change(report);
  expect(() => parseReport(JSON.stringify(report))).toThrow(message);
}

const company = (r: Mutable) => r.companies[0];
const latest = (r: Mutable) => company(r).periods.at(-1);
const unavailable = (r: Mutable) =>
  company(r)
    .periods.flatMap((p: Mutable) => p.metrics)
    .find((m: Mutable) => m.status === "unavailable");

describe("real screen output", () => {
  it.each([
    ["Microsoft", msftText],
    ["Apple", aaplText],
    ["edge cases", edgeText],
    ["no annual period", emptyText],
  ])("accepts the %s report without changing it", (_name, text) => {
    expect(parseReport(text)).toEqual(JSON.parse(text));
  });

  it("loads both committed examples, Microsoft first", () => {
    const { reports, failures } = loadExamples();
    expect(failures).toEqual([]);
    expect(reports.map((r) => r.contents)).toEqual([msftText, aaplText]);
    expect(reports.map((r) => r.report.companies[0].ticker)).toEqual(["MSFT", "AAPL"]);
  });

  it("reports a broken example instead of throwing", () => {
    const { reports, failures } = loadExamples([{ fileName: "bad.json", contents: "{" }]);
    expect(reports).toEqual([]);
    expect(failures[0]).toMatch(/bad\.json: .*not valid JSON/);
  });
});

describe("rejected files", () => {
  it.each([
    ["", /empty/],
    ["{", /not valid JSON/],
    ["[]", /must be a JSON object/],
    ["null", /must be a JSON object/],
    ["{}", /spec_version is missing/],
    ["# Financial screen report\n", /Markdown report/],
    ['{"schema_version": "atlas-financial-snapshot-v1"}', /source snapshot/],
  ])("explains %j", (text, message) => {
    expect(() => parseReport(text)).toThrow(message);
  });

  it("refuses an unsupported spec version", () => {
    rejects((r) => (r.spec_version = "atlas-screen-spec-0.3"), /Unsupported spec version.*0\.2 only/);
  });

  it("refuses a report that claims to be verified", () => {
    rejects((r) => (r.report_status = "VERIFIED"), /report_status/);
  });

  it("refuses files above the size limit before reading them", async () => {
    const huge = new File([new Uint8Array(MAX_REPORT_BYTES + 1)], "huge.json");
    await expect(readImport(huge, "x")).rejects.toThrow(/larger than 5 MB/);
  });

  it.each<[string, (r: Mutable) => void, RegExp]>([
    ["a missing field", (r) => delete r.as_of, /as_of is missing/],
    ["an unexpected field", (r) => (company(r).score = 9), /unexpected field "score"/],
    [
      "a prototype key",
      (r) => Object.defineProperty(r, "__proto__", { value: 1, enumerable: true }),
      /unexpected field "__proto__"/,
    ],
    ["a timezone-free cutoff", (r) => (r.as_of = "2026-11-29T04:30:00"), /timezone/],
    ["an impossible date", (r) => (latest(r).period_end = "2026-02-30"), /not a real date/],
    ["no companies", (r) => (r.companies = []), /companies must have/],
    ["a repeated company", (r) => r.companies.push(company(r)), /more than once/],
    [
      "a numeric value",
      (r) => (latest(r).metrics[0].value = 133749000000),
      /exact decimal in text form/,
    ],
    [
      "exponent notation",
      (r) => (latest(r).metrics[1].value = "2.2e-1"),
      /exact decimal in text form/,
    ],
    ["a value on an unavailable metric", (r) => (unavailable(r).value = "0"), /carries a value/],
    ["an unavailable metric without reason", (r) => (unavailable(r).reasons = []), /must explain/],
    [
      "an unknown reason",
      (r) => (unavailable(r).reasons[0].code = "ESTIMATED"),
      /must be one of/,
    ],
    ["an unknown flag", (r) => latest(r).flags.push("TRUST_ME"), /must be one of/],
    ["a ratio without an anchor", (r) => (latest(r).metrics[1].anchors = []), /common filing/],
    ["a relabelled metric", (r) => (latest(r).metrics[2].label = "Shareholder return"), /label/],
    ["reordered metrics", (r) => latest(r).metrics.reverse(), /must be/],
    [
      "evidence from another period",
      (r) => (latest(r).metrics[1].inputs[0].period_end = "2025-06-30"),
      /does not belong/,
    ],
    [
      "metrics citing different evidence",
      (r) => (latest(r).metrics[2].inputs[1].value = "1"),
      /different ending_assets evidence/,
    ],
    [
      "income that differs from its input",
      (r) => (latest(r).metrics[0].value = "1"),
      /differs from its only input|different net_income/,
    ],
    [
      "a cited filing outside the tied list",
      (r) => (latest(r).metrics[0].inputs[0].tied_documents = ["0000000000-00-000000"]),
      /cited filing/,
    ],
    [
      "a script URL on an input",
      (r) => (latest(r).metrics[0].inputs[0].source_url = "javascript:alert(1)"),
      /listed sources/,
    ],
    [
      "a foreign URL on a live source",
      (r) => (company(r).sources[0].url = "https://example.com/facts.json"),
      /does not match its origin/,
    ],
    [
      "a fixture hiding its origin",
      (r) => {
        company(r).sources[0].origin = "fixture";
        company(r).sources[0].url = "fixture://x";
        for (const p of company(r).periods)
          for (const m of p.metrics)
            for (const i of m.inputs) if (i.role === "net_income") i.source_url = "fixture://x";
        for (const p of company(r).periods)
          for (const m of p.metrics)
            for (const i of m.inputs) if (i.source_url) i.source_url = "fixture://x";
      },
      /NOT_LIVE_SOURCE/,
    ],
    [
      "a hidden stale warning",
      (r) => latest(r).flags.push("STALE_PERIOD"),
      /LATEST_ANNUAL_PERIOD_STALE/,
    ],
    ["a wrong latest period", (r) => (company(r).latest_annual_period_end = null), /listed periods/],
    ["unordered periods", (r) => company(r).periods.reverse(), /ordered/],
    [
      "a beginning balance from an older year",
      (r) => {
        for (const metric of latest(r).metrics)
          for (const input of metric.inputs)
            if (input.role === "beginning_assets") input.period_end = "2000-06-30";
      },
      /does not belong/,
    ],
    [
      "a day count that disagrees with its dates",
      (r) => (latest(r).period_days = 364),
      /does not match.*dates/,
    ],
    [
      "a period shorter than the annual range",
      (r) => {
        const period = latest(r);
        period.period_start = period.period_end;
        period.period_days = 1;
        const previous = new Date(`${period.period_end}T00:00:00Z`);
        previous.setUTCDate(previous.getUTCDate() - 1);
        for (const metric of period.metrics)
          for (const input of metric.inputs) {
            if (input.role === "net_income") input.period_start = period.period_start;
            if (input.role === "beginning_assets") input.period_end = previous.toISOString().slice(0, 10);
          }
      },
      /350 to 380 days/,
    ],
    ["periods removed without reason", (r) => {
      company(r).periods = [];
      company(r).latest_annual_period_end = null;
    }, /empty period list/],
  ])("refuses %s", (_name, change, message) => {
    rejects(change, message);
  });

  it("bounds untrusted text quoted in errors", () => {
    const report = JSON.parse(msftText);
    report["x".repeat(10_000)] = 1;
    expect(() => parseReport(JSON.stringify(report))).toThrow(
      new RegExp(`"${"x".repeat(60)}…"$`),
    );
  });
});
