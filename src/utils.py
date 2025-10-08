#!/usr/bin/env python3
"""
Utilities module for the Text2SQL Analytics System.

This module provides utility functions for:
- DataFrame to JSON conversion
- Query execution plan analysis
- Performance monitoring and quality assessment

Key Features:
- Efficient DataFrame to JSON conversion
- PostgreSQL EXPLAIN ANALYZE integration
- Query performance analysis
- Index usage detection for quality assessment

Author: Text2SQL Development Team
Version: 1.0.0
"""

import pandas as pd
from typing import Dict, Any, List, Optional, Union
from sqlalchemy.engine import Engine
from sqlalchemy import text

from config import get_logger


class UtilsError(Exception):
    """Custom exception for utilities errors."""

    pass


def df_to_json(df: pd.DataFrame) -> List[Dict[str, Any]]:
    """
    Convert a pandas DataFrame to a list of dictionaries (JSON format).

    This function efficiently converts DataFrame rows to a JSON-serializable
    format suitable for API responses and data exchange.

    Args:
        df: pandas DataFrame to convert.

    Returns:
        List[Dict[str, Any]]: List of dictionaries where each dictionary
            represents a row with column names as keys.

    Raises:
        UtilsError: If conversion fails.
    """
    logger = get_logger()

    try:
        if df.empty:
            logger.debug("Converting empty DataFrame to JSON")
            return []

        # Convert DataFrame to list of dictionaries
        raw_result = df.to_dict("records")
        
        # Ensure proper typing by explicitly converting to List[Dict[str, Any]]
        result: List[Dict[str, Any]] = [
            {str(k): v for k, v in row.items()} for row in raw_result
        ]

        logger.debug(
            f"Successfully converted DataFrame with {len(result)} rows to JSON"
        )
        return result

    except Exception as e:
        logger.error(f"Failed to convert DataFrame to JSON: {e}")
        raise UtilsError(f"DataFrame to JSON conversion failed: {e}")


def get_explain(
    sql: str, db: Union[Engine, Any], timeout: int = 30
) -> Optional[pd.DataFrame]:
    """
    Get PostgreSQL execution plan for a SQL query using EXPLAIN ANALYZE.

    This function executes EXPLAIN ANALYZE on the provided SQL query to
    get detailed execution statistics including actual execution time,
    row counts, and access methods used.

    Args:
        sql: SQL query to analyze.
        db: Database engine or connection object.
        timeout: Query timeout in seconds (default: 30).

    Returns:
        Optional[pd.DataFrame]: DataFrame containing execution plan details,
            or None if analysis fails.

    Raises:
        UtilsError: If execution plan analysis fails.
    """
    logger = get_logger()

    try:
        # Construct EXPLAIN ANALYZE query
        explain_sql = f"EXPLAIN ANALYZE {sql}"

        logger.debug(f"Analyzing execution plan for query: {sql[:100]}...")

        # Execute EXPLAIN ANALYZE query
        if hasattr(db, "execute"):
            # SQLAlchemy Engine
            with db.connect() as conn:
                result = conn.execute(text(explain_sql))
                rows = result.fetchall()
                columns = list(result.keys())
                explain_df = pd.DataFrame(rows, columns=columns)
        else:
            # Direct pandas read_sql
            explain_df = pd.read_sql(explain_sql, db)

        logger.info(
            f"Successfully analyzed execution plan: {len(explain_df)} plan steps"
        )
        logger.debug(f"Execution plan:\n{explain_df.to_string()}")

        return explain_df

    except Exception as e:
        logger.error(f"Failed to get execution plan: {e}")
        return None


