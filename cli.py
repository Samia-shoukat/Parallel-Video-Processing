"""Command-line interface.

Examples:
    python cli.py run video.mp4 --mode parallel --workers 4 --ops grayscale blur
    python cli.py benchmark video.mp4 --ops blur edges --workers 1 2 4 --repeats 3
    python cli.py sample demo.mp4 --seconds 10 --size 1280x720

Kept tiny on purpose: every spawned worker process re-imports this file.
"""
import sys

if __name__ == "__main__":
    from ui.commands import main

    sys.exit(main())
