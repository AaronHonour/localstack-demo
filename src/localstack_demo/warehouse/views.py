"""Analytical views for common warehouse queries"""

from typing import Dict

from localstack_demo.logging_config import get_logger

from .client import ClickHouseClient

logger = get_logger(__name__)


class AnalyticalViews:
    """Manages analytical views in ClickHouse"""

    def __init__(self, client: ClickHouseClient):
        """Initialize analytical views manager

        Args:
            client: ClickHouse client instance
        """
        self.client = client

    def create_all_views(self) -> None:
        """Create all analytical views"""
        views = self._get_view_definitions()
        for view_name, view_sql in views.items():
            self.client.execute_command(view_sql)
        logger.info("Analytical views created successfully")

    @staticmethod
    def _get_view_definitions() -> Dict[str, str]:
        """Get all view definitions

        Returns:
            Dict mapping view names to SQL definitions
        """
        return {
            "vw_service_performance": """
                CREATE OR REPLACE VIEW vw_service_performance AS
                SELECT
                    s.service_name,
                    s.service_category,
                    count(*) as total_operations,
                    countIf(f.is_success = 1) as successful_operations,
                    countIf(f.is_client_error = 1) as client_errors,
                    countIf(f.is_server_error = 1) as server_errors,
                    round(countIf(f.is_success = 1) / count() * 100, 2) as success_rate_pct,
                    round(avg(f.response_time_ms), 2) as avg_response_time_ms,
                    min(f.operation_timestamp) as first_operation,
                    max(f.operation_timestamp) as last_operation
                FROM fact_aws_operations f
                JOIN dim_aws_services s ON f.service_id = s.service_id
                GROUP BY s.service_name, s.service_category
                ORDER BY total_operations DESC
            """,
            "vw_hourly_operations": """
                CREATE OR REPLACE VIEW vw_hourly_operations AS
                SELECT
                    toStartOfHour(f.operation_timestamp) as hour,
                    s.service_name,
                    o.operation_name,
                    count(*) as operation_count,
                    countIf(f.is_success = 1) as successful_count,
                    round(countIf(f.is_success = 1) / count() * 100, 2) as success_rate_pct
                FROM fact_aws_operations f
                JOIN dim_aws_services s ON f.service_id = s.service_id
                JOIN dim_operations o ON f.operation_id = o.operation_id
                GROUP BY hour, s.service_name, o.operation_name
                ORDER BY hour DESC, operation_count DESC
            """,
            "vw_error_analysis": """
                CREATE OR REPLACE VIEW vw_error_analysis AS
                SELECT
                    s.service_name,
                    o.operation_name,
                    f.status_code,
                    count(*) as error_count,
                    round(count() / (SELECT count() FROM fact_aws_operations WHERE is_success = 0) * 100, 2) as error_percentage,
                    max(f.operation_timestamp) as last_error_time,
                    any(f.original_log_line) as sample_error_log
                FROM fact_aws_operations f
                JOIN dim_aws_services s ON f.service_id = s.service_id
                JOIN dim_operations o ON f.operation_id = o.operation_id
                WHERE f.is_success = 0
                GROUP BY s.service_name, o.operation_name, f.status_code
                ORDER BY error_count DESC
            """,
        }
