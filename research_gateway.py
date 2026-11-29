"""Bounded, simulated research requests over the existing SQLite cost ledger.

No vendor SDK, endpoint, credentials or paid mode is provided. Injected fixture
handlers are trusted application code, not a sandbox. See docs/RESEARCH_GATEWAY.md.
"""
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import json

from control import Blocked, Journal, digest, encode


def whole(value, label, *, positive=False):
    if type(value) is not int or value < (1 if positive else 0):
        raise Blocked(f"{label} must be a {'positive' if positive else 'nonnegative'} integer")
    return value


def label(value, name):
    if not isinstance(value, str) or not value.strip() or len(value) > 200:
        raise Blocked(f"{name} must be nonempty text of at most 200 characters")
    return value


@dataclass(frozen=True)
class Limits:
    max_input_bytes: int = 64_000
    max_output_tokens: int = 1_000
    max_output_bytes: int = 64_000
    max_reservation_cents: int = 100

    def __post_init__(self):
        for name, value in asdict(self).items():
            whole(value, name, positive=name != "max_reservation_cents")


@dataclass(frozen=True)
class Rates:
    """Invented fixture prices, integer USD cents per million fixture tokens."""
    version: str
    input_cents_per_million: int
    output_cents_per_million: int

    def __post_init__(self):
        label(self.version, "rate version")
        whole(self.input_cents_per_million, "input rate")
        whole(self.output_cents_per_million, "output rate")

    def cost(self, input_tokens, output_tokens):
        whole(input_tokens, "reported input tokens")
        whole(output_tokens, "reported output tokens")
        amount = (input_tokens * self.input_cents_per_million
                  + output_tokens * self.output_cents_per_million)
        # Round the combined charge up once per call; never floating point.
        return (amount + 999_999) // 1_000_000


@dataclass(frozen=True)
class ProviderRequest:
    input_json: str
    input_tokens: int
    max_output_tokens: int


@dataclass(frozen=True)
class ProviderReply:
    response: object
    input_tokens: int
    output_tokens: int
    request_id: str


@dataclass(frozen=True)
class SimulatedAdapter:
    model: str
    version: str
    rates: Rates
    handler: object

    def __post_init__(self):
        label(self.model, "fixture model")
        label(self.version, "adapter version")
        if type(self.rates) is not Rates or not callable(self.handler):
            raise Blocked("A fixture rate card and callable handler are required")


@dataclass(frozen=True)
class ResearchGateway:
    journal: Journal
    adapter: SimulatedAdapter
    limits: Limits = field(default_factory=Limits, kw_only=True)

    def __post_init__(self):
        if type(self.adapter) is not SimulatedAdapter:
            raise Blocked("Only the simulated adapter is supported; paid mode is not implemented")
        if type(self.limits) is not Limits:
            raise Blocked("Explicit validated Limits required")

    def run(self, *, role, prompt, evidence, cutoff, prompt_version, policy_version):
        if role not in ("analyst", "critic", "synthesis"):
            raise Blocked("Unknown research role")
        label(prompt_version, "prompt version")
        label(policy_version, "policy version")
        if not isinstance(prompt, str) or not prompt.strip():
            raise Blocked("A nonempty prompt is required")
        if type(evidence) is not dict or not evidence:
            raise Blocked("A nonempty JSON evidence object is required")
        try:
            moment = datetime.fromisoformat(cutoff)
            if moment.utcoffset() is None:
                raise ValueError("timezone missing")
            cutoff = moment.astimezone(timezone.utc).isoformat()
            input_json = encode({"role": role, "prompt": prompt, "evidence": evidence,
                                 "cutoff": cutoff})
            size = len(input_json.encode("utf-8"))
        except (ValueError, TypeError, OverflowError, RecursionError, UnicodeError) as error:
            raise Blocked("Valid timezone-aware cutoff and finite JSON evidence required") from error
        if size > self.limits.max_input_bytes:
            raise Blocked("Research input exceeds the configured byte limit")
        # Fixture tokenization only: one UTF-8 byte = one token. This is not a
        # tokenizer estimate for Claude, OpenAI or any other vendor.
        request = ProviderRequest(input_json, size, self.limits.max_output_tokens)
        reservation = self.adapter.rates.cost(size, request.max_output_tokens)
        if reservation > self.limits.max_reservation_cents:
            raise Blocked("Research reservation exceeds the per-call limit")
        identity = {
            "role": role, "provider": "fixture", "model": self.adapter.model,
            "prompt_version": prompt_version, "policy_version": policy_version,
            "input_hash": digest(json.loads(input_json)),
            "gateway_version": "atlas-simulated-gateway-1",
            "adapter_version": self.adapter.version,
            "tokenizer_version": "fixture-utf8-bytes-1",
            "rates": asdict(self.adapter.rates), "limits": asdict(self.limits),
        }

        def invoke():
            reply = self.adapter.handler(request)
            if type(reply) is not ProviderReply:
                raise Blocked("Missing provider usage receipt; cost is uncertain")
            # Unusable usage cannot be rated. The journal retains the reservation
            # and blocks retries. A valid cost is recorded even for rejected output.
            cost = self.adapter.rates.cost(reply.input_tokens, reply.output_tokens)
            reasons = []
            if reply.input_tokens != request.input_tokens:
                reasons.append("INPUT_USAGE_MISMATCH")
            if reply.output_tokens > request.max_output_tokens:
                reasons.append("OUTPUT_TOKEN_LIMIT")
            if not isinstance(reply.request_id, str) or not reply.request_id.strip() or len(reply.request_id) > 200:
                reasons.append("INVALID_REQUEST_ID")
            try:
                text = encode(reply.response)
                output_size = len(text.encode("utf-8"))
            except (ValueError, TypeError, OverflowError, RecursionError, UnicodeError):
                text, output_size = None, None
                reasons.append("NON_JSON_RESPONSE")
            if output_size is not None and output_size > self.limits.max_output_bytes:
                reasons.append("OUTPUT_BYTE_LIMIT")
            record = {
                "mode": "SIMULATED", "identity": identity,
                "request_id": reply.request_id if "INVALID_REQUEST_ID" not in reasons else None,
                "usage": {"input_tokens": reply.input_tokens, "output_tokens": reply.output_tokens},
                "rated_cost_cents": cost, "reservation_cents": reservation,
                "status": "REJECTED" if reasons else "ACCEPTED", "reasons": reasons,
                "response": None if reasons else json.loads(text),
                "response_hash": None if reasons else digest(json.loads(text)),
            }
            return record, cost

        result = self.journal.research(identity, reservation, invoke)
        receipt = result["response"]
        if receipt["status"] != "ACCEPTED":
            raise Blocked("Research output rejected; cost recorded: " + ", ".join(receipt["reasons"]))
        return {"cached": result["cached"],
                "call_cost_cents": 0 if result["cached"] else receipt["rated_cost_cents"],
                "receipt": receipt}
