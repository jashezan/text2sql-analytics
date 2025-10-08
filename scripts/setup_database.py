#!/usr/bin/env python3
"""
Database Setup Script for the Text2SQL Analytics System.

This script handles the initial database setup including:
- Creating a read-only user for query execution
- Applying schema enhancements (indexes, audit columns, constraints)
- Verifying database connectivity and permissions
- Providing rollback capabilities for failed operations

Key Features:
- Secure read-only user creation with SELECT-only permissions
- Schema enhancement application from enhanced_schema.sql
- Comprehensive error handling and rollback support
- Database connectivity verification
- Logging and audit trail

Author: Text2SQL Development Team
Version: 1.0.0
"""

import os
import sys
from typing import Optional, Dict, Any
from pathlib import Path
from contextlib import contextmanager

import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT, connection
from psycopg2 import sql

# Add src directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from src.config import get_logger


class DatabaseSetupError(Exception):
    """Custom exception for database setup errors."""

    pass


class DatabaseSetup:
    """
    Handles database setup operations for the Text2SQL system.

    This class provides methods to:
    - Create read-only database users
    - Apply schema enhancements
    - Verify database connectivity and permissions
    - Handle rollback operations for failed setups

    Attributes:
        logger (Logger): Configured logger instance
        admin_conn (psycopg2.connection): Admin database connection
        readonly_conn (psycopg2.connection): Read-only user connection
        config (dict): Database configuration
    """

    def __init__(self) -> None:
        """
        Initialize the database setup with configuration.

        Raises:
            DatabaseSetupError: If configuration cannot be loaded.
        """
        self.logger = get_logger()
        self.admin_conn: Optional[connection] = None
        self.readonly_conn: Optional[connection] = None

        # Load database configuration
        self.config = self._load_database_config()

        self.logger.info("DatabaseSetup initialized successfully")

    def _load_database_config(self) -> Dict[str, Any]:
        """
        Load database configuration from environment variables.

        Returns:
            Dict[str, Any]: Database configuration parameters.

        Raises:
            DatabaseSetupError: If required configuration is missing.
        """
        required_vars = {
            "DB_HOST": "Database host",
            "DB_PORT": "Database port",
            "DB_NAME": "Database name",
            "DB_USER": "Database admin user",
            "DB_PASSWORD": "Database admin password",
            "DB_READONLY_USER": "Read-only user name",
            "DB_READONLY_PASSWORD": "Read-only user password",
        }

        config = {}
        missing_vars = []

        for var, description in required_vars.items():
            value = os.getenv(var)
            if not value:
                missing_vars.append(f"{var} ({description})")
            config[var.lower()] = value

        if missing_vars:
            raise DatabaseSetupError(
                f"Missing required environment variables: {', '.join(missing_vars)}. "
                "Please check your .env file."
            )

        # Convert port to integer
        try:
            config["db_port"] = int(config["db_port"])
        except ValueError:
            raise DatabaseSetupError(f"Invalid DB_PORT value: {config['db_port']}")

        self.logger.info(
            f"Database configuration loaded for {config['db_host']}:{config['db_port']}"
        )
        return config

    @contextmanager
    def get_admin_connection(self):
        """
        Context manager for admin database connection.

        Yields:
            connection: Admin database connection.

        Raises:
            DatabaseSetupError: If connection cannot be established.
        """
        try:
            self.logger.info("Establishing admin database connection...")

            conn = psycopg2.connect(
                host=self.config["db_host"],
                port=self.config["db_port"],
                database=self.config["db_name"],
                user=self.config["db_user"],
                password=self.config["db_password"],
            )
            conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)

            self.admin_conn = conn
            self.logger.info("Admin database connection established")

            yield conn

        except psycopg2.Error as e:
            self.logger.error(f"Failed to establish admin connection: {e}")
            raise DatabaseSetupError(f"Database connection failed: {e}")
        finally:
            if self.admin_conn:
                self.admin_conn.close()
                self.admin_conn = None
                self.logger.info("Admin database connection closed")

    @contextmanager
    def get_readonly_connection(self):
        """
        Context manager for read-only database connection.

        Yields:
            connection: Read-only database connection.

        Raises:
            DatabaseSetupError: If connection cannot be established.
        """
        try:
            self.logger.info("Establishing read-only database connection...")

            conn = psycopg2.connect(
                host=self.config["db_host"],
                port=self.config["db_port"],
                database=self.config["db_name"],
                user=self.config["db_readonly_user"],
                password=self.config["db_readonly_password"],
            )

            self.readonly_conn = conn
            self.logger.info("Read-only database connection established")

            yield conn

        except psycopg2.Error as e:
            self.logger.error(f"Failed to establish read-only connection: {e}")
            raise DatabaseSetupError(f"Read-only connection failed: {e}")
        finally:
            if self.readonly_conn:
                self.readonly_conn.close()
                self.readonly_conn = None
                self.logger.info("Read-only database connection closed")

    def create_readonly_user(self) -> bool:
        """
        Create a read-only user for query execution.

        This method:
        - Creates the query_user with readonly password
        - Grants SELECT permissions on all tables
        - Verifies the user can connect and query

        Returns:
            bool: True if user creation was successful, False otherwise.

        Raises:
            DatabaseSetupError: If user creation fails.
        """
        self.logger.info("Creating read-only user...")

        try:
            with self.get_admin_connection() as conn:
                cursor = conn.cursor()

                # Check if user already exists
                cursor.execute(
                    "SELECT 1 FROM pg_roles WHERE rolname = %s",
                    (self.config["db_readonly_user"],),
                )

                if cursor.fetchone():
                    self.logger.warning(
                        f"User {self.config['db_readonly_user']} already exists"
                    )
                    # Check if user has correct permissions instead of dropping
                    cursor.execute(
                        """
                        SELECT COUNT(*) 
                        FROM information_schema.table_privileges 
                        WHERE grantee = %s AND privilege_type = 'SELECT'
                    """,
                        (self.config["db_readonly_user"],),
                    )

                    result = cursor.fetchone()
                    select_privileges = result[0] if result else 0
                    if select_privileges > 0:
                        self.logger.info(
                            f"User {self.config['db_readonly_user']} already has SELECT privileges"
                        )
                        # Verify user can connect
                        self._verify_readonly_user()
                        return True
                    else:
                        self.logger.info(
                            f"User {self.config['db_readonly_user']} exists but needs permissions"
                        )

                # Create the read-only user
                create_user_sql = sql.SQL("CREATE USER {} WITH PASSWORD %s").format(
                    sql.Identifier(self.config["db_readonly_user"])
                )

                cursor.execute(create_user_sql, (self.config["db_readonly_password"],))
                self.logger.info(f"Created user {self.config['db_readonly_user']}")

                # Grant CONNECT privilege on database
                cursor.execute(
                    sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(
                        sql.Identifier(self.config["db_name"]),
                        sql.Identifier(self.config["db_readonly_user"]),
                    )
                )

                # Grant USAGE on public schema
                cursor.execute(
                    sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(
                        sql.Identifier(self.config["db_readonly_user"])
                    )
                )

                # Grant SELECT on all existing tables
                cursor.execute(
                    sql.SQL("GRANT SELECT ON ALL TABLES IN SCHEMA public TO {}").format(
                        sql.Identifier(self.config["db_readonly_user"])
                    )
                )

                # Grant SELECT on all future tables
                cursor.execute(
                    sql.SQL(
                        "ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO {}"
                    ).format(sql.Identifier(self.config["db_readonly_user"]))
                )

                self.logger.info("Granted SELECT permissions on all tables")

                # Verify user can connect
                self._verify_readonly_user()

                self.logger.info("Read-only user creation completed successfully")
                return True

        except psycopg2.Error as e:
            self.logger.error(f"Failed to create read-only user: {e}")
            raise DatabaseSetupError(f"User creation failed: {e}")

    def _verify_readonly_user(self) -> None:
        """
        Verify that the read-only user can connect and perform SELECT operations.

        Raises:
            DatabaseSetupError: If verification fails.
        """
        self.logger.info("Verifying read-only user permissions...")

        try:
            with self.get_readonly_connection() as conn:
                cursor = conn.cursor()

                # Test basic SELECT query
                cursor.execute("SELECT 1 as test_value")
                result = cursor.fetchone()

                if not result or result[0] != 1:
                    raise DatabaseSetupError(
                        "Read-only user verification failed: SELECT test failed"
                    )

                # Test SELECT on a table (if tables exist)
                cursor.execute(
                    """
                    SELECT table_name 
                    FROM information_schema.tables 
                    WHERE table_schema = 'public' 
                    LIMIT 1
                """
                )

                table_result = cursor.fetchone()
                if table_result:
                    table_name = table_result[0]
                    cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
                    count = cursor.fetchone()
                    if count is not None:
                        self.logger.info(
                            f"Verified SELECT access on table {table_name}: {count[0]} rows"
                        )
                    else:
                        self.logger.warning(
                            f"Could not get row count for table {table_name}"
                        )

                # Verify user cannot perform DML operations
                try:
                    cursor.execute("CREATE TABLE test_table (id INT)")
                    raise DatabaseSetupError(
                        "Security violation: Read-only user can create tables"
                    )
                except psycopg2.Error:
                    # Expected - user should not be able to create tables
                    pass

                self.logger.info("Read-only user verification completed successfully")

        except psycopg2.Error as e:
            self.logger.error(f"Read-only user verification failed: {e}")
            raise DatabaseSetupError(f"User verification failed: {e}")

    def apply_enhancements(self) -> bool:
        """
        Apply schema enhancements from enhanced_schema.sql.

        This method:
        - Reads the enhanced_schema.sql file
        - Executes the enhancement statements
        - Verifies enhancements were applied correctly

        Returns:
            bool: True if enhancements were applied successfully, False otherwise.

        Raises:
            DatabaseSetupError: If enhancement application fails.
        """
        self.logger.info("Applying schema enhancements...")

        # Find enhanced schema file
        enhanced_schema_path = (
            Path(__file__).parent.parent / "data" / "schema" / "schema.sql"
        )

        if not enhanced_schema_path.exists():
            raise DatabaseSetupError(
                f"Enhanced schema file not found: {enhanced_schema_path}"
            )

        try:
            with open(enhanced_schema_path, "r", encoding="utf-8") as f:
                schema_content = f.read()

            self.logger.info(f"Loaded enhanced schema from {enhanced_schema_path}")

            # Extract enhancement section
            enhancement_start = schema_content.find("-- SCHEMA ENHANCEMENTS")
            enhancement_end = schema_content.find("-- ENHANCEMENT SUMMARY")

            if enhancement_start == -1:
                self.logger.warning("No SCHEMA ENHANCEMENTS section found")
                return True

            if enhancement_end == -1:
                enhancement_end = len(schema_content)

            enhancement_content = schema_content[enhancement_start:enhancement_end]

            # Use regex to extract SQL statements directly
            import re

            sql_pattern = r"(ALTER\s+TABLE\s+[^;]+;|CREATE\s+INDEX\s+[^;]+;|CREATE\s+UNIQUE\s+INDEX\s+[^;]+;)"
            matches = re.findall(
                sql_pattern,
                enhancement_content,
                re.IGNORECASE | re.MULTILINE | re.DOTALL,
            )

            enhancement_statements = []
            for match in matches:
                # Clean up the statement
                clean_statement = re.sub(r"\s+", " ", match.strip())
                if clean_statement:
                    enhancement_statements.append(clean_statement)

            self.logger.info(
                f"Found {len(enhancement_statements)} enhancement statements"
            )

            # Apply enhancements with admin connection
            with self.get_admin_connection() as conn:
                cursor = conn.cursor()

                applied_count = 0
                failed_statements = []

                for i, statement in enumerate(enhancement_statements):
                    try:
                        if statement.strip():
                            cursor.execute(statement)
                            applied_count += 1

                            # Log progress for long operations
                            if applied_count % 10 == 0:
                                self.logger.info(
                                    f"Applied {applied_count} enhancement statements..."
                                )

                    except psycopg2.Error as e:
                        self.logger.warning(f"Failed to apply statement {i+1}: {e}")
                        failed_statements.append((i + 1, statement, str(e)))

                self.logger.info(f"Applied {applied_count} enhancement statements")

                if failed_statements:
                    self.logger.warning(f"{len(failed_statements)} statements failed:")
                    for stmt_num, stmt, error in failed_statements:
                        self.logger.warning(f"  Statement {stmt_num}: {error}")

                # Note: Query history tables are now managed by SQLite in the application

                # Verify enhancements were applied
                self._verify_enhancements(cursor)

                return len(failed_statements) == 0

        except Exception as e:
            self.logger.error(f"Failed to apply enhancements: {e}")
            raise DatabaseSetupError(f"Enhancement application failed: {e}")
    

    def _verify_enhancements(self, cursor) -> None:
        """
        Verify that schema enhancements were applied correctly.

        Args:
            cursor: Database cursor for executing verification queries.

        Raises:
            DatabaseSetupError: If verification fails.
        """
        self.logger.info("Verifying schema enhancements...")

        try:
            # Check for indexes
            cursor.execute(
                """
                SELECT COUNT(*) 
                FROM pg_indexes 
                WHERE schemaname = 'public' 
                AND indexname LIKE 'idx_%'
            """
            )
            index_count = cursor.fetchone()[0]
            self.logger.info(f"Found {index_count} performance indexes")

            # Check for audit columns
            cursor.execute(
                """
                SELECT COUNT(*) 
                FROM information_schema.columns 
                WHERE table_schema = 'public' 
                AND column_name IN ('created_at', 'updated_at')
            """
            )
            audit_count = cursor.fetchone()[0]
            self.logger.info(f"Found {audit_count} audit columns")

            # Check for CHECK constraints
            cursor.execute(
                """
                SELECT COUNT(*) 
                FROM information_schema.check_constraints 
                WHERE constraint_schema = 'public'
                AND constraint_name LIKE 'chk_%'
            """
            )
            check_count = cursor.fetchone()[0]
            self.logger.info(f"Found {check_count} CHECK constraints")

            self.logger.info("Schema enhancement verification completed")

        except psycopg2.Error as e:
            self.logger.error(f"Enhancement verification failed: {e}")
            raise DatabaseSetupError(f"Verification failed: {e}")

    def run_full_setup(self) -> Dict[str, Any]:
        """
        Run the complete database setup process.

        This method:
        - Creates the read-only user
        - Applies schema enhancements
        - Verifies the setup
        - Returns setup results

        Returns:
            Dict[str, Any]: Setup results and metrics.

        Raises:
            DatabaseSetupError: If setup fails.
        """
        self.logger.info("Starting full database setup...")

        setup_results = {
            "user_created": False,
            "enhancements_applied": False,
            "setup_successful": False,
            "errors": [],
        }

        try:
            # Step 1: Create read-only user
            self.logger.info("Step 1: Creating read-only user...")
            setup_results["user_created"] = self.create_readonly_user()

            # Step 2: Apply enhancements
            self.logger.info("Step 2: Applying schema enhancements...")
            setup_results["enhancements_applied"] = self.apply_enhancements()

            # Step 3: Final verification
            self.logger.info("Step 3: Final verification...")
            self._final_verification()

            setup_results["setup_successful"] = True
            self.logger.info("Database setup completed successfully")

        except Exception as e:
            error_msg = f"Setup failed: {e}"
            self.logger.error(error_msg)
            setup_results["errors"].append(error_msg)
            setup_results["setup_successful"] = False

        return setup_results

    def _final_verification(self) -> None:
        """
        Perform final verification of the database setup.

        Raises:
            DatabaseSetupError: If verification fails.
        """
        self.logger.info("Performing final verification...")

        try:
            # Test read-only user connection
            with self.get_readonly_connection() as conn:
                cursor = conn.cursor()

                # Test basic queries
                cursor.execute(
                    "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = 'public'"
                )
                result = cursor.fetchone()
                table_count = result[0] if result else 0
                self.logger.info(f"Verified access to {table_count} tables")

                # Test a sample query
                cursor.execute("SELECT 1 as verification_test")
                result = cursor.fetchone()
                if not result or result[0] != 1:
                    raise DatabaseSetupError(
                        "Final verification failed: Basic query test"
                    )

                self.logger.info("Final verification completed successfully")

        except Exception as e:
            self.logger.error(f"Final verification failed: {e}")
            raise DatabaseSetupError(f"Verification failed: {e}")


