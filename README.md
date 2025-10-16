# LocalStack Analytics Pipeline

End-to-end observability for LocalStack operations with real-time streaming analytics and dimensional warehousing.

## Architecture Overview

```mermaid
graph LR
    A[LocalStack] -->|docker logs| B[Log Streamer]
    B -->|raw logs| C[Tinybird]
    C -->|materialized view| D[Parsed Operations]
    D -->|ETL sync| E[ClickHouse Warehouse]
    E -->|star schema| F[Analytics]
    A -->|S3 API| G[Web Viewer]
```

### Data Flow

The pipeline follows a **"store raw, parse later"** philosophy for maximum flexibility:

```mermaid
sequenceDiagram
    participant LS as LocalStack
    participant TB as Tinybird
    participant CH as ClickHouse
    participant UI as Web UI

    LS->>TB: Stream raw logs (no parsing)
    TB->>TB: Materialized view parsing
    TB->>CH: ETL to normalized warehouse
    CH->>CH: Dimensional modeling
    CH->>UI: Analytical queries
    LS->>UI: Direct S3 visualization
```

### Component Architecture

```mermaid
graph TB
    subgraph "Streaming Layer"
        A[localstack_log_streamer]
        B[data_generator]
        C[unified_test_pipeline]
    end

    subgraph "Storage Layer"
        D[Tinybird Raw Logs]
        E[Tinybird Parsed Ops]
    end

    subgraph "Warehouse Layer"
        F[ETL Pipeline]
        G[Dimension Tables]
        H[Fact Tables]
        I[Analytical Views]
    end

    subgraph "Presentation Layer"
        J[Flask Web App]
        K[CLI Tools]
    end

    C -->|orchestrates| A
    C -->|generates| B
    A -->|streams| D
    D -->|transforms| E
    E -->|syncs| F
    F -->|populates| G
    F -->|loads| H
    G -->|joins| I
    H -->|joins| I
    I -->|queries| K
    J -->|visualizes| C
```

## Installation

```bash
# Install package
pip install -e .

# Configure environment
cp .env.example .env
# Edit .env with your ClickHouse credentials
```

## Quick Start

### 1. Setup Infrastructure

```bash
# Start LocalStack
localstack start

# Configure Tinybird
tb deploy && tb deployment promote --wait
```

### 2. Run Test Pipeline

```bash
python -m localstack_demo.pipeline.unified_test_pipeline \
  --scenario demo \
  --operations 25 \
  --keep-buckets \
  --container localstack-main
```

**CLI Parameters:**
- `--scenario` - Test scenario name (used in bucket naming)
- `--operations` - Number of S3 operations (default: 20)
- `--keep-buckets` - Skip cleanup to keep buckets for viewing
- `--no-streaming` - Disable log streaming to Tinybird
- `--container` - LocalStack container name (default: localstack-main)

### 3. View Results

```bash
# Web UI (S3 buckets)
python -m localstack_demo.viewer.s3_viewer

# Tinybird (raw logs)
tb sql "SELECT count() FROM localstack_raw_logs"

# ClickHouse (analytics)
python -m localstack_demo.warehouse.manager
```

## Data Model

### Star Schema

```mermaid
erDiagram
    FACT_AWS_OPERATIONS ||--o{ DIM_AWS_SERVICES : service_id
    FACT_AWS_OPERATIONS ||--o{ DIM_OPERATIONS : operation_id
    FACT_AWS_OPERATIONS ||--o{ DIM_ENVIRONMENTS : environment_id
    FACT_AWS_OPERATIONS ||--o{ DIM_TIME : date_key

    FACT_AWS_OPERATIONS {
        uint64 operation_key PK
        uint32 service_id FK
        uint32 operation_id FK
        uint32 environment_id FK
        uint32 date_key FK
        uint16 status_code
        float32 response_time_ms
        bool is_success
        datetime operation_timestamp
        string original_log_line
    }

    DIM_AWS_SERVICES {
        uint32 service_id PK
        string service_name
        string service_category
    }

    DIM_OPERATIONS {
        uint32 operation_id PK
        uint32 service_id FK
        string operation_name
        string operation_type
        bool is_mutating
    }

    DIM_ENVIRONMENTS {
        uint32 environment_id PK
        string environment_name
        string host_name
    }

    DIM_TIME {
        uint32 date_key PK
        date date
        uint16 year
        uint8 month
        uint8 day
    }
```

## Usage Patterns

### Testing LocalStack Operations

```python
from localstack_demo.pipeline.unified_test_pipeline import UnifiedTestPipeline

pipeline = UnifiedTestPipeline()
pipeline.start_log_streaming(container_name='localstack-main')
pipeline.run_s3_test_scenario(
    scenario_name='load-test',
    num_operations=100,
    skip_cleanup=False
)
pipeline.stop_log_streaming()
```

### Querying the Warehouse

```python
from localstack_demo.warehouse import WarehouseManager

# Uses configuration from environment
warehouse = WarehouseManager()

# Setup schema and load data
warehouse.setup_warehouse()
warehouse.sync_and_load()

# Query analytics
warehouse.get_warehouse_summary()
```

Or with custom configuration:

```python
from localstack_demo.config import ClickHouseConfig
from localstack_demo.warehouse import WarehouseManager

config = ClickHouseConfig(
    host='your-host.clickhouse.cloud',
    user='default',
    password='your-password',
    secure=True
)

warehouse = WarehouseManager(config)
```

### Running the Web Viewer

```python
from localstack_demo.viewer import run_app

run_app()  # Opens on http://localhost:5000
```

## Configuration

All configuration is centralized in `src/localstack_demo/config/settings.py` with environment variable support.

