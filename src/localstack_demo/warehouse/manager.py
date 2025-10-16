"""Main warehouse manager orchestrating all warehouse operations"""

from typing import Optional

from localstack_demo.config import ClickHouseConfig, get_config

from .client import ClickHouseClient
from .dimensions import DimensionManager
from .etl import TinybirdETL
from .schema import WarehouseSchema
from .views import AnalyticalViews


class WarehouseManager:
    """Coordinates all warehouse operations"""

    def __init__(self, config: Optional[ClickHouseConfig] = None):
        """Initialize warehouse manager

        Args:
            config: ClickHouse configuration (uses global config if not provided)
        """
        if config is None:
            config = get_config().clickhouse

        self.client = ClickHouseClient(config)
        self.schema = WarehouseSchema()
        self.dim_manager = DimensionManager(self.client)
        self.views = AnalyticalViews(self.client)
        self.etl = TinybirdETL(self.client, self.dim_manager)

    def test_connection(self) -> bool:
        """Test ClickHouse connection

        Returns:
            bool: True if connection successful
        """
        return self.client.test_connection()

    def setup_warehouse(self) -> None:
        """Complete warehouse setup - creates schema and populates reference data"""
        print("Setting up normalized data warehouse...")

        # Create all tables
        self._create_tables()

        # Populate reference data
        self.dim_manager.populate_time_dimension()
        self.dim_manager.populate_all_reference_data()

        # Create analytical views
        self.views.create_all_views()

        print("Warehouse setup complete")

    def _create_tables(self) -> None:
        """Create all warehouse tables"""
        # Create staging table
        self.client.execute_command(self.schema.get_staging_table_ddl())
        print("Staging table created")

        # Create dimension tables
        self.client.execute_command(self.schema.get_dim_aws_services_ddl())
        self.client.execute_command(self.schema.get_dim_operations_ddl())
        self.client.execute_command(self.schema.get_dim_environments_ddl())
        self.client.execute_command(self.schema.get_dim_time_ddl())
        print("Dimension tables created")

        # Create fact table
        self.client.execute_command(self.schema.get_fact_aws_operations_ddl())
        print("Fact table created")

    def sync_and_load(self) -> bool:
        """Sync data from Tinybird and load to warehouse

        Returns:
            bool: True if sync and load successful
        """
        print("\nSyncing data from Tinybird...")
        if self.etl.sync_from_tinybird():
            self.etl.transform_to_warehouse()
            return True
        return False

    def get_warehouse_summary(self) -> None:
        """Get comprehensive warehouse statistics"""
        print("\n" + "=" * 60)
        print("NORMALIZED DATA WAREHOUSE SUMMARY")
        print("=" * 60)

        # Dimension counts
        services_count = self.client.query("SELECT count() FROM dim_aws_services").result_set[0][0]
        operations_count = self.client.query("SELECT count() FROM dim_operations").result_set[0][0]
        environments_count = self.client.query("SELECT count() FROM dim_environments").result_set[
            0
        ][0]
        time_records = self.client.query("SELECT count() FROM dim_time").result_set[0][0]

        print("Dimensions:")
        print(f"  AWS Services: {services_count}")
        print(f"  Operations: {operations_count}")
        print(f"  Environments: {environments_count}")
        print(f"  Time Records: {time_records}")

        # Fact table
        fact_count = self.client.query("SELECT count() FROM fact_aws_operations").result_set[0][0]
        print("\nFact Table:")
        print(f"  Total Operations: {fact_count:,}")

        if fact_count > 0:
            # Service performance
            print("\nService Performance:")
            service_stats = self.client.query("SELECT * FROM vw_service_performance").result_set
            for row in service_stats[:5]:
                (
                    service,
                    category,
                    total,
                    success,
                    client_err,
                    server_err,
                    success_rate,
                    avg_time,
                    first,
                    last,
                ) = row
                print(f"  {service} ({category}): {total} ops, {success_rate}% success")

            # Recent operations
            print("\nRecent Operations (Last 10):")
            recent_ops = self.client.query(
                """
                SELECT s.service_name, o.operation_name, f.status_code,
                       toString(f.operation_timestamp) as timestamp
                FROM fact_aws_operations f
                JOIN dim_aws_services s ON f.service_id = s.service_id
                JOIN dim_operations o ON f.operation_id = o.operation_id
                ORDER BY f.operation_timestamp DESC
                LIMIT 10
            """
            ).result_set

            for service, operation, status, timestamp in recent_ops:
                print(f"  {timestamp}: {service}.{operation} => {status}")

        print("=" * 60)


def main():
    """Main execution"""

    # Use configuration from environment
    warehouse = WarehouseManager()

    # Test connection
    if not warehouse.test_connection():
        return

    print("Setting up normalized data warehouse...")

    # Create schema
    warehouse.setup_warehouse()

    # Sync and transform data
    print("\nSyncing data from Tinybird...")
    if warehouse.sync_and_load():
        # Show results
        warehouse.get_warehouse_summary()

    print("\nNormalized data warehouse setup complete!")


if __name__ == "__main__":
    main()
