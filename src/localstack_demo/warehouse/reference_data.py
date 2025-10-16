"""Static reference data for warehouse dimensions"""

from typing import List, Tuple


class ReferenceData:
    """Static reference data for dimension tables"""

    @staticmethod
    def get_aws_services() -> List[Tuple]:
        """Get AWS services reference data

        Returns:
            List of tuples: (service_id, service_name, category, description)
        """
        return [
            (1, "s3", "Storage", "Simple Storage Service"),
            (2, "lambda", "Compute", "Serverless Functions"),
            (3, "dynamodb", "Database", "NoSQL Database"),
            (4, "sqs", "Messaging", "Simple Queue Service"),
            (5, "sns", "Messaging", "Simple Notification Service"),
            (6, "apigateway", "API", "API Gateway"),
            (7, "iam", "Security", "Identity Access Management"),
            (8, "cloudformation", "Infrastructure", "Infrastructure as Code"),
            (9, "logs", "Monitoring", "CloudWatch Logs"),
            (10, "events", "Integration", "EventBridge"),
        ]

    @staticmethod
    def get_s3_operations() -> List[Tuple]:
        """Get S3 operations reference data

        Returns:
            List of tuples: (operation_id, service_id, operation_name, operation_type,
                           is_mutating, is_read, is_write, description)
        """
        return [
            (1, 1, "CreateBucket", "CREATE", 1, 0, 1, "Create a new S3 bucket"),
            (2, 1, "DeleteBucket", "DELETE", 1, 0, 0, "Delete an S3 bucket"),
            (3, 1, "PutObject", "WRITE", 1, 0, 1, "Upload object to S3"),
            (4, 1, "GetObject", "READ", 0, 1, 0, "Download object from S3"),
            (5, 1, "DeleteObject", "DELETE", 1, 0, 0, "Delete object from S3"),
            (6, 1, "ListObjects", "READ", 0, 1, 0, "List objects in bucket"),
            (7, 1, "ListObjectsV2", "READ", 0, 1, 0, "List objects in bucket (v2)"),
            (8, 1, "HeadObject", "READ", 0, 1, 0, "Get object metadata"),
            (9, 1, "CopyObject", "WRITE", 1, 0, 1, "Copy object within S3"),
            (10, 1, "ListBuckets", "READ", 0, 1, 0, "List all buckets"),
        ]

    @staticmethod
    def get_environments() -> List[Tuple]:
        """Get environment reference data

        Returns:
            List of tuples: (environment_id, environment_name, host_name, environment_type)
        """
        return [
            (1, "development", "localhost", "development"),
            (2, "staging", "staging-host", "staging"),
            (3, "production", "prod-host", "production"),
        ]
