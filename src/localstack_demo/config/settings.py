"""Centralized configuration management for LocalStack Demo

Configuration precedence (highest to lowest):
1. Environment variables
2. .env file
3. Default values
"""

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass
class LocalStackConfig:
    """LocalStack connection configuration"""

    endpoint_url: str = "http://localhost:4566"
    aws_access_key_id: str = "test"
    aws_secret_access_key: str = "test"
    region_name: str = "us-east-1"
    container_name: str = "localstack-main"

    @classmethod
    def from_env(cls) -> "LocalStackConfig":
        """Load configuration from environment variables"""
        return cls(
            endpoint_url=os.getenv("LOCALSTACK_ENDPOINT_URL", cls.endpoint_url),
            aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID", cls.aws_access_key_id),
            aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY", cls.aws_secret_access_key),
            region_name=os.getenv("AWS_DEFAULT_REGION", cls.region_name),
            container_name=os.getenv("LOCALSTACK_CONTAINER_NAME", cls.container_name),
        )


@dataclass
class ClickHouseConfig:
    """ClickHouse connection configuration"""

    host: str = "localhost"
    port: int = 9000
    user: str = "default"
    password: str = ""
    database: str = "default"
    secure: bool = True

    @classmethod
    def from_env(cls) -> "ClickHouseConfig":
        """Load configuration from environment variables"""
        return cls(
            host=os.getenv("CLICKHOUSE_HOST", cls.host),
            port=int(os.getenv("CLICKHOUSE_PORT", cls.port)),
            user=os.getenv("CLICKHOUSE_USER", cls.user),
            password=os.getenv("CLICKHOUSE_PASSWORD", cls.password),
            database=os.getenv("CLICKHOUSE_DATABASE", cls.database),
            secure=os.getenv("CLICKHOUSE_SECURE", "true").lower() == "true",
        )


@dataclass
class TinybirdConfig:
    """Tinybird connection configuration"""

    token: Optional[str] = None
    region: str = "eu"

    @classmethod
    def from_env(cls) -> "TinybirdConfig":
        """Load configuration from environment variables or .tinyb file"""
        token = os.getenv("TINYBIRD_TOKEN")

        # Fall back to .tinyb file if token not in env
        if not token:
            token = cls._load_token_from_file()

        return cls(
            token=token,
            region=os.getenv("TINYBIRD_REGION", cls.region),
        )

    @staticmethod
    def _load_token_from_file() -> Optional[str]:
        """Load token from .tinyb file"""
        try:
            import json

            tinyb_path = Path.cwd() / ".tinyb"
            if tinyb_path.exists():
                with open(tinyb_path) as f:
                    config = json.load(f)
                    return config.get("token")
        except Exception:
            pass
        return None


@dataclass
class ViewerConfig:
    """Web viewer configuration"""

    host: str = "0.0.0.0"
    port: int = 5000
    debug: bool = True

    @classmethod
    def from_env(cls) -> "ViewerConfig":
        """Load configuration from environment variables"""
        return cls(
            host=os.getenv("VIEWER_HOST", cls.host),
            port=int(os.getenv("VIEWER_PORT", cls.port)),
            debug=os.getenv("VIEWER_DEBUG", "true").lower() == "true",
        )


@dataclass
class AppConfig:
    """Main application configuration"""

    localstack: LocalStackConfig
    clickhouse: ClickHouseConfig
    tinybird: TinybirdConfig
    viewer: ViewerConfig

    # General settings
    environment: str = "development"
    log_level: str = "INFO"

    @classmethod
    def from_env(cls) -> "AppConfig":
        """Load all configuration from environment variables"""
        return cls(
            localstack=LocalStackConfig.from_env(),
            clickhouse=ClickHouseConfig.from_env(),
            tinybird=TinybirdConfig.from_env(),
            viewer=ViewerConfig.from_env(),
            environment=os.getenv("ENVIRONMENT", "development"),
            log_level=os.getenv("LOG_LEVEL", "INFO"),
        )

    @classmethod
    def load(cls, env_file: Optional[str] = None) -> "AppConfig":
        """Load configuration with optional .env file

        Args:
            env_file: Path to .env file (optional, defaults to .env in cwd)

        Returns:
            AppConfig instance
        """
        # Auto-load .env from current directory if not specified
        if env_file is None:
            env_file = ".env"

        cls._load_env_file(env_file)
        return cls.from_env()

    @staticmethod
    def _load_env_file(env_file: str) -> None:
        """Load environment variables from .env file"""
        env_path = Path(env_file)
        if not env_path.exists():
            return

        with open(env_path) as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue

                if "=" in line:
                    key, value = line.split("=", 1)
                    os.environ[key.strip()] = value.strip()


# Global configuration instance (lazy-loaded)
_config: Optional[AppConfig] = None


def get_config() -> AppConfig:
    """Get global configuration instance

    Returns:
        AppConfig: Global configuration
    """
    global _config
    if _config is None:
        _config = AppConfig.load()
    return _config


def reload_config(env_file: Optional[str] = None) -> AppConfig:
    """Reload configuration (useful for testing)

    Args:
        env_file: Path to .env file (optional)

    Returns:
        AppConfig: Reloaded configuration
    """
    global _config
    _config = AppConfig.load(env_file)
    return _config
