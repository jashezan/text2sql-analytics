#!/usr/bin/env python3
"""
Configuration module for the Text2SQL Analytics System.

This module handles environment variable loading, database connection configuration,
logging setup, and provides centralized configuration management for the entire system.
It ensures secure handling of sensitive information like API keys and database credentials.

Key Features:
- Environment variable loading with validation
- Database connection string construction
- Logging configuration with structured output
- Security: No sensitive data exposure in logs or errors
- Type hints and comprehensive error handling

Author: Text2SQL Development Team
Version: 1.0.0
"""

import os
import logging
import sys
from typing import Optional, Dict, Any
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, Engine, text
from sqlalchemy.pool import QueuePool


class ConfigError(Exception):
    """Custom exception for configuration-related errors."""

    pass


class Config:
    """
    Centralized configuration management for the Text2SQL Analytics System.

    This class handles all configuration aspects including environment variables,
    database connections, logging setup, and API keys. It provides secure access
    to configuration values with proper error handling and validation.

    Attributes:
        db_url (str): PostgreSQL database connection string
        gemini_api_key (str): Google Gemini API key for text-to-SQL generation
        log_level (str): Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        query_timeout (int): Query execution timeout in seconds
        max_rows (int): Maximum number of rows to return from queries
        engine (Engine): SQLAlchemy database engine instance
        logger (Logger): Configured logger instance
    """

    def __init__(self, env_file: Optional[str] = None) -> None:
        """
        Initialize the configuration with environment variables.

        Args:
            env_file (Optional[str]): Path to .env file. If None, searches for .env
                                    in the project root directory.

        Raises:
            ConfigError: If required environment variables are missing or invalid.
        """
        self._load_environment(env_file)
        self._validate_required_vars()
        self._setup_logging()
        self._setup_database_engine()

    def _load_environment(self, env_file: Optional[str] = None) -> None:
        """
        Load environment variables from .env file.

        Args:
            env_file (Optional[str]): Path to .env file. If None, searches for .env
                                    in the project root directory.

        Raises:
            ConfigError: If .env file cannot be found or loaded.
        """
        if env_file is None:
            # Search for .env file in project root
            project_root = Path(__file__).parent.parent
            env_file = str(project_root / ".env")

        if not Path(env_file).exists():
            raise ConfigError(
                f"Environment file not found: {env_file}. "
                "Please create .env file from .env.example template."
            )

        try:
            load_dotenv(env_file)
        except Exception as e:
            raise ConfigError(f"Failed to load environment file {env_file}: {e}")

    def _validate_required_vars(self) -> None:
        """
        Validate that all required environment variables are present.

        Raises:
            ConfigError: If any required environment variables are missing.
        """
        required_vars = {
            "DB_URL": "Database connection string",
            "GEMINI_API_KEY": "Google Gemini API key",
        }

        missing_vars = []
        for var, description in required_vars.items():
            if not os.getenv(var):
                missing_vars.append(f"{var} ({description})")

        if missing_vars:
            raise ConfigError(
                f"Missing required environment variables: {', '.join(missing_vars)}. "
                "Please check your .env file."
            )

    def _setup_logging(self) -> None:
        """
        Configure logging with structured output and appropriate level.

        Sets up a logger with:
        - Configurable log level from environment
        - Structured format with timestamps
        - Console output for development
        - Security: No sensitive data in log messages
        """
        log_level = os.getenv("LOG_LEVEL", "INFO").upper()

        # Validate log level
        valid_levels = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
        if log_level not in valid_levels:
            log_level = "INFO"

        # Configure logging format
        log_format = (
            "%(asctime)s - %(name)s - %(levelname)s - "
            "%(filename)s:%(lineno)d - %(message)s"
        )

        # Configure root logger
        logging.basicConfig(
            level=getattr(logging, log_level),
            format=log_format,
            handlers=[logging.StreamHandler(sys.stdout)],
        )

        # Create application logger
        self.logger = logging.getLogger("text2sql")
        self.logger.info(f"Logging configured at {log_level} level")

    def _setup_database_engine(self) -> None:
        """
        Create and configure SQLAlchemy database engine.

        Creates a database engine with:
        - Connection pooling (5 connections)
        - Proper timeout settings
        - Security: Connection string validation
        - Error handling for connection issues

        Raises:
            ConfigError: If database engine cannot be created.
        """
        try:
            # Get database URL from environment
            self.db_url = os.getenv("DB_URL")
            if not self.db_url:
                raise ConfigError("DB_URL environment variable is required")

            # Validate database URL format
            if not self.db_url.startswith("postgresql://"):
                raise ConfigError("DB_URL must be a PostgreSQL connection string")

            # Create engine with connection pooling
            self.engine = create_engine(
                self.db_url,
                poolclass=QueuePool,
                pool_size=5,
                max_overflow=10,
                pool_pre_ping=True,
                pool_recycle=3600,
                echo=False,  # Set to True for SQL query logging in development
            )

            self.logger.info("Database engine created successfully")

        except Exception as e:
            self.logger.error("Failed to create database engine")
            raise ConfigError(f"Database engine creation failed: {e}")

    @property
    def gemini_api_key(self) -> str:
        """
        Get the Google Gemini API key.

        Returns:
            str: The Gemini API key from environment variables.

        Raises:
            ConfigError: If API key is not available.
        """
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise ConfigError("GEMINI_API_KEY environment variable is required")
        return api_key

    @property
    def query_timeout(self) -> int:
        """
        Get the query execution timeout in seconds.

        Returns:
            int: Query timeout in seconds (default: 5).
        """
        try:
            return int(os.getenv("QUERY_TIMEOUT", "5"))
        except ValueError:
            self.logger.warning("Invalid QUERY_TIMEOUT value, using default: 5")
            return 5

    @property
    def max_rows(self) -> int:
        """
        Get the maximum number of rows to return from queries.

        Returns:
            int: Maximum rows limit (default: 1000).
        """
        try:
            return int(os.getenv("MAX_ROWS", "1000"))
        except ValueError:
            self.logger.warning("Invalid MAX_ROWS value, using default: 1000")
            return 1000

    @property
    def redis_url(self) -> Optional[str]:
        """
        Get the Redis URL for caching (optional feature).

        Returns:
            Optional[str]: Redis URL if configured, None otherwise.
        """
        return os.getenv("REDIS_URL")

    @property
    def cache_ttl(self) -> int:
        """
        Get the cache TTL in seconds.

        Returns:
            int: Cache TTL in seconds (default: 3600).
        """
        try:
            return int(os.getenv("CACHE_TTL", "3600"))
        except ValueError:
            self.logger.warning("Invalid CACHE_TTL value, using default: 3600")
            return 3600

    def get_database_config(self) -> Dict[str, Any]:
        """
        Get database configuration as a dictionary.

        Returns:
            Dict[str, Any]: Database configuration parameters.
        """
        return {
            "url": self.db_url,
            "timeout": self.query_timeout,
            "max_rows": self.max_rows,
            "pool_size": 5,
            "max_overflow": 10,
        }

    def get_api_config(self) -> Dict[str, Any]:
        """
        Get API configuration as a dictionary.

        Returns:
            Dict[str, Any]: API configuration parameters.
        """
        return {
            "gemini_api_key": self.gemini_api_key,
            "timeout": self.query_timeout,
            "max_rows": self.max_rows,
        }

    def validate_connection(self) -> bool:
        """
        Validate database connection by attempting to connect.

        Returns:
            bool: True if connection is successful, False otherwise.
        """
        try:
            with self.engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            self.logger.info("Database connection validated successfully")
            return True
        except Exception as e:
            self.logger.error(f"Database connection validation failed: {e}")
            return False