def analyze_query_quality(explain_df: pd.DataFrame) -> Dict[str, Any]:
    """
    Analyze query execution plan for quality indicators.

    This function examines the execution plan to determine query quality
    based on access methods, execution time, and other performance indicators.

    Args:
        explain_df: DataFrame containing EXPLAIN ANALYZE results.

    Returns:
        Dict[str, Any]: Quality analysis results including:
            - has_index_scan: Boolean indicating if Index Scan is used
            - has_seq_scan: Boolean indicating if Sequential Scan is used
            - execution_time: Estimated execution time in milliseconds
            - quality_score: Overall quality score (0-1)
            - recommendations: List of optimization recommendations
    """
    logger = get_logger()

    try:
        if explain_df.empty:
            logger.warning("Empty execution plan provided for quality analysis")
            return {
                "has_index_scan": False,
                "has_seq_scan": False,
                "execution_time": 0,
                "quality_score": 0.0,
                "recommendations": ["No execution plan available"],
            }

        # Convert to string for analysis
        plan_text = explain_df.to_string().lower()

        # Check for Index Scan usage (good)
        has_index_scan = "index scan" in plan_text or "index only scan" in plan_text

        # Check for Sequential Scan usage (potentially bad)
        has_seq_scan = "seq scan" in plan_text

        # Extract execution time (look for "actual time" patterns)
        execution_time = 0
        time_patterns = ["actual time=", "execution time:"]

        for pattern in time_patterns:
            if pattern in plan_text:
                # Simple extraction - could be enhanced with regex
                try:
                    # Find the pattern and extract numbers
                    start_idx = plan_text.find(pattern)
                    if start_idx != -1:
                        # Look for numbers after the pattern
                        remaining = plan_text[
                            start_idx + len(pattern) : start_idx + len(pattern) + 50
                        ]
                        import re

                        numbers = re.findall(r"\d+\.?\d*", remaining)
                        if numbers:
                            execution_time = float(numbers[0])
                            break
                except (ValueError, IndexError):
                    pass

        # Calculate quality score
        quality_score = 0.0
        recommendations = []

        if has_index_scan:
            quality_score += 0.4
        else:
            recommendations.append("Consider adding indexes for better performance")

        if not has_seq_scan:
            quality_score += 0.3
        else:
            recommendations.append("Sequential scan detected - consider indexing")

        # Time-based scoring (lower is better)
        if execution_time < 10:  # Less than 10ms
            quality_score += 0.3
        elif execution_time < 100:  # Less than 100ms
            quality_score += 0.2
        elif execution_time < 1000:  # Less than 1s
            quality_score += 0.1
        else:
            recommendations.append(
                "Query execution time is high - consider optimization"
            )

        # Ensure quality score is between 0 and 1
        quality_score = min(1.0, max(0.0, quality_score))

        if not recommendations:
            recommendations.append("Query performance looks good")

        result = {
            "has_index_scan": has_index_scan,
            "has_seq_scan": has_seq_scan,
            "execution_time": execution_time,
            "quality_score": quality_score,
            "recommendations": recommendations,
        }

        logger.info(
            f"Query quality analysis completed: score={quality_score:.2f}, "
            f"index_scan={has_index_scan}, seq_scan={has_seq_scan}"
        )

        return result

    except Exception as e:
        logger.error(f"Failed to analyze query quality: {e}")
        return {
            "has_index_scan": False,
            "has_seq_scan": False,
            "execution_time": 0,
            "quality_score": 0.0,
            "recommendations": [f"Quality analysis failed: {e}"],
        }


def format_query_results(data: List[Dict[str, Any]], max_rows: int = 10) -> str:
    """
    Format query results for display or logging.

    Args:
        data: List of dictionaries representing query results.
        max_rows: Maximum number of rows to display (default: 10).

    Returns:
        str: Formatted string representation of the results.
    """
    logger = get_logger()

    try:
        if not data:
            return "No results returned"

        # Limit rows for display
        display_data = data[:max_rows]

        # Convert to DataFrame for nice formatting
        df = pd.DataFrame(display_data)

        # Format the output
        result = f"Query Results ({len(data)} total rows):\n"
        result += df.to_string(index=False)

        if len(data) > max_rows:
            result += f"\n... and {len(data) - max_rows} more rows"

        logger.debug(f"Formatted {len(data)} query results for display")
        return result

    except Exception as e:
        logger.error(f"Failed to format query results: {e}")
        return f"Error formatting results: {e}"


def test_utils() -> None:
    """
    Test the utilities functions with sample data.

    This function demonstrates the usage of utility functions
    with sample data and execution plans.
    """
    logger = get_logger()
    logger.info("Testing utilities functions...")

    try:
        # Test df_to_json with sample data
        sample_data = {
            "customer_id": ["ALFKI", "ANATR", "ANTON"],
            "company_name": [
                "Alfreds Futterkiste",
                "Ana Trujillo Emparedados",
                "Antonio Moreno Taquería",
            ],
            "contact_name": ["Maria Anders", "Ana Trujillo", "Antonio Moreno"],
        }

        df = pd.DataFrame(sample_data)
        json_result = df_to_json(df)

        logger.info(f"✅ df_to_json test: {len(json_result)} records converted")
        logger.debug(f"Sample JSON: {json_result[0]}")

        # Test format_query_results
        formatted = format_query_results(json_result, max_rows=2)
        logger.info("✅ format_query_results test completed")
        logger.debug(f"Formatted results:\n{formatted}")

        # Test analyze_query_quality with mock execution plan
        mock_plan_data = {
            "QUERY PLAN": [
                "Index Scan using idx_orders_customer on orders  (cost=0.29..8.30 rows=1 width=4) (actual time=0.123..0.125 rows=1 loops=1)",
                "  Index Cond: (customer_id = 'ALFKI'::bpchar)",
                "Planning Time: 0.234 ms",
                "Execution Time: 0.456 ms",
            ]
        }

        mock_explain_df = pd.DataFrame(mock_plan_data)
        quality_result = analyze_query_quality(mock_explain_df)

        logger.info(
            f"✅ analyze_query_quality test: score={quality_result['quality_score']:.2f}"
        )
        logger.info(f"   Index Scan: {quality_result['has_index_scan']}")
        logger.info(f"   Seq Scan: {quality_result['has_seq_scan']}")
        logger.info(f"   Recommendations: {quality_result['recommendations']}")

        logger.info("Utilities test completed successfully")

    except Exception as e:
        logger.error(f"Utilities test failed: {e}")


def main() -> None:
    """
    Main function to demonstrate utilities usage.

    This function shows how to use the utility functions
    for DataFrame conversion and query analysis.
    """
    logger = get_logger()
    logger.info("Testing utilities module...")

    try:
        # Test all utility functions
        test_utils()

        logger.info("Utilities module test completed successfully")

    except Exception as e:
        logger.error(f"Utilities module test failed: {e}")


if __name__ == "__main__":
    main()
