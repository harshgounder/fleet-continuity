#!/bin/sh
set -eu
cd "$(dirname "$0")"
python3 -B -m unittest discover -s tests -v
printf '%s\n' 'Verified: local mailbox and acknowledged Unix-socket delivery.' 'Live Codex, DSH and Warp integration: not tested by this check.'
