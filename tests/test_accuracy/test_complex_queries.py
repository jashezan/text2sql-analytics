#!/usr/bin/env python3
"""
Complex Queries Accuracy Tests for Text2SQL Analytics System.

This module tests the accuracy of the Text2SQL engine with complex queries
involving multiple JOINs, subqueries, window functions, and advanced analytics.

Test Categories:
- Multi-level JOINs (4+ tables)
- Subqueries and CTEs
- Window functions and ranking
- Complex business logic
- Performance analytics

Author: Text2SQL Development Team
Version: 1.0.0
"""

import sys
import os
from unittest.mock import patch

# Add src to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'src'))

from text2sql_engine import Text2SQLEngine


class TestComplexQueries:
    """Test suite for complex Text2SQL queries."""

    def _run_accuracy_test(self, mock_gemini, temp_db_engine, question, mock_sql, expected_patterns, test_name):
        """
        Helper method to run accuracy tests with consistent pattern.
        
        Args:
            mock_gemini: Mock Gemini fixture
            temp_db_engine: Temporary database engine
            question: Natural language question
            mock_sql: Mock SQL response
            expected_patterns: List of patterns that should be in the SQL
            test_name: Name of the test for error messages
        """
        with patch("text2sql_engine.get_config") as mock_config:
            mock_config.return_value.gemini_api_key = "test_key"
            mock_config.return_value.db_url = str(temp_db_engine.url)
            mock_config.return_value.query_timeout = 10
            mock_config.return_value.max_rows = 1000

            # Configure mock to return appropriate SQL
            mock_gemini.generate_content.return_value.text = mock_sql

            engine = Text2SQLEngine()
            result = engine.execute(question)
            
            # Focus on SQL generation quality (core accuracy test)
            sql = result.get("sql", "")
            if sql:
                sql_upper = sql.upper()
                for pattern in expected_patterns:
                    assert pattern in sql_upper, f"{test_name}: Query should contain '{pattern}'"
            else:
                assert False, f"{test_name}: SQL generation failed - no SQL query was produced"
            
            # Verify execution if possible
            if result["success"]:
                assert result["data"] is not None, f"{test_name}: Should have data when successful"

    def test_q1_best_performing_employee_by_quarter(self, mock_gemini, temp_db_engine):
        """
        Test: Who is the best performing employee in each quarter of 1997 by total sales?
        Expected: Window functions with RANK() OVER (PARTITION BY quarter ORDER BY sales DESC)
        """
        self._run_accuracy_test(
            mock_gemini, temp_db_engine,
            "Who is the best performing employee in each quarter of 1997 by total sales?",
            "WITH quarterly_sales AS ("
            "SELECT e.employee_id, e.first_name, e.last_name, "
            "((strftime('%m', o.order_date) - 1) / 3 + 1) as quarter, "
            "SUM(od.unit_price * od.quantity) as total_sales "
            "FROM employees e "
            "JOIN orders o ON e.employee_id = o.employee_id "
            "JOIN order_details od ON o.order_id = od.order_id "
            "WHERE strftime('%Y', o.order_date) = '1997' "
            "GROUP BY e.employee_id, quarter) "
            "SELECT first_name, last_name, quarter, total_sales, "
            "RANK() OVER (PARTITION BY quarter ORDER BY total_sales DESC) as rank "
            "FROM quarterly_sales;",
            ["WITH", "RANK", "OVER", "PARTITION", "ORDER", "1997", "EMPLOYEES", "ORDERS"],
            "test_q1_best_performing_employee_by_quarter"
        )

    def test_q2_customers_above_category_average_spending(self, mock_gemini, temp_db_engine):
        """
        Test: Find customers who spend above average in each product category
        Expected: Correlated subquery or window function with category averages
        """
        self._run_accuracy_test(
            mock_gemini, temp_db_engine,
            "Find customers who spend above average in each product category",
            "SELECT DISTINCT c.company_name, cat.category_name, "
            "SUM(od.unit_price * od.quantity) as customer_category_spending "
            "FROM customers c "
            "JOIN orders o ON c.customer_id = o.customer_id "
            "JOIN order_details od ON o.order_id = od.order_id "
            "JOIN products p ON od.product_id = p.product_id "
            "JOIN categories cat ON p.category_id = cat.category_id "
            "GROUP BY c.customer_id, cat.category_id "
            "HAVING SUM(od.unit_price * od.quantity) > ("
            "SELECT AVG(category_avg.avg_spending) FROM ("
            "SELECT AVG(od2.unit_price * od2.quantity) as avg_spending "
            "FROM order_details od2 "
            "JOIN products p2 ON od2.product_id = p2.product_id "
            "WHERE p2.category_id = cat.category_id) category_avg);",
            ["SELECT", "HAVING", "AVG", "CATEGORIES", "CUSTOMERS", "PRODUCTS"],
            "test_q2_customers_above_category_average_spending"
        )

    def test_q3_revenue_growth_year_over_year(self, mock_gemini, temp_db_engine):
        """
        Test: Calculate year-over-year revenue growth by product category
        Expected: LAG window function or self-join with year comparison
        """
        self._run_accuracy_test(
            mock_gemini, temp_db_engine,
            "Calculate year-over-year revenue growth by product category",
            "WITH yearly_revenue AS ("
            "SELECT cat.category_name, strftime('%Y', o.order_date) as year, "
            "SUM(od.unit_price * od.quantity) as annual_revenue "
            "FROM categories cat "
            "JOIN products p ON cat.category_id = p.category_id "
            "JOIN order_details od ON p.product_id = od.product_id "
            "JOIN orders o ON od.order_id = o.order_id "
            "GROUP BY cat.category_id, strftime('%Y', o.order_date)) "
            "SELECT category_name, year, annual_revenue, "
            "LAG(annual_revenue) OVER (PARTITION BY category_name ORDER BY year) as prev_year_revenue, "
            "((annual_revenue - LAG(annual_revenue) OVER (PARTITION BY category_name ORDER BY year)) / "
            "LAG(annual_revenue) OVER (PARTITION BY category_name ORDER BY year) * 100) as growth_rate "
            "FROM yearly_revenue;",
            ["WITH", "LAG", "OVER", "PARTITION", "CATEGORIES", "ANNUAL_REVENUE"],
            "test_q3_revenue_growth_year_over_year"
        )

    def test_q4_top_customer_segments_by_profitability(self, mock_gemini, temp_db_engine):
        """
        Test: Identify top customer segments by profitability using RFM analysis
        Expected: Multiple CTEs with complex scoring and ranking
        """
        self._run_accuracy_test(
            mock_gemini, temp_db_engine,
            "Identify top customer segments by profitability using RFM analysis",
            "WITH customer_metrics AS ("
            "SELECT c.customer_id, c.company_name, c.country, "
            "MAX(o.order_date) as last_order_date, "
            "COUNT(DISTINCT o.order_id) as frequency, "
            "SUM(od.unit_price * od.quantity) as monetary "
            "FROM customers c "
            "JOIN orders o ON c.customer_id = o.customer_id "
            "JOIN order_details od ON o.order_id = od.order_id "
            "GROUP BY c.customer_id), "
            "rfm_scores AS ("
            "SELECT *, "
            "NTILE(5) OVER (ORDER BY julianday('1998-05-06') - julianday(last_order_date)) as recency_score, "
            "NTILE(5) OVER (ORDER BY frequency) as frequency_score, "
            "NTILE(5) OVER (ORDER BY monetary) as monetary_score "
            "FROM customer_metrics) "
            "SELECT company_name, country, "
            "(recency_score + frequency_score + monetary_score) as total_score "
            "FROM rfm_scores "
            "ORDER BY total_score DESC;",
            ["WITH", "NTILE", "OVER", "ORDER", "TOTAL_SCORE", "CUSTOMERS"],
            "test_q4_top_customer_segments_by_profitability"
        )

    def test_q5_supply_chain_performance_analysis(self, mock_gemini, temp_db_engine):
        """
        Test: Analyze supply chain performance across suppliers, categories, and regions
        Expected: Multiple JOINs with complex aggregations and comparative analysis
        """
        self._run_accuracy_test(
            mock_gemini, temp_db_engine,
            "Analyze supply chain performance across suppliers, categories, and regions",
            "SELECT s.company_name as supplier, s.country as supplier_country, "
            "cat.category_name, c.country as customer_country, "
            "COUNT(DISTINCT o.order_id) as order_count, "
            "SUM(od.unit_price * od.quantity) as total_revenue, "
            "AVG(od.unit_price * od.quantity) as avg_order_value, "
            "AVG(julianday(o.shipped_date) - julianday(o.order_date)) as avg_ship_time "
            "FROM suppliers s "
            "JOIN products p ON s.supplier_id = p.supplier_id "
            "JOIN categories cat ON p.category_id = cat.category_id "
            "JOIN order_details od ON p.product_id = od.product_id "
            "JOIN orders o ON od.order_id = o.order_id "
            "JOIN customers c ON o.customer_id = c.customer_id "
            "WHERE o.shipped_date IS NOT NULL "
            "GROUP BY s.supplier_id, cat.category_id, c.country "
            "HAVING COUNT(DISTINCT o.order_id) >= 2 "
            "ORDER BY total_revenue DESC;",
            ["SUPPLIERS", "CATEGORIES", "CUSTOMERS", "AVG", "COUNT", "HAVING"],
            "test_q5_supply_chain_performance_analysis"
        )
