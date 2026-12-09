#!/usr/bin/env python3
# CoED: starts ACIM (cim.py, unchanged) with the CoED web console beside it.
#   python3 run.py [cim.py options] FOLDER
# Environment:
#   COED_PORT   web console port (default 8272, 0 = no console)
#   COED_DATA   where accounts and the session key live (default /cache/coed)
#   COED_ADMIN  "name:password" creates a first admin account if none exists
#   COED_NAME   display name (default CoED)
#   ACIM_DIR    where cim.py is (default /opt/acim)
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.environ.get("ACIM_DIR", "/opt/acim"))
sys.path.insert(1, HERE)

import cim    # noqa: E402  (the official ACIM, github.com/rperissi/acim)
import coed   # noqa: E402

port = int(os.environ.get("COED_PORT") or 8272)
if port:
    coed.start(cim, port, os.environ.get("COED_DATA") or "/cache/coed")
sys.exit(cim.main(["cim.py"] + sys.argv[1:]))
