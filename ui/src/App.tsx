import { useEffect, useRef, useState } from "react";
import { Evidence } from "./components/Evidence";
import { Overview } from "./components/Overview";
import { Assessment, ReportDetails } from "./components/ReportDetails";
import { readableTime } from "./report/format";
import {
  entries,
  errorMessage,
  loadExamples,
  readImport,
  type Entry,
  type LoadedReport,
} from "./report/library";
import type { MetricId } from "./report/types";
import { WARNING_TEXT } from "./report/vocabulary";

const VIEWS = [
  { id: "overview", name: "Overview" },
  { id: "evidence", name: "Evidence" },
  { id: "report", name: "Report & sources" },
  { id: "assessment", name: "AI assessment" },
] as const;
type View = (typeof VIEWS)[number]["id"];

function Tabs({ view, onChange }: { view: View; onChange: (view: View) => void }) {
  function onKeyDown(event: React.KeyboardEvent, index: number) {
    const moves: Record<string, number> = {
      ArrowRight: index + 1,
      ArrowLeft: index - 1,
      Home: 0,
      End: VIEWS.length - 1,
    };
    if (!(event.key in moves)) return;
    event.preventDefault();
    const next = VIEWS[(moves[event.key] + VIEWS.length) % VIEWS.length].id;
    onChange(next);
    document.getElementById(`tab-${next}`)?.focus();
  }
  return (
    <div className="tabs" role="tablist" aria-label="Report views">
      {VIEWS.map((item, i) => (
        <button
          key={item.id}
          id={`tab-${item.id}`}
          type="button"
          role="tab"
          aria-selected={view === item.id}
          aria-controls="panel"
          tabIndex={view === item.id ? 0 : -1}
          onClick={() => onChange(item.id)}
          onKeyDown={(event) => onKeyDown(event, i)}
        >
          {item.name}
        </button>
      ))}
    </div>
  );
}

