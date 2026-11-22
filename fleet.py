#!/usr/bin/env python3
"""Local, explicit-delivery mailbox for a small agent fleet."""
import argparse
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import socket
import sqlite3
import stat
import struct
from uuid import uuid4

SEATS = ("user", "codex", "dsh")


@contextmanager
def connect(path):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    descriptor = os.open(path, os.O_CREAT | os.O_RDWR, 0o600)
    os.close(descriptor)
    db = sqlite3.connect(path, timeout=5)
    try:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.executescript("""
            CREATE TABLE IF NOT EXISTS messages (
                id TEXT PRIMARY KEY, sender TEXT NOT NULL, body TEXT NOT NULL,
                reply_to TEXT REFERENCES messages(id)
            );
            CREATE TABLE IF NOT EXISTS deliveries (
                message_id TEXT REFERENCES messages(id), recipient TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'stored',
                PRIMARY KEY (message_id, recipient)
            );
        """)
        yield db
    finally:
        db.close()


def send(db, sender, target, body, reply_to=None):
    if sender not in SEATS or target not in (*SEATS, "both"):
        raise ValueError("Unknown seat.")
    recipients = ("codex", "dsh") if target == "both" else (target,)
    recipients = tuple(recipient for recipient in recipients if recipient != sender)
    if not recipients or not body.strip() or len(body.encode()) > 8000:
        raise ValueError("Supply a recipient other than yourself and 1–8000 bytes of text.")
    mid = uuid4().hex
    with db:
        if reply_to and not db.execute(
            "SELECT 1 FROM deliveries WHERE message_id=? AND recipient=?", (reply_to, sender)
        ).fetchone():
            raise ValueError("Reply target was not addressed to this seat.")
        db.execute("INSERT INTO messages(id,sender,body,reply_to) VALUES (?,?,?,?)",
                   (mid, sender, body, reply_to))
        db.executemany("INSERT INTO deliveries(message_id,recipient) VALUES (?,?)",
                       [(mid, recipient) for recipient in recipients])
    return mid


def inbox(db, seat):
    return [dict(row) for row in db.execute("""
        SELECT m.id, m.sender, m.body, m.reply_to, d.recipient, d.status
        FROM messages m JOIN deliveries d ON m.id=d.message_id
        WHERE d.recipient=? ORDER BY m.rowid
    """, (seat,))]


def deliver(db, message_id, seat, endpoint, retry_uncertain=False):
    database = Path(db.execute("PRAGMA database_list").fetchone()[2])
    lock_path = database.with_suffix(database.suffix + ".dispatch.lock")
    with lock_path.open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return "busy"
        return dispatch_locked(db, message_id, seat, endpoint, retry_uncertain)


def dispatch_locked(db, message_id, seat, endpoint, retry_uncertain):
    record = db.execute("""
        SELECT m.id, m.sender, m.body, m.reply_to, d.recipient, d.status
        FROM messages m JOIN deliveries d ON m.id=d.message_id
        WHERE m.id=? AND d.recipient=?
    """, (message_id, seat)).fetchone()
    if record is None:
        raise ValueError("No delivery for that message and recipient.")
    current = record["status"]
    if current == "acknowledged" or (current == "uncertain" and not retry_uncertain):
        return current
    details = endpoint.stat()
    if not stat.S_ISSOCK(details.st_mode) or details.st_uid != os.getuid():
        raise ValueError("The endpoint must be a local Unix socket owned by this user.")

    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
        connection.settimeout(3)
        connection.connect(str(endpoint))
        credentials = connection.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize("3i"))
        if struct.unpack("3i", credentials)[1] != os.getuid():
            raise ValueError("The receiving process belongs to another user.")
        with db:
            claim = db.execute("UPDATE deliveries SET status='uncertain' "
                               "WHERE message_id=? AND recipient=? AND status=?",
                               (message_id, seat, current))
        if not claim.rowcount:
            return "uncertain"
        envelope = {key: record[key] for key in record.keys() if key != "status"}
        try:
            connection.sendall((json.dumps(envelope) + "\n").encode())
            with connection.makefile("rb") as response:
                receipt = json.loads(response.readline(4096))
        except (OSError, ValueError):
            return "uncertain"
    if not isinstance(receipt, dict) or receipt.get("id") != message_id or receipt.get("ack") is not True:
        return "uncertain"
    with db:
        db.execute("UPDATE deliveries SET status='acknowledged' WHERE message_id=? AND recipient=?",
                   (message_id, seat))
    return "acknowledged"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path,
                        default=Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state")) /
                        "fleet-continuity/mail.db")
    commands = parser.add_subparsers(dest="op", required=True)
    transmit = commands.add_parser("send")
    transmit.add_argument("--from", dest="sender", choices=SEATS, required=True)
    transmit.add_argument("--to", choices=(*SEATS, "both"), required=True)
    transmit.add_argument("--reply-to")
    transmit.add_argument("text")
    receive = commands.add_parser("inbox")
    receive.add_argument("seat", choices=SEATS)
    route = commands.add_parser("deliver")
    route.add_argument("message_id")
    route.add_argument("seat", choices=SEATS)
    route.add_argument("socket", type=Path)
    route.add_argument("--retry-uncertain", action="store_true",
                       help="Reattempt after checking the receiver, which may already have processed it.")
    args = parser.parse_args()
    try:
        with connect(args.db.expanduser()) as db:
            if args.op == "send":
                result = {"id": send(db, args.sender, args.to, args.text, args.reply_to)}
            elif args.op == "inbox":
                result = inbox(db, args.seat)
            else:
                status = deliver(db, args.message_id, args.seat, args.socket, args.retry_uncertain)
                print(json.dumps({"status": status}))
                return 0 if status == "acknowledged" else 1
    except (OSError, ValueError, sqlite3.Error) as error:
        parser.exit(2, f"{error}\n")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
