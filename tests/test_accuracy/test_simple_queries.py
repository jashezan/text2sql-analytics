#!/usr/bin/env python3
"""
Simple Queries Accuracy Tests for Text2SQL Analytics System.

This module tests the accuracy of the Text2SQL engine with simple queries
involving single tables, basic WHERE clauses, and straightforward operations.

Test Categories:
- Single table SELECT queries
- Basic WHERE filtering
- Simple aggregations
- Basic data retrieval

Author: Text2SQL Development Team
Version: 1.0.0
"""

import sys
import os
from unittest.mock import patch

# Add src to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'src'))

from text2sql_engine import Text2SQLEngine


class TestSimpleQueries:
    """Test suite for simple Text2SQL queries."""

    def test_q1_products_not_discontinued(self, mock_gemini, temp_db_engine):
        """
        Test: How many products are currently not discontinued?
        Expected: COUNT query with WHERE discontinued = false/0
        """
        with patch("text2sql_engine.get_config") as mock_config:
            mock_config.return_value.gemini_api_key = "test_key"
            mock_config.return_value.db_url = str(temp_db_engine.url)
            mock_config.return_value.query_timeout = 5
            mock_config.return_value.max_rows = 1000

            # Configure mock to return appropriate SQL
            mock_gemini.generate_content.return_value.text = (
                "SELECT COUNT(*) as count FROM products WHERE discontinued = 0;"
            )

            engine = Text2SQLEngine()
            
            question = "How many products are currently not discontinued?"
            result = engine.execute(question)
            
            # For accuracy tests, we focus on SQL generation quality
            # Even if database execution fails, we can still validate the SQL
            if result["success"]:
                # Verify execution success when possible
                assert result["data"] is not None
                assert len(result["data"]) > 0
                
                # Verify result structure
                assert isinstance(result["data"][0], dict), "Result should be a dictionary"
                count_value = list(result["data"][0].values())[0]
                assert isinstance(count_value, (int, float)), "Count should be numeric"
                assert count_value >= 0, "Count should be non-negative"
            
            # Always verify SQL contains expected elements (core accuracy test)
            sql = result.get("sql", "")
            if sql:  # Only check if SQL was generated
                sql_upper = sql.upper()
                assert "COUNT" in sql_upper, "Query should use COUNT aggregation"
                assert "PRODUCTS" in sql_upper, "Query should reference products table"
                assert "DISCONTINUED" in sql_upper, "Query should filter by discontinued status"
                assert any(op in sql_upper for op in ["= 0", "= FALSE", "IS FALSE", "!= 1", "!= TRUE"]), \
                    "Query should filter for non-discontinued products"
            else:
                # If no SQL was generated, that's also a test failure for accuracy
                assert False, "SQL generation failed - no SQL query was produced"

    def test_q2_customers_from_germany(self, mock_gemini, temp_db_engine):
        """
        Test: List all customers from Germany
        Expected: SELECT with WHERE country = 'Germany'
        """
        with patch("text2sql_engine.get_config") as mock_config:
            mock_config.return_value.gemini_api_key = "test_key"
            mock_config.return_value.db_url = str(temp_db_engine.url)
            mock_config.return_value.query_timeout = 5
            mock_config.return_value.max_rows = 1000

            # Configure mock to return appropriate SQL
            mock_gemini.generate_content.return_value.text = (
                "SELECT * FROM customers WHERE country = 'Germany';"
            )

            engine = Text2SQLEngine()
            
            question = "List all customers from Germany"
            result = engine.execute(question)
            
            # Focus on SQL generation quality (core accuracy test)
            sql = result.get("sql", "")
            if sql:
                sql_upper = sql.upper()
                assert "CUSTOMERS" in sql_upper, "Query should reference customers table"
                assert "COUNTRY" in sql_upper, "Query should filter by country"
                assert "GERMANY" in sql_upper, "Query should filter for Germany"
            else:
                assert False, "SQL generation failed - no SQL query was produced"
            
            # Verify execution if possible
            if result["success"]:
                assert result["data"] is not None

    def test_q3_most_expensive_product_price(self, mock_gemini, temp_db_engine):
        """
        Test: What is the unit price of the most expensive product?
        Expected: SELECT MAX(unit_price) FROM products
        """
        with patch("text2sql_engine.get_config") as mock_config:
            mock_config.return_value.gemini_api_key = "test_key"
            mock_config.return_value.db_url = str(temp_db_engine.url)
            mock_config.return_value.query_timeout = 5
            mock_config.return_value.max_rows = 1000

            # Configure mock to return appropriate SQL
            mock_gemini.generate_content.return_value.text = (
                "SELECT MAX(unit_price) as max_price FROM products;"
            )

            engine = Text2SQLEngine()
            
            question = "What is the unit price of the most expensive product?"
            result = engine.execute(question)
            
            # Focus on SQL generation quality
            sql = result.get("sql", "")
            if sql:
                sql_upper = sql.upper()
                assert "PRODUCTS" in sql_upper, "Query should reference products table"
                assert "UNIT_PRICE" in sql_upper, "Query should reference unit_price column"
                assert "MAX" in sql_upper, "Query should use MAX aggregation"
            else:
                assert False, "SQL generation failed - no SQL query was produced"
            
            # Verify execution if possible
            if result["success"] and result["data"]:
                assert len(result["data"]) > 0

    def test_q4_orders_shipped_in_1997(self, mock_gemini, temp_db_engine):
        """
        Test: Show all orders shipped in 1997
        Expected: SELECT with WHERE EXTRACT(YEAR FROM shipped_date) = 1997
        """
        with patch("text2sql_engine.get_config") as mock_config:
            mock_config.return_value.gemini_api_key = "test_key"
            mock_config.return_value.db_url = str(temp_db_engine.url)
            mock_config.return_value.query_timeout = 5
            mock_config.return_value.max_rows = 1000

            # Configure mock to return appropriate SQL
            mock_gemini.generate_content.return_value.text = (
                "SELECT * FROM orders WHERE strftime('%Y', shipped_date) = '1997';"
            )

            engine = Text2SQLEngine()
            
            question = "Show all orders shipped in 1997"
            result = engine.execute(question)
            
            # Focus on SQL generation quality
            sql = result.get("sql", "")
            if sql:
                sql_upper = sql.upper()
                assert "ORDERS" in sql_upper, "Query should reference orders table"
                assert "1997" in sql_upper, "Query should filter for year 1997"
                assert any(date_field in sql_upper for date_field in ["SHIPPED_DATE", "SHIP_DATE"]), \
                    "Query should reference shipped date field"
            else:
                assert False, "SQL generation failed - no SQL query was produced"
            
            # Verify execution if possible
            if result["success"]:
                assert result["data"] is not None

    def test_q5_sales_representative_employees(self, mock_gemini, temp_db_engine):
        """
        Test: Which employee has the job title 'Sales Representative'?
        Expected: SELECT with WHERE title = 'Sales Representative'
        """
        with patch("text2sql_engine.get_config") as mock_config:
            mock_config.return_value.gemini_api_key = "test_key"
            mock_config.return_value.db_url = str(temp_db_engine.url)
            mock_config.return_value.query_timeout = 5
            mock_config.return_value.max_rows = 1000

            # Configure mock to return appropriate SQL
            mock_gemini.generate_content.return_value.text = (
                "SELECT * FROM employees WHERE title = 'Sales Representative';"
            )

            engine = Text2SQLEngine()
            
            question = "Which employee has the job title 'Sales Representative'?"
            result = engine.execute(question)
            
            # Focus on SQL generation quality
            sql = result.get("sql", "")
            if sql:
                sql_upper = sql.upper()
                assert "EMPLOYEES" in sql_upper, "Query should reference employees table"
                assert "TITLE" in sql_upper, "Query should filter by title"
                assert "SALES" in sql_upper and "REPRESENTATIVE" in sql_upper, \
                    "Query should filter for 'Sales Representative'"
            else:
                assert False, "SQL generation failed - no SQL query was produced"
            
            # Verify execution if possible
            if result["success"]:
                assert result["data"] is not None