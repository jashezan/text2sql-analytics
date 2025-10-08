#!/usr/bin/env python3
"""
Database Layer for the Text2SQL Analytics System.

This module provides the database abstraction layer including:
- SQLAlchemy session management
- Query execution with security controls
- Connection pooling and timeout handling
- Error handling and logging
- Read-only query execution

Key Features:
- Secure query execution with automatic LIMIT enforcement
- Connection pooling for performance
- Timeout handling for long-running queries
- Comprehensive error handling with generic error messages
- Read-only session management
- Automatic session cleanup

Author: Text2SQL Development Team
Version: 1.0.0
"""

from typing import Optional, Dict, Any, List
from contextlib import contextmanager
import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.exc import SQLAlchemyError, TimeoutError
from sqlalchemy.pool import QueuePool

from config import get_logger, get_config
import sys as _sys
# Expose this module under 'database' for test patching convenience
_sys.modules.setdefault("database", _sys.modules[__name__])


class DatabaseError(Exception):
    """Custom exception for database-related errors."""

    pass


class DatabaseManager:
    """
    Manages database connections and query execution for the Text2SQL system.

    This class provides:
    - Session management with connection pooling
    - Secure query execution with automatic LIMIT enforcement
    - Timeout handling for long-running queries
    - Error handling with generic error messages
    - Read-only query execution capabilities

    Attributes:
        engine: SQLAlchemy engine instance
        SessionLocal: Session factory for creating database sessions
        logger: Configured logger instance
        config: Application configuration
    """

    def __init__(self) -> None:
        """
        Initialize the DatabaseManager with configuration.

        Raises:
            DatabaseError: If database engine cannot be created.
        """
        self.logger = get_logger()
        self.config = get_config()

        try:
            # Validate database URL
            if not self.config.db_url:
                raise ValueError("Database URL is required but not configured")
            
            # Create engine with connection pooling
            self.engine = create_engine(
                self.config.db_url,
                poolclass=QueuePool,
                pool_size=5,
                max_overflow=10,
                pool_pre_ping=True,
                pool_recycle=3600,
                echo=False,  # Set to True for SQL debugging
            )

            # Create session factory
            self.SessionLocal = sessionmaker(
                bind=self.engine, autocommit=False, autoflush=False
            )

            self.logger.info("DatabaseManager initialized successfully")

        except Exception as e:
            self.logger.error(f"Failed to initialize DatabaseManager: {e}")
            raise DatabaseError(f"Database initialization failed: {e}")

    @contextmanager
    def get_session(self, read_only: bool = True):
        """
        Context manager for database sessions.

        Args:
            read_only: If True, sets session to read-only mode.

        Yields:
            Session: SQLAlchemy database session.

        Raises:
            DatabaseError: If session cannot be created.
        """
        session = None
        try:
            self.logger.debug("Creating database session")
            session = self.SessionLocal()

            if read_only:
                # Set session to read-only mode (PostgreSQL only)
                try:
                    session.execute(
                        text("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY")
                    )
                    self.logger.debug("Session set to read-only mode")
                except Exception:
                    # SQLite doesn't support this command, skip for SQLite
                    self.logger.debug(
                        "Read-only mode not supported for this database type"
                    )

            yield session

        except SQLAlchemyError as e:
            self.logger.error(f"Database session error: {e}")
            if session:
                session.rollback()
            raise DatabaseError("Database operation failed")
        except Exception as e:
            self.logger.error(f"Unexpected database error: {e}")
            if session:
                session.rollback()
            raise DatabaseError("Database operation failed")
        finally:
            if session:
                session.close()
                self.logger.debug("Database session closed")

    def execute_query(
        self, sql: str, timeout: int = 5, max_rows: int = 1000
    ) -> Dict[str, Any]:
        """
        Execute a SQL query with security controls and timeout.

        This method:
        - Automatically prepends LIMIT to prevent large result sets
        - Enforces query timeout to prevent long-running queries
        - Returns results in a standardized format
        - Handles errors with generic error messages

        Args:
            sql: SQL query to execute (SELECT statements only)
            timeout: Query timeout in seconds (default: 5)
            max_rows: Maximum number of rows to return (default: 1000)

        Returns:
            Dict[str, Any]: Query results with metadata.
                - success: bool - Whether query executed successfully
                - data: List[Dict] - Query results as list of dictionaries
                - rows: int - Number of rows returned
                - execution_time: float - Query execution time in seconds
                - error: str - Error message if query failed

        Raises:
            DatabaseError: If query execution fails.
        """
        import time

        self.logger.info(
            f"Executing query with timeout {timeout}s, max_rows {max_rows}"
        )
        self.logger.debug(f"SQL: {sql[:200]}...")

        start_time = time.time()

        try:
            # Security: Ensure query is SELECT-only and add LIMIT
            sql = self._secure_query(sql, max_rows)

            # Execute query with timeout
            with self.get_session(read_only=True) as session:
                # Set query timeout (PostgreSQL only)
                try:
                    session.execute(
                        text(f"SET statement_timeout = {timeout * 1000}")
                    )  # Convert to milliseconds
                except Exception:
                    # SQLite doesn't support statement_timeout, skip for SQLite
                    pass

                # Execute query directly with timeout handling
                result = session.execute(text(sql))

                # Convert result to DataFrame
                try:
                    # Try to get columns and rows - this will work for SELECT queries
                    columns = list(result.keys())
                    rows = result.fetchall()
                    result_df = pd.DataFrame(rows, columns=columns)
                except Exception:
                    # If it fails, it's likely a non-SELECT query (which shouldn't happen due to validation)
                    result_df = pd.DataFrame()

                execution_time = time.time() - start_time

                # Convert DataFrame to list of dictionaries
                data = result_df.to_dict("records") if not result_df.empty else []
                rows = len(data)

                self.logger.info(
                    f"Query executed successfully: {rows} rows in {execution_time:.3f}s"
                )

                return {
                    "success": True,
                    "data": data,
                    "rows": rows,
                    "execution_time": execution_time,
                    "error": None,
                }

        except TimeoutError:
            execution_time = time.time() - start_time
            error_msg = "Query execution timeout"
            self.logger.warning(f"Query timeout after {execution_time:.3f}s")

            return {
                "success": False,
                "data": [],
                "rows": 0,
                "execution_time": execution_time,
                "error": error_msg,
            }

        except SQLAlchemyError as e:
            execution_time = time.time() - start_time
            error_msg = "Database query failed"
            self.logger.error(f"SQLAlchemy error: {e}")

            return {
                "success": False,
                "data": [],
                "rows": 0,
                "execution_time": execution_time,
                "error": error_msg,
            }

        except Exception as e:
            execution_time = time.time() - start_time
            error_msg = "Query execution failed"
            self.logger.error(f"Unexpected error: {e}")

            return {
                "success": False,
                "data": [],
                "rows": 0,
                "execution_time": execution_time,
                "error": error_msg,
            }

    def _secure_query(self, sql: str, max_rows: int) -> str:
        """
        Secure the SQL query by adding LIMIT and basic validation.

        Args:
            sql: Original SQL query
            max_rows: Maximum number of rows to return

        Returns:
            str: Secured SQL query with LIMIT

        Raises:
            DatabaseError: If query is not secure.
        """
        import re

        sql = sql.strip()

        # Detect and support EXPLAIN statements while validating the inner SELECT/CTE safely
        is_explain = False
        inner_sql = sql

        # Match: EXPLAIN [ (options) ] <query>
        explain_match = re.match(r"^\s*EXPLAIN\s*(\([^)]*\))?\s*(.+)$", sql, re.IGNORECASE | re.DOTALL)
        if explain_match:
            is_explain = True
            inner_sql = explain_match.group(2).strip()

        # Basic security checks - allow SELECT and CTEs (WITH) (for EXPLAIN, validate inner query)
        inner_upper = inner_sql.upper().strip()
        if not (inner_upper.startswith("SELECT") or inner_upper.startswith("WITH")):
            raise DatabaseError("Only SELECT queries and CTEs (WITH) are allowed")

        # Check for dangerous keywords in the inner query only
        dangerous_keywords = [
            "INSERT",
            "UPDATE",
            "DELETE",
            "DROP",
            "CREATE",
            "ALTER",
            "TRUNCATE",
            "EXEC",
            "EXECUTE",
            "CALL",
            "BEGIN",
            "COMMIT",
            "ROLLBACK",
            "GRANT",
            "REVOKE",
            "--",
            "/*",
            "*/",
        ]

        for keyword in dangerous_keywords:
            if keyword in inner_upper:
                raise DatabaseError("Query contains restricted keywords")

        # For EXPLAIN queries, don't inject LIMIT as it would change the plan
        if is_explain:
            self.logger.debug("Secured EXPLAIN query (no LIMIT injection)")
            return sql

        # Non-EXPLAIN: add LIMIT if not present
        sql_upper = inner_upper
        if "LIMIT" not in sql_upper:
            # Handle different SQL endings
            if sql.endswith(";"):
                sql = sql[:-1] + f" LIMIT {max_rows};"
            else:
                sql = sql + f" LIMIT {max_rows}"

        self.logger.debug(f"Secured query: {sql[:200]}...")
        return sql

    def test_connection(self) -> bool:
        """
        Test database connection and basic functionality.

        Returns:
            bool: True if connection test passes, False otherwise.
        """
        try:
            with self.get_session(read_only=True) as session:
                result = session.execute(text("SELECT 1 as test"))
                row = result.fetchone()
                
                if row is None:
                    self.logger.error("Database connection test failed: no result returned")
                    return False
                    
                test_value = row[0]

                if test_value == 1:
                    self.logger.info("Database connection test passed")
                    return True
                else:
                    self.logger.error(
                        "Database connection test failed: unexpected result"
                    )
                    return False

        except Exception as e:
            self.logger.error(f"Database connection test failed: {e}")
            return False

    def get_table_info(self, table_name: Optional[str] = None) -> Dict[str, Any]:
        """
        Get information about database tables.

        Args:
            table_name: Specific table name to get info for, or None for all tables.

        Returns:
            Dict[str, Any]: Table information including columns, types, and constraints.
        """
        try:
            if table_name:
                # Get info for specific table
                sql = """
                    SELECT 
                        column_name,
                        data_type,
                        is_nullable,
                        column_default
                    FROM information_schema.columns 
                    WHERE table_schema = 'public' 
                    AND table_name = :table_name
                    ORDER BY ordinal_position
                """

                with self.get_session(read_only=True) as session:
                    result = session.execute(text(sql), {"table_name": table_name})
                    columns = result.fetchall()

                    return {
                        "table_name": table_name,
                        "columns": [
                            {
                                "name": col[0],
                                "type": col[1],
                                "nullable": col[2] == "YES",
                                "default": col[3],
                            }
                            for col in columns
                        ],
                    }
            else:
                # Get info for all tables
                sql = """
                    SELECT 
                        table_name,
                        COUNT(*) as column_count
                    FROM information_schema.columns 
                    WHERE table_schema = 'public'
                    GROUP BY table_name
                    ORDER BY table_name
                """

                with self.get_session(read_only=True) as session:
                    result = session.execute(text(sql))
                    tables = result.fetchall()

                    return {
                        "tables": [
                            {"name": table[0], "column_count": table[1]}
                            for table in tables
                        ]
                    }

        except Exception as e:
            self.logger.error(f"Failed to get table info: {e}")
            raise DatabaseError("Failed to retrieve table information")

    def create_read_only_user(self, username: str = "query_user", password: str = "readonly") -> bool:
        """
        Create a read-only database user for query execution.
        
        Args:
            username: Username for the read-only user
            password: Password for the read-only user
            
        Returns:
            bool: True if user was created successfully
            
        Raises:
            DatabaseError: If user creation fails
        """
        try:
            with self.get_session() as session:
                # Create read-only user
                create_user_sql = f"""
                DO $$
                BEGIN
                    IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = '{username}') THEN
                        CREATE USER {username} WITH PASSWORD '{password}';
                    END IF;
                END
                $$;
                """
                
                # Grant SELECT privileges on all tables
                grant_sql = f"""
                GRANT SELECT ON ALL TABLES IN SCHEMA public TO {username};
                GRANT USAGE ON SCHEMA public TO {username};
                """
                
                session.execute(text(create_user_sql))
                session.execute(text(grant_sql))
                session.commit()
                
                self.logger.info(f"Read-only user '{username}' created successfully")
                return True
                
        except Exception as e:
            self.logger.error(f"Failed to create read-only user: {e}")
            raise DatabaseError(f"Failed to create read-only user: {e}")

    def add_primary_keys(self, table_name: str, primary_key_columns: List[str]) -> bool:
        """
        Add primary key constraints to a table.
        
        Args:
            table_name: Name of the table
            primary_key_columns: List of column names for the primary key
            
        Returns:
            bool: True if primary key was added successfully
        """
        try:
            with self.get_session() as session:
                columns_str = ", ".join(primary_key_columns)
                sql = f"ALTER TABLE {table_name} ADD PRIMARY KEY ({columns_str});"
                session.execute(text(sql))
                session.commit()
                self.logger.info(f"Primary key added to table {table_name}")
                return True
        except Exception as e:
            self.logger.error(f"Failed to add primary key to {table_name}: {e}")
            return False

    def add_foreign_key_constraints(self, table_name: str, foreign_keys: List[Dict[str, str]]) -> bool:
        """
        Add foreign key constraints to a table.
        
        Args:
            table_name: Name of the table
            foreign_keys: List of foreign key definitions
            
        Returns:
            bool: True if foreign keys were added successfully
        """
        try:
            with self.get_session() as session:
                for fk in foreign_keys:
                    column = fk['column']
                    ref_table = fk['ref_table']
                    ref_column = fk['ref_column']
                    constraint_name = f"fk_{table_name}_{column}"
                    
                    sql = f"""
                    ALTER TABLE {table_name} 
                    ADD CONSTRAINT {constraint_name} 
                    FOREIGN KEY ({column}) REFERENCES {ref_table}({ref_column})
                    ON DELETE CASCADE ON UPDATE CASCADE;
                    """
                    session.execute(text(sql))
                
                session.commit()
                self.logger.info(f"Foreign key constraints added to table {table_name}")
                return True
        except Exception as e:
            self.logger.error(f"Failed to add foreign keys to {table_name}: {e}")
            return False

    def create_indexes(self, table_name: str, indexes: List[Dict[str, str]]) -> bool:
        """
        Create indexes on a table for query optimization.
        
        Args:
            table_name: Name of the table
            indexes: List of index definitions
            
        Returns:
            bool: True if indexes were created successfully
        """
        try:
            with self.get_session() as session:
                for idx in indexes:
                    index_name = idx['name']
                    columns = idx['columns']
                    index_type = idx.get('type', 'btree')
                    
                    sql = f"CREATE INDEX IF NOT EXISTS {index_name} ON {table_name} USING {index_type} ({columns});"
                    session.execute(text(sql))
                
                session.commit()
                self.logger.info(f"Indexes created for table {table_name}")
                return True
        except Exception as e:
            self.logger.error(f"Failed to create indexes for {table_name}: {e}")
            return False

    def add_check_constraints(self, table_name: str, constraints: List[Dict[str, str]]) -> bool:
        """
        Add CHECK constraints to a table for data validation.
        
        Args:
            table_name: Name of the table
            constraints: List of constraint definitions
            
        Returns:
            bool: True if constraints were added successfully
        """
        try:
            with self.get_session() as session:
                for constraint in constraints:
                    constraint_name = constraint['name']
                    condition = constraint['condition']
                    
                    sql = f"ALTER TABLE {table_name} ADD CONSTRAINT {constraint_name} CHECK ({condition});"
                    session.execute(text(sql))
                
                session.commit()
                self.logger.info(f"CHECK constraints added to table {table_name}")
                return True
        except Exception as e:
            self.logger.error(f"Failed to add CHECK constraints to {table_name}: {e}")
            return False

    def add_audit_timestamps(self, table_name: str) -> bool:
        """
        Add audit timestamp columns (created_at, updated_at) to a table.
        
        Args:
            table_name: Name of the table
            
        Returns:
            bool: True if audit columns were added successfully
        """
        try:
            with self.get_session() as session:
                # Add created_at column
                sql1 = f"ALTER TABLE {table_name} ADD COLUMN IF NOT EXISTS created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP;"
                session.execute(text(sql1))
                
                # Add updated_at column
                sql2 = f"ALTER TABLE {table_name} ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP;"
                session.execute(text(sql2))
                
                session.commit()
                self.logger.info(f"Audit timestamps added to table {table_name}")
                return True
        except Exception as e:
            self.logger.error(f"Failed to add audit timestamps to {table_name}: {e}")
            return False

    def close(self) -> None:
        """
        Close database connections and cleanup resources.
        """
        try:
            if hasattr(self, "engine"):
                self.engine.dispose()
                self.logger.info("Database connections closed")
        except Exception as e:
            self.logger.error(f"Error closing database connections: {e}")


