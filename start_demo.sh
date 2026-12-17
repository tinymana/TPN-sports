#!/bin/sh
# The whole channel with made-up teams, captions and no voices. Needs only Python. Costs nothing. SAMPLE DATA stays on the screen.
cd "$(dirname "$0")" && SPORTS_DEMO=1 SPORTS_SILENT=1 python3 -m gantry.server
