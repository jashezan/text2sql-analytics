#!/usr/bin/env python3
"""
Accuracy Test Package for Text2SQL Analytics System.

This package contains accuracy tests for evaluating the Text2SQL engine
across different query complexity levels:

- Simple Queries: Single table operations, basic filtering
- Intermediate Queries: Multi-table JOINs, aggregations, GROUP BY
- Complex Queries: Advanced analytics, window functions, subqueries

Test Categories:
- Execution Accuracy (20%): Does the query execute without errors?
- Result Match (40%): Do the results match expected output?
- Query Quality (40%): Does the SQL demonstrate good practices?

Accuracy tests account for 40% of the testing grade (25% coverage + 25% accuracy).

Author: Text2SQL Development Team
Version: 1.0.0
"""

__version__ = "1.0.0"
__author__ = "Text2SQL Development Team"

# Test category metadata
TEST_CATEGORIES = {
    "simple": {
        "count": 5,
        "description": "Single table SELECT, WHERE clauses",
        "examples": [
            "How many products are currently not discontinued?",
            "List all customers from Germany",
            "What is the unit price of the most expensive product?"
        ]
    },
    "intermediate": {
        "count": 10,
        "description": "JOINs (2-3 tables), GROUP BY, aggregations",
        "examples": [
            "What is the total revenue per product category?",
            "Which employee has processed the most orders?",
            "Show monthly sales trends for 1997"
        ]
    },
    "complex": {
        "count": 5,
        "description": "Multi-level JOINs (4+ tables), subqueries",
        "examples": [
            "What is the average order value by customer, sorted by their total lifetime value?",
            "Which products have above-average profit margins and are frequently ordered together?",
            "Show the year-over-year sales growth for each product category"
        ]
    }
}

# Accuracy scoring weights
ACCURACY_WEIGHTS = {
    "execution_success": 0.20,
    "result_match": 0.40,
    "query_quality": 0.40
}

# Query quality metrics
QUALITY_METRICS = {
    "uses_proper_joins": "No cartesian products",
    "has_necessary_where": "Proper filtering",
    "correct_group_by": "Appropriate grouping",
    "efficient_indexing": "Uses indexes effectively",
    "execution_time": "< 1 second for simple, < 5 seconds for complex"
}