# Global configuration instance
_config: Optional[Config] = None


def get_config() -> Config:
    """
    Get the global configuration instance.

    Returns:
        Config: The global configuration instance.

    Raises:
        ConfigError: If configuration cannot be initialized.
    """
    global _config
    if _config is None:
        _config = Config()
    return _config


def initialize_config(env_file: Optional[str] = None) -> Config:
    """
    Initialize the global configuration with optional custom env file.

    Args:
        env_file (Optional[str]): Path to .env file. If None, uses default location.

    Returns:
        Config: The initialized configuration instance.

    Raises:
        ConfigError: If configuration cannot be initialized.
    """
    global _config
    _config = Config(env_file)
    return _config


# Convenience properties for easy access
def get_logger() -> logging.Logger:
    """Get the configured logger instance."""
    return get_config().logger


def get_engine() -> Engine:
    """Get the database engine instance."""
    return get_config().engine


def get_gemini_api_key() -> str:
    """Get the Gemini API key."""
    return get_config().gemini_api_key


if __name__ == "__main__":
    """Test configuration loading and validation."""
    try:
        config = initialize_config()
        print("✅ Configuration loaded successfully")
        db_url_display = config.db_url[:20] + "..." if config.db_url else "Not configured"
        print(f"Database URL: {db_url_display}")
        print(f"Log Level: {config.logger.level}")
        print(f"Query Timeout: {config.query_timeout}s")
        print(f"Max Rows: {config.max_rows}")

        # Test database connection
        if config.validate_connection():
            print("✅ Database connection successful")
        else:
            print("❌ Database connection failed")

    except ConfigError as e:
        print(f"❌ Configuration error: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        sys.exit(1)
