"""ETL operations for loading data from Tinybird to ClickHouse"""

import os
import re
import subprocess
from datetime import datetime
from typing import Any, Dict, List

from localstack_demo.logging_config import get_logger

from .client import ClickHouseClient
from .dimensions import DimensionManager

logger = get_logger(__name__)


class TinybirdETL:
    """Handles ETL from Tinybird to ClickHouse warehouse"""

    def __init__(self, client: ClickHouseClient, dim_manager: DimensionManager):
        """Initialize ETL processor

        Args:
            client: ClickHouse client instance
            dim_manager: Dimension manager instance
        """
        self.client = client
        self.dim_manager = dim_manager

    def sync_from_tinybird(self) -> bool:
        """Sync and transform data from Tinybird to staging

        Returns:
            bool: True if sync successful, False otherwise
        """
        logger.info("Syncing parsed AWS operations from Tinybird...")

        try:
            # Use environment variables to handle encoding issues
            env = os.environ.copy()
            env["PYTHONIOENCODING"] = "utf-8"
            env["LANG"] = "en_US.UTF-8"

            result = subprocess.run(
                [
                    "tb",
                    "sql",
                    "SELECT parsed_timestamp, log_level, aws_service, operation, status_code, raw_log, timestamp_collected, environment, host FROM parsed_aws_operations WHERE aws_service != '' ORDER BY timestamp_collected",
                ],
                capture_output=True,
                text=True,
                errors="replace",
                env=env,
                encoding="utf-8",
            )

            if result.returncode != 0 and not result.stdout:
                logger.error("Failed to export parsed operations from Tinybird: %s", result.stderr)
                return False

            # Parse key:value format output from Tinybird
            records = self._parse_tinybird_output(result.stdout)

            logger.info("Parsed %d complete records from Tinybird", len(records))

            if records:
                # Clear staging first
                self.client.truncate_table("staging_parsed_operations")

                # Insert new data
                expected_fields = [
                    "parsed_timestamp",
                    "log_level",
                    "aws_service",
                    "operation",
                    "status_code",
                    "raw_log",
                    "timestamp_collected",
                    "environment",
                    "host",
                ]
                self.client.insert(
                    "staging_parsed_operations", records, column_names=expected_fields
                )
                logger.info("Synced %d records to staging", len(records))
                return True
            else:
                logger.info("No records to sync")
                return False

        except Exception as e:
            logger.error("Sync error: %s", e, exc_info=True)
            return False

    def _parse_tinybird_output(self, output: str) -> List[List[str]]:
        """Parse Tinybird key:value format output

        Args:
            output: Raw output from Tinybird CLI

        Returns:
            List of records as lists
        """
        records = []
        current_record = {}

        expected_fields = [
            "parsed_timestamp",
            "log_level",
            "aws_service",
            "operation",
            "status_code",
            "raw_log",
            "timestamp_collected",
            "environment",
            "host",
        ]

        lines = output.strip().split("\n") if output else []

        for line in lines:
            line = line.strip()
            if not line or line.startswith("Running against") or "─" in line:
                continue

            # Parse key:value pairs
            if ":" in line:
                key, value = line.split(":", 1)
                key = key.strip()
                value = value.strip()

                if key in expected_fields:
                    current_record[key] = value

                    # If we have all fields, add to records
                    if len(current_record) == len(expected_fields):
                        # Convert to ordered list matching column_names
                        record = [current_record.get(field, "") for field in expected_fields]
                        records.append(record)
                        current_record = {}  # Reset for next record

        return records

    def transform_to_warehouse(self) -> None:
        """Transform staging data to normalized warehouse"""
        logger.info("Transforming staging data to normalized warehouse...")

        # Get staging data for transformation
        staging_data = self.client.query(
            """
            SELECT parsed_timestamp, log_level, aws_service, operation, status_code,
                   raw_log, timestamp_collected, environment, host
            FROM staging_parsed_operations
            ORDER BY timestamp_collected
        """
        ).result_set

        if not staging_data:
            logger.info("No staging data to transform")
            return

        fact_records = []
        operation_key = int(datetime.now().timestamp() * 1000)  # Start with timestamp-based key

        for record in staging_data:
            (
                parsed_ts,
                log_level,
                aws_service,
                operation,
                status_code,
                raw_log,
                ts_collected,
                env,
                host,
            ) = record

            # Enhanced parsing from raw_log if operation is missing
            if not operation or operation == "":
                parsed_fields = self._parse_enhanced_log_fields(raw_log)
                if parsed_fields["service"] != "unknown":
                    aws_service = parsed_fields["service"]
                    operation = parsed_fields["operation"]
                    if not status_code:
                        status_code = str(parsed_fields["status_code"])

            # Skip if still no valid operation
            if not operation or operation == "":
                continue

            # Generate dimension keys
            service_id = self.dim_manager.get_or_create_service_id(aws_service)
            operation_id = self.dim_manager.get_or_create_operation_id(service_id, operation)
            environment_id = self.dim_manager.get_or_create_environment_id(env, host)

            # Generate time key
            ts = parsed_ts if parsed_ts else ts_collected
            date_key = int(ts.strftime("%Y%m%d")) if ts else 20250101

            # Parse additional fields from raw log
            parsed_fields = self._parse_enhanced_log_fields(raw_log)
            thread_name = parsed_fields.get("thread", "unknown")
            component = parsed_fields.get("component", "unknown")

            # Calculate measures
            status_int = int(status_code) if status_code.isdigit() else 0
            is_success = 1 if status_int < 400 else 0
            is_client_error = 1 if 400 <= status_int < 500 else 0
            is_server_error = 1 if status_int >= 500 else 0

            fact_record = [
                operation_key,
                service_id,
                operation_id,
                environment_id,
                date_key,
                thread_name,
                component,
                "",  # request_id
                status_int,
                0.0,  # response_time_ms
                0,  # request_size_bytes
                0,  # response_size_bytes
                is_success,
                is_client_error,
                is_server_error,
                ts,
                raw_log,
            ]

            fact_records.append(fact_record)
            operation_key += 1

        # Insert fact records
        if fact_records:
            # Clear existing facts first
            self.client.truncate_table("fact_aws_operations")

            self.client.insert(
                "fact_aws_operations",
                fact_records,
                column_names=[
                    "operation_key",
                    "service_id",
                    "operation_id",
                    "environment_id",
                    "date_key",
                    "thread_name",
                    "component",
                    "request_id",
                    "status_code",
                    "response_time_ms",
                    "request_size_bytes",
                    "response_size_bytes",
                    "is_success",
                    "is_client_error",
                    "is_server_error",
                    "operation_timestamp",
                    "original_log_line",
                ],
            )

            logger.info("Transformed %d records to warehouse", len(fact_records))

    @staticmethod
    def _parse_enhanced_log_fields(raw_log: str) -> Dict[str, Any]:
        """Enhanced parsing of LocalStack log format

        Args:
            raw_log: Raw log line from LocalStack

        Returns:
            Dict with parsed fields
        """
        # Pattern: 2025-09-09T10:20:18.907  INFO --- [et.reactor-0] localstack.request.aws     : AWS s3.CreateBucket => 200
        pattern = r"(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3})\s+(\w+)\s+---\s+\[([^\]]+)\]\s+([^\s]+)\s+:\s+AWS\s+(\w+)\.(\w+)\s+=>\s+(\d+)"

        match = re.search(pattern, raw_log)
        if match:
            return {
                "timestamp": match.group(1),
                "log_level": match.group(2),
                "thread": match.group(3),
                "component": match.group(4),
                "service": match.group(5),
                "operation": match.group(6),
                "status_code": int(match.group(7)),
            }
        else:
            # Fallback parsing for malformed logs
            return {
                "timestamp": None,
                "log_level": "UNKNOWN",
                "thread": "unknown",
                "component": "unknown",
                "service": "unknown",
                "operation": "unknown",
                "status_code": 0,
            }
