"""Version-pinned integration using upstream assess/build-orders/SimBroker."""
import os
from pathlib import Path
import subprocess
import sys

PIN = "5c553b5222044f6a5527bd377b4104c50ee0ad28"


def load():
    root = Path(os.environ.get("ATLAS_UPSTREAM_PATH", str(Path(__file__).parent / "vendor/ai-hedge-fund"))).resolve()
    try:
        head = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True, stderr=subprocess.DEVNULL).strip()
        dirty = subprocess.check_output(["git", "-C", str(root), "status", "--porcelain", "--untracked-files=no"], text=True)
    except (OSError, subprocess.CalledProcessError):
        raise ValueError("Pinned upstream checkout missing; follow README setup") from None
    if head != PIN or dirty:
        raise ValueError("Upstream revision mismatch or modified tracked files; integration blocked")
    sys.path.insert(0, str(root))
    import hedge_fund
    if Path(hedge_fund.__file__).resolve().parent != root / "hedge_fund":
        raise ValueError("Unexpected upstream Python package loaded")
    return root


def preview(book):
    load()
    from hedge_fund.brokers.sim import SimBroker
    from hedge_fund.brokers.models import Position
    from hedge_fund.data.models import Price
    from hedge_fund.fund import Fund, FundSpec
    from hedge_fund.models import Signal
    from hedge_fund.pipeline import assess_fund, build_orders
    from hedge_fund.signals import ALPHA_MODEL_REGISTRY

    class FixtureAnalyst:
        investment_approach = "long_only"
        horizon_days = 21
        name = "atlas_fixture"

        def predict(self, ticker, date, data_client):
            return Signal(model_name=self.name, ticker=ticker, date=date, value=1.0,
                          metadata={"synthetic": True, "thesis": "Fixed demonstration signal; no AI call"})

    class Data:
        def get_prices(self, ticker, start_date, end_date, **kwargs):
            value = {"DEMO_A": 100.0, "DEMO_B": 200.0, "SPY": 100.0}[ticker]
            return [Price(open=value, close=value, high=value, low=value, volume=100000,
                          time=f"{end_date}T00:00:00Z")]

    previous = ALPHA_MODEL_REGISTRY.get("atlas_fixture")
    ALPHA_MODEL_REGISTRY["atlas_fixture"] = FixtureAnalyst
    try:
        spec = FundSpec(schema_version=2, name="Atlas synthetic control demo", capital=10000,
                        strategies=[{"name": "demo", "models": [{"name": "atlas_fixture"}],
                                     "blend": {"mode": "long_only", "gross_target": 0.4}}],
                        risk={"max_position_pct": 0.25, "max_gross_exposure": 0.5},
                        costs={"spread_bps": 5, "commission_per_share": 0.005,
                               "impact_coefficient": 0, "min_trade_pct": 0})
        fund = Fund(spec, models={"demo": [FixtureAnalyst()]})
        decision = assess_fund(fund, "2024-06-03", Data(), ["DEMO_A", "DEMO_B"])
    finally:
        if previous is None:
            ALPHA_MODEL_REGISTRY.pop("atlas_fixture", None)
        else:
            ALPHA_MODEL_REGISTRY["atlas_fixture"] = previous
    before = book["state"]
    marks = {"DEMO_A": 100.0, "DEMO_B": 200.0}
    if set(before["positions"]) - marks.keys():
        raise ValueError("Demo cannot value unknown holdings")
    positions = {t: Position(ticker=t, shares=q) for t, q in before["positions"].items()}
    equity = before["cash"] + sum(p.shares * marks[t] for t, p in positions.items())
    orders = build_orders(decision.final_weights, positions, marks, equity)
    broker = SimBroker(cash=before["cash"], costs=spec.costs)
    # Pinned-version restoration shim: upstream has no public initial-holdings constructor.
    broker._shares = dict(before["positions"])
    fills = [broker.place_order(order) for order in orders]
    after = {"cash": broker.cash(), "positions": {t: p.shares for t, p in broker.positions().items()}}
    if after["cash"] < 0 or any(q < 0 for q in after["positions"].values()):
        raise ValueError("Atlas demo requires nonnegative cash and long-only holdings")
    nav = after["cash"] + sum(q * marks[t] for t, q in after["positions"].items())
    if any(q * marks[t] / nav > 0.25 + 1e-9 for t, q in after["positions"].items()):
        raise ValueError("Post-cost position cap exceeded")
    return {"mode": "SYNTHETIC_PAPER", "upstream_commit": PIN,
            "policy_version": "atlas-synthetic-v0.2",
            "book_revision": book["revision"], "before": before, "after": after,
            "assessment": decision.model_dump(mode="json"), "marks": marks,
            "orders": [o.model_dump(mode="json") for o in orders],
            "hypothetical_fills": [f.model_dump(mode="json") for f in fills],
            "simulated_nav": nav,
            "notice": "Frozen synthetic preview at invented prices. Approval records this exact preview; it does not submit orders or refresh quotes."}
