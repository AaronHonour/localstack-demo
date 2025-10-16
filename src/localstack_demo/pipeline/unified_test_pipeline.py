#!/usr/bin/env python3
"""
Unified LocalStack S3 Testing with Tinybird Log Analytics
Combines S3 operations with real-time log streaming to Tinybird
"""

import argparse
import json
import threading
import time
from datetime import datetime
from typing import Any, Dict, Optional

import boto3

from localstack_demo.pipeline.data_generator import DataPattern, JSONDataGenerator, TestConfig
from localstack_demo.streaming.localstack_log_streamer import RawLogStreamer


class UnifiedTestPipeline:
    """Orchestrates S3 testing with log streaming to Tinybird"""

    def __init__(self, tinybird_token: str = None):
        from localstack_demo.config import get_config

        config = get_config()

        # Use boto3 directly for LocalStack
        self.s3_client = boto3.client(
            "s3",
            endpoint_url=config.localstack.endpoint_url,
            aws_access_key_id=config.localstack.aws_access_key_id,
            aws_secret_access_key=config.localstack.aws_secret_access_key,
            region_name=config.localstack.region_name,
        )
        self.tinybird_token = tinybird_token or self._get_tinybird_token()
        self.log_streamer = None
        self.streaming_thread = None
        self.test_results = {"operations": [], "errors": [], "start_time": None, "end_time": None}

    def _get_tinybird_token(self) -> str:
        """Get Tinybird token from .tinyb file"""
        try:
            with open(".tinyb", "r") as f:
                config = json.load(f)
                return config.get("token")
        except (FileNotFoundError, json.JSONDecodeError, KeyError):
            print("Warning: Could not read Tinybird token from .tinyb file")
            return None

    def start_log_streaming(self, container_name: str = "localstack"):
        """Start streaming LocalStack logs to Tinybird in background"""
        if not self.tinybird_token:
            print(" Tinybird token not found - log streaming disabled")
            return

        print("Starting log streaming to Tinybird...")
        self.log_streamer = RawLogStreamer(self.tinybird_token)
        self.log_streamer.batch_size = 5  # Smaller batches for testing

        # Start streaming in background thread
        self.streaming_thread = threading.Thread(
            target=self.log_streamer.stream_localstack_logs, args=(container_name,), daemon=True
        )
        self.streaming_thread.start()
        time.sleep(2)  # Give it time to start
        print("Log streaming active")

    def stop_log_streaming(self):
        """Stop log streaming and flush remaining logs"""
        if self.log_streamer:
            print(" Stopping log streaming...")
            self.log_streamer.stop()
            time.sleep(2)  # Allow final flush
            print(" Log streaming stopped")

    def run_s3_test_scenario(
        self,
        scenario_name: str,
        bucket_name: str = None,
        num_operations: int = 20,
        skip_cleanup: bool = False,
    ) -> Dict[str, Any]:
        """Run a specific S3 test scenario"""

        bucket_name = bucket_name or f"test-{scenario_name}-{int(time.time())}"
        print(f"\nRunning scenario: {scenario_name}")
        print(f"   Bucket: {bucket_name}")

        self.test_results["start_time"] = datetime.now().isoformat()

        try:
            # Create bucket
            self._log_operation("create_bucket", bucket_name)
            self.s3_client.create_bucket(Bucket=bucket_name)
            print("    Created bucket")

            # Generate and upload test data
            test_config = TestConfig(pattern=DataPattern.TIME_SERIES)
            generator = JSONDataGenerator(config=test_config)
            for i in range(num_operations):
                # Generate data
                data = generator.generate_record()
                key = f"{scenario_name}/record-{i:04d}.json"

                # Upload
                self._log_operation("put_object", f"{bucket_name}/{key}")
                self.s3_client.put_object(
                    Bucket=bucket_name,
                    Key=key,
                    Body=json.dumps(data),
                    ContentType="application/json",
                )

                if (i + 1) % 5 == 0:
                    print(f"    Uploaded {i + 1}/{num_operations} objects")

                # Add some variety in operations
                if i % 3 == 0:
                    # List objects
                    self._log_operation("list_objects", bucket_name)
                    self.s3_client.list_objects_v2(Bucket=bucket_name, MaxKeys=10)

                if i % 5 == 0:
                    # Get object
                    self._log_operation("get_object", f"{bucket_name}/{key}")
                    self.s3_client.get_object(Bucket=bucket_name, Key=key)

                time.sleep(0.1)  # Small delay to not overwhelm

            # Generate some errors for testing
            print("   🔍 Generating test errors...")
            for i in range(3):
                try:
                    self._log_operation("get_object", f"{bucket_name}/non-existent-{i}.json")
                    self.s3_client.get_object(Bucket=bucket_name, Key=f"non-existent-{i}.json")
                except Exception as e:
                    self.test_results["errors"].append(
                        {
                            "operation": "get_object",
                            "error": str(e),
                            "timestamp": datetime.now().isoformat(),
                        }
                    )

            # Cleanup (optional)
            if not skip_cleanup:
                print("   Cleaning up...")
                objects = self.s3_client.list_objects_v2(Bucket=bucket_name)
                if "Contents" in objects:
                    for obj in objects["Contents"]:
                        self.s3_client.delete_object(Bucket=bucket_name, Key=obj["Key"])

                self._log_operation("delete_bucket", bucket_name)
                self.s3_client.delete_bucket(Bucket=bucket_name)
                print("   Deleted bucket")
            else:
                print(f"   Skipping cleanup - bucket {bucket_name} left for viewing")

        except Exception as e:
            print(f"    Error: {e}")
            self.test_results["errors"].append(
                {"operation": "scenario", "error": str(e), "timestamp": datetime.now().isoformat()}
            )

        self.test_results["end_time"] = datetime.now().isoformat()
        return self.test_results

    def _log_operation(self, operation: str, target: str):
        """Log an operation for tracking"""
        self.test_results["operations"].append(
            {"operation": operation, "target": target, "timestamp": datetime.now().isoformat()}
        )

    def print_summary(self):
        """Print test summary"""
        print("\n" + "=" * 60)
        print(" TEST SUMMARY")
        print("=" * 60)
        print(f"Total operations: {len(self.test_results['operations'])}")
        print(f"Errors generated: {len(self.test_results['errors'])}")

        if self.test_results["start_time"] and self.test_results["end_time"]:
            start = datetime.fromisoformat(self.test_results["start_time"])
            end = datetime.fromisoformat(self.test_results["end_time"])
            duration = (end - start).total_seconds()
            print(f"Duration: {duration:.2f} seconds")

        print("\n Operation breakdown:")
        op_counts = {}
        for op in self.test_results["operations"]:
            op_type = op["operation"]
            op_counts[op_type] = op_counts.get(op_type, 0) + 1

        for op_type, count in sorted(op_counts.items()):
            print(f"   {op_type}: {count}")

        if self.tinybird_token:
            print("\n Logs have been streamed to Tinybird")
            print("   Check your Tinybird dashboard for:")
            print("   - localstack_raw_logs: Raw log entries")
            print("   - parsed_aws_operations: Parsed AWS operations")

    def query_tinybird_stats(self) -> Optional[Dict]:
        """Query Tinybird for recent operation statistics"""
        if not self.tinybird_token:
            return None

        import requests

        try:
            # Query for recent operations count
            response = requests.get(
                "https://api.europe-west2.gcp.tinybird.co/v0/sql",
                headers={"Authorization": f"Bearer {self.tinybird_token}"},
                params={
                    "q": """
                        SELECT
                            count() as total_logs,
                            countIf(log_level_raw = 'ERROR') as errors,
                            max(timestamp_collected) as latest_log
                        FROM localstack_raw_logs
                        WHERE timestamp_collected >= now() - INTERVAL 5 MINUTE
                    """
                },
            )

            if response.status_code == 200:
                data = response.json()
                if data.get("data"):
                    return data["data"][0]
        except Exception as e:
            print(f"Could not query Tinybird: {e}")

        return None


