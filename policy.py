"""Independent fixed policy for the synthetic demonstration only."""
import math

POLICY = "atlas-synthetic-v0.2"
PIN = "5c553b5222044f6a5527bd377b4104c50ee0ad28"


def number(value):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError("Finite numbers required")
    return value


def validate(payload):
    if payload.get("mode") != "SYNTHETIC_PAPER" or payload.get("policy_version") != POLICY or payload.get("upstream_commit") != PIN:
        raise ValueError("Unknown paper mode, policy or upstream revision")
    marks = payload["marks"]
    if set(marks) != {"DEMO_A", "DEMO_B"} or any(number(p) <= 0 for p in marks.values()):
        raise ValueError("Only the two invented demo instruments are permitted")
    for name in ("before", "after"):
        state = payload[name]
        if number(state["cash"]) < 0 or set(state["positions"]) - marks.keys():
            raise ValueError("Invalid paper cash or instrument")
        if any(type(q) is not int or q < 0 for q in state["positions"].values()):
            raise ValueError("Long-only whole-share positions required")
    cash, positions = payload["before"]["cash"], dict(payload["before"]["positions"])
    orders, fills = payload["orders"], payload["hypothetical_fills"]
    if not isinstance(orders, list) or not isinstance(fills, list) or len(orders) != len(fills):
        raise ValueError("Every hypothetical order needs exactly one fill")
    for order, fill in zip(orders, fills):
        ticker, side, quantity = order["ticker"], order["side"], order["quantity"]
        if ticker not in marks or side not in ("buy", "sell") or type(quantity) is not int or quantity <= 0:
            raise ValueError("Invalid order")
        if any(fill.get(k) != order[k] for k in ("ticker", "side", "quantity")):
            raise ValueError("Fill differs from approved order")
        if number(order["price"]) != marks[ticker]:
            raise ValueError("Order price differs from frozen quote")
        expected = marks[ticker] * (1.0005 if side == "buy" else 0.9995)
        if not math.isclose(number(fill["price"]), expected, rel_tol=1e-12, abs_tol=1e-9):
            raise ValueError("Fill differs from fixed demo spread model")
        sign = 1 if side == "buy" else -1
        positions[ticker] = positions.get(ticker, 0) + sign * quantity
        if positions[ticker] < 0:
            raise ValueError("Order would create a short position")
        cash -= sign * quantity * expected + quantity * 0.005
    positions = {t: q for t, q in positions.items() if q}
    if positions != {t: q for t, q in payload["after"]["positions"].items() if q} or not math.isclose(cash, payload["after"]["cash"], abs_tol=1e-8, rel_tol=1e-12):
        raise ValueError("Paper accounting does not reconcile to hypothetical fills")
    nav = cash + sum(q * marks[t] for t, q in positions.items())
    if nav <= 0 or not math.isclose(number(payload["simulated_nav"]), nav, abs_tol=1e-8, rel_tol=1e-12):
        raise ValueError("Invalid marked portfolio value")
    weights = [q * marks[t] / nav for t, q in positions.items()]
    if any(w > 0.25 + 1e-9 for w in weights) or sum(weights) > 0.5 + 1e-9:
        raise ValueError("Post-cost portfolio exceeds demo risk limits")