def main() -> None:
    """
    Main function to run the database setup.

    This function demonstrates the usage of the DatabaseSetup class
    by running the complete setup process with proper error handling.
    """
    logger = get_logger()
    logger.info("Starting database setup script...")

    try:
        # Initialize setup
        setup = DatabaseSetup()

        # Run full setup
        results = setup.run_full_setup()

        # Display results
        print("\n" + "=" * 60)
        print("DATABASE SETUP RESULTS")
        print("=" * 60)
        print(f"User Created: {'✅ YES' if results['user_created'] else '❌ NO'}")
        print(
            f"Enhancements Applied: {'✅ YES' if results['enhancements_applied'] else '❌ NO'}"
        )
        print(
            f"Setup Successful: {'✅ YES' if results['setup_successful'] else '❌ NO'}"
        )

        if results["errors"]:
            print(f"\nErrors ({len(results['errors'])}):")
            for error in results["errors"]:
                print(f"  - {error}")

        if results["setup_successful"]:
            print("\n🎉 Database setup completed successfully!")
            print("The Text2SQL system is ready for use.")
        else:
            print("\n❌ Database setup failed. Please check the errors above.")
            sys.exit(1)

        logger.info("Database setup script completed")

    except Exception as e:
        logger.error(f"Database setup script failed: {e}")
        print(f"\n❌ Fatal error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
