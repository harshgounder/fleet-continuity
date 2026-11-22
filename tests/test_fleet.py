import json
from pathlib import Path
import socket
import tempfile
import threading
import unittest

import fleet


class FleetTest(unittest.TestCase):
    def test_group_and_peer_reply_are_persisted_with_separate_visibility(self):
        with tempfile.TemporaryDirectory() as directory, fleet.connect(Path(directory) / "mail.db") as db:
            root = fleet.send(db, "user", "both", "Read the plan.")
            reply = fleet.send(db, "dsh", "codex", "I found one issue.", root)
            self.assertEqual([m["id"] for m in fleet.inbox(db, "codex")], [root, reply])
            self.assertEqual([m["id"] for m in fleet.inbox(db, "dsh")], [root])
            with self.assertRaises(ValueError):
                fleet.send(db, "dsh", "codex", "Unbound reply.", "missing")

    def test_delivery_requires_exact_receiver_acknowledgement(self):
        with tempfile.TemporaryDirectory() as directory:
            with fleet.connect(Path(directory) / "mail.db") as db:
                message_id = fleet.send(db, "user", "codex", "Test delivery.")
                path = Path(directory) / "probe.sock"
                with socket.socket(socket.AF_UNIX) as listener:
                    listener.bind(str(path))
                    listener.listen()
                    def answer():
                        for ack_id in ("wrong-id", message_id):
                            peer, _ = listener.accept()
                            with peer, peer.makefile("rb") as incoming:
                                envelope = json.loads(incoming.readline())
                                assert envelope["id"] == message_id
                                peer.sendall((json.dumps({"id": ack_id, "ack": True}) + "\n").encode())
                    thread = threading.Thread(target=answer, daemon=True)
                    thread.start()
                    self.assertEqual(fleet.deliver(db, message_id, "codex", path), "uncertain")
                    self.assertEqual(fleet.deliver(db, message_id, "codex", path), "uncertain")
                    self.assertEqual(fleet.deliver(db, message_id, "codex", path, retry_uncertain=True), "acknowledged")
                    self.assertEqual(fleet.deliver(db, message_id, "codex", path), "acknowledged")
                    thread.join(timeout=2)
                    self.assertFalse(thread.is_alive())
