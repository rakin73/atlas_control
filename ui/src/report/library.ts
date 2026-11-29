// The reports open in this browser tab. Nothing is persisted or sent anywhere.
import msftJson from "../../../examples/screen/msft.json?raw";
import aaplJson from "../../../examples/screen/aapl.json?raw";
import type { Company, Report } from "./types";
import { MAX_REPORT_BYTES, parseReport, ReportError } from "./validate";

export interface LoadedReport {
  id: string;
  kind: "example" | "import";
  fileName: string;
  /** The file exactly as read. */
  contents: string;
  report: Report;
  /** When this tab opened the file. Local UI history, unrelated to research or filing dates. */
  openedAt?: Date;
}

export interface Entry {
  key: string;
  loaded: LoadedReport;
  company: Company;
}

export const EXAMPLE_FILES = [
  { fileName: "examples/screen/msft.json", contents: msftJson },
  { fileName: "examples/screen/aapl.json", contents: aaplJson },
];

export function loadExamples(files = EXAMPLE_FILES) {
  const reports: LoadedReport[] = [];
  const failures: string[] = [];
  for (const { fileName, contents } of files) {
    try {
      const report = parseReport(contents);
      reports.push({ id: fileName, kind: "example", fileName, contents, report });
    } catch (error) {
      failures.push(`${fileName}: ${errorMessage(error)}`);
    }
  }
  return { reports, failures };
}

export async function readImport(file: File, id: string): Promise<LoadedReport> {
  if (file.size > MAX_REPORT_BYTES) {
    throw new ReportError("The file is larger than 5 MB, far above the size of a screen report.");
  }
  let contents: string;
  try {
    contents = await file.text();
  } catch {
    throw new ReportError("The browser could not read the file.");
  }
  const report = parseReport(contents);
  return { id, kind: "import", fileName: file.name, contents, report, openedAt: new Date() };
}

export function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "Unknown error";
}

export function entries(reports: LoadedReport[]): Entry[] {
  return reports.flatMap((loaded) =>
    loaded.report.companies.map((company) => ({
      key: `${loaded.id}#${company.cik}`,
      loaded,
      company,
    })),
  );
}
