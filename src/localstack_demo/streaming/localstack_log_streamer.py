#!/usr/bin/env python3
"""
LocalStack Raw Log Streamer for Tinybird
Implements the 'store raw, parse later' pattern
"""

import json
import os
import signal
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from queue import Queue
from typing import Optional

from localstack_demo.logging_config import get_logger

logger = get_logger(__name__)


class RawLogStreamer:
    """Streams raw LocalStack logs to Tinybird without parsing"""

    def __init__(self, tinybird_token: str, tinybird_host: Optional[str] = None):
        self.token = tinybird_token
        self.host = tinybird_host or "https://api.europe-west2.gcp.tinybird.co"
        self.batch = []
        self.batch_size = 1000
        self.batch_timeout = 5  # seconds
        self.last_flush = time.time()
        self.environment = os.getenv("ENVIRONMENT", "development")
        self.hostname = os.getenv("HOSTNAME", "localhost")
        self.log_queue = Queue()
        self.running = True

    def extract_log_level(self, line: str) -> Optional[str]:
        """Extract log level for quick filtering (minimal parsing)"""
        for level in ["ERROR", "WARN", "INFO", "DEBUG"]:
            if f" {level} " in line:
                return level
        return None

    def add_log_line(self, line: str):
        """Add raw log line with minimal metadata"""
        line = line.strip()
        if not line:
            return

        # Validate log line format (should contain timestamp and AWS request info)
        if not ("localstack.request.aws" in line and "AWS" in line and "=>" in line):
            return

        event = {
            "raw_log": line,
            "timestamp_collected": datetime.now(timezone.utc).isoformat(),
            "log_level_raw": self.extract_log_level(line),
            "source": "localstack",
            "environment": self.environment,
            "host": self.hostname,
            "ingestion_batch_id": f"{self.hostname}_{int(datetime.now(timezone.utc).timestamp())}",
        }

        self.batch.append(event)
        logger.debug("Added log: %s...", line[:100])

        # Flush if batch is full or timeout reached
        if (
            len(self.batch) >= self.batch_size
            or (time.time() - self.last_flush) > self.batch_timeout
        ):
            self.flush()

    def flush(self):
        """Send batch to Tinybird using CLI (for local mode)"""
        if not self.batch:
            return

        try:
            # Create temporary NDJSON file
            import tempfile

            with tempfile.NamedTemporaryFile(mode="w", suffix=".ndjson", delete=False) as f:
                temp_file = f.name
                for event in self.batch:
                    f.write(json.dumps(event) + "\n")

            # Use tb CLI to append (ignore Unicode display issues)
            try:
                result = subprocess.run(
                    ["tb", "datasource", "append", "localstack_raw_logs", temp_file],
                    stdout=subprocess.DEVNULL,  # Suppress output to avoid encoding issues
                    stderr=subprocess.PIPE,
                    text=True,
                    timeout=30,
                    errors="ignore",
                )

                # Clean up temp file
                os.unlink(temp_file)

                # TB CLI returns 1 even on success due to Unicode display issues
                # So we'll assume success if no actual error in stderr
                if "error" not in result.stderr.lower() and "failed" not in result.stderr.lower():
                    logger.info("Sent %d raw logs to Tinybird", len(self.batch))
                    self.batch = []
                    self.last_flush = time.time()
                else:
                    logger.error("Failed to send logs: %s", result.stderr)

            except subprocess.TimeoutExpired:
                os.unlink(temp_file)
                logger.warning("TB CLI timeout - keeping batch for retry")
        except Exception as e:
            logger.error("Error sending to Tinybird: %s", e, exc_info=True)

    def process_queue(self):
        """Process log lines from queue"""
        while self.running:
            try:
                # Check for timeout even if queue is empty
                if (time.time() - self.last_flush) > self.batch_timeout:
                    self.flush()

                # Try to get a log line with timeout
                try:
                    line = self.log_queue.get(timeout=1)
                    self.add_log_line(line)
                except Exception:
                    pass  # Queue was empty, continue

            except Exception as e:
                logger.error("Error processing log: %s", e, exc_info=True)

    def stream_localstack_logs(self, container_name: str = "localstack"):
        """Stream logs from LocalStack container"""
        logger.info("Starting to stream logs from container: %s", container_name)

        # Start queue processor in background
        processor_thread = threading.Thread(target=self.process_queue, daemon=True)
        processor_thread.start()

        try:
            # Follow LocalStack container logs (only new logs from now)
            logger.debug("Running: docker logs -f --since=1s %s", container_name)
            process = subprocess.Popen(
                ["docker", "logs", "-f", "--since=1s", container_name],  # Only get recent logs
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                universal_newlines=True,
                bufsize=1,
            )

            if process.poll() is not None:
                logger.error(
                    "Failed to start docker logs process. Return code: %d", process.returncode
                )
                return

            # Process each log line
            for line in process.stdout:
                if self.running and line.strip():  # Skip empty lines
                    # Only process AWS request logs
                    if "localstack.request.aws" in line:
                        self.log_queue.put(line.strip())
                else:
                    break

        except KeyboardInterrupt:
            logger.info("Stopping log stream...")
        except Exception as e:
            logger.error("Error streaming logs: %s", e, exc_info=True)
        finally:
            self.running = False
            self.flush()  # Final flush
            logger.info("Log streaming stopped")

    def stop(self):
        """Stop streaming and flush remaining logs"""
        self.running = False
        self.flush()


def main():
    """Main entry point"""
    import argparse

    parser = argparse.ArgumentParser(description="Stream LocalStack logs to Tinybird")
    parser.add_argument("--token", default=os.getenv("TINYBIRD_TOKEN"), help="Tinybird API token")
    parser.add_argument("--host", default=os.getenv("TINYBIRD_HOST"), help="Tinybird API host")
    parser.add_argument("--container", default="localstack", help="LocalStack container name")
    parser.add_argument("--batch-size", type=int, default=1000, help="Batch size for sending logs")

    args = parser.parse_args()

    if not args.token:
        # Try to read from .tinyb file
        try:
            with open(".tinyb", "r") as f:
                config = json.load(f)
                args.token = config.get("token")
                args.host = args.host or config.get("host")
        except (FileNotFoundError, json.JSONDecodeError, KeyError):
            logger.error("No Tinybird token provided. Use --token or set TINYBIRD_TOKEN")
            sys.exit(1)

    # Create streamer
    streamer = RawLogStreamer(args.token, args.host)
    streamer.batch_size = args.batch_size

    # Handle graceful shutdown
    def signal_handler(sig, frame):
        logger.info("Shutting down gracefully...")
        streamer.stop()
        sys.exit(0)

    signal.signal(signal.SIGINT, signal_handler)

    # Setup logging
    from localstack_demo.logging_config import setup_logging

    setup_logging(level="INFO")

    # Start streaming
    logger.info("Starting LocalStack log streamer")
    logger.info("Tinybird host: %s", streamer.host)
    logger.info("Batch size: %d", streamer.batch_size)
    logger.info("Environment: %s", streamer.environment)

    streamer.stream_localstack_logs(args.container)


if __name__ == "__main__":
    main()
