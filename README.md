# Fleet Continuity

A Linux-local mailbox and verifiable delivery baseline for a user, Codex and DSH. Run [verify.sh](verify.sh) after cloning. [State](state.json) records exactly which paths have been verified.

This project starts from an empty database. Messages are persisted locally. Sending a message and delivering it to an endpoint are separate operations. An endpoint must acknowledge the exact message ID before delivery is recorded as acknowledged. A missing or mismatched receipt stays uncertain until someone checks the recipient. Ordinary replies never start a model turn by themselves.

## Run locally

Requires Python 3 and Linux Unix-domain sockets. The verifier needs no accounts, API keys or network services.

```bash
./verify.sh
python3 fleet.py --db /tmp/fleet-example.db send --from user --to both "Read the project brief."
python3 fleet.py --db /tmp/fleet-example.db inbox codex
```

For normal use, omit the database flag to store the mailbox under your local state directory. The seat label identifies a message within this trusted local CLI. It is not authentication. Only run the CLI and its acknowledgment endpoint under your own account. See [rebuild and recovery](REBUILD.md).

## Decisions

- Use a single SQLite database for records. Keep live machine state outside Git.
- Verify transport using a disposable receiver that reads the envelope and returns a matching ID. Verify each real agent route using a separate, bounded round trip.
- Keep workflow decisions and failure evidence in Git as the project changes. A past decision earns trust from its inputs and reproducible checks.
- Model wake, active-turn steering, app launch and production workflows are outside this baseline's verified scope.
