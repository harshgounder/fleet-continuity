#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ "$#" -gt 0 ]; then
    if [ "$#" -ne 2 ] || [ "$1" != "--bundle" ]; then
        printf '%s\n' 'Usage: ./verify.sh [--bundle PATH]' >&2
        exit 2
    fi
    python3 - "$2" <<'PY'
from pathlib import Path
import subprocess
import sys
import tempfile

bundle = Path(sys.argv[1]).expanduser().resolve(strict=True)
with tempfile.TemporaryDirectory(prefix="fleet-bundle-") as directory:
    checkout = Path(directory) / "checkout"
    subprocess.run(["git", "clone", "--quiet", "-b", "main", str(bundle), str(checkout)], check=True)
    subprocess.run([str(checkout / "verify.sh")], check=True)
    print("Verified: offline bundle cloned and its own verifier passed.")
PY
    exit 0
fi
python3 - <<'PY'
import hashlib
import json
from pathlib import Path

state = json.loads(Path("state.json").read_text())["verification"]
digest = hashlib.sha256()
for name in sorted(state["files"]):
    digest.update(name.encode() + b"\0")
    digest.update(hashlib.sha256(Path(name).read_bytes()).digest())
if digest.hexdigest() != state["tested_files_sha256"]:
    raise SystemExit("State describes different test inputs. Reconcile the evidence record before reporting verification.")
print("Verified: state fingerprint matches the test inputs.")
PY
python3 -B -m unittest discover -s tests -v
printf '%s\n' 'Verified: local mailbox and acknowledged Unix-socket delivery.' 'Live Codex, DSH and Warp integration: not tested by this check.'