### Environment Variables

Create a `.env` file from the template:

```bash
cp .env.example .env
```

Key configuration sections:

**LocalStack**
```env
LOCALSTACK_ENDPOINT_URL=http://localhost:4566
LOCALSTACK_CONTAINER_NAME=localstack-main
AWS_ACCESS_KEY_ID=test
AWS_SECRET_ACCESS_KEY=test
```

**ClickHouse**
```env
CLICKHOUSE_HOST=your-host.clickhouse.cloud
CLICKHOUSE_USER=default
CLICKHOUSE_PASSWORD=your-password
CLICKHOUSE_SECURE=true
```

**Tinybird**
```env
# Token read from .tinyb file by default
TINYBIRD_REGION=eu
```

**Web Viewer**
```env
VIEWER_HOST=0.0.0.0
VIEWER_PORT=5000
VIEWER_DEBUG=true
```

### Configuration in Code

```python
from localstack_demo.config import get_config

config = get_config()

# Access specific configurations
print(config.localstack.endpoint_url)
print(config.clickhouse.host)
print(config.viewer.port)
```

### Tinybird Configuration Files

Located in `datasources/` and `pipes/`:
- `localstack_raw_logs.datasource` - Raw log storage
- `parsed_aws_operations.datasource` - Parsed operations
- `parse_aws_operations.pipe` - Parsing logic

## Analytical Queries

### Tinybird Queries

```bash
# View raw logs
tb sql "SELECT count() FROM localstack_raw_logs"
tb sql "SELECT timestamp_collected, raw_log FROM localstack_raw_logs ORDER BY timestamp_collected DESC LIMIT 10"

# View parsed operations
tb sql "SELECT aws_service, operation, count() as requests FROM parsed_aws_operations GROUP BY aws_service, operation ORDER BY requests DESC"

# Clear data
tb datasource truncate localstack_raw_logs
tb datasource truncate parsed_aws_operations
```

### ClickHouse Analytical Views

```sql
-- Service Performance
SELECT * FROM vw_service_performance
ORDER BY total_operations DESC;

-- Hourly Trends
SELECT * FROM vw_hourly_operations
WHERE hour >= now() - INTERVAL 24 HOUR
ORDER BY hour DESC;

-- Error Analysis
SELECT * FROM vw_error_analysis
WHERE error_count > 0
ORDER BY error_count DESC;
```

### Custom Analytics

```sql
-- Operations by Service and Type
SELECT
    s.service_name,
    o.operation_name,
    count(*) as operations,
    round(avg(if(f.is_success=1, 1, 0)) * 100, 2) as success_rate
FROM fact_aws_operations f
JOIN dim_aws_services s ON f.service_id = s.service_id
JOIN dim_operations o ON f.operation_id = o.operation_id
GROUP BY s.service_name, o.operation_name
ORDER BY operations DESC;

-- Operations by Time of Day
SELECT
    toHour(t.hour_of_day) as hour,
    count(*) as total_operations,
    round(avg(f.is_success) * 100, 1) as success_rate
FROM fact_aws_operations f
JOIN dim_time t ON f.time_id = t.time_id
WHERE f.created_date >= today() - 1
GROUP BY toHour(t.hour_of_day)
ORDER BY hour;
```

## Pipeline Verification

```bash
# Check all components
echo "Raw logs:" && tb sql "SELECT count() FROM localstack_raw_logs"
echo "Parsed:" && tb sql "SELECT count() FROM parsed_aws_operations"
echo "Warehouse:" && python -c "from localstack_demo.warehouse import WarehouseManager; w = WarehouseManager(); print(w.client.query('SELECT count() FROM fact_aws_operations').result_set[0][0])"
```

## Prerequisites

- **LocalStack**: AWS cloud emulator
- **Tinybird**: Real-time data platform (CLI: `tb`)
- **ClickHouse**: Column-oriented database (cloud or self-hosted)
- **Python 3.8+**: With dependencies from `pyproject.toml`

**Verify prerequisites:**
```bash
# Check services are running
docker ps | grep localstack
tb auth info
python -c "import clickhouse_connect; print('ClickHouse client ready')"
```

## Extending the Pipeline

### Add New Dimensions

1. Define table in `warehouse/schema.py`
2. Add reference data in `warehouse/reference_data.py`
3. Update ETL in `warehouse/etl.py`
4. Create views in `warehouse/views.py`

### Add New Parsers

1. Update Tinybird pipe: `pipes/parse_aws_operations.pipe`
2. Add fields to datasource schema
3. Redeploy: `tb deploy && tb deployment promote`

### Add New Services

1. Extend `data_generator.py` patterns
2. Update `reference_data.py` service list
3. Add service-specific views

## Quick Commands Reference

```bash
# Start services
localstack start
tb deploy && tb deployment promote --wait

# Run tests
python -m localstack_demo.pipeline.unified_test_pipeline --scenario demo --operations 25 --keep-buckets --container localstack-main

# View data
python -m localstack_demo.viewer.s3_viewer  # http://localhost:5000
tb sql "SELECT count() FROM localstack_raw_logs"
python -m localstack_demo.warehouse.manager

# Clean data
tb datasource truncate localstack_raw_logs
tb datasource truncate parsed_aws_operations
aws --endpoint-url=http://localhost:4566 s3 rb s3://test-demo-* --force

# Health checks
docker ps | grep localstack
tb auth info
echo "Warehouse:" && python -c "from localstack_demo.warehouse import WarehouseManager; w = WarehouseManager(); print(w.client.query('SELECT count() FROM fact_aws_operations').result_set[0][0])"
```
