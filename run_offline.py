"""Launch a fresh, allowlisted child environment; block sockets before imports."""

import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile


def blocked(*args, **kwargs):
    raise PermissionError("offline harness blocks sockets, listeners and DNS")


def child(mode):
    def audit(event, args):
        if event.startswith("socket."):
            blocked()
    sys.addaudithook(audit)
    socket.create_connection = blocked
    socket.getaddrinfo = blocked
    import importlib.metadata as metadata
    import json
    import unittest
    import hypothesis
    import test_contract

    distribution = metadata.distribution("hypothesis")
    print("Hypothesis", hypothesis.__version__, "imported from", hypothesis.__file__, flush=True)
    print("Install origin:", distribution.read_text("direct_url.json"), flush=True)
    print("Resolved:", json.dumps(sorted(
        (dist.metadata["Name"], dist.version) for dist in metadata.distributions())), flush=True)
    if mode == "mutant":
        result = test_contract.mutant_suite()
    else:
        result = unittest.TextTestRunner(verbosity=2).run(
            unittest.defaultTestLoader.loadTestsFromModule(test_contract))
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--child":
        raise SystemExit(child(sys.argv[2]))
    if sys.argv[1:] not in ([], ["--mutant"]):
        raise SystemExit("usage: python run_offline.py [--mutant]")
    mode = "mutant" if sys.argv[1:] else "normal"
    with tempfile.TemporaryDirectory(prefix="osi18-") as isolated:
        # Never inherit API tokens, cloud credentials, proxy settings or plugins.
        env = {key: os.environ[key] for key in ("SYSTEMROOT", "WINDIR") if key in os.environ}
        env.update(HOME=isolated, USERPROFILE=isolated, APPDATA=isolated,
                   LOCALAPPDATA=isolated, XDG_CONFIG_HOME=isolated,
                   XDG_CACHE_HOME=isolated, TEMP=isolated, TMP=isolated,
                   HYPOTHESIS_STORAGE_DIRECTORY=isolated,
                   DO_NOT_TRACK="1", OTEL_SDK_DISABLED="true")
        command = [sys.executable, "-I", "-B", "-c",
                   "import sys,runpy; root=sys.argv.pop(1); sys.path.insert(0,root); "
                   "runpy.run_path(root+'/run_offline.py',run_name='__main__')",
                   str(Path(__file__).resolve().parent), "--child", mode]
        # run_path sees the script as argv[0], followed by --child and mode.
        raise SystemExit(subprocess.run(command, env=env, cwd=isolated).returncode)
