# Local persistence and explicit delivery

A single SQLite database records local messages and their per-recipient delivery states. It starts empty and lives outside Git. A delivery attempt succeeds only after the local receiver returns the exact message ID. An uncertain result requires deliberate review before a retry.

A collection of per-seat queue files would keep file formats simple but makes group sends and consistent delivery state harder to verify. Treating socket connection as delivery would be simpler still, but fails to establish whether the receiver accepted the envelope.

The tests create the database from a new path using the actual CLI, reopen it in separate processes, and compare valid and mismatched acknowledgment behavior. The same-user socket exchange verifies local transport. Application adapters require their own end-to-end checks.

Reopen the database decision when a real deployment requires two OS users or hosts to write to the same mailbox. Replace the socket receipt only after an adapter test shows that a matching acknowledgment survives a process restart and a mismatched message ID is rejected.
