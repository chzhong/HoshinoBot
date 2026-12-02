"""Restart requests handled by the Docker entrypoint."""

import os
import signal


RESTART_EXIT_CODE = 75
enabled = False
requested = False


def enable_if_supervised():
    global enabled
    enabled = os.environ.get('HOSHINO_SUPERVISED_RESTART') == '1'


def request_restart():
    global requested
    if not enabled or requested:
        return

    # Quart handles SIGTERM by shutting down the server and its event loop.
    requested = True
    signal.raise_signal(signal.SIGTERM)
