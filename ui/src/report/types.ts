// Mirrors the JSON written by screen_report.py (spec atlas-screen-spec-0.2).
// Financial values stay as the exact decimal strings Python produced.

export const SPEC_VERSION = "atlas-screen-spec-0.2";

export const WARNINGS = [
  "RECONSTRUCTED_FROM_LATER_RETRIEVAL",
  "COVERAGE_INCOMPLETE_AFTER_RETRIEVAL",
  "NOT_LIVE_SOURCE",
  "LATEST_ANNUAL_PERIOD_STALE",
] as const;
export const PERIOD_FLAGS = [
  "STALE_PERIOD",
  "FIFTY_THREE_WEEK_YEAR",
  "NONSTANDARD_YEAR_LENGTH",
  "PERIOD_GAP",
] as const;
export const METRIC_FLAGS = [
  "REVISED",
  "AMENDMENT_SOURCE",
  "NO_ACCEPTANCE_TIME",
  "INELIGIBLE_VALUE_DIFFERS",
  "MIXED_SOURCE_FILINGS",
] as const;
export const REASONS = [
  "OVERLAPPING_PERIODS",
  "NO_VISIBLE_VALUE",
  "INELIGIBLE_SOURCES_ONLY",
  "AMBIGUOUS_REVISION",
  "NON_POSITIVE_ASSETS",
  "INCONSISTENT_VINTAGE",
] as const;
export const COMPANY_REASONS = ["NO_ELIGIBLE_ANNUAL_PERIOD"] as const;

export type Warning = (typeof WARNINGS)[number];
export type PeriodFlag = (typeof PERIOD_FLAGS)[number];
export type MetricFlag = (typeof METRIC_FLAGS)[number];
export type ReasonCode = (typeof REASONS)[number];
export type CompanyReason = (typeof COMPANY_REASONS)[number];
export type Role = "net_income" | "ending_assets" | "beginning_assets";

export const METRICS = [
  {
    id: "annual_net_income_loss",
    label: "NetIncomeLoss for the annual period",
    short: "NetIncomeLoss",
    unit: "USD",
    roles: ["net_income"],
  },
  {
    id: "asset_growth",
    label: "(ending Assets - beginning Assets) / beginning Assets",
    short: "Asset growth",
    unit: "fraction",
    roles: ["ending_assets", "beginning_assets"],
  },
  {
    id: "net_income_loss_to_average_assets",
    label: "NetIncomeLoss / average Assets",
    short: "NetIncomeLoss / average Assets",
    unit: "fraction",
    roles: ["net_income", "ending_assets", "beginning_assets"],
  },
] as const;

export type MetricId = (typeof METRICS)[number]["id"];
export type Unit = "USD" | "fraction";

export interface Reason {
  code: ReasonCode;
  input: Role | null;
}

interface InputKey {
  role: Role;
  concept: string;
  unit: "USD";
  period_start: string | null;
  period_end: string;
}

export interface SelectedInput extends InputKey {
  value: string;
  document_id: string;
  form: string;
  filed_date: string;
  accepted_at: string | null;
  available_at: string;
  content_hash: string;
  source_url: string;
  tied_documents: string[];
}

export interface UnselectedInput extends InputKey {
  value?: undefined;
  conflicting_documents: string[];
}

export type Input = SelectedInput | UnselectedInput;

export interface Metric {
  id: MetricId;
  label: string;
  unit: Unit;
  status: "available" | "unavailable";
  value?: string;
  reasons: Reason[];
  flags: MetricFlag[];
  anchors: string[];
  inputs: Input[];
}

export interface Period {
  period_start: string;
  period_end: string;
  period_days: number;
  flags: PeriodFlag[];
  metrics: Metric[];
}

export interface Source {
  role: "companyfacts" | "submissions";
  origin: "fixture" | "sec_live";
  url: string;
  sha256: string;
  retrieved_at: string;
}

export interface Company {
  cik: string;
  entity_name: string;
  ticker: string;
  exchange: string | null;
  identity_observed_at: string;
  snapshot_hash: string;
  sources: Source[];
  observed_by_as_of: boolean;
  latest_annual_period_end: string | null;
  warnings: Warning[];
  reasons: CompanyReason[];
  periods: Period[];
}

export interface Report {
  spec_version: typeof SPEC_VERSION;
  report_status: "PROVISIONAL";
  provisional_reason: string;
  as_of: string;
  configuration: {
    eligible_forms: string[];
    annual_period_days: number[];
    stale_after_months: number;
  };
  notices: string[];
  companies: Company[];
}
