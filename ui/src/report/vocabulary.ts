// Plain-language wording for report codes, following docs/FINANCIAL_SCREEN_SPEC.md sections 5-7.
import type { CompanyReason, MetricFlag, PeriodFlag, ReasonCode, Role, Warning } from "./types";

export interface Meaning {
  short: string;
  detail: string;
}

export const WARNING_TEXT: Record<Warning, Meaning> = {
  RECONSTRUCTED_FROM_LATER_RETRIEVAL: {
    short: "Reconstructed history",
    detail:
      "The cutoff is earlier than the data retrieval. This is a reconstruction, not proof of what was available then.",
  },
  COVERAGE_INCOMPLETE_AFTER_RETRIEVAL: {
    short: "Coverage may be incomplete",
    detail:
      "The cutoff is later than a retrieval time, so filings published after retrieval may be missing.",
  },
  NOT_LIVE_SOURCE: {
    short: "Not an SEC response",
    detail: "At least one source is a test fixture, not a response retrieved from the SEC.",
  },
  LATEST_ANNUAL_PERIOD_STALE: {
    short: "Latest period is stale",
    detail:
      "At the report cutoff, the newest annual period was older than the report's staleness threshold.",
  },
};

export const FLAG_TEXT: Record<PeriodFlag | MetricFlag, Meaning> = {
  STALE_PERIOD: {
    short: "Stale",
    detail:
      "The period ended more than the staleness threshold before the cutoff. Older periods normally carry this.",
  },
  FIFTY_THREE_WEEK_YEAR: {
    short: "53-week year",
    detail: "The period is 371 days. Figures are not annualized or adjusted.",
  },
  NONSTANDARD_YEAR_LENGTH: {
    short: "Unusual length",
    detail: "The period is outside 364-366 days and is not 53 weeks. Figures are not adjusted.",
  },
  PERIOD_GAP: {
    short: "Gap before period",
    detail: "The period starts later than the day after the previous listed period ends.",
  },
  REVISED: {
    short: "Revised",
    detail: "An input has more than one distinct eligible value visible at the cutoff.",
  },
  AMENDMENT_SOURCE: {
    short: "From 10-K/A",
    detail: "A selected value comes from an amended annual report.",
  },
  NO_ACCEPTANCE_TIME: {
    short: "No acceptance time",
    detail: "A cited filing has no SEC acceptance time or submissions cross-check.",
  },
  INELIGIBLE_VALUE_DIFFERS: {
    short: "Other form differs",
    detail:
      "A filing of an ineligible form, no older than the selected one, reports a different value. The selection is unchanged.",
  },
  MIXED_SOURCE_FILINGS: {
    short: "Mixed filings",
    detail: "The cited inputs come from more than one filing. A common anchor filing is listed.",
  },
};

export const REASON_TEXT: Record<ReasonCode, Meaning> = {
  OVERLAPPING_PERIODS: {
    short: "Overlapping periods",
    detail: "This annual period overlaps another, so no metric is computed for either.",
  },
  NO_VISIBLE_VALUE: {
    short: "No value",
    detail: "No row for this input is visible in the snapshot at the cutoff.",
  },
  INELIGIBLE_SOURCES_ONLY: {
    short: "Ineligible sources only",
    detail: "Values exist, but none comes from a 10-K or 10-K/A.",
  },
  AMBIGUOUS_REVISION: {
    short: "Conflicting revisions",
    detail: "The newest eligible filings disagree. Atlas does not choose between them.",
  },
  NON_POSITIVE_ASSETS: {
    short: "Assets not positive",
    detail: "A selected asset value is zero or negative.",
  },
  INCONSISTENT_VINTAGE: {
    short: "No common filing",
    detail:
      "Each input has a value, but no single eligible filing reports all of them together. Atlas will not mix them.",
  },
};

export const COMPANY_REASON_TEXT: Record<CompanyReason, Meaning> = {
  NO_ELIGIBLE_ANNUAL_PERIOD: {
    short: "No annual period",
    detail: "No annual period from a 10-K or 10-K/A was visible at the cutoff.",
  },
};

export const ROLE_TEXT: Record<Role, string> = {
  net_income: "Net income",
  ending_assets: "Ending assets",
  beginning_assets: "Beginning assets",
};
