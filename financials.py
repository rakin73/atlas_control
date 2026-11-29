"""Financial-source snapshots with provenance. Offline: this module never opens a connection.

Raw SEC responses are kept byte-for-byte; normalized values are derived from them and can be
re-derived to check a stored snapshot. This is local bookkeeping, not tamper-proof storage.
"""
from dataclasses import asdict, dataclass
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
from zoneinfo import ZoneInfo

from control import digest, encode

SCHEMA = "atlas-financial-snapshot-v1"
ROLES = ("companyfacts", "submissions")
ORIGINS = ("fixture", "sec_live")
EASTERN = ZoneInfo("America/New_York")


class SnapshotError(ValueError):
    pass


def sec_url(role, cik):
    """Endpoint patterns published at sec.gov/search-filings/edgar-application-programming-interfaces."""
    cik = normalize_cik(cik)
    if role == "companyfacts":
        return f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
    if role == "submissions":
        return f"https://data.sec.gov/submissions/CIK{cik}.json"
    raise SnapshotError("Unknown source role")


def normalize_cik(value):
    if type(value) not in (int, str) or not re.fullmatch(r"[0-9]{1,10}", str(value)) or int(value) == 0:
        raise SnapshotError("CIK must be 1..10 digits and nonzero")
    return str(value).zfill(10)


def utc_text(moment):
    if not isinstance(moment, datetime) or moment.utcoffset() is None:
        raise SnapshotError("Timezone-aware time required")
    return moment.astimezone(timezone.utc).isoformat()


def parse_time(text):
    try:
        moment = datetime.fromisoformat(text)
    except (TypeError, ValueError):
        raise SnapshotError(f"Invalid timestamp: {text!r}") from None
    utc_text(moment)
    return moment


