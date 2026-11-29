"""Local paper-only approval journal and research-call reservation ledger."""
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
import time
import uuid
from policy import validate as validate_preview


class Blocked(ValueError):
    pass


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(encode(value).encode()).hexdigest()


def cents(value):
    if type(value) is not int or value < 0:
        raise Blocked("Costs must be nonnegative integer USD cents")
    return value


class Journal:
    def __init__(self, path, *, clock=time.time):
        self.path, self.clock = str(path), clock
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with self.tx() as db:
            db.executescript('''
                CREATE TABLE IF NOT EXISTS book (id INTEGER PRIMARY KEY CHECK(id=1), revision INTEGER,
                    state TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS proposals (id TEXT PRIMARY KEY, payload TEXT NOT NULL,
                    hash TEXT NOT NULL, expires REAL NOT NULL, revision INTEGER NOT NULL,
                    status TEXT NOT NULL, approved_hash TEXT, actor TEXT);
                CREATE TABLE IF NOT EXISTS events (seq INTEGER PRIMARY KEY AUTOINCREMENT,
                    body TEXT NOT NULL, previous TEXT NOT NULL, hash TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS budgets (period TEXT PRIMARY KEY, cap INTEGER NOT NULL);
                CREATE TABLE IF NOT EXISTS research (key TEXT PRIMARY KEY, period TEXT NOT NULL,
                    reserved INTEGER NOT NULL, actual INTEGER, status TEXT NOT NULL, response TEXT);
            ''')

    @contextmanager
    def tx(self):
        db = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        db.row_factory = sqlite3.Row
        try:
            db.execute("BEGIN IMMEDIATE")
            yield db
            if db.in_transaction:
                db.execute("COMMIT")
        except BaseException:
            if db.in_transaction:
                db.execute("ROLLBACK")
            raise
        finally:
            db.close()

    def _event(self, db, action, details):
        row = db.execute("SELECT hash FROM events ORDER BY seq DESC LIMIT 1").fetchone()
        previous = row[0] if row else "GENESIS"
        body = encode({"action": action, "details": details, "at": self.clock()})
        hash_ = digest({"previous": previous, "body": body})
        db.execute("INSERT INTO events(body,previous,hash) VALUES(?,?,?)", (body, previous, hash_))

    def initialize(self, state):
        with self.tx() as db:
            if db.execute("SELECT 1 FROM book").fetchone():
                raise Blocked("Book already initialized")
            db.execute("INSERT INTO book VALUES(1,0,?)", (encode(state),))
            self._event(db, "initialize_paper_book", {"state_hash": digest(state)})

    def book(self):
        with self.tx() as db:
            row = db.execute("SELECT revision,state FROM book WHERE id=1").fetchone()
            if row is None:
                raise Blocked("Initialize a paper book first")
            return {"revision": row[0], "state": json.loads(row[1])}

    def propose(self, payload, *, ttl=900):
        if type(ttl) is not int or not 0 < ttl <= 3600:
            raise Blocked("Proposal lifetime must be 1..3600 seconds")
        if payload.get("mode") != "SYNTHETIC_PAPER" or "before" not in payload or "after" not in payload:
            raise Blocked("Only synthetic paper previews are accepted in this release")
        validate_preview(payload)
        id_ = str(uuid.uuid4())
        with self.tx() as db:
            row = db.execute("SELECT revision,state FROM book WHERE id=1").fetchone()
            if row is None or payload.get("book_revision") != row[0] or encode(payload["before"]) != row[1]:
                raise Blocked("Proposal uses a different book state")
            text, hash_ = encode(payload), digest(payload)
            db.execute("INSERT INTO proposals VALUES(?,?,?,?,?,'PENDING',NULL,NULL)",
                       (id_, text, hash_, self.clock() + ttl, row[0]))
            self._event(db, "proposal_created", {"id": id_, "hash": hash_})
        return self.proposal(id_)

    def proposal(self, id_):
        with self.tx() as db:
            row = db.execute("SELECT * FROM proposals WHERE id=?", (id_,)).fetchone()
            if row is None:
                raise Blocked("Unknown proposal")
            result = dict(row)
            result["payload"] = json.loads(result["payload"])
            return result

    def _checked(self, db, id_, expected_hash):
        row = db.execute("SELECT * FROM proposals WHERE id=?", (id_,)).fetchone()
        if row is None:
            raise Blocked("Unknown proposal")
        payload = json.loads(row["payload"])
        if digest(payload) != row["hash"] or expected_hash != row["hash"]:
            raise Blocked("Proposal changed or digest does not match")
        validate_preview(payload)
        if row["expires"] <= self.clock():
            raise Blocked("Proposal expired; generate and review a new one")
        book = db.execute("SELECT revision,state FROM book WHERE id=1").fetchone()
        if book[0] != row["revision"] or encode(payload["before"]) != book[1]:
            raise Blocked("Book changed; new proposal and approval required")
        return row, payload

    def approve(self, id_, expected_hash, actor):
        if not isinstance(actor, str) or not actor.strip() or len(actor) > 100:
            raise Blocked("A short operator label is required")
        with self.tx() as db:
            row, _ = self._checked(db, id_, expected_hash)
            if row["status"] != "PENDING":
                raise Blocked("Proposal is not pending")
            db.execute("UPDATE proposals SET status='APPROVED',approved_hash=?,actor=? WHERE id=?",
                       (expected_hash, actor.strip(), id_))
            self._event(db, "paper_proposal_approved", {"id": id_, "hash": expected_hash, "actor": actor.strip()})

    def reject(self, id_):
        with self.tx() as db:
            row = db.execute("SELECT status FROM proposals WHERE id=?", (id_,)).fetchone()
            if row is None or row[0] not in ("PENDING", "APPROVED"):
                raise Blocked("Proposal cannot be rejected")
            db.execute("UPDATE proposals SET status='REJECTED' WHERE id=?", (id_,))
            self._event(db, "paper_proposal_rejected", {"id": id_})

    def commit_paper(self, id_, expected_hash):
        with self.tx() as db:
            row, payload = self._checked(db, id_, expected_hash)
            if row["status"] != "APPROVED" or row["approved_hash"] != expected_hash:
                raise Blocked("Exact, unused paper approval required")
            db.execute("UPDATE book SET revision=revision+1,state=? WHERE id=1", (encode(payload["after"]),))
            db.execute("UPDATE proposals SET status='RECORDED' WHERE id=?", (id_,))
            self._event(db, "paper_preview_recorded", {"id": id_, "hash": expected_hash,
                        "state_hash": digest(payload["after"])})
        return self.book()

    def verify_events(self):
        with self.tx() as db:
            previous, count = "GENESIS", 0
            for row in db.execute("SELECT body,previous,hash FROM events ORDER BY seq"):
                if row["previous"] != previous or row["hash"] != digest({"previous": previous, "body": row["body"]}):
                    raise Blocked("Event history altered")
                previous, count = row["hash"], count + 1
            return count

    def set_budget(self, period, cap):
        cents(cap)
        datetime.strptime(period, "%Y-%m")
        with self.tx() as db:
            if db.execute("SELECT 1 FROM budgets WHERE period=?", (period,)).fetchone():
                raise Blocked("Budget already configured; explicit reconciliation needed to change it")
            db.execute("INSERT INTO budgets VALUES(?,?)", (period, cap))

    def budget(self, period):
        with self.tx() as db:
            cap = db.execute("SELECT cap FROM budgets WHERE period=?", (period,)).fetchone()
            used = db.execute("SELECT COALESCE(SUM(COALESCE(actual,reserved)),0) FROM research WHERE period=?", (period,)).fetchone()[0]
            return {"cap_cents": cap[0] if cap else None, "accounted_cents": used}

    def research(self, identity, reservation_cents, worker):
        """worker returns (JSON response, actual USD cents); failures retain reservation."""
        cents(reservation_cents)
        required = {"role", "provider", "model", "prompt_version", "policy_version", "input_hash"}
        if not required <= identity.keys() or any(not isinstance(identity[k], str) or not identity[k] for k in required):
            raise Blocked("Complete versioned research identity required")
        key = digest(identity)
        period = datetime.fromtimestamp(self.clock(), timezone.utc).strftime("%Y-%m")
        with self.tx() as db:
            cached = db.execute("SELECT * FROM research WHERE key=?", (key,)).fetchone()
            if cached:
                if cached["status"] == "DONE":
                    return {"cached": True, "response": json.loads(cached["response"])}
                raise Blocked("Request in progress or needs cost reconciliation; no automatic retry")
            cap = db.execute("SELECT cap FROM budgets WHERE period=?", (period,)).fetchone()
            used = db.execute("SELECT COALESCE(SUM(COALESCE(actual,reserved)),0) FROM research WHERE period=?", (period,)).fetchone()[0]
            if cap is None or used + reservation_cents > cap[0] or used > cap[0]:
                raise Blocked("Research reservation exceeds configured monthly budget")
            db.execute("INSERT INTO research VALUES(?,?,?,?, 'RUNNING',NULL)", (key, period, reservation_cents, None))
        try:
            response, actual = worker()
            cents(actual)
            text = encode(response)
        except BaseException:
            with self.tx() as db:
                db.execute("UPDATE research SET status='UNCERTAIN' WHERE key=?", (key,))
            raise
        with self.tx() as db:
            status = "OVERRUN" if actual > reservation_cents else "DONE"
            db.execute("UPDATE research SET actual=?,status=?,response=? WHERE key=?", (actual, status, text, key))
        if status == "OVERRUN":
            raise Blocked("Provider cost exceeded reservation; actual recorded, reconciliation required")
        return {"cached": False, "response": response}
