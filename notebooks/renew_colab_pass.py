"""Give a running Colab session a fresh access pass. Run in WSL with /usr/bin/python3, where the Colab CLI is installed.

The pass lasts about an hour and Colab CLI 0.6.0 never renews it, so after an hour copies fail and the CLI drops the session
although the machine is still running. Colab's own list of the account's machines comes with a fresh pass.

    python3 notebooks/renew_colab_pass.py SESSION                      renew, and start the keep-alive again if it died; prints nothing
    python3 notebooks/renew_colab_pass.py SESSION ENDPOINT [KERNEL]    take back a machine the CLI has dropped
"""
import os
import sys

from colab_cli.common import state
from colab_cli.commands.session import spawn_keep_alive
from colab_cli.state import SessionState

name, endpoint, kernel = (sys.argv[1:] + [None, None])[:3]
known = state.store.get(name)
wanted = known.endpoint if known else endpoint
machine = next((a for a in state.client.list_assignments() if a.endpoint == wanted), None)
if machine is None:
    sys.exit(f"Colab no longer has the machine for {name}")
fresh = {"token": machine.runtime_proxy_info.token, "url": machine.runtime_proxy_info.url}
known = state.store.get(name)      # again: another command may have written to it meanwhile
if known:
    running = f"/proc/{known.keep_alive_pid}/cmdline"
    if not (os.path.exists(running) and b"keep-alive" in open(running, "rb").read()):      # it dies when WSL is closed, and then Colab may take the machine
        fresh["keep_alive_pid"] = spawn_keep_alive(wanted, name, auth_provider=state.auth_provider, config_path=state.config_path)
    state.store.add(known.model_copy(update=fresh))
else:
    back = SessionState(name=name, endpoint=wanted, variant="GPU", accelerator=machine.accelerator.value, kernel_id=kernel, **fresh)
    state.store.add(back)
    back.keep_alive_pid = spawn_keep_alive(wanted, name, auth_provider=state.auth_provider, config_path=state.config_path)
    state.store.add(back)
    print("taken back:", name, "| pass good for", machine.runtime_proxy_info.token_expires_in_seconds, "seconds")