def parse_date(text, name):
    if not isinstance(text, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        raise SnapshotError(f"{name} must be a YYYY-MM-DD date")
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise SnapshotError(f"{name} is not a real date") from None


@dataclass(frozen=True)
class ConceptSpec:
    """One requested XBRL concept, with the unit and period shape the caller expects."""
    taxonomy: str
    concept: str
    unit: str
    period_type: str  # "instant" or "duration"

    def __post_init__(self):
        if any(not isinstance(v, str) or not v.strip() for v in asdict(self).values()):
            raise SnapshotError("Concept needs taxonomy, name, unit and period type")
        if self.period_type not in ("instant", "duration"):
            raise SnapshotError("Period type must be instant or duration")


@dataclass(frozen=True)
class RawSource:
    """A response body plus where and when it was obtained."""
    role: str
    url: str
    retrieved_at: datetime
    origin: str
    body: bytes

    def __post_init__(self):
        if self.role not in ROLES or self.origin not in ORIGINS:
            raise SnapshotError("Unknown source role or origin")
        utc_text(self.retrieved_at)
        if not isinstance(self.body, bytes) or not self.body:
            raise SnapshotError("Source body must be nonempty bytes")
        if not isinstance(self.url, str) or not self.url:
            raise SnapshotError("Source URL required")

    @property
    def sha256(self):
        return hashlib.sha256(self.body).hexdigest()

    def reference(self):
        return {"role": self.role, "url": self.url, "retrieved_at": utc_text(self.retrieved_at),
                "origin": self.origin, "sha256": self.sha256, "bytes": len(self.body)}


@dataclass(frozen=True)
class SecurityIdentity:
    """As reported at retrieval time. Ticker and exchange are NOT point-in-time history."""
    cik: str
    entity_name: str
    registrant_name: str
    ticker: str
    exchange: str | None
    observed_at: str


@dataclass(frozen=True)
class FinancialValue:
    taxonomy: str
    concept: str
    unit: str
    value: str  # exact decimal text, never a binary float
    period_type: str
    period_start: str | None
    period_end: str
    filing_fiscal_year: int | None  # SEC "fy": may differ from the value's own period
    filing_fiscal_period: str | None  # SEC "fp"
    form: str
    source_url: str
    document_id: str  # SEC accession number
    filed_date: str
    accepted_at: str | None
    available_at: str  # conservative earliest time this tool treats the value as public
    availability_basis: str
    retrieved_at: str
    source_sha256: str
    content_hash: str  # excludes retrieval metadata, so it is stable across retrievals


def _unique_keys(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise SnapshotError("Source JSON repeats an object key")
    return result


def _no_constant(name):
    raise SnapshotError(f"Source JSON contains non-finite number {name}")


def _load(source):
    try:
        data = json.loads(source.body.decode("utf-8"), parse_float=Decimal,
                          parse_constant=_no_constant, object_pairs_hook=_unique_keys)
    except SnapshotError:
        raise
    except (ValueError, ArithmeticError, RecursionError):
        raise SnapshotError(f"{source.role} response is not valid JSON") from None
    if not isinstance(data, dict):
        raise SnapshotError(f"{source.role} response must be a JSON object")
    return data


def _get(mapping, key, kind, where):
    value = mapping.get(key) if isinstance(mapping, dict) else None
    if not isinstance(value, kind) or (isinstance(value, str) and not value.strip()):
        raise SnapshotError(f"Missing or invalid field {where}.{key}")
    return value


def _decimal_text(value):
    if type(value) not in (int, Decimal):
        raise SnapshotError("Fact value must be a JSON number")
    number = Decimal(value)
    if not number.is_finite() or (number and not -30 <= number.adjusted() <= 30):
        raise SnapshotError("Fact value outside supported range")
    text = format(number, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return "0" if not number else text


def _identity(facts, submissions, cik, ticker, observed_at):
    for name, data in (("companyfacts", facts), ("submissions", submissions)):
        if "cik" not in data or normalize_cik(data["cik"]) != cik:
            raise SnapshotError(f"{name} CIK is missing or does not match the request")
    tickers = _get(submissions, "tickers", list, "submissions")
    exchanges = _get(submissions, "exchanges", list, "submissions")
    if len(tickers) != len(exchanges):
        raise SnapshotError("Ticker and exchange lists do not line up")
    if tickers.count(ticker) != 1:
        raise SnapshotError("Requested ticker is not listed exactly once for this company")
    exchange = exchanges[tickers.index(ticker)]
    if exchange is not None and not isinstance(exchange, str):
        raise SnapshotError("Invalid exchange value")
    return SecurityIdentity(cik, _get(facts, "entityName", str, "companyfacts"),
                            _get(submissions, "name", str, "submissions"), ticker, exchange or None, observed_at)


def _filings(submissions):
    """Index the recent-filings columns by accession number. Older paged files are not read."""
    recent = _get(_get(submissions, "filings", dict, "submissions"), "recent", dict, "submissions.filings")
    names = ("accessionNumber", "filingDate", "acceptanceDateTime", "form")
    columns = [_get(recent, name, list, "submissions.filings.recent") for name in names]
    if len({len(c) for c in columns}) != 1:
        raise SnapshotError("Submissions columns have different lengths")
    result = {}
    for accession, filed, accepted, form in zip(*columns):
        if not isinstance(accession, str) or accession in result:
            raise SnapshotError("Invalid or repeated accession number in submissions")
        result[accession] = (filed, accepted, form)
    return result


def _value(spec, row, filings, source):
    where = f"{spec.taxonomy}:{spec.concept}"
    end = parse_date(_get(row, "end", str, where), f"{where}.end")
    filed = parse_date(_get(row, "filed", str, where), f"{where}.filed")
    accession = _get(row, "accn", str, where)
    form = _get(row, "form", str, where)
    if not re.fullmatch(r"\d{10}-\d{2}-\d{6}", accession):
        raise SnapshotError(f"{where}.accn is not an accession number")
    if "val" not in row:
        raise SnapshotError(f"Missing or invalid field {where}.val")
    start = row.get("start")
    if spec.period_type == "duration":
        if parse_date(start, f"{where}.start") > end:
            raise SnapshotError(f"{where} period starts after it ends")
    elif start is not None:
        raise SnapshotError(f"{where} was requested as instant but has a start date")
    if end > filed:
        raise SnapshotError(f"{where} period ends after its filing date")
    if filed > source.retrieved_at.astimezone(EASTERN).date():
        raise SnapshotError(f"{where} filing date is later than retrieval")
    fiscal_year, fiscal_period = row.get("fy"), row.get("fp")
    if fiscal_year is not None and type(fiscal_year) is not int:
        raise SnapshotError(f"{where}.fy must be an integer")
    if fiscal_period is not None and not isinstance(fiscal_period, str):
        raise SnapshotError(f"{where}.fp must be text")

    # SEC publishes only a filing date with each fact. Waiting until that day has ended in New York
    # delays availability, which is safer than leaking a value into an earlier decision.
    available = datetime.combine(filed + timedelta(days=1), time(), EASTERN)
    basis, accepted = "DAY_AFTER_FILING_ET", None
    if accession in filings:
        listed_date, accepted_text, listed_form = filings[accession]
        if listed_date != row["filed"] or listed_form != form:
            raise SnapshotError(f"{where} disagrees with submissions metadata for {accession}")
        if accepted_text:
            moment = parse_time(accepted_text)
            if moment > source.retrieved_at:
                raise SnapshotError(f"{where} acceptance time is later than retrieval")
            accepted = utc_text(moment)
            if moment > available:
                available, basis = moment, "SEC_ACCEPTANCE_TIME"

    content = {"taxonomy": spec.taxonomy, "concept": spec.concept, "unit": spec.unit,
               "value": _decimal_text(row["val"]), "period_type": spec.period_type,
               "period_start": start, "period_end": row["end"], "filing_fiscal_year": fiscal_year,
               "filing_fiscal_period": fiscal_period, "form": form, "document_id": accession,
               "filed_date": row["filed"]}
    return FinancialValue(**content, source_url=source.url, accepted_at=accepted,
                          available_at=utc_text(available), availability_basis=basis,
                          retrieved_at=utc_text(source.retrieved_at), source_sha256=source.sha256,
                          content_hash=digest(content))


def _request(cik, concepts, companyfacts, submissions):
    cik = normalize_cik(cik)
    if companyfacts.role != "companyfacts" or submissions.role != "submissions":
        raise SnapshotError("Sources supplied in the wrong roles")
    if companyfacts.origin != submissions.origin:
        raise SnapshotError("Cannot mix fixture and live sources")
    for source in (companyfacts, submissions):
        # A fixture must never carry an SEC URL, and a live source must carry the exact one.
        valid = (source.url == sec_url(source.role, cik) if source.origin == "sec_live"
                 else source.url.startswith("fixture://"))
        if not valid:
            raise SnapshotError("Source URL does not match its origin")
    concepts = sorted(concepts, key=lambda c: (c.taxonomy, c.concept))
    if not concepts or len({(c.taxonomy, c.concept) for c in concepts}) != len(concepts):
        raise SnapshotError("Request at least one concept, each only once")
    return cik, concepts


def _units(all_facts, spec):
    where = f"{spec.taxonomy}:{spec.concept}"
    taxonomy = _get(all_facts, spec.taxonomy, dict, "companyfacts.facts")
    return _get(_get(taxonomy, spec.concept, dict, spec.taxonomy), "units", dict, where)


def _unit_conflict(spec, units):
    return (f"Conflicting units for {spec.taxonomy}:{spec.concept}: "
            f"expected only {spec.unit}, found {sorted(units)}")


def _unit_rows(units, spec):
    where = f"{spec.taxonomy}:{spec.concept}"
    rows = _get(units, spec.unit, list, f"{where}.units")
    if not rows:
        raise SnapshotError(f"No facts reported for {where}")
    return rows


def _collect(values, spec, item):
    key = (spec.taxonomy, spec.concept, item.period_start or "", item.period_end, item.document_id)
    if values.setdefault(key, item) != item:
        raise SnapshotError(f"One filing reports conflicting entries for {spec.taxonomy}:{spec.concept} "
                            f"ending {item.period_end}")


def normalize(cik, ticker, concepts, companyfacts, submissions):
    """Build a snapshot dict, or raise SnapshotError. Any defect rejects the whole snapshot."""
    cik, concepts = _request(cik, concepts, companyfacts, submissions)
    facts, filing_data = _load(companyfacts), _load(submissions)
    identity = _identity(facts, filing_data, cik, ticker, utc_text(submissions.retrieved_at))
    filings = _filings(filing_data)
    all_facts = _get(facts, "facts", dict, "companyfacts")
    values = {}
    for spec in concepts:
        units = _units(all_facts, spec)
        if set(units) != {spec.unit}:
            raise SnapshotError(_unit_conflict(spec, units))
        for row in _unit_rows(units, spec):
            _collect(values, spec, _value(spec, row, filings, companyfacts))

    body = {"schema_version": SCHEMA, "identity": asdict(identity),
            "requested_concepts": [asdict(c) for c in concepts],
            "sources": [companyfacts.reference(), submissions.reference()],
            "values": [asdict(values[k]) for k in sorted(values)]}
    return {**body, "snapshot_hash": digest(body)}


# Row fields the parser was written against. Others are ignored, and reported by diagnose().
FACT_FIELDS = frozenset({"start", "end", "val", "accn", "fy", "fp", "form", "filed", "frame"})


def diagnose(cik, ticker, concepts, companyfacts, submissions):
    """List every incompatibility found, for checking the parser against retained responses.

    Read-only: produces no values and relaxes nothing. `compatible` is exactly whether
    normalize() accepts the same input. Later checks are skipped when an earlier one they
    depend on fails, so a fixed problem can reveal another.
    """
    cik, concepts = _request(cik, concepts, companyfacts, submissions)
    report = {"cik": cik, "ticker": ticker, "sources": [companyfacts.reference(), submissions.reference()],
              "compatible": True, "first_rejection": None, "source_problems": [], "concepts": []}
    try:
        normalize(cik, ticker, concepts, companyfacts, submissions)
    except SnapshotError as error:
        report.update(compatible=False, first_rejection=str(error))

    def attempt(action):
        try:
            return action()
        except SnapshotError as error:
            report["source_problems"].append(str(error))
            return None

    facts = attempt(lambda: _load(companyfacts))
    filing_data = attempt(lambda: _load(submissions))
    filings = None
    if filing_data is not None:
        filings = attempt(lambda: _filings(filing_data))
        if facts is not None:
            attempt(lambda: _identity(facts, filing_data, cik, ticker, utc_text(submissions.retrieved_at)))
    all_facts = None if facts is None else attempt(lambda: _get(facts, "facts", dict, "companyfacts"))
    # Without a usable filing list, rows are still checked but not cross-checked against it.
    report["filing_cross_check"] = filings is not None

    for spec in concepts:
        entry = {**asdict(spec), "units_found": [], "rows": 0, "rows_accepted": 0,
                 "rows_in_recent_filings": 0, "unrecognized_fields": [], "problems": []}
        report["concepts"].append(entry)
        problems, unknown, values = {}, set(), {}

        def note(message, row):
            # Group rows that fail the same way even when the filing or period differs.
            kind = re.sub(r"\d{10}-\d{2}-\d{6}|\d{4}-\d{2}-\d{2}", "*", message)
            found = problems.setdefault(kind, {"message": message, "count": 0, "first_row": row})
            found["count"] += 1

        if all_facts is None:
            entry["problems"] = [{"message": "Not checked: companyfacts facts unavailable",
                                  "count": 1, "first_row": None}]
            continue
        try:
            units = _units(all_facts, spec)
            entry["units_found"] = sorted(units)
            if set(units) != {spec.unit}:
                note(_unit_conflict(spec, units), None)
            rows = _unit_rows(units, spec)
        except SnapshotError as error:
            note(str(error), None)
            rows = []
        entry["rows"] = len(rows)
        for index, row in enumerate(rows):
            if isinstance(row, dict):
                unknown |= row.keys() - FACT_FIELDS
            try:
                _collect(values, spec, _value(spec, row, filings or {}, companyfacts))
            except SnapshotError as error:
                note(str(error), index)
                continue
            entry["rows_accepted"] += 1
            entry["rows_in_recent_filings"] += row["accn"] in (filings or {})
        entry["unrecognized_fields"] = sorted(unknown)
        entry["problems"] = list(problems.values())
    return report


# Inclusive day ranges. They allow for 52/53-week calendars (13/14-week quarters, 371-day years).
PERIOD_LENGTHS = (("quarter", 80, 100), ("six_months", 170, 200), ("nine_months", 260, 290), ("annual", 350, 380))
ANNUAL_FORMS = ("10-K", "20-F", "40-F")  # amendments such as 10-K/A share the prefix


def _days(item):
    return (date.fromisoformat(item["period_end"]) - date.fromisoformat(item["period_start"])).days + 1


def _length(item):
    if item["period_start"] is None:
        return "instant"
    days = _days(item)
    return next((name for name, low, high in PERIOD_LENGTHS if low <= days <= high), "other")


def _fiscal_starts(items):
    """Fiscal-year start dates shown by annual periods in annual reports."""
    starts = set()
    for item in items:
        if _length(item) == "annual" and item["form"].startswith(ANNUAL_FORMS):
            starts.add(date.fromisoformat(item["period_start"]))
            starts.add(date.fromisoformat(item["period_end"]) + timedelta(days=1))
    return starts


def _period(item, starts):
    """Describe the measured period from its dates, never from the filing's fy/fp labels.

    `starts_fiscal_year` true means the period runs from a fiscal-year start (so a six- or
    nine-month period is year-to-date, and a quarter is the first quarter). False means it
    begins inside a known fiscal year. None means the available evidence cannot say.
    """
    length = _length(item)
    result = {"period_length": length, "period_days": None, "starts_fiscal_year": None}
    if length == "instant":
        return result
    result["period_days"] = _days(item)
    start = date.fromisoformat(item["period_start"])
    if start in starts:
        result["starts_fiscal_year"] = True
    elif any(0 < (start - known).days < 350 for known in starts):
        result["starts_fiscal_year"] = False
    return result


def values_as_of(snapshot, as_of):
    """Latest version of each concept/period available at `as_of`; later filings are excluded.

    When `observed_by_as_of` is false the answer is a reconstruction from a later retrieval,
    not evidence of what SEC served on that date.
    """
    utc_text(as_of)
    periods = {}
    for item in snapshot["values"]:
        if parse_time(item["available_at"]) <= as_of:
            key = (item["taxonomy"], item["concept"], item["unit"], item["period_start"] or "", item["period_end"])
            periods.setdefault(key, []).append(item)
    # Only filings available by `as_of` may establish the fiscal calendar.
    starts = _fiscal_starts([v for versions in periods.values() for v in versions])
    selected = []
    for key in sorted(periods):
        versions = periods[key]
        newest = max(parse_time(v["available_at"]) for v in versions)
        latest = [v for v in versions if parse_time(v["available_at"]) == newest]
        if len({v["value"] for v in latest}) != 1:
            raise SnapshotError(f"Cannot order same-time revisions of {key[0]}:{key[1]} ending {key[4]}")
        chosen = max(latest, key=lambda v: v["document_id"])
        selected.append({**chosen, **_period(chosen, starts), "versions_known": len(versions),
                         "revised": len({v["value"] for v in versions}) > 1})
    observed = all(parse_time(s["retrieved_at"]) <= as_of for s in snapshot["sources"])
    return {"snapshot_hash": snapshot["snapshot_hash"], "as_of": utc_text(as_of),
            "observed_by_as_of": observed, "values": selected}


def _write_once(path, data):
    """Atomically create a file; an existing file must already hold identical bytes."""
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(handle, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        try:
            os.link(temporary, path)
        except FileExistsError:
            if path.read_bytes() != data:
                raise SnapshotError(f"Stored file differs and will not be overwritten: {path.name}") from None
    finally:
        os.unlink(temporary)


class SnapshotStore:
    """raw/ holds response bytes, receipts/ holds retrieval records, normalized/ holds snapshots."""

    def __init__(self, root):
        self.root = Path(root)

    def put_raw(self, source):
        """Call before normalizing so that rejected responses are retained for diagnosis."""
        _write_once(self.root / "raw" / f"{source.sha256}.json", source.body)
        receipt = source.reference()
        _write_once(self.root / "receipts" / f"{digest(receipt)}.json", encode(receipt).encode())

    def create(self, cik, ticker, concepts, companyfacts, submissions):
        self.put_raw(companyfacts)
        self.put_raw(submissions)
        snapshot = normalize(cik, ticker, concepts, companyfacts, submissions)
        _write_once(self.root / "normalized" / f"{snapshot['snapshot_hash']}.json", encode(snapshot).encode())
        return snapshot

    def _read_source(self, ref):
        if not re.fullmatch(r"[0-9a-f]{64}", ref["sha256"]):
            raise SnapshotError("Invalid source hash")
        source = RawSource(ref["role"], ref["url"], parse_time(ref["retrieved_at"]), ref["origin"],
                           (self.root / "raw" / f"{ref['sha256']}.json").read_bytes())
        if source.reference() != ref:
            raise SnapshotError("Raw source does not match its recorded hash")
        return source

    def latest_live_source(self, role, cik):
        """Most recently retrieved retained SEC response for one company and role."""
        url = sec_url(role, cik)
        try:
            found = []
            for path in (self.root / "receipts").glob("*.json"):
                ref = json.loads(path.read_bytes())
                if digest(ref) != path.stem:
                    raise SnapshotError(f"Retrieval receipt was altered: {path.name}")
                if ref["origin"] == "sec_live" and ref["url"] == url and ref["role"] == role:
                    found.append(ref)
            if not found:
                raise SnapshotError(f"No retained live {role} response for this CIK in {self.root}")
            return self._read_source(max(found, key=lambda r: parse_time(r["retrieved_at"])))
        except SnapshotError:
            raise
        except (OSError, ValueError, KeyError, TypeError):
            raise SnapshotError("Retained response or receipt is missing or unreadable") from None

    def load(self, snapshot_hash):
        """Read a snapshot and re-derive it from the raw bytes; any difference is an error."""
        if not re.fullmatch(r"[0-9a-f]{64}", snapshot_hash):
            raise SnapshotError("Snapshot hash must be 64 hexadecimal characters")
        try:
            stored = json.loads((self.root / "normalized" / f"{snapshot_hash}.json").read_bytes())
            sources = {}
            for ref in stored["sources"]:
                source = self._read_source(ref)
                sources[source.role] = source
            rebuilt = normalize(stored["identity"]["cik"], stored["identity"]["ticker"],
                                [ConceptSpec(**c) for c in stored["requested_concepts"]],
                                sources["companyfacts"], sources["submissions"])
        except SnapshotError:
            raise
        except (OSError, ValueError, KeyError, TypeError):
            raise SnapshotError("Snapshot or raw source is missing or unreadable") from None
        if rebuilt != stored or rebuilt["snapshot_hash"] != snapshot_hash:
            raise SnapshotError("Stored snapshot does not match its raw sources")
        return stored
