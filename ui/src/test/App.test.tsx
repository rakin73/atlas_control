import { fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import aaplText from "../../../examples/screen/aapl.json?raw";
import msftText from "../../../examples/screen/msft.json?raw";
import { App } from "../App";
import type { Report } from "../report/types";
import edgeText from "./fixtures/edge-cases.json?raw";
import emptyText from "./fixtures/no-annual-period.json?raw";

// Expected figures come straight from the report files, not from the app's own formatting.
const msft = (JSON.parse(msftText) as Report).companies[0];
const aapl = (JSON.parse(aaplText) as Report).companies[0];
const grouped = (integer: string) => BigInt(integer).toLocaleString("en-US");

const company = (name: RegExp) => screen.getByRole("button", { name });
const tab = (name: string) => screen.getByRole("tab", { name });
const panel = () => screen.getByRole("tabpanel");
/** A latest-period summary button, found by its visible heading. */
const tile = (heading: string) =>
  within(panel()).getByText(heading, { selector: ".tile-name" }).closest("button")!;
const row = (periodEnd: string) =>
  within(panel()).getByRole("row", { name: new RegExp(`^${periodEnd}`) });
const cell = (metric: string, periodEnd: string) =>
  within(panel()).getByRole("button", {
    name: (name) => name.startsWith(`${metric}, period ending ${periodEnd}:`),
  });
const json = (text: string, name = "report.json") =>
  new File([text], name, { type: "application/json" });
const chooser = () => screen.getByLabelText("Open a report (JSON)");

describe("example reports", () => {
  it("opens on Microsoft with its real figures, provenance and limits", () => {
    render(<App />);
    expect(screen.getByRole("heading", { level: 2, name: "MICROSOFT CORP" })).toBeVisible();
    expect(screen.getByText("PROVISIONAL")).toBeVisible();
    expect(screen.getByText("Retained example report, not live market data.")).toBeVisible();
    expect(screen.getByText("2026-11-29 04:30:00 UTC")).toBeVisible();
    expect(screen.getByText("2026-11-29 04:16:10 UTC")).toBeVisible();
    expect(screen.getByText("COVERAGE_INCOMPLETE_AFTER_RETRIEVAL")).toBeVisible();
    expect(screen.getByText("No AI analyst or critic assessment exists.")).toBeVisible();
    expect(tile("NetIncomeLoss (USD)")).toHaveTextContent("133,749,000,000");
    expect(tile("Asset growth")).toHaveTextContent("22.52%exact 0.2251572286");
    expect(tile("NetIncomeLoss / average Assets")).toHaveTextContent("19.42%");
  });

  it("switches company", async () => {
    const user = userEvent.setup();
    render(<App />);
    await user.click(company(/^Apple Inc\./));
    expect(screen.getByRole("heading", { level: 2, name: "Apple Inc." })).toBeVisible();
    expect(company(/^Apple Inc\./)).toHaveAttribute("aria-pressed", "true");
    expect(company(/^MICROSOFT/)).toHaveAttribute("aria-pressed", "false");
    expect(tile("NetIncomeLoss (USD)")).toHaveTextContent("132,175,000,000");
    expect(tile("Asset growth")).toHaveTextContent("12.61%");
    expect(tile("NetIncomeLoss / average Assets")).toHaveTextContent("34.61%");
    expect(screen.queryByText(/133,749,000,000/)).toBeNull();
  });

  it.each([
    ["MICROSOFT CORP", msft],
    ["Apple Inc.", aapl],
  ])("lists every %s period and never turns a missing result into a number", (name, data) => {
    render(<App />);
    fireEvent.click(company(new RegExp(`^${name}`)));
    // One header row plus one row per period.
    expect(within(panel()).getAllByRole("row")).toHaveLength(data.periods.length + 1);
    for (const period of data.periods) {
      const cells = within(row(period.period_end)).getAllByRole("cell");
      period.metrics.forEach((metric, i) => {
        // The visible result, without the screen-reader context around it.
        const result = cells[i].querySelector(".number, .unavailable")!.textContent!;
        if (metric.value === undefined) {
          expect(result).toMatch(/^Unavailable/);
          expect(result).not.toMatch(/\d/);
        } else if (metric.unit === "USD") {
          expect(result).toBe(grouped(metric.value));
        } else {
          expect(result).toMatch(/^-?[\d,]+\.\d\d%$/);
          // Rounding for display moves the exact fraction by at most half of 0.01%.
          const shown = Number(result.replace(/[,%]/g, ""));
          expect(Math.abs(shown - Number(metric.value) * 100)).toBeLessThanOrEqual(0.005 + 1e-9);
        }
      });
    }
  });

  it("keeps the reason on an unavailable result", async () => {
    const user = userEvent.setup();
    render(<App />);
    const missing = cell("Asset growth", "2015-06-30");
    expect(missing).toHaveTextContent("UnavailableNo common filing");
    await user.click(missing);
    expect(panel()).toHaveTextContent("INCONSISTENT_VINTAGE");
    expect(panel()).toHaveTextContent("Atlas will not mix them.");
    expect(panel()).toHaveTextContent("None listed, because the metric is unavailable.");
    expect(panel()).not.toHaveTextContent("Exact value in the report");

    await user.selectOptions(screen.getByLabelText("Annual period"), "2007-07-01_2008-06-30");
    const ending = within(panel()).getByRole("article", { name: "Ending assets" });
    expect(ending).toHaveTextContent("No value selected");
    expect(ending).toHaveTextContent("None listed");
    expect(panel()).toHaveTextContent("No value (ending assets).");
    expect(panel()).toHaveTextContent("No value (beginning assets).");
  });

  it("traces the Microsoft 2022 ratio to its three filings and common anchor", async () => {
    const user = userEvent.setup();
    render(<App />);
    await user.click(cell("NetIncomeLoss / average Assets", "2022-06-30"));
    expect(panel()).toHaveTextContent("Exact value in the report: 0.2082336724");
    const expected = [
      ["Net income", "72,738,000,000 USD", "0000950170-24-087843"],
      ["Ending assets", "364,840,000,000 USD", "0000950170-23-035122"],
      ["Beginning assets", "333,779,000,000 USD", "0001564590-22-026876"],
    ];
    for (const [role, value, accession] of expected) {
      const card = within(panel()).getByRole("article", { name: role });
      expect(card).toHaveTextContent(value);
      expect(card).toHaveTextContent(accession);
      expect(card).toHaveTextContent(msft.sources[0].sha256);
      expect(within(card).getByRole("link")).toHaveAttribute("href", msft.sources[0].url);
      expect(within(card).getByRole("link")).toHaveAttribute("rel", "noopener noreferrer");
    }
    const anchors = within(panel()).getByRole("heading", { name: "Common anchor filings" });
    expect(anchors.nextElementSibling?.nextElementSibling).toHaveTextContent(
      /^0001564590-22-026876$/,
    );
  });

  it.each([
    ["MICROSOFT CORP", msft],
    ["Apple Inc.", aapl],
  ])("shows the matching evidence for every %s result", (name, data) => {
    render(<App />);
    fireEvent.click(company(new RegExp(`^${name}`)));
    fireEvent.click(tab("Evidence"));
    for (const period of data.periods) {
      fireEvent.change(screen.getByLabelText("Annual period"), {
        target: { value: `${period.period_start}_${period.period_end}` },
      });
      for (const metric of period.metrics) {
        fireEvent.change(screen.getByLabelText("Metric"), { target: { value: metric.id } });
        const shown = panel().textContent!;
        if (metric.value !== undefined) expect(shown).toContain(metric.value);
        for (const reason of metric.reasons) expect(shown).toContain(reason.code);
        for (const flag of [...period.flags, ...metric.flags]) expect(shown).toContain(flag);
        for (const anchor of metric.anchors) expect(shown).toContain(anchor);
        const cards = within(panel()).getAllByRole("article");
        expect(cards).toHaveLength(metric.inputs.length);
        metric.inputs.forEach((input, i) => {
          const card = cards[i].textContent!;
          expect(card).toContain(input.period_end);
          if (input.value === undefined) {
            expect(card).toContain("No value selected");
          } else {
            for (const fact of [
              input.value,
              input.document_id,
              input.form,
              input.filed_date,
              input.content_hash,
              input.source_url,
              ...input.tied_documents,
            ]) {
              expect(card).toContain(fact);
            }
          }
        });
      }
    }
  });

  it("shows report details, sources and the exact file on request", async () => {
    const user = userEvent.setup();
    render(<App />);
    await user.click(tab("Report & sources"));
    for (const source of msft.sources) {
      const card = within(panel()).getByRole("article", { name: source.role });
      expect(card).toHaveTextContent(source.sha256);
      expect(card).toHaveTextContent(source.retrieved_at);
    }
    expect(panel()).toHaveTextContent(msft.snapshot_hash);
    expect(panel()).toHaveTextContent("Not investment advice");
    expect(screen.queryByLabelText("Report JSON")).toBeNull();
    const details = screen.getByText("Exact report file contents").closest("details")!;
    details.open = true;
    fireEvent(details, new Event("toggle"));
    expect(screen.getByLabelText("Report JSON").textContent).toBe(msftText);
  });

  it("states that no AI assessment exists", async () => {
    const user = userEvent.setup();
    render(<App />);
    await user.click(tab("AI assessment"));
    expect(screen.getByRole("heading", { name: "No AI assessment exists yet" })).toBeVisible();
    expect(panel()).toHaveTextContent("no opinion, score or recommendation");
  });
});

describe("keyboard use", () => {
  it("moves between tabs with arrow, Home and End keys", async () => {
    const user = userEvent.setup();
    render(<App />);
    tab("Overview").focus();
    await user.keyboard("{ArrowRight}");
    expect(tab("Evidence")).toHaveFocus();
    expect(tab("Evidence")).toHaveAttribute("aria-selected", "true");
    await user.keyboard("{End}");
    expect(tab("AI assessment")).toHaveFocus();
    await user.keyboard("{ArrowRight}");
    expect(tab("Overview")).toHaveFocus();
    await user.keyboard("{ArrowLeft}{Home}");
    expect(tab("Overview")).toHaveFocus();
  });

  it("moves focus to the evidence and back to the selected value", async () => {
    const user = userEvent.setup();
    render(<App />);
    cell("Asset growth", "2022-06-30").focus();
    await user.keyboard("{Enter}");
    expect(screen.getByRole("heading", { name: /ending Assets - beginning/ })).toHaveFocus();
    screen.getByRole("button", { name: "Back to annual results" }).focus();
    await user.keyboard("{Enter}");
    expect(cell("Asset growth", "2022-06-30")).toHaveFocus();
  });
});

describe("imported reports", () => {
  it("opens a local file, labels it, records local history and closes it", async () => {
    const user = userEvent.setup();
    const fetch = vi.spyOn(globalThis, "fetch");
    const send = vi.spyOn(XMLHttpRequest.prototype, "send");
    const store = vi.spyOn(Storage.prototype, "setItem");
    render(<App />);
    expect(screen.getByText("No files opened yet.")).toBeVisible();

    await user.upload(chooser(), json(edgeText, "edge.json"));
    expect(await screen.findByRole("heading", { level: 2, name: "INVENTED CO" })).toBeVisible();
    expect(screen.getByRole("status")).toHaveTextContent("Opened edge.json: INVENTED CO.");
    expect(screen.getByText(/Imported file edge\.json/)).toBeVisible();
    expect(panel().parentElement).toHaveTextContent("values, hashes and origin were not verified");
    expect(screen.getByText("NOT_LIVE_SOURCE")).toBeVisible();
    expect(screen.getByText("LATEST_ANNUAL_PERIOD_STALE")).toBeVisible();
    expect(panel()).not.toHaveTextContent("backup-retention");
    expect(cell("NetIncomeLoss", "2014-12-31")).toHaveTextContent("-25");
    for (const reason of [
      "Ineligible sources only",
      "Conflicting revisions",
      "Assets not positive",
      "Overlapping periods",
      "No common filing",
      "No value",
    ]) {
      expect(panel()).toHaveTextContent(reason);
    }

    await user.click(cell("Asset growth", "2016-12-31"));
    const conflict = within(panel()).getByRole("article", { name: "Ending assets" });
    expect(conflict).toHaveTextContent("9999999999-24-000003");
    expect(conflict).toHaveTextContent("9999999999-24-000004");

    const history = screen.getByRole("region", { name: "Local import history" });
    expect(history).toHaveTextContent("edge.json");
    expect(history).toHaveTextContent("not research or filing history");
    await user.click(within(history).getByRole("button", { name: "Close edge.json" }));
    expect(screen.getByRole("heading", { level: 2, name: "MICROSOFT CORP" })).toBeVisible();
    expect(screen.getByText("No files opened yet.")).toBeVisible();
    expect(chooser()).toHaveFocus();

    expect(fetch).not.toHaveBeenCalled();
    expect(send).not.toHaveBeenCalled();
    expect(store).not.toHaveBeenCalled();
  });

  it("shows fixture URLs as text rather than links", async () => {
    const user = userEvent.setup();
    render(<App />);
    await user.upload(chooser(), json(edgeText.replaceAll("https://data.sec.gov", "fixture://x")));
    await screen.findByRole("heading", { level: 2, name: "INVENTED CO" });
    await user.click(tab("Report & sources"));
    expect(within(panel()).queryAllByRole("link")).toEqual([]);
    expect(panel()).toHaveTextContent("shown as text, not a web link");
  });

  it("explains a report with no annual period", async () => {
    const user = userEvent.setup();
    render(<App />);
    await user.upload(chooser(), json(emptyText));
    expect(await screen.findByRole("heading", { name: "No annual results" })).toBeVisible();
    expect(panel()).toHaveTextContent("NO_ELIGIBLE_ANNUAL_PERIOD");
    expect(screen.getByText("RECONSTRUCTED_FROM_LATER_RETRIEVAL")).toBeVisible();
    await user.click(tab("Evidence"));
    expect(screen.getByRole("heading", { name: "No evidence to show" })).toBeVisible();
  });

  it.each([
    ["malformed JSON", "{", /not valid JSON/],
    ["an unsupported version", msftText.replace("spec-0.2", "spec-9.9"), /Unsupported spec version/],
    ["a broken structure", msftText.replace('"PROVISIONAL"', '"FINAL"'), /report_status/],
  ])("rejects %s and keeps the current report", async (_name, text, message) => {
    const user = userEvent.setup();
    render(<App />);
    await user.upload(chooser(), json(text, "bad.json"));
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("Could not open bad.json.");
    expect(alert).toHaveTextContent(message);
    expect(screen.getByRole("heading", { level: 2, name: "MICROSOFT CORP" })).toBeVisible();
    expect(screen.getByText("No files opened yet.")).toBeVisible();
    await user.click(within(alert).getByRole("button", { name: "Dismiss" }));
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("accepts the same file name again after a failure", async () => {
    const user = userEvent.setup();
    render(<App />);
    await user.upload(chooser(), json("{"));
    await screen.findByRole("alert");
    await user.upload(chooser(), json(aaplText));
    expect(await screen.findByRole("heading", { level: 2, name: "Apple Inc." })).toBeVisible();
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("renders markup in imported text as plain text", async () => {
    const user = userEvent.setup();
    const hostile = '<img src=x onerror="window.hacked=1"><script>window.hacked=1</script>';
    const report = JSON.parse(msftText);
    report.companies[0].entity_name = hostile;
    report.provisional_reason = hostile;
    render(<App />);
    await user.upload(chooser(), json(JSON.stringify(report)));
    expect(await screen.findByRole("heading", { level: 2, name: hostile })).toBeVisible();
    expect(document.querySelector("img, script")).toBeNull();
    expect("hacked" in window).toBe(false);
  });
});

describe("empty and error states", () => {
  it("explains when no report can be shown", () => {
    render(<App examples={{ reports: [], failures: ["msft.json: broken"] }} />);
    expect(screen.getByRole("alert")).toHaveTextContent("msft.json: broken");
    expect(screen.getByRole("heading", { name: "No report to show" })).toBeVisible();
    expect(chooser()).toBeVisible();
  });
});
