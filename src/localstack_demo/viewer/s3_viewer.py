#!/usr/bin/env python3
"""
Entry point for LocalStack S3 Viewer web application
"""

from .app import run_app

if __name__ == "__main__":
    # Ensure dependencies are installed
    try:
        import flask  # noqa: F401
        import humanize  # noqa: F401
    except ImportError:
        print("Installing required packages...")
        import subprocess

        subprocess.check_call(["pip", "install", "flask", "humanize"])

    run_app()
