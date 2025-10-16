"""ClickHouse Data Warehouse Module

Modular warehouse implementation with:
- Client: ClickHouse connection management
- Schema: DDL definitions for all tables
- Dimensions: Dimension table management
- Views: Analytical views
- ETL: Tinybird to ClickHouse data pipeline
- Manager: Main orchestrator
"""

from .client import ClickHouseClient
from .dimensions import DimensionManager
from .etl import TinybirdETL
from .manager import WarehouseManager
from .reference_data import ReferenceData
from .schema import WarehouseSchema
from .views import AnalyticalViews

__all__ = [
    "WarehouseManager",
    "ClickHouseClient",
    "DimensionManager",
    "AnalyticalViews",
    "TinybirdETL",
    "WarehouseSchema",
    "ReferenceData",
]
