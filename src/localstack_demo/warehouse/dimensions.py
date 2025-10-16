"""Dimension table management and operations"""

from localstack_demo.logging_config import get_logger

from .client import ClickHouseClient
from .reference_data import ReferenceData
from .schema import WarehouseSchema

logger = get_logger(__name__)


class DimensionManager:
    """Manages dimension tables and reference data population"""

    def __init__(self, client: ClickHouseClient):
        """Initialize dimension manager

        Args:
            client: ClickHouse client instance
        """
        self.client = client
        self.schema = WarehouseSchema()
        self.ref_data = ReferenceData()

    def populate_time_dimension(
        self, start_date: str = "2025-01-01", end_date: str = "2025-12-31"
    ) -> None:
        """Populate time dimension with date hierarchy

        Args:
            start_date: Start date for time dimension (YYYY-MM-DD)
            end_date: End date for time dimension (YYYY-MM-DD)

        Raises:
            ValueError: If dates are invalid or in wrong order
        """
        # Basic date format validation (YYYY-MM-DD)
        import re

        date_pattern = r"^\d{4}-\d{2}-\d{2}$"
        if not re.match(date_pattern, start_date):
            raise ValueError(f"Invalid start_date format: {start_date}. Expected YYYY-MM-DD")
        if not re.match(date_pattern, end_date):
            raise ValueError(f"Invalid end_date format: {end_date}. Expected YYYY-MM-DD")
        if start_date >= end_date:
            raise ValueError(f"start_date ({start_date}) must be before end_date ({end_date})")

        # Check if already populated
        count = self.client.query("SELECT count() FROM dim_time").result_set[0][0]
        if count > 0:
            logger.info("Time dimension already populated with %d records", count)
            return

        populate_sql = self.schema.get_time_dimension_populate_sql(start_date, end_date)
        self.client.execute_command(populate_sql)
        logger.info("Time dimension populated successfully")

    def populate_aws_services(self) -> None:
        """Populate AWS services dimension"""
        count = self.client.query("SELECT count() FROM dim_aws_services").result_set[0][0]
        if count == 0:
            services_data = self.ref_data.get_aws_services()
            self.client.insert(
                "dim_aws_services",
                services_data,
                column_names=[
                    "service_id",
                    "service_name",
                    "service_category",
                    "service_description",
                ],
            )
            logger.info("AWS Services dimension populated")

    def populate_s3_operations(self) -> None:
        """Populate S3 operations dimension"""
        count = self.client.query(
            "SELECT count() FROM dim_operations WHERE service_id = 1"
        ).result_set[0][0]
        if count == 0:
            operations_data = self.ref_data.get_s3_operations()
            self.client.insert(
                "dim_operations",
                operations_data,
                column_names=[
                    "operation_id",
                    "service_id",
                    "operation_name",
                    "operation_type",
                    "is_mutating",
                    "is_read",
                    "is_write",
                    "operation_description",
                ],
            )
            logger.info("S3 Operations dimension populated")

    def populate_environments(self) -> None:
        """Populate environments dimension"""
        count = self.client.query("SELECT count() FROM dim_environments").result_set[0][0]
        if count == 0:
            environments_data = self.ref_data.get_environments()
            self.client.insert(
                "dim_environments",
                environments_data,
                column_names=[
                    "environment_id",
                    "environment_name",
                    "host_name",
                    "environment_type",
                ],
            )
            logger.info("Environments dimension populated")

    def populate_all_reference_data(self) -> None:
        """Populate all dimension reference data"""
        self.populate_aws_services()
        self.populate_s3_operations()
        self.populate_environments()

    def get_or_create_service_id(self, service_name: str) -> int:
        """Get existing service ID or create new one

        Args:
            service_name: Name of the AWS service

        Returns:
            int: Service ID

        Raises:
            ValueError: If service_name is invalid
        """
        if not service_name or not isinstance(service_name, str):
            raise ValueError(f"service_name must be a non-empty string, got: {service_name}")
        if len(service_name) > 255:
            raise ValueError(f"service_name too long (max 255 chars): {len(service_name)}")

        result = self.client.query(
            "SELECT service_id FROM dim_aws_services WHERE service_name = %s", [service_name]
        ).result_set

        if result:
            return result[0][0]
        else:
            # Get next ID
            next_id = (
                self.client.query("SELECT max(service_id) + 1 FROM dim_aws_services").result_set[0][
                    0
                ]
                or 1
            )
            self.client.insert(
                "dim_aws_services",
                [(next_id, service_name, "Unknown", "")],
                column_names=[
                    "service_id",
                    "service_name",
                    "service_category",
                    "service_description",
                ],
            )
            return next_id

    def get_or_create_operation_id(self, service_id: int, operation_name: str) -> int:
        """Get existing operation ID or create new one

        Args:
            service_id: Service ID this operation belongs to
            operation_name: Name of the operation

        Returns:
            int: Operation ID

        Raises:
            ValueError: If parameters are invalid
        """
        if not isinstance(service_id, int) or service_id <= 0:
            raise ValueError(f"service_id must be a positive integer, got: {service_id}")
        if not operation_name or not isinstance(operation_name, str):
            raise ValueError(f"operation_name must be a non-empty string, got: {operation_name}")
        if len(operation_name) > 255:
            raise ValueError(f"operation_name too long (max 255 chars): {len(operation_name)}")

        result = self.client.query(
            "SELECT operation_id FROM dim_operations WHERE service_id = %s AND operation_name = %s",
            [service_id, operation_name],
        ).result_set

        if result:
            return result[0][0]
        else:
            # Get next ID
            next_id = (
                self.client.query("SELECT max(operation_id) + 1 FROM dim_operations").result_set[0][
                    0
                ]
                or 1
            )

            # Determine operation type based on name
            op_type = "READ"
            is_mutating = 0
            is_read = 1
            is_write = 0

            if any(
                x in operation_name.lower() for x in ["create", "put", "post", "delete", "update"]
            ):
                if "put" in operation_name.lower() or "post" in operation_name.lower():
                    op_type = "WRITE"
                elif "create" in operation_name.lower():
                    op_type = "CREATE"
                else:
                    op_type = "DELETE"
                is_mutating = 1
                is_read = 0
                is_write = 1

            self.client.insert(
                "dim_operations",
                [
                    (
                        next_id,
                        service_id,
                        operation_name,
                        op_type,
                        is_mutating,
                        is_read,
                        is_write,
                        "",
                    )
                ],
                column_names=[
                    "operation_id",
                    "service_id",
                    "operation_name",
                    "operation_type",
                    "is_mutating",
                    "is_read",
                    "is_write",
                    "operation_description",
                ],
            )
            return next_id

    def get_or_create_environment_id(self, env_name: str, host_name: str) -> int:
        """Get existing environment ID or create new one

        Args:
            env_name: Environment name
            host_name: Host name

        Returns:
            int: Environment ID

        Raises:
            ValueError: If parameters are invalid
        """
        if not env_name or not isinstance(env_name, str):
            raise ValueError(f"env_name must be a non-empty string, got: {env_name}")
        if not host_name or not isinstance(host_name, str):
            raise ValueError(f"host_name must be a non-empty string, got: {host_name}")
        if len(env_name) > 100:
            raise ValueError(f"env_name too long (max 100 chars): {len(env_name)}")
        if len(host_name) > 255:
            raise ValueError(f"host_name too long (max 255 chars): {len(host_name)}")

        result = self.client.query(
            "SELECT environment_id FROM dim_environments WHERE environment_name = %s AND host_name = %s",
            [env_name, host_name],
        ).result_set

        if result:
            return result[0][0]
        else:
            next_id = (
                self.client.query(
                    "SELECT max(environment_id) + 1 FROM dim_environments"
                ).result_set[0][0]
                or 1
            )
            self.client.insert(
                "dim_environments",
                [(next_id, env_name, host_name, env_name)],
                column_names=[
                    "environment_id",
                    "environment_name",
                    "host_name",
                    "environment_type",
                ],
            )
            return next_id
