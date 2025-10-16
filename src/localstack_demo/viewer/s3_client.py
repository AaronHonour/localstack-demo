"""S3 client configuration for LocalStack"""

import boto3

from localstack_demo.config import get_config


def get_s3_client():
    """Get configured S3 client for LocalStack

    Returns:
        boto3.client: Configured S3 client
    """
    config = get_config().localstack

    return boto3.client(
        "s3",
        endpoint_url=config.endpoint_url,
        aws_access_key_id=config.aws_access_key_id,
        aws_secret_access_key=config.aws_secret_access_key,
        region_name=config.region_name,
    )
