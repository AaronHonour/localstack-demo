"""
Production-grade JSON data generator for S3 volume testing.
Supports various data patterns and sizes with memory optimization.
"""

import logging
import random
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, Iterator

from faker import Faker

logger = logging.getLogger(__name__)


class DataPattern(Enum):
    """Different data patterns for testing various scenarios"""

    TRANSACTIONAL = "transactional"  # E-commerce/financial transactions
    TIME_SERIES = "time_series"  # IoT/metrics data
    USER_EVENTS = "user_events"  # User activity/clickstream
    LOG_ENTRIES = "log_entries"  # Application logs
    NESTED_DOCUMENTS = "nested"  # Complex nested structures


@dataclass
class TestConfig:
    """Configuration for volume testing"""

    total_files: int = 1000
    records_per_file: int = 100
    pattern: DataPattern = DataPattern.TRANSACTIONAL
    size_variation: float = 0.2  # ±20% size variation
    include_nulls: bool = True
    null_percentage: float = 0.05
    nested_depth: int = 3
    array_max_length: int = 10


class JSONDataGenerator:
    """
    Memory-efficient JSON data generator with various patterns.
    Uses generators to avoid loading all data in memory.
    """

    def __init__(self, config: TestConfig = TestConfig()):
        self.config = config
        self.fake = Faker()

    def generate_transactional_record(self) -> Dict[str, Any]:
        """Generate e-commerce/financial transaction data"""
        return {
            "transaction_id": str(uuid.uuid4()),
            "timestamp": datetime.utcnow().isoformat(),
            "user_id": f"user_{random.randint(1, 10000):06d}",
            "amount": round(random.uniform(10, 1000), 2),
            "currency": random.choice(["USD", "EUR", "GBP", "JPY"]),
            "payment_method": random.choice(["credit_card", "debit_card", "paypal", "crypto"]),
            "status": random.choice(["completed", "pending", "failed", "refunded"]),
            "merchant": {
                "id": f"merchant_{random.randint(1, 1000):04d}",
                "name": self.fake.company(),
                "category": random.choice(["retail", "food", "services", "digital"]),
            },
            "items": [
                {
                    "sku": f"SKU{random.randint(1000, 9999)}",
                    "name": self.fake.word(),
                    "quantity": random.randint(1, 5),
                    "price": round(random.uniform(5, 200), 2),
                }
                for _ in range(random.randint(1, 5))
            ],
            "metadata": (
                {
                    "ip_address": self.fake.ipv4(),
                    "user_agent": self.fake.user_agent(),
                    "session_id": str(uuid.uuid4()),
                    "fraud_score": round(random.random(), 3),
                }
                if random.random() > 0.2
                else None
            ),  # Sometimes null
        }

    def generate_time_series_record(self) -> Dict[str, Any]:
        """Generate IoT/metrics time series data"""
        base_time = datetime.utcnow()

        return {
            "device_id": f"device_{random.randint(1, 1000):04d}",
            "timestamp": base_time.isoformat(),
            "metrics": {
                "temperature": round(random.uniform(15, 35), 2),
                "humidity": round(random.uniform(30, 80), 2),
                "pressure": round(random.uniform(980, 1040), 1),
                "battery": round(random.uniform(0, 100), 1),
            },
            "location": {
                "lat": round(random.uniform(-90, 90), 6),
                "lon": round(random.uniform(-180, 180), 6),
                "altitude": round(random.uniform(0, 5000), 1),
            },
            "status": {
                "online": random.choice([True, False]),
                "error_count": random.randint(0, 10),
                "last_maintenance": (
                    base_time - timedelta(days=random.randint(1, 365))
                ).isoformat(),
            },
            "tags": [f"tag_{i}" for i in range(random.randint(0, 5))],
        }

    def generate_user_event_record(self) -> Dict[str, Any]:
        """Generate user activity/clickstream data"""
        event_types = ["page_view", "click", "scroll", "form_submit", "video_play", "purchase"]

        return {
            "event_id": str(uuid.uuid4()),
            "session_id": str(uuid.uuid4()),
            "user_id": f"user_{random.randint(1, 10000):06d}" if random.random() > 0.1 else None,
            "timestamp": datetime.utcnow().isoformat(),
            "event_type": random.choice(event_types),
            "page": {
                "url": self.fake.url(),
                "title": self.fake.sentence(),
                "referrer": self.fake.url() if random.random() > 0.3 else None,
            },
            "properties": {
                "element_id": f"elem_{random.randint(1, 100)}",
                "element_class": random.choice(["button", "link", "form", "video"]),
                "value": self.fake.word() if random.random() > 0.5 else None,
            },
            "context": {
                "ip": self.fake.ipv4(),
                "country": self.fake.country_code(),
                "device_type": random.choice(["desktop", "mobile", "tablet"]),
                "browser": random.choice(["Chrome", "Firefox", "Safari", "Edge"]),
                "os": random.choice(["Windows", "MacOS", "Linux", "iOS", "Android"]),
            },
        }

    def generate_log_entry_record(self) -> Dict[str, Any]:
        """Generate application log data"""
        log_levels = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
        services = ["api", "database", "cache", "queue", "storage", "auth"]

        return {
            "timestamp": datetime.utcnow().isoformat(),
            "level": random.choice(log_levels),
            "service": random.choice(services),
            "host": f"server-{random.randint(1, 20):02d}.example.com",
            "process_id": random.randint(1000, 9999),
            "thread_id": random.randint(1, 100),
            "message": self.fake.sentence(),
            "error": (
                {
                    "type": random.choice(
                        ["ValueError", "KeyError", "TimeoutError", "ConnectionError"]
                    ),
                    "message": self.fake.sentence(),
                    "stacktrace": "\n".join(
                        [self.fake.sentence() for _ in range(random.randint(3, 10))]
                    ),
                }
                if random.random() > 0.7
                else None
            ),
            "request": (
                {
                    "method": random.choice(["GET", "POST", "PUT", "DELETE"]),
                    "path": f"/api/v1/{self.fake.word()}",
                    "duration_ms": random.randint(10, 5000),
                    "status_code": random.choice([200, 201, 400, 404, 500]),
                }
                if random.random() > 0.5
                else None
            ),
            "metadata": {f"key_{i}": self.fake.word() for i in range(random.randint(0, 5))},
        }

    def generate_nested_document(self, depth: int = 3) -> Dict[str, Any]:
        """Generate deeply nested document structure"""
        if depth <= 0:
            return {
                "value": random.choice(
                    [self.fake.word(), random.randint(1, 1000), random.random(), None]
                )
            }

        return {
            "id": str(uuid.uuid4()),
            "type": random.choice(["document", "record", "entity"]),
            "attributes": {f"attr_{i}": self.fake.word() for i in range(random.randint(2, 5))},
            "nested": self.generate_nested_document(depth - 1),
            "array": [
                self.generate_nested_document(depth - 1) for _ in range(random.randint(0, 3))
            ],
        }

    def generate_record(self) -> Dict[str, Any]:
        """Generate a single record based on configured pattern"""
        generators = {
            DataPattern.TRANSACTIONAL: self.generate_transactional_record,
            DataPattern.TIME_SERIES: self.generate_time_series_record,
            DataPattern.USER_EVENTS: self.generate_user_event_record,
            DataPattern.LOG_ENTRIES: self.generate_log_entry_record,
            DataPattern.NESTED_DOCUMENTS: lambda: self.generate_nested_document(
                self.config.nested_depth
            ),
        }

        return generators[self.config.pattern]()

    def generate_file_data(self, file_index: int) -> Dict[str, Any]:
        """Generate data for a single file with metadata"""
        # Vary the number of records per file
        variation = int(self.config.records_per_file * self.config.size_variation)
        num_records = self.config.records_per_file + random.randint(-variation, variation)

        records = [self.generate_record() for _ in range(num_records)]

        return {
            "file_metadata": {
                "file_index": file_index,
                "generated_at": datetime.utcnow().isoformat(),
                "pattern": self.config.pattern.value,
                "record_count": len(records),
                "schema_version": "1.0.0",
            },
            "records": records,
        }

    def generate_files_iterator(self) -> Iterator[Dict[str, Any]]:
        """
        Memory-efficient iterator for generating files.
        Yields one file at a time to avoid memory overload.
        """
        for i in range(self.config.total_files):
            yield self.generate_file_data(i)

            # Log progress every 100 files
            if (i + 1) % 100 == 0:
                logger.info(f"Generated {i + 1}/{self.config.total_files} files")
