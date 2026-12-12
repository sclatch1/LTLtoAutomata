# Person 5 — Marina
# What to be ready to explain
# Compare interleaving vs synchronous handshaking on Client and Server.
# Show why G (wait <-> busy) holds only when send_req and send_ack synchronize.

"""Toy client-server protocol demonstrating synchronous handshaking."""

from mc.model import ProgramGraph

INIT_VARS: dict[str, int] = {}
SYNC_ACTIONS = {"send_req", "send_ack"}

client = ProgramGraph(
    {"idle", "req", "wait"},
    "idle",
    [
        ("idle", None, lambda v: True, dict, "req"),
        ("req", "send_req", lambda v: True, dict, "wait"),
        ("wait", "send_ack", lambda v: True, dict, "idle"),
    ],
)

server = ProgramGraph(
    {"ready", "busy"},
    "ready",
    [
        ("ready", "send_req", lambda v: True, dict, "busy"),
        ("busy", "send_ack", lambda v: True, dict, "ready"),
    ],
)

PROCESSES = [client, server]