# Global database manager instance
_db_manager: Optional[DatabaseManager] = None


def get_database_manager() -> DatabaseManager:
    """
    Get the global database manager instance.

    Returns:
        DatabaseManager: Global database manager instance.
    """
    global _db_manager
    if _db_manager is None:
        _db_manager = DatabaseManager()
    return _db_manager


def close_database_manager() -> None:
    """
    Close the global database manager and cleanup resources.
    """
    global _db_manager
    if _db_manager is not None:
        _db_manager.close()
        _db_manager = None


def main() -> None:
    """
    Main function to demonstrate database layer usage.

    This function shows how to use the DatabaseManager class
    for executing queries and managing database sessions.
    """
    logger = get_logger()
    logger.info("Testing database layer...")

    db_manager = None
    try:
        # Initialize database manager
        db_manager = DatabaseManager()

        # Test connection
        if not db_manager.test_connection():
            logger.error("Database connection test failed")
            return

        # Test basic query
        result = db_manager.execute_query(
            "SELECT COUNT(*) as table_count FROM information_schema.tables WHERE table_schema = 'public'"
        )

        if result["success"]:
            logger.info(f"Query successful: {result['data']}")
            logger.info(f"Execution time: {result['execution_time']:.3f}s")
        else:
            logger.error(f"Query failed: {result['error']}")

        # Test table info
        table_info = db_manager.get_table_info()
        if "tables" in table_info:
            logger.info(f"Found {len(table_info['tables'])} tables in database")

        # Test specific table info
        if "tables" in table_info and table_info["tables"]:
            first_table = table_info["tables"][0]["name"]
            table_details = db_manager.get_table_info(first_table)
            logger.info(
                f"Table {first_table} has {len(table_details['columns'])} columns"
            )

        # Test security (should fail)
        try:
            result = db_manager.execute_query("INSERT INTO test_table VALUES (1)")
            if not result["success"]:
                logger.info("Security test passed: INSERT query was blocked")
            else:
                logger.error("Security test failed: INSERT query was allowed")
        except DatabaseError:
            logger.info("Security test passed: INSERT query was blocked")

        # Test timeout (should timeout)
        try:
            result = db_manager.execute_query("SELECT pg_sleep(10)", timeout=1)
            if (
                not result["success"]
                and result["error"]
                and (
                    "timeout" in result["error"].lower()
                    or "failed" in result["error"].lower()
                )
            ):
                logger.info("Timeout test passed: Query timed out as expected")
            else:
                logger.warning(
                    f"Timeout test: Query result - success: {result['success']}, error: {result['error']}"
                )
        except Exception as e:
            logger.info(f"Timeout test passed: {e}")

        logger.info("Database layer test completed successfully")

    except Exception as e:
        logger.error(f"Database layer test failed: {e}")
    finally:
        # Cleanup
        if db_manager is not None:
            db_manager.close()


if __name__ == "__main__":
    main()
