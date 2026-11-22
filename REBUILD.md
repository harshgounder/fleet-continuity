# Rebuild and recovery

1. Clone the repository and run `./verify.sh`. The socket fixture uses its own temporary directory and no real agent sessions.
2. Use the local mailbox with a fresh database to verify that a broadcast appears in both inboxes.
3. For endpoint integration, configure a receiver on a private same-user Unix socket. It reads a newline-delimited JSON envelope with `id`, `sender`, `body`, `reply_to`, and `recipient`. After recording the message ID and accepting responsibility for it, the receiver returns one JSON line with the same `id` and `ack: true`. Consumers should deduplicate by ID. Seat labels are metadata; the CLI has no per-seat authentication. Point `fleet.py deliver MESSAGE_ID SEAT PATH_TO_SOCKET` at that receiver.
4. Test the Codex and DSH integrations separately when adapters are available. Verify delivery into the correct running sessions, a matching human-readable reply, and the absence of duplicate wakes. A socket receipt alone covers the local transport.
5. Update the state record with the checked revision, timestamp, route, and result. Preserve unknowns. Keep the database, credentials, paths containing usernames, and session IDs out of the public record.

For recovery, keep a clone and an offline Git bundle on separate storage. Create and test a bundle from a committed baseline:

```bash
git bundle create /path/to/backup/fleet-continuity.bundle main
./verify.sh --bundle /path/to/backup/fleet-continuity.bundle
```

The second command clones the bundle into a temporary directory and runs that checkout's verifier. Archive any private application state independently under your control. A different provider or GitHub login requires separate access to that provider's session history.
