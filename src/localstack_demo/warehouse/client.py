"""ClickHouse client connection wrapper"""

from typing import Any, List, Optional

import clickhouse_connect

from localstack_demo.config import ClickHouseConfig, get_config
from localstack_demo.logging_config import get_logger

logger = get_logger(__name__)


class ClickHouseClient:
    """Manages ClickHouse connection and base operations"""

    # Allowed tables for truncation (security whitelist)
    ALLOWED_TABLES = {
        "staging_parsed_operations",
        "dim_aws_services",
        "dim_operations",
        "dim_environments",
        "dim_time",
        "fact_aws_operations",
    }

    def __init__(self, config: Optional[ClickHouseConfig] = None):
        """Initialize ClickHouse client

        Args:
            config: ClickHouse configuration (uses global config if not provided)
        """
        if config is None:
            config = get_config().clickhouse

        self.host = config.host
        self.user = config.user
        self.password = config.password
        self.secure = config.secure
        self._client = None

    @property
    def client(self):
        """Lazy initialization of client connection"""
        if self._client is None:
            self._client = clickhouse_connect.get_client(
                host=self.host, user=self.user, password=self.password, secure=self.secure
            )
        return self._client

    def test_connection(self) -> bool:
        """Test ClickHouse connection

        Returns:
            bool: True if connection successful, False otherwise
        """
        try:
            result = self.client.query("SELECT 1").result_set[0][0]
            logger.info("ClickHouse connection successful: %s", result)
            return True
        except Exception as e:
            logger.error("ClickHouse connection failed: %s", e, exc_info=True)
            return False

    def execute_command(self, sql: str) -> None:
        """Execute DDL/DML command

        Args:
            sql: SQL command to execute
        """
        self.client.command(sql)

    def query(self, sql: str, parameters: Optional[List[Any]] = None):
        """Execute query with optional parameters

        Args:
            sql: SQL query to execute
            parameters: Optional list of parameters for parameterized queries

        Returns:
            Query result object
        """
        if parameters:
            return self.client.query(sql, parameters)
        return self.client.query(sql)

    def insert(self, table: str, data: List[Any], column_names: Optional[List[str]] = None):
        """Insert data into table

        Args:
            table: Table name
            data: List of tuples/lists with data to insert
            column_names: Optional list of column names
        """
        self.client.insert(table, data, column_names=column_names)

    def truncate_table(self, table: str) -> None:
        """Truncate a table

        Args:
            table: Table name to truncate

        Raises:
            ValueError: If table name is not in allowed list
        """
        if table not in self.ALLOWED_TABLES:
            raise ValueError(
                f"Table '{table}' not allowed for truncation. "
                f"Allowed tables: {', '.join(sorted(self.ALLOWED_TABLES))}"
            )
        self.execute_command(f"TRUNCATE TABLE {table}")
