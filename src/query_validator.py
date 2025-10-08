#!/usr/bin/env python3
"""
Query Validator for the Text2SQL Analytics System.

This module provides comprehensive SQL query validation including:
- SQL syntax validation using sqlparse
- Security validation to block dangerous operations
- DML/DDL operation blocking
- SQL injection prevention
- Automatic LIMIT enforcement

Key Features:
- Comprehensive security validation using regex and sqlparse
- Blocks DML (INSERT, UPDATE, DELETE) operations
- Blocks DDL (CREATE, DROP, ALTER) operations
- Blocks PostgreSQL-specific dangerous functions
- Automatic LIMIT 1000 enforcement
- Detailed logging and error reporting
- SQL injection prevention

Author: Text2SQL Development Team
Version: 1.0.0
"""

import re
from typing import Optional, List, Dict, Any
import sqlparse
from sqlparse import tokens
from sqlparse.sql import Statement

from config import get_logger


class QueryValidationError(Exception):
    """Custom exception for query validation errors."""

    pass


class QueryValidator:
    """
    Validates and sanitizes SQL queries for the Text2SQL system.

    This class provides comprehensive SQL validation including:
    - Syntax validation using sqlparse
    - Security validation to block dangerous operations
    - DML/DDL operation blocking
    - SQL injection prevention
    - Automatic LIMIT enforcement

    Attributes:
        logger: Configured logger instance
        dangerous_keywords: List of blocked SQL keywords
        dangerous_functions: List of blocked PostgreSQL functions
        max_rows: Maximum number of rows to return (default: 1000)
    """

    def __init__(self, max_rows: int = 1000) -> None:
        """
        Initialize the QueryValidator with configuration.

        Args:
            max_rows: Maximum number of rows to return (default: 1000).
        """
        self.logger = get_logger()
        self.max_rows = max_rows

        # Define dangerous SQL keywords to block
        self.dangerous_keywords = {
            # DML operations
            "INSERT",
            "UPDATE",
            "DELETE",
            "MERGE",
            "UPSERT",
            # DDL operations
            "CREATE",
            "DROP",
            "ALTER",
            "TRUNCATE",
            "RENAME",
            # Transaction control
            "BEGIN",
            "COMMIT",
            "ROLLBACK",
            "SAVEPOINT",
            "RELEASE",
            # Privilege management
            "GRANT",
            "REVOKE",
            "DENY",
            # System functions
            "EXEC",
            "EXECUTE",
            "CALL",
            "SP_EXECUTESQL",
            # Comments and multi-line comments
            "--",
            "/*",
            "*/",
            # PostgreSQL specific dangerous operations
            "COPY",
            "VACUUM",
            "ANALYZE",
            "REINDEX",
            "CLUSTER",
            "LOCK",
            "UNLOCK",
            "PREPARE",
            "DEALLOCATE",
        }

        # Define dangerous PostgreSQL functions to block
        self.dangerous_functions = {
            "pg_",  # All PostgreSQL system functions
            "current_user",
            "session_user",
            "user",
            "version",
            "pg_version",
            "pg_read_file",
            "pg_ls_dir",
            "pg_stat_file",
            "lo_import",
            "lo_export",
            "lo_create",
            "lo_unlink",
            "pg_sleep",
            "sleep",  # MySQL SLEEP function
            "benchmark",  # MySQL BENCHMARK function
            "pg_backend_pid",
            "pg_terminate_backend",
            "pg_cancel_backend",
            "pg_reload_conf",
            "pg_rotate_logfile",
            "pg_start_backup",
            "pg_stop_backup",
            "pg_switch_wal",
            "pg_create_restore_point",
            "pg_drop_replication_slot",
            "pg_create_logical_replication_slot",
            "pg_create_physical_replication_slot",
        }

        # Define allowed SQL keywords for SELECT queries
        self.allowed_keywords = {
            "SELECT",
            "FROM",
            "WHERE",
            "GROUP",
            "BY",
            "HAVING",
            "ORDER",
            "LIMIT",
            "OFFSET",
            "JOIN",
            "INNER",
            "LEFT",
            "RIGHT",
            "FULL",
            "OUTER",
            "ON",
            "USING",
            "UNION",
            "ALL",
            "DISTINCT",
            "AS",
            "AND",
            "OR",
            "NOT",
            "IN",
            "EXISTS",
            "BETWEEN",
            "LIKE",
            "ILIKE",
            "IS",
            "NULL",
            "CASE",
            "WHEN",
            "THEN",
            "ELSE",
            "END",
            "COUNT",
            "SUM",
            "AVG",
            "MIN",
            "MAX",
            "STDDEV",
            "VARIANCE",
            "EXTRACT",
            "DATE_PART",
            "DATE_TRUNC",
            "NOW",
            "CURRENT_DATE",
            "CURRENT_TIME",
            "CURRENT_TIMESTAMP",
            "INTERVAL",
            "CAST",
            "COALESCE",
            "NULLIF",
            "SUBSTRING",
            "UPPER",
            "LOWER",
            "TRIM",
            "LENGTH",
            "POSITION",
            "ROUND",
            "CEIL",
            "FLOOR",
            "ABS",
            "MOD",
            "POWER",
            "SQRT",
            "WITH",
            "RECURSIVE",
            "WINDOW",
            "OVER",
            "PARTITION",
            "RANK",
            "ROW_NUMBER",
            "LEAD",
            "LAG",
            "FIRST_VALUE",
            "LAST_VALUE",
            "NTH_VALUE",
        }

        self.logger.info("QueryValidator initialized successfully")

    def validate(self, sql_query: str) -> str:
        """
        Validate and sanitize a SQL query.

        This method performs comprehensive validation including:
        - Syntax validation using sqlparse
        - Security validation to block dangerous operations
        - DML/DDL operation blocking
        - SQL injection prevention
        - Automatic LIMIT enforcement

        Args:
            sql_query: SQL query string to validate.

        Returns:
            str: Validated and sanitized SQL query with LIMIT.

        Raises:
            QueryValidationError: If query validation fails.
        """
        self.logger.info("Starting query validation")
        self.logger.debug(f"Original query: {sql_query[:200]}...")

        try:
            # Step 1: Basic input validation
            sql_query = self._sanitize_input(sql_query)

            # Step 2: Parse SQL using sqlparse
            parsed_statements = self._parse_sql(sql_query)

            # Step 3: Validate each statement
            validated_statements = []
            for statement in parsed_statements:
                validated_statement = self._validate_statement(statement)
                if validated_statement.strip():  # Only add non-empty statements
                    validated_statements.append(validated_statement)

            # Step 4: Combine validated statements
            final_query = " ".join(validated_statements)
            
            # Check if we ended up with an empty query (e.g., comment-only)
            if not final_query.strip():
                raise QueryValidationError("Query contains no executable SQL statements")

            # Step 5: Add LIMIT if not present
            final_query = self._add_limit(final_query)

            self.logger.info("Query validation completed successfully")
            self.logger.debug(f"Validated query: {final_query[:200]}...")

            return final_query

        except Exception as e:
            self.logger.error(f"Query validation failed: {e}")
            raise QueryValidationError(f"Query validation failed: {str(e)}")

    def _sanitize_input(self, sql_query: str) -> str:
        """
        Sanitize input SQL query.

        Args:
            sql_query: Raw SQL query string.

        Returns:
            str: Sanitized SQL query.

        Raises:
            QueryValidationError: If input is invalid.
        """
        if not sql_query or not isinstance(sql_query, str):
            raise QueryValidationError("Query must be a non-empty string")

        # Remove leading/trailing whitespace
        sql_query = sql_query.strip()

        if not sql_query:
            raise QueryValidationError("Query cannot be empty")

        # Check for suspicious patterns
        suspicious_patterns = [
            r"--.*$",  # Single-line comments
            r"/\*.*?\*/",  # Multi-line comments
            r";\s*$",  # Trailing semicolons
            r"^\s*;\s*$",  # Only semicolons
        ]

        for pattern in suspicious_patterns:
            if re.search(pattern, sql_query, re.MULTILINE | re.DOTALL):
                self.logger.warning(f"Suspicious pattern detected: {pattern}")

        return sql_query

    def _parse_sql(self, sql_query: str) -> List[Statement]:
        """
        Parse SQL query using sqlparse.

        Args:
            sql_query: SQL query string to parse.

        Returns:
            List[Statement]: Parsed SQL statements.

        Raises:
            QueryValidationError: If SQL parsing fails.
        """
        try:
            statements = sqlparse.parse(sql_query)

            if not statements:
                raise QueryValidationError("No valid SQL statements found")

            # Filter out empty statements
            valid_statements = [
                stmt for stmt in statements if stmt.tokens and not stmt.is_whitespace
            ]

            if not valid_statements:
                raise QueryValidationError("No valid SQL statements found")

            self.logger.debug(f"Parsed {len(valid_statements)} SQL statements")
            return valid_statements

        except Exception as e:
            raise QueryValidationError(f"SQL parsing failed: {str(e)}")

    def _validate_statement(self, statement: Statement) -> str:
        """
        Validate a single SQL statement.

        Args:
            statement: Parsed SQL statement.

        Returns:
            str: Validated SQL statement.

        Raises:
            QueryValidationError: If statement validation fails.
        """
        # Convert statement to string for analysis
        statement_str = str(statement).strip()

        # Check if statement is empty or whitespace
        if not statement_str or statement_str.isspace():
            raise QueryValidationError("Empty SQL statement")

        # Check for comment-only statements (skip them)
        statement_lines = statement_str.split('\n')
        non_comment_lines = []
        for line in statement_lines:
            line = line.strip()
            if line and not line.startswith(('--', '/*')) and not line.endswith('*/'):
                non_comment_lines.append(line)
        
        # If no non-comment lines, this is comment-only
        if not non_comment_lines:
            return ""  # Skip comment-only statements

        # Extract the first token (should be SELECT or WITH)
        first_token = self._get_first_keyword(statement)

        if not first_token:
            # If no keyword found, it might be a comment or whitespace
            if statement_str.strip().startswith(('--', '/*')):
                return statement_str
            raise QueryValidationError("No SQL keyword found in statement")

        # Validate that it's a SELECT statement or CTE (WITH)
        allowed_first_tokens = ["SELECT", "WITH"]
        if first_token.upper() not in allowed_first_tokens:
            raise QueryValidationError(
                f"Only SELECT statements and CTEs (WITH) are allowed, found: {first_token}"
            )

        # Check for dangerous keywords
        self._check_dangerous_keywords(statement_str)

        # Check for dangerous functions
        self._check_dangerous_functions(statement_str)

        # Check for SQL injection patterns
        self._check_sql_injection(statement_str)

        # Check for system table access
        self._check_system_table_access(statement_str)

        # Validate SQL syntax for common malformed patterns
        self._check_sql_syntax(statement_str)

        # Validate SQL structure
        self._validate_sql_structure(statement)

        return statement_str

    def _get_first_keyword(self, statement: Statement) -> Optional[str]:
        """
        Get the first SQL keyword from a statement.

        Args:
            statement: Parsed SQL statement.

        Returns:
            Optional[str]: First keyword or None if not found.
        """
        for token in statement.flatten():
            if token.ttype and token.ttype in (
                tokens.Keyword,
                tokens.Keyword.DML,
                tokens.Keyword.DDL,
                tokens.Keyword.CTE,
            ):
                # Return the first significant keyword (WITH, SELECT, etc.)
                return token.value.upper()
        return None

    def _check_dangerous_keywords(self, sql_query: str) -> None:
        """
        Check for dangerous SQL keywords.

        Args:
            sql_query: SQL query string to check.

        Raises:
            QueryValidationError: If dangerous keywords are found.
        """
        sql_upper = sql_query.upper()

        for keyword in self.dangerous_keywords:
            # Use word boundaries to avoid false positives
            pattern = r"\b" + re.escape(keyword) + r"\b"
            if re.search(pattern, sql_upper):
                self.logger.error(f"Dangerous keyword detected: {keyword}")
                raise QueryValidationError(
                    f"Dangerous keyword '{keyword}' is not allowed"
                )

    def _check_dangerous_functions(self, sql_query: str) -> None:
        """
        Check for dangerous PostgreSQL functions.

        Args:
            sql_query: SQL query string to check.

        Raises:
            QueryValidationError: If dangerous functions are found.
        """
        sql_upper = sql_query.upper()

        for func in self.dangerous_functions:
            # Check for function calls
            pattern = r"\b" + re.escape(func.upper()) + r"\s*\("
            if re.search(pattern, sql_upper):
                self.logger.error(f"Dangerous function detected: {func}")
                raise QueryValidationError(
                    f"Dangerous function '{func}' is not allowed"
                )

    def _check_sql_injection(self, sql_query: str) -> None:
        """
        Check for SQL injection patterns.

        Args:
            sql_query: SQL query string to check.

        Raises:
            QueryValidationError: If SQL injection patterns are found.
        """
        # Common SQL injection patterns
        injection_patterns = [
            r"union\s+select",  # UNION SELECT injection
            r"or\s+1\s*=\s*1",  # OR 1=1 injection
            r"and\s+1\s*=\s*1",  # AND 1=1 injection
            r";\s*drop\s+table",  # DROP TABLE injection
            r";\s*delete\s+from",  # DELETE injection
            r";\s*insert\s+into",  # INSERT injection
            r";\s*update\s+set",  # UPDATE injection
            r"exec\s*\(",  # EXEC injection
            r"sp_executesql",  # SQL Server injection
            r"pg_sleep\s*\(",  # PostgreSQL sleep injection
            r"waitfor\s+delay",  # SQL Server delay injection
            r"benchmark\s*\(",  # MySQL benchmark injection
            r"@@\w+",  # System variables (@@version, @@servername, etc.)
        ]

        sql_upper = sql_query.upper()

        for pattern in injection_patterns:
            if re.search(pattern, sql_upper, re.IGNORECASE):
                self.logger.error(f"SQL injection pattern detected: {pattern}")
                raise QueryValidationError("Potential SQL injection detected")

    def _check_system_table_access(self, sql_query: str) -> None:
        """
        Check for system table access attempts.

        Args:
            sql_query: SQL query string to check.

        Raises:
            QueryValidationError: If system table access is detected.
        """
        # System table access patterns
        system_table_patterns = [
            r"pg_catalog\.",
            r"information_schema\.",
            r"sys\.",
            r"mysql\.",
            r"system\.",
            r"master\.",
            r"tempdb\.",
            r"msdb\.",
            r"model\.",
            r"performance_schema\.",
            r"sys\.",  # Oracle system schema
            r"dba_\w+",  # Oracle DBA views
            r"user_\w+",  # Oracle user views
            r"all_\w+\s*\.",  # Oracle all views (more specific pattern)
        ]

        sql_upper = sql_query.upper()

        for pattern in system_table_patterns:
            if re.search(pattern, sql_upper, re.IGNORECASE):
                self.logger.error(f"System table access detected: {pattern}")
                raise QueryValidationError("System table access is not allowed")

    def _check_sql_syntax(self, sql_query: str) -> None:
        """
        Check for common malformed SQL patterns.

        Args:
            sql_query: SQL query string to check.

        Raises:
            QueryValidationError: If malformed SQL is detected.
        """
        sql_upper = sql_query.upper().strip()
        
        # Patterns that indicate malformed SQL
        malformed_patterns = [
            r'\bWHERE\s*$',  # WHERE at end of query
            r'\bWHERE\s+\w+\s*=\s*$',  # WHERE with incomplete condition
            r'\bAND\s*$',  # AND at end of query
            r'\bOR\s*$',  # OR at end of query
            r'\bORDER\s+BY\s*$',  # ORDER BY at end
            r'\bGROUP\s+BY\s*$',  # GROUP BY at end
            r'\bHAVING\s*$',  # HAVING at end
            r'\bJOIN\s*$',  # JOIN at end
            r'\bON\s*$',  # ON at end
        ]
        
        for pattern in malformed_patterns:
            if re.search(pattern, sql_upper):
                self.logger.error(f"Malformed SQL pattern detected: {pattern}")
                raise QueryValidationError("Malformed SQL query detected")

    def _validate_sql_structure(self, statement: Statement) -> None:
        """
        Validate SQL statement structure.

        Args:
            statement: Parsed SQL statement.

        Raises:
            QueryValidationError: If SQL structure is invalid.
        """
        # Check for balanced parentheses
        paren_count = 0
        for token in statement.flatten():
            if token.ttype is tokens.Punctuation:
                if token.value == "(":
                    paren_count += 1
                elif token.value == ")":
                    paren_count -= 1
                    if paren_count < 0:
                        raise QueryValidationError("Unbalanced parentheses in SQL")

        if paren_count != 0:
            raise QueryValidationError("Unbalanced parentheses in SQL")

        # Check for basic SELECT structure
        has_select = False
        has_from = False

        for token in statement.flatten():
            if token.ttype and token.ttype in (
                tokens.Keyword,
                tokens.Keyword.DML,
                tokens.Keyword.DDL,
            ):
                if token.value.upper() == "SELECT":
                    has_select = True
                elif token.value.upper() == "FROM":
                    has_from = True

        if not has_select:
            raise QueryValidationError("SELECT statement must contain SELECT keyword")

        if not has_from:
            # Allow SELECT without FROM for simple queries like SELECT 1
            self.logger.debug(
                "SELECT statement without FROM clause (allowed for simple queries)"
            )

    def _add_limit(self, sql_query: str) -> str:
        """
        Add LIMIT clause if not present.

        Args:
            sql_query: SQL query string.

        Returns:
            str: SQL query with LIMIT clause.
        """
        sql_upper = sql_query.upper()

        # Check if LIMIT is already present
        if "LIMIT" in sql_upper:
            self.logger.debug("LIMIT clause already present")
            return sql_query

        # Add LIMIT clause
        if sql_query.rstrip().endswith(";"):
            # Remove trailing semicolon, add LIMIT, then add semicolon back
            sql_query = sql_query.rstrip()[:-1] + f" LIMIT {self.max_rows};"
        else:
            sql_query = sql_query + f" LIMIT {self.max_rows}"

        self.logger.debug(f"Added LIMIT {self.max_rows} to query")
        return sql_query

    def get_validation_summary(self, sql_query: str) -> Dict[str, Any]:
        """
        Get a summary of query validation results.

        Args:
            sql_query: SQL query to analyze.

        Returns:
            Dict[str, Any]: Validation summary with details.
        """
        try:
            validated_query = self.validate(sql_query)

            return {
                "valid": True,
                "original_query": sql_query,
                "validated_query": validated_query,
                "max_rows": self.max_rows,
                "warnings": [],
                "errors": [],
            }

        except QueryValidationError as e:
            return {
                "valid": False,
                "original_query": sql_query,
                "validated_query": None,
                "max_rows": self.max_rows,
                "warnings": [],
                "errors": [str(e)],
            }

    def test_validation(self) -> None:
        """
        Test the query validator with various test cases.

        This method demonstrates the validator's capabilities with
        examples of valid and invalid queries.
        """
        self.logger.info("Running query validator tests...")

        # Test cases: (query, should_pass, description)
        test_cases = [
            # Valid queries
            ("SELECT * FROM customers", True, "Simple SELECT query"),
            (
                "SELECT COUNT(*) FROM orders WHERE order_date > '2023-01-01'",
                True,
                "SELECT with WHERE clause",
            ),
            (
                "SELECT c.name, COUNT(o.order_id) FROM customers c JOIN orders o ON c.customer_id = o.customer_id GROUP BY c.name",
                True,
                "Complex SELECT with JOIN and GROUP BY",
            ),
            ("SELECT 1 as test", True, "SELECT without FROM"),
            # Invalid queries - should raise QueryValidationError
            ("INSERT INTO customers VALUES (1, 'John')", False, "INSERT statement"),
            (
                "UPDATE customers SET name = 'John' WHERE id = 1",
                False,
                "UPDATE statement",
            ),
            ("DELETE FROM customers WHERE id = 1", False, "DELETE statement"),
            ("DROP TABLE customers", False, "DROP statement"),
            ("CREATE TABLE test (id INT)", False, "CREATE statement"),
            (
                "SELECT * FROM customers; DROP TABLE customers",
                False,
                "SQL injection with DROP",
            ),
            (
                "SELECT * FROM customers WHERE id = 1 OR 1=1",
                False,
                "SQL injection with OR 1=1",
            ),
            ("SELECT pg_sleep(10)", False, "Dangerous PostgreSQL function"),
            (
                "SELECT * FROM customers UNION SELECT * FROM orders",
                False,
                "UNION SELECT injection",
            ),
        ]

        passed_tests = 0
        total_tests = len(test_cases)

        for query, should_pass, description in test_cases:
            try:
                self.validate(query)
                if should_pass:
                    self.logger.info(f"✅ PASS: {description}")
                    passed_tests += 1
                else:
                    self.logger.error(
                        f"❌ FAIL: {description} - Should have been rejected but was accepted"
                    )
            except QueryValidationError:
                if not should_pass:
                    self.logger.info(f"✅ PASS: {description}")
                    passed_tests += 1
                else:
                    self.logger.error(
                        f"❌ FAIL: {description} - Should have been accepted but was rejected"
                    )
            except Exception as e:
                self.logger.error(f"❌ ERROR: {description} - Unexpected error: {e}")

        self.logger.info(
            f"Query validator tests completed: {passed_tests}/{total_tests} tests passed"
        )

        if passed_tests == total_tests:
            self.logger.info("🎉 All query validator tests passed!")
        else:
            self.logger.warning(f"⚠️ {total_tests - passed_tests} tests failed")


def main() -> None:
    """
    Main function to demonstrate query validator usage.

    This function shows how to use the QueryValidator class
    for validating and sanitizing SQL queries.
    """
    logger = get_logger()
    logger.info("Testing query validator...")

    try:
        # Initialize validator
        validator = QueryValidator(max_rows=1000)

        # Run validation tests
        validator.test_validation()

        # Test individual queries
        test_queries = [
            "SELECT * FROM customers LIMIT 10",
            "SELECT COUNT(*) FROM orders",
            "SELECT c.name, o.order_date FROM customers c JOIN orders o ON c.customer_id = o.customer_id",
        ]

        for query in test_queries:
            try:
                validated = validator.validate(query)
                logger.info(f"✅ Validated: {validated}")
            except QueryValidationError as e:
                logger.error(f"❌ Validation failed: {e}")

        logger.info("Query validator test completed successfully")

    except Exception as e:
        logger.error(f"Query validator test failed: {e}")


if __name__ == "__main__":
    main()
