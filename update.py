#!/usr/bin/env python3
"""Preview managed file updates. Use --diff for the full patch."""
import sys
sys.dont_write_bytecode = True
from setup import main
import subprocess

if __name__ == "__main__":
    try:
        main(update=True)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        sys.exit(str(exc))
