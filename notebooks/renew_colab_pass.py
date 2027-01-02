"""Give a running Colab session a fresh access pass. Run in WSL with /usr/bin/python3, where the Colab CLI (0.8.1 or later) is installed.

The pass lasts about an hour. Since 0.8.1 the CLI renews it by itself before each command, so this is needed for two things only:
to hear whether Colab still has the machine, and to take back a machine that the CLI has dropped although it is still running.

    python3 notebooks/renew_colab_pass.py SESSION                      renew; prints nothing of its own if all is well
    python3 notebooks/renew_colab_pass.py SESSION ENDPOINT [KERNEL]    take back a machine the CLI has dropped
"""
import sys

from colab_cli.common import state
from colab_cli.state import SessionState

name, endpoint, kernel = (sys.argv[1:] + [None, None])[:3]
known = state.store.get(name)
wanted = known.endpoint if known else endpoint
machine = next((a for a in state.client.list_assignments() if a.endpoint == wanted), None)
if machine is None:
    sys.exit(f"Colab no longer has the machine for {name}")
info = machine.runtime_proxy_info
fresh = {"token": info.token, "url": info.url, "token_expires_at": info.expires_at()}
known = state.store.get(name)      # again: another command may have written to it meanwhile
if known:
    state.store.add(known.model_copy(update=fresh))
else:
    state.store.add(SessionState(name=name, endpoint=wanted, variant="GPU", accelerator=machine.accelerator.value, kernel_id=kernel, **fresh))
    print("taken back:", name, "| pass good for", info.token_expires_in_seconds, "seconds")
