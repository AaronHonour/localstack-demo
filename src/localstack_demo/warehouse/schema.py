"""ClickHouse table schema definitions"""


class WarehouseSchema:
    """Contains all DDL for warehouse tables"""

    @staticmethod
    def get_staging_table_ddl() -> str:
        """Get staging table DDL for raw Tinybird data"""
        return """
        CREATE TABLE IF NOT EXISTS staging_parsed_operations (
            parsed_timestamp DateTime64(3),
            log_level String DEFAULT '',
            aws_service String DEFAULT '',
            operation String DEFAULT '',
            status_code String DEFAULT '',
            raw_log String,
            timestamp_collected DateTime64(3),
            environment String,
            host String,
            sync_timestamp DateTime DEFAULT now()
        ) ENGINE = MergeTree()
        ORDER BY timestamp_collected
        PARTITION BY toYYYYMM(timestamp_collected)
        """

    @staticmethod
    def get_dim_aws_services_ddl() -> str:
        """Get AWS Services dimension table DDL"""
        return """
        CREATE TABLE IF NOT EXISTS dim_aws_services (
            service_id UInt32,
            service_name LowCardinality(String),
            service_category LowCardinality(String),
            service_description String DEFAULT '',
            created_at DateTime DEFAULT now()
        ) ENGINE = MergeTree()
        ORDER BY service_id
        PRIMARY KEY service_id
        """

    @staticmethod
    def get_dim_operations_ddl() -> str:
        """Get Operations dimension table DDL"""
        return """
        CREATE TABLE IF NOT EXISTS dim_operations (
            operation_id UInt32,
            service_id UInt32,
            operation_name LowCardinality(String),
            operation_type LowCardinality(String),
            is_mutating Bool DEFAULT 0,
            is_read Bool DEFAULT 0,
            is_write Bool DEFAULT 0,
            operation_description String DEFAULT '',
            created_at DateTime DEFAULT now()
        ) ENGINE = MergeTree()
        ORDER BY (operation_id, service_id)
        PRIMARY KEY operation_id
        """

    @staticmethod
    def get_dim_environments_ddl() -> str:
        """Get Environments dimension table DDL"""
        return """
        CREATE TABLE IF NOT EXISTS dim_environments (
            environment_id UInt32,
            environment_name LowCardinality(String),
            host_name String,
            environment_type LowCardinality(String) DEFAULT 'development',
            created_at DateTime DEFAULT now()
        ) ENGINE = MergeTree()
        ORDER BY environment_id
        PRIMARY KEY environment_id
        """

    @staticmethod
    def get_dim_time_ddl() -> str:
        """Get Time dimension table DDL"""
        return """
        CREATE TABLE IF NOT EXISTS dim_time (
            date_key UInt32,
            date Date,
            year UInt16,
            quarter UInt8,
            month UInt8,
            day UInt8,
            hour UInt8,
            minute UInt8,
            day_of_week UInt8,
            day_name LowCardinality(String),
            month_name LowCardinality(String),
            is_weekend Bool,
            is_holiday Bool DEFAULT 0
        ) ENGINE = MergeTree()
        ORDER BY date_key
        PRIMARY KEY date_key
        """

    @staticmethod
    def get_fact_aws_operations_ddl() -> str:
        """Get Fact table DDL for AWS operations"""
        return """
        CREATE TABLE IF NOT EXISTS fact_aws_operations (
            operation_key UInt64,

            -- Foreign Keys (Dimensions)
            service_id UInt32,
            operation_id UInt32,
            environment_id UInt32,
            date_key UInt32,

            -- Degenerate Dimensions
            thread_name String,
            component LowCardinality(String),
            request_id String DEFAULT '',

            -- Measures/Facts
            status_code UInt16,
            response_time_ms Float32 DEFAULT 0,
            request_size_bytes UInt64 DEFAULT 0,
            response_size_bytes UInt64 DEFAULT 0,

            -- Calculated Measures
            is_success Bool,
            is_client_error Bool,
            is_server_error Bool,

            -- Timestamps
            operation_timestamp DateTime64(3),
            operation_date Date DEFAULT toDate(operation_timestamp),
            operation_hour DateTime DEFAULT toStartOfHour(operation_timestamp),

            -- Metadata
            original_log_line String,
            ingested_at DateTime DEFAULT now()
        ) ENGINE = MergeTree()
        ORDER BY (date_key, service_id, operation_id, operation_timestamp)
        PRIMARY KEY (date_key, service_id, operation_id)
        PARTITION BY date_key
        """

    @staticmethod
    def get_time_dimension_populate_sql(
        start_date: str = "2025-01-01", end_date: str = "2025-12-31"
    ) -> str:
        """Get SQL to populate time dimension with date hierarchy"""
        return f"""
        INSERT INTO dim_time
        WITH date_range AS (
            SELECT addDays(toDate('{start_date}'), number) as date
            FROM numbers(dateDiff('day', toDate('{start_date}'), toDate('{end_date}')) + 1)
        )
        SELECT
            toUInt32(formatDateTime(date, '%Y%m%d')) as date_key,
            date,
            toYear(date) as year,
            ceil(toMonth(date) / 3.0) as quarter,
            toMonth(date) as month,
            toDayOfMonth(date) as day,
            0 as hour,
            0 as minute,
            toDayOfWeek(date) as day_of_week,
            if(toDayOfWeek(date) = 1, 'Monday',
               if(toDayOfWeek(date) = 2, 'Tuesday',
                  if(toDayOfWeek(date) = 3, 'Wednesday',
                     if(toDayOfWeek(date) = 4, 'Thursday',
                        if(toDayOfWeek(date) = 5, 'Friday',
                           if(toDayOfWeek(date) = 6, 'Saturday', 'Sunday')))))) as day_name,
            if(toMonth(date) = 1, 'January',
               if(toMonth(date) = 2, 'February',
                  if(toMonth(date) = 3, 'March',
                     if(toMonth(date) = 4, 'April',
                        if(toMonth(date) = 5, 'May',
                           if(toMonth(date) = 6, 'June',
                              if(toMonth(date) = 7, 'July',
                                 if(toMonth(date) = 8, 'August',
                                    if(toMonth(date) = 9, 'September',
                                       if(toMonth(date) = 10, 'October',
                                          if(toMonth(date) = 11, 'November', 'December'))))))))))) as month_name,
            if(toDayOfWeek(date) IN (6, 7), 1, 0) as is_weekend,
            0 as is_holiday
        FROM date_range
        """
