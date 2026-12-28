#!/usr/bin/env python3
"""
MYTH / CYTHAN CODFISH — SHA-256 local proof-of-work demo
Standard-library only. This is an educational LOCAL TESTNET, not a Bitcoin
miner, mining pool client, wallet, or source of real cryptocurrency earnings.

Examples:
  python myth_codfish.py init
  python myth_codfish.py mine --data "first test block" --difficulty 4
  python myth_codfish.py status
  python myth_codfish.py validate
  python myth_codfish.py serve --host 127.0.0.1 --port 3333

The SQLite database is created beside this script as myth_chain.db.
"""

import argparse
import hashlib
import json
import sqlite3
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DB_PATH = Path(__file__).with_name("myth_chain.db")
MAX_DIFFICULTY = 6


def connect():
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    db.execute("""
        CREATE TABLE IF NOT EXISTS blocks (
            idx INTEGER PRIMARY KEY,
            timestamp REAL NOT NULL,
            data TEXT NOT NULL,
            previous_hash TEXT NOT NULL,
            nonce INTEGER NOT NULL,
            difficulty INTEGER NOT NULL,
            block_hash TEXT NOT NULL
        )
    """)
    db.commit()
    return db


def block_payload(idx, timestamp, data, previous_hash, nonce, difficulty):
    # Canonical serialization makes the hash reproducible.
    return json.dumps(
        {
            "index": idx,
            "timestamp": timestamp,
            "data": data,
            "previous_hash": previous_hash,
            "nonce": nonce,
            "difficulty": difficulty,
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")


def digest_block(idx, timestamp, data, previous_hash, nonce, difficulty):
    return hashlib.sha256(
        block_payload(idx, timestamp, data, previous_hash, nonce, difficulty)
    ).hexdigest()


def rows(db):
    return db.execute("SELECT * FROM blocks ORDER BY idx").fetchall()


def initialize():
    with connect() as db:
        if db.execute("SELECT COUNT(*) FROM blocks").fetchone()[0]:
            print(f"Chain already initialized: {DB_PATH}")
            return
        ts = time.time()
        data = "MYTH local testnet genesis block; no coin issuance"
        prev = "0" * 64
        h = digest_block(0, ts, data, prev, 0, 0)
        db.execute(
            "INSERT INTO blocks VALUES (?, ?, ?, ?, ?, ?, ?)",
            (0, ts, data, prev, 0, 0, h),
        )
    print(f"Initialized local chain: {DB_PATH}")


def mine(data, difficulty):
    if not 1 <= difficulty <= MAX_DIFFICULTY:
        raise SystemExit(f"Difficulty must be between 1 and {MAX_DIFFICULTY}.")
    initialize()
    with connect() as db:
        chain = rows(db)
        previous = chain[-1]
        idx = int(previous["idx"]) + 1
        ts = time.time()
        previous_hash = previous["block_hash"]
        target = "0" * difficulty
        nonce = 0
        started = time.time()

        print(f"Mining local test block #{idx} with SHA-256, difficulty {difficulty}...")
        while True:
            h = digest_block(idx, ts, data, previous_hash, nonce, difficulty)
            if h.startswith(target):
                break
            nonce += 1

        elapsed = max(time.time() - started, 0.000001)
        db.execute(
            "INSERT INTO blocks VALUES (?, ?, ?, ?, ?, ?, ?)",
            (idx, ts, data, previous_hash, nonce, difficulty, h),
        )

    print(f"Accepted block #{idx}")
    print(f"Hash: {h}")
    print(f"Nonce: {nonce} | Attempts/sec: {nonce / elapsed:,.0f} | Time: {elapsed:.3f}s")
    print("Reward: 0 — this local demo does not issue cryptocurrency.")


def validate():
    with connect() as db:
        chain = rows(db)
    if not chain:
        print("No chain. Run: python myth_codfish.py init")
        return False

    for i, block in enumerate(chain):
        expected = digest_block(
            block["idx"], block["timestamp"], block["data"],
            block["previous_hash"], block["nonce"], block["difficulty"]
        )
        if expected != block["block_hash"]:
            print(f"INVALID: block #{i} hash mismatch")
            return False
        if i == 0:
            if block["previous_hash"] != "0" * 64:
                print("INVALID: bad genesis link")
                return False
        else:
            prior = chain[i - 1]
            if block["previous_hash"] != prior["block_hash"]:
                print(f"INVALID: block #{i} previous-hash mismatch")
                return False
            if not block["block_hash"].startswith("0" * block["difficulty"]):
                print(f"INVALID: block #{i} does not meet proof-of-work target")
                return False

    print(f"VALID: {len(chain)} blocks; SHA-256 links and proof-of-work verified.")
    return True


def status():
    with connect() as db:
        chain = rows(db)
    if not chain:
        print("Chain not initialized. Run: python myth_codfish.py init")
        return
    latest = chain[-1]
    print("=== MYTH / CODFISH LOCAL TESTNET ===")
    print(f"Database: {DB_PATH}")
    print(f"Blocks: {len(chain)}")
    print(f"Latest height: {latest['idx']}")
    print(f"Latest hash: {latest['block_hash']}")
    print(f"Latest difficulty: {latest['difficulty']}")
    print("Network: local only | Currency balance: not applicable")
    print("Mining mode: SHA-256 proof-of-work demonstration")


def dashboard_html():
    with connect() as db:
        chain = rows(db)
    blocks = []
    for b in reversed(chain[-20:]):
        blocks.append(
            "<tr>"
            f"<td>{b['idx']}</td>"
            f"<td>{datetime.fromtimestamp(b['timestamp'], timezone.utc).isoformat()}</td>"
            f"<td><code>{b['block_hash'][:24]}…</code></td>"
            f"<td>{b['difficulty']}</td>"
            f"<td>{b['nonce']}</td>"
            f"<td>{b['data'][:100]}</td>"
            "</tr>"
        )
    table = "".join(blocks) or "<tr><td colspan='6'>No blocks yet. Run the mine command.</td></tr>"
    return f"""<!doctype html>
<html><head><meta charset="utf-8"><meta http-equiv="refresh" content="5">
<title>MYTH Codfish — Local Testnet</title>
<style>
body{{background:#07101c;color:#e9f5ff;font:15px system-ui;margin:2rem}}
h1{{color:#ffd34d}} .panel{{border:1px solid #16cfff;border-radius:10px;padding:1rem;margin:1rem 0}}
small,.muted{{color:#9cb4c8}} code{{overflow-wrap:anywhere;color:#73f6ff}}
table{{width:100%;border-collapse:collapse}} th,td{{padding:.65rem;text-align:left;border-bottom:1px solid #234}}
th{{color:#ffd34d}} .warning{{color:#ffcf6b}}
</style></head><body>
<h1>MYTH / CYTHAN CODFISH</h1>
<p class="muted">SHA-256 local proof-of-work dashboard · auto-refreshes every 5 seconds</p>
<div class="panel"><b>Chain height:</b> {len(chain)-1 if chain else 0}
&nbsp; <b>Blocks:</b> {len(chain)}
&nbsp; <b>Latest hash:</b> <code>{chain[-1]['block_hash'] if chain else 'not initialized'}</code></div>
<div class="panel warning"><b>LOCAL TESTNET ONLY.</b> This demo does not connect to Bitcoin,
a mining pool, or a peer network; it does not create spendable coins or real earnings.</div>
<div class="panel"><h2>Recent blocks</h2><table><thead><tr>
<th>Height</th><th>UTC time</th><th>Hash</th><th>Difficulty</th><th>Nonce</th><th>Data</th>
</tr></thead><tbody>{table}</tbody></table></div>
<p class="muted">To add a block: <code>python myth_codfish.py mine --data "your note" --difficulty 4</code></p>
</body></html>"""


def serve(host, port):
    initialize()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/api/blocks":
                with connect() as db:
                    payload = [dict(r) for r in rows(db)]
                body = json.dumps(payload, indent=2).encode()
                content_type = "application/json; charset=utf-8"
            elif self.path in ("/", "/index.html"):
                body = dashboard_html().encode("utf-8")
                content_type = "text/html; charset=utf-8"
            else:
                body = b"Not found"
                self.send_response(404)
                self.send_header("Content-Type", "text/plain")
                self.end_headers()
                self.wfile.write(body)
                return
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, fmt, *args):
            print("[http] " + fmt % args)

    server = ThreadingHTTPServer((host, port), Handler)
    print(f"Dashboard: http://{host}:{port}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping dashboard.")
    finally:
        server.server_close()


def main():
    parser = argparse.ArgumentParser(
        description="MYTH Codfish SHA-256 local testnet demonstration"
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init", help="create the local chain")
    sub.add_parser("status", help="show chain status")
    sub.add_parser("validate", help="verify every block and hash link")

    m = sub.add_parser("mine", help="mine one local demonstration block")
    m.add_argument("--data", default="MYTH test block")
    m.add_argument("--difficulty", type=int, default=4)

    s = sub.add_parser("serve", help="start the read-only web dashboard")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=3333)

    args = parser.parse_args()
    if args.command == "init":
        initialize()
    elif args.command == "mine":
        mine(args.data, args.difficulty)
    elif args.command == "status":
        status()
    elif args.command == "validate":
        raise SystemExit(0 if validate() else 1)
    elif args.command == "serve":
        serve(args.host, args.port)


if __name__ == "__main__":
    main()
