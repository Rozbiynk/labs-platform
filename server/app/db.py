import sqlite3
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lab_id TEXT NOT NULL,
    ts TEXT NOT NULL,
    score INTEGER NOT NULL,
    max_score INTEGER NOT NULL,
    passed INTEGER NOT NULL,
    hostname TEXT NOT NULL DEFAULT '',
    client_version TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS attempts_lab ON attempts(lab_id, ts);
CREATE TABLE IF NOT EXISTS check_results (
    attempt_id INTEGER NOT NULL REFERENCES attempts(id) ON DELETE CASCADE,
    check_id TEXT NOT NULL,
    ok INTEGER NOT NULL,
    points INTEGER NOT NULL,
    message TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS check_results_attempt ON check_results(attempt_id);
"""


class DB:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.conn() as c:
            c.execute("PRAGMA journal_mode=WAL")
            c.executescript(SCHEMA)

    @contextmanager
    def conn(self):
        c = sqlite3.connect(self.path, timeout=10)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA foreign_keys=ON")
        try:
            yield c
            c.commit()
        finally:
            c.close()

    def add_attempt(self, r, ts: str) -> int:
        with self.conn() as c:
            cur = c.execute(
                "INSERT INTO attempts(lab_id, ts, score, max_score, passed, hostname, client_version)"
                " VALUES (?,?,?,?,?,?,?)",
                (r.lab_id, ts, r.score, r.max_score, int(r.passed), r.hostname, r.client_version),
            )
            aid = cur.lastrowid
            c.executemany(
                "INSERT INTO check_results(attempt_id, check_id, ok, points, message) VALUES (?,?,?,?,?)",
                [(aid, ch.id, int(ch.ok), ch.points, ch.message) for ch in r.checks],
            )
            return aid

    def progress(self) -> dict[str, dict]:
        with self.conn() as c:
            rows = c.execute(
                "SELECT lab_id, MAX(score) AS best, COUNT(*) AS n, MAX(ts) AS last FROM attempts GROUP BY lab_id"
            ).fetchall()
        return {r["lab_id"]: {"best_score": r["best"], "attempts": r["n"], "last_ts": r["last"]} for r in rows}

    def attempts(self, lab_id: str, limit: int) -> list[dict]:
        with self.conn() as c:
            rows = c.execute(
                "SELECT * FROM attempts WHERE lab_id = ? ORDER BY ts DESC, id DESC LIMIT ?", (lab_id, limit)
            ).fetchall()
            out = []
            for a in rows:
                checks = c.execute(
                    "SELECT check_id AS id, ok, points, message FROM check_results WHERE attempt_id = ? ORDER BY rowid",
                    (a["id"],),
                ).fetchall()
                d = dict(a)
                d["passed"] = bool(d["passed"])
                d["checks"] = [dict(ch, ok=bool(ch["ok"])) for ch in checks]
                out.append(d)
        return out