def main():
    parser = argparse.ArgumentParser(
        description="Unified LocalStack S3 Testing with Tinybird Analytics"
    )
    parser.add_argument("--scenario", default="volume-test", help="Test scenario name")
    parser.add_argument(
        "--operations", type=int, default=20, help="Number of S3 operations to perform"
    )
    parser.add_argument(
        "--no-streaming", action="store_true", help="Disable log streaming to Tinybird"
    )
    parser.add_argument("--container", default="localstack", help="LocalStack container name")
    parser.add_argument(
        "--keep-buckets", action="store_true", help="Skip cleanup to keep buckets for viewing"
    )

    args = parser.parse_args()

    print(" LocalStack S3 Testing with Tinybird Analytics")
    print("=" * 60)

    # Create pipeline
    pipeline = UnifiedTestPipeline()

    # Start log streaming
    if not args.no_streaming:
        pipeline.start_log_streaming(args.container)

    try:
        # Run test scenario
        pipeline.run_s3_test_scenario(
            scenario_name=args.scenario,
            num_operations=args.operations,
            skip_cleanup=args.keep_buckets,
        )

        # Print summary
        pipeline.print_summary()

        # Query Tinybird for stats
        if not args.no_streaming:
            print("\n Waiting for logs to be processed...")
            time.sleep(5)

            stats = pipeline.query_tinybird_stats()
            if stats:
                print("\n Tinybird Statistics (last 5 min):")
                print(f"   Total logs: {stats.get('total_logs', 0)}")
                print(f"   Errors: {stats.get('errors', 0)}")
                print(f"   Latest log: {stats.get('latest_log', 'N/A')}")

    finally:
        # Stop log streaming
        if not args.no_streaming:
            pipeline.stop_log_streaming()

    print("\n Test pipeline complete!")


if __name__ == "__main__":
    main()
