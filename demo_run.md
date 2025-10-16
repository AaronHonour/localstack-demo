# LocalStack Demo - Quick Start Guide

Complete end-to-end demonstration of LocalStack S3 testing with real-time analytics pipeline.

## Prerequisites

```bash
# Verify services
docker ps | grep localstack
tb auth info
localstack-demo
```

## Demo Steps

### 1. Initialize Infrastructure

```bash
# Start LocalStack (if needed)
localstack start

# Deploy Tinybird configuration
tb deploy
tb deployment promote --wait
```

### 2. Clean Existing Data (Optional)

```bash
tb datasource truncate localstack_raw_logs
tb datasource truncate parsed_aws_operations
```

### 3. Run S3 Test Pipeline

```bash
python -m localstack_demo.pipeline.unified_test_pipeline \
  --scenario demo \
  --operations 25 \
  --keep-buckets \
  --container localstack-main
```

### 4. Verify Data in Tinybird

```bash
# Check raw logs
tb sql "SELECT count() as total_logs FROM localstack_raw_logs"

# Check parsed operations
tb sql "SELECT aws_service, operation, status_code, count() as requests
        FROM parsed_aws_operations
        WHERE aws_service = 's3'
        GROUP BY aws_service, operation, status_code
        ORDER BY requests DESC"
```

### 5. Setup ClickHouse Warehouse

```bash
python -m localstack_demo.warehouse.manager
```

### 6. Query Analytics

```bash
# Service performance
python -c "
import clickhouse_connect
client = clickhouse_connect.get_client(
    host='your-host.clickhouse.cloud',
    user='default',
    password='your-password',
    secure=True
)

result = client.query('SELECT * FROM vw_service_performance').result_set
for row in result:
    print(f'{row[0]}: {row[2]} ops, {row[6]:.1f}% success')
"

# Recent operations
python -c "
import clickhouse_connect
client = clickhouse_connect.get_client(
    host='your-host.clickhouse.cloud',
    user='default',
    password='your-password',
    secure=True
)

result = client.query('''
    SELECT s.service_name, o.operation_name, f.status_code,
           toString(f.operation_timestamp) as timestamp
    FROM fact_aws_operations f
    JOIN dim_aws_services s ON f.service_id = s.service_id
    JOIN dim_operations o ON f.operation_id = o.operation_id
    ORDER BY f.operation_timestamp DESC
    LIMIT 10
''').result_set

for row in result:
    print(f'{row[3]}: {row[0]}.{row[1]} => {row[2]}')
"
```

### 7. View S3 Data (Optional)

```bash
# Start web viewer (separate terminal)
python -m localstack_demo.viewer.s3_viewer
# Open: http://localhost:5000
```

## Pipeline Verification

```bash
# Complete health check
echo "=== PIPELINE HEALTH ==="
echo "Raw logs:" && tb sql "SELECT count() FROM localstack_raw_logs" | tail -1
echo "Parsed ops:" && tb sql "SELECT count() FROM parsed_aws_operations WHERE aws_service != ''" | tail -1
echo "Warehouse ops:" && python -c "import clickhouse_connect; client = clickhouse_connect.get_client(host='your-host.clickhouse.cloud', user='default', password='your-password', secure=True); print(client.query('SELECT count() FROM fact_aws_operations').result_set[0][0])"
```

## Key Queries for Presentation

### Hourly Operations Trend
```sql
SELECT * FROM vw_hourly_operations
WHERE hour >= now() - INTERVAL 24 HOUR
ORDER BY hour DESC
```

### Error Analysis
```sql
SELECT * FROM vw_error_analysis
WHERE error_count > 0
```

### Operations by Time of Day
```sql
SELECT
    toHour(t.hour_of_day) as hour,
    count(*) as total_operations,
    round(avg(f.is_success) * 100, 1) as success_rate
FROM fact_aws_operations f
JOIN dim_time t ON f.time_id = t.time_id
WHERE f.created_date >= today() - 1
GROUP BY toHour(t.hour_of_day)
ORDER BY hour
```

## Clean Up

```bash
# Remove test buckets
aws --endpoint-url=http://localhost:4566 s3 rb s3://test-demo-* --force

# Truncate data sources
tb datasource truncate localstack_raw_logs
tb datasource truncate parsed_aws_operations
```