function CompanyHeading({ entry }: { entry: Entry }) {
  const { company, loaded } = entry;
  const fixture = company.sources.some((source) => source.origin === "fixture");
  const retrieved = company.sources.map((source) => source.retrieved_at).sort();
  return (
    <section className="company" aria-labelledby="company-name">
      <div className="company-title">
        <h2 id="company-name">{company.entity_name}</h2>
        <span className="muted">
          {company.ticker} · CIK {company.cik}
        </span>
        <span className="badge provisional">{loaded.report.report_status}</span>
      </div>
      <p className="provenance">
        <strong>
          {loaded.kind === "example"
            ? "Retained example report, not live market data."
            : `Imported file ${loaded.fileName}. Not live market data.`}
        </strong>{" "}
        {fixture && "It contains test fixture data, not SEC data. "}
        {loaded.kind === "import" &&
          "Its structure was checked. Its values, hashes and origin were not verified. "}
        Calculated annual figures only: no AI assessment or recommendation, and not verified against
        the filings.
      </p>
      <dl className="facts">
        <div>
          <dt>Cutoff</dt>
          <dd>{readableTime(loaded.report.as_of)}</dd>
        </div>
        <div>
          <dt>Data retrieved</dt>
          <dd>
            {[...new Set(retrieved.map(readableTime))].map((moment) => (
              <span key={moment}>{moment}</span>
            ))}
          </dd>
        </div>
        <div>
          <dt>Latest annual period end</dt>
          <dd>{company.latest_annual_period_end ?? "None"}</dd>
        </div>
      </dl>
      {company.warnings.length > 0 && (
        <ul className="warnings" aria-label="Report warnings">
          {company.warnings.map((code) => (
            <li key={code}>
              <strong>{WARNING_TEXT[code].short}.</strong> {WARNING_TEXT[code].detail}{" "}
              <code>{code}</code>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

export function App({ examples }: { examples?: ReturnType<typeof loadExamples> }) {
  const [initial] = useState(() => examples ?? loadExamples());
  const [reports, setReports] = useState<LoadedReport[]>(initial.reports);
  const [selected, setSelected] = useState<string>();
  const [view, setView] = useState<View>("overview");
  const [period, setPeriod] = useState("");
  const [metric, setMetric] = useState<MetricId>("annual_net_income_loss");
  const [importError, setImportError] = useState<{ file: string; message: string }>();
  const [status, setStatus] = useState("");
  const imports = useRef(0);
  const returnTo = useRef("");
  const focusNext = useRef("");

  const all = entries(reports);
  const entry = all.find((item) => item.key === selected) ?? all[0];
  const imported = reports.filter((item) => item.kind === "import");

  // Move keyboard focus only after the target view has rendered.
  useEffect(() => {
    if (!focusNext.current) return;
    document.getElementById(focusNext.current)?.focus();
    focusNext.current = "";
  });

  function select(key: string) {
    setSelected(key);
    setPeriod("");
    returnTo.current = "";
  }

  async function open(event: React.ChangeEvent<HTMLInputElement>) {
    const input = event.currentTarget;
    const file = input.files?.[0];
    if (!file) return;
    input.value = ""; // allow choosing the same file again after fixing it
    setImportError(undefined);
    setStatus("");
    try {
      const loaded = await readImport(file, `import-${++imports.current}`);
      const added = entries([loaded]);
      setReports((current) => [...current, loaded]);
      select(added[0].key);
      setView("overview");
      setStatus(
        `Opened ${file.name}: ${added.map((item) => item.company.entity_name).join(", ")}.`,
      );
    } catch (error) {
      setImportError({ file: file.name, message: errorMessage(error) });
    }
  }

  function remove(id: string) {
    setReports((current) => current.filter((item) => item.id !== id));
    if (entry?.loaded.id === id) {
      select("");
      setView("overview");
    }
    setStatus("Closed the imported report.");
    focusNext.current = "report-file";
  }

  return (
    <>
      <a className="skip" href="#content">
        Skip to report
      </a>
      <header className="masthead">
        <div>
          <h1>Atlas Research Desk</h1>
          <p>Read-only viewer for offline financial-screen reports</p>
        </div>
        <p className="badge">Local · no live data · no trading</p>
      </header>

      <section className="toolbar" aria-label="Choose a report">
        <nav aria-label="Companies">
          <ul className="companies">
            {all.map((item) => (
              <li key={item.key}>
                <button
                  type="button"
                  aria-pressed={item.key === entry?.key}
                  onClick={() => select(item.key)}
                >
                  <span>{item.company.entity_name}</span>
                  <small>
                    {item.company.ticker} ·{" "}
                    {item.loaded.kind === "example"
                      ? "Example report"
                      : `Imported: ${item.loaded.fileName}`}
                  </small>
                </button>
              </li>
            ))}
          </ul>
        </nav>
        <div className="open">
          <label htmlFor="report-file">Open a report (JSON)</label>
          <input id="report-file" type="file" accept=".json,application/json" onChange={open} />
          <small>Read in this tab only. Not uploaded or saved.</small>
        </div>
      </section>

      <main id="content" tabIndex={-1}>
        {importError && (
          <div className="error" role="alert">
            <div>
              <strong>Could not open {importError.file}.</strong>
              <p>{importError.message}</p>
              <p>Nothing was added. {entry ? "The report below is unchanged." : ""}</p>
            </div>
            <button type="button" className="secondary" onClick={() => setImportError(undefined)}>
              Dismiss
            </button>
          </div>
        )}
        {initial.failures.length > 0 && (
          <div className="error" role="alert">
            <div>
              <strong>An example report could not be loaded.</strong>
              {initial.failures.map((failure) => (
                <p key={failure}>{failure}</p>
              ))}
            </div>
          </div>
        )}
        <p className="status" role="status">
          {status}
        </p>

        {!entry ? (
          <section className="card empty">
            <h2>No report to show</h2>
            <p>Open a JSON file created by screen_report.py to begin.</p>
          </section>
        ) : (
          <>
            <CompanyHeading entry={entry} />
            <Tabs view={view} onChange={setView} />
            <div id="panel" role="tabpanel" aria-labelledby={`tab-${view}`} key={entry.key}>
              {view === "overview" && (
                <Overview
                  entry={entry}
                  onOpen={(nextPeriod, nextMetric, from) => {
                    setPeriod(nextPeriod);
                    setMetric(nextMetric);
                    setView("evidence");
                    returnTo.current = from;
                    focusNext.current = "evidence-heading";
                  }}
                />
              )}
              {view === "evidence" && (
                <Evidence
                  entry={entry}
                  period={period}
                  metric={metric}
                  onSelect={(nextPeriod, nextMetric) => {
                    setPeriod(nextPeriod);
                    setMetric(nextMetric);
                  }}
                  onBack={() => {
                    setView("overview");
                    focusNext.current = returnTo.current || "tab-overview";
                  }}
                />
              )}
              {view === "report" && <ReportDetails entry={entry} />}
              {view === "assessment" && <Assessment entry={entry} />}
            </div>
          </>
        )}

        <section className="history" aria-labelledby="history-heading">
          <h2 id="history-heading">Local import history</h2>
          <p className="muted">
            Files opened in this tab, cleared on reload. These times are not research or filing
            history.
          </p>
          {imported.length ? (
            <ul>
              {imported.map((item) => (
                <li key={item.id}>
                  <span>
                    <strong>{item.fileName}</strong>
                    <small>Opened {item.openedAt?.toLocaleString()}</small>
                  </span>
                  <button
                    type="button"
                    className="secondary"
                    aria-label={`Close ${item.fileName}`}
                    onClick={() => remove(item.id)}
                  >
                    Close
                  </button>
                </li>
              ))}
            </ul>
          ) : (
            <p>No files opened yet.</p>
          )}
        </section>
      </main>
    </>
  );
}
