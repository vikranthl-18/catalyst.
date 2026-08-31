#!/usr/bin/env python3
"""Minimal double-fork daemonizer.

Detaches a child process into its own session (os.setsid) so it survives the
terminal tool's process-group teardown. Usage:

    daemonize.py --pidfile <path> -- <command...>

The command runs with the CWD of this helper; set it via os.chdir if needed.
"""
import os
import sys


def main() -> int:
    args = sys.argv[1:]
    pidfile = None
    if args and args[0] == "--pidfile":
        pidfile = args[1]
        args = args[2:]
    assert args and args[0] == "--", "usage: daemonize.py [--pidfile p] -- cmd..."
    cmd = args[1:]

    # First fork -> detach from controlling terminal.
    if os.fork() > 0:
        os._exit(0)
    os.setsid()

    # Second fork -> ensure we are not a session leader (never regain a tty).
    if os.fork() > 0:
        os._exit(0)

    # Redirect stdio to /dev/null unless the caller passes explicit redirects.
    devnull = os.open(os.devnull, os.O_RDWR)
    for fd in (0, 1, 2):
        try:
            os.dup2(devnull, fd)
        except OSError:
            pass

    pid = os.fork()
    if pid > 0:
        # Third fork's parent records the daemon PID and exits.
        if pidfile:
            with open(pidfile, "w") as f:
                f.write(str(pid))
        os._exit(0)

    # Grandchild: exec the command.
    try:
        os.execvp(cmd[0], cmd)
    except OSError as e:
        sys.stderr.write(f"daemonize exec failed: {e}\n")
        os._exit(127)


if __name__ == "__main__":
    os._exit(main())