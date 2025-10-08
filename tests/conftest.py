#!/usr/bin/env python3
"""
Test configuration and fixtures for the Text2SQL Analytics System.

This module provides pytest fixtures for:
- Mock Gemini API responses
- Temporary SQLite database for testing
- Test data and utilities
- Database connection mocking

Key Features:
- Mock Gemini API with configurable responses
- In-memory SQLite database for isolated testing
- Reusable test data and utilities
- Comprehensive fixture setup and teardown

Author: Text2SQL Development Team
Version: 1.0.0
"""

import pytest
import sqlite3
from unittest.mock import Mock, patch
from typing import List
import pandas as pd
from sqlalchemy import create_engine, text

# Add src to path for imports
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))


@pytest.fixture
def mock_gemini():
    """
    Mock Gemini API response fixture.

    Provides a mock Gemini model that returns configurable SQL responses
    for testing the Text2SQL engine without making actual API calls.

    Yields:
        Mock: Mocked Gemini model with configurable response.
    """
    mock_model = Mock()
    mock_response = Mock()

    # Default SQL response
    mock_response.text = "SELECT COUNT(*) FROM customers;"
    mock_model.generate_content.return_value = mock_response

    with patch("google.generativeai.GenerativeModel", return_value=mock_model):
        yield mock_model


@pytest.fixture
def mock_gemini_with_custom_response():
    """
    Mock Gemini API with custom response fixture.

    Allows tests to specify custom SQL responses for different scenarios.

    Yields:
        tuple: (mock_model, response_setter) for configuring responses.
    """
    mock_model = Mock()
    mock_response = Mock()

    def set_response(sql_text: str):
        """Set the SQL response for the mock."""
        mock_response.text = sql_text
        mock_model.generate_content.return_value = mock_response

    # Default response
    set_response("SELECT COUNT(*) FROM customers;")

    with patch("google.generativeai.GenerativeModel", return_value=mock_model):
        yield mock_model, set_response


@pytest.fixture
def temp_db():
    """
    Temporary SQLite database fixture.

    Creates an in-memory SQLite database with Northwind schema
    for isolated testing without affecting the main database.

    Yields:
        sqlite3.Connection: Connection to temporary database.
    """
    # Create in-memory SQLite database
    conn = sqlite3.connect(":memory:")
    cursor = conn.cursor()

    # Create basic Northwind tables for testing
    cursor.execute(
        """
        CREATE TABLE customers (
            customer_id TEXT PRIMARY KEY,
            company_name TEXT NOT NULL,
            contact_name TEXT,
            contact_title TEXT,
            address TEXT,
            city TEXT,
            region TEXT,
            postal_code TEXT,
            country TEXT,
            phone TEXT,
            fax TEXT
        )
    """
    )

    cursor.execute(
        """
        CREATE TABLE categories (
            category_id INTEGER PRIMARY KEY,
            category_name TEXT NOT NULL,
            description TEXT,
            picture BLOB
        )
    """
    )

    cursor.execute(
        """
        CREATE TABLE products (
            product_id INTEGER PRIMARY KEY,
            product_name TEXT NOT NULL,
            supplier_id INTEGER,
            category_id INTEGER,
            quantity_per_unit TEXT,
            unit_price REAL,
            units_in_stock INTEGER,
            units_on_order INTEGER,
            reorder_level INTEGER,
            discontinued INTEGER,
            FOREIGN KEY (category_id) REFERENCES categories(category_id)
        )
    """
    )

    cursor.execute(
        """
        CREATE TABLE orders (
            order_id INTEGER PRIMARY KEY,
            customer_id TEXT,
            employee_id INTEGER,
            order_date TEXT,
            required_date TEXT,
            shipped_date TEXT,
            ship_via INTEGER,
            freight REAL,
            ship_name TEXT,
            ship_address TEXT,
            ship_city TEXT,
            ship_region TEXT,
            ship_postal_code TEXT,
            ship_country TEXT,
            FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
        )
    """
    )

    cursor.execute(
        """
        CREATE TABLE order_details (
            order_id INTEGER,
            product_id INTEGER,
            unit_price REAL,
            quantity INTEGER,
            discount REAL,
            PRIMARY KEY (order_id, product_id),
            FOREIGN KEY (order_id) REFERENCES orders(order_id),
            FOREIGN KEY (product_id) REFERENCES products(product_id)
        )
    """
    )

    # Insert test data
    cursor.execute(
        """
        INSERT INTO customers (customer_id, company_name, contact_name, city, country)
        VALUES 
            ('ALFKI', 'Alfreds Futterkiste', 'Maria Anders', 'Berlin', 'Germany'),
            ('ANATR', 'Ana Trujillo Emparedados', 'Ana Trujillo', 'México D.F.', 'Mexico'),
            ('ANTON', 'Antonio Moreno Taquería', 'Antonio Moreno', 'México D.F.', 'Mexico')
    """
    )

    cursor.execute(
        """
        INSERT INTO categories (category_id, category_name, description)
        VALUES 
            (1, 'Beverages', 'Soft drinks, coffees, teas, beers, and ales'),
            (2, 'Condiments', 'Sweet and savory sauces, relishes, spreads, and seasonings'),
            (3, 'Confections', 'Desserts, candies, and sweet breads')
    """
    )

    cursor.execute(
        """
        INSERT INTO products (product_id, product_name, category_id, unit_price, discontinued)
        VALUES 
            (1, 'Chai', 1, 18.0, 1),
            (2, 'Chang', 1, 19.0, 1),
            (3, 'Aniseed Syrup', 2, 10.0, 0),
            (4, 'Chef Anton''s Cajun Seasoning', 2, 22.0, 0)
    """
    )

    cursor.execute(
        """
        INSERT INTO orders (order_id, customer_id, order_date, freight)
        VALUES 
            (10248, 'ALFKI', '1996-07-04', 32.38),
            (10249, 'ANATR', '1996-07-05', 11.61),
            (10250, 'ANTON', '1996-07-08', 65.83)
    """
    )

    cursor.execute(
        """
        INSERT INTO order_details (order_id, product_id, unit_price, quantity, discount)
        VALUES 
            (10248, 1, 18.0, 12, 0.0),
            (10248, 2, 19.0, 10, 0.0),
            (10249, 3, 10.0, 5, 0.0),
            (10250, 4, 22.0, 9, 0.0)
    """
    )

    conn.commit()

    yield conn

    # Cleanup
    conn.close()


@pytest.fixture
def temp_db_engine():
    """
    Temporary SQLite database with SQLAlchemy engine fixture.

    Creates an in-memory SQLite database with SQLAlchemy engine
    for testing database operations with ORM.

    Yields:
        sqlalchemy.Engine: SQLAlchemy engine for temporary database.
    """
    # Create in-memory SQLite database with SQLAlchemy
    engine = create_engine("sqlite:///:memory:", echo=False)

    # Create tables using SQLAlchemy
    with engine.connect() as conn:
        conn.execute(
            text(
                """
            CREATE TABLE customers (
                customer_id TEXT PRIMARY KEY,
                company_name TEXT NOT NULL,
                contact_name TEXT,
                city TEXT,
                country TEXT
            )
        """
            )
        )

        conn.execute(
            text(
                """
            CREATE TABLE categories (
                category_id INTEGER PRIMARY KEY,
                category_name TEXT NOT NULL,
                description TEXT
            )
        """
            )
        )

        conn.execute(
            text(
                """
            CREATE TABLE products (
                product_id INTEGER PRIMARY KEY,
                product_name TEXT NOT NULL,
                category_id INTEGER,
                unit_price REAL,
                discontinued INTEGER,
                FOREIGN KEY (category_id) REFERENCES categories(category_id)
            )
        """
            )
        )

        # Insert test data
        conn.execute(
            text(
                """
            INSERT INTO customers (customer_id, company_name, contact_name, city, country)
            VALUES 
                ('ALFKI', 'Alfreds Futterkiste', 'Maria Anders', 'Berlin', 'Germany'),
                ('ANATR', 'Ana Trujillo Emparedados', 'Ana Trujillo', 'México D.F.', 'Mexico'),
                ('ANTON', 'Antonio Moreno Taquería', 'Antonio Moreno', 'México D.F.', 'Mexico')
        """
            )
        )

        conn.execute(
            text(
                """
            INSERT INTO categories (category_id, category_name, description)
            VALUES 
                (1, 'Beverages', 'Soft drinks, coffees, teas, beers, and ales'),
                (2, 'Condiments', 'Sweet and savory sauces, relishes, spreads, and seasonings'),
                (3, 'Confections', 'Desserts, candies, and sweet breads')
        """
            )
        )

        conn.execute(
            text(
                """
            INSERT INTO products (product_id, product_name, category_id, unit_price, discontinued)
            VALUES 
                (1, 'Chai', 1, 18.0, 1),
                (2, 'Chang', 1, 19.0, 1),
                (3, 'Aniseed Syrup', 2, 10.0, 0),
                (4, 'Chef Anton''s Cajun Seasoning', 2, 22.0, 0)
        """
            )
        )

        conn.commit()

    yield engine

    # Cleanup
    engine.dispose()


@pytest.fixture
def sample_sql_content():
    """
    Sample SQL content fixture for testing schema parsing.

    Provides a sample SQL file content that mimics the Northwind schema
    for testing the data loader functionality.

    Returns:
        str: Sample SQL content with CREATE TABLE statements.
    """
    return """
-- Sample Northwind Database Schema
SET statement_timeout = 0;
SET lock_timeout = 0;

-- Drop tables
DROP TABLE IF EXISTS order_details;
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS products;
DROP TABLE IF EXISTS categories;
DROP TABLE IF EXISTS customers;

-- Create tables
CREATE TABLE customers (
    customer_id character varying(5) NOT NULL,
    company_name character varying(40) NOT NULL,
    contact_name character varying(30),
    contact_title character varying(30),
    address character varying(60),
    city character varying(15),
    region character varying(15),
    postal_code character varying(10),
    country character varying(15),
    phone character varying(24),
    fax character varying(24)
);

CREATE TABLE categories (
    category_id smallint NOT NULL,
    category_name character varying(15) NOT NULL,
    description text,
    picture bytea
);

CREATE TABLE products (
    product_id smallint NOT NULL,
    product_name character varying(40) NOT NULL,
    supplier_id smallint,
    category_id smallint,
    quantity_per_unit character varying(20),
    unit_price real,
    units_in_stock smallint,
    units_on_order smallint,
    reorder_level smallint,
    discontinued integer NOT NULL
);

CREATE TABLE orders (
    order_id smallint NOT NULL,
    customer_id character varying(5),
    employee_id smallint,
    order_date date,
    required_date date,
    shipped_date date,
    ship_via smallint,
    freight real,
    ship_name character varying(40),
    ship_address character varying(60),
    ship_city character varying(15),
    ship_region character varying(15),
    ship_postal_code character varying(10),
    ship_country character varying(15)
);

CREATE TABLE order_details (
    order_id smallint NOT NULL,
    product_id smallint NOT NULL,
    unit_price real NOT NULL,
    quantity smallint NOT NULL,
    discount real NOT NULL
);

-- Add primary key constraints
ALTER TABLE ONLY customers ADD CONSTRAINT pk_customers PRIMARY KEY (customer_id);
ALTER TABLE ONLY categories ADD CONSTRAINT pk_categories PRIMARY KEY (category_id);
ALTER TABLE ONLY products ADD CONSTRAINT pk_products PRIMARY KEY (product_id);
ALTER TABLE ONLY orders ADD CONSTRAINT pk_orders PRIMARY KEY (order_id);
ALTER TABLE ONLY order_details ADD CONSTRAINT pk_order_details PRIMARY KEY (order_id, product_id);

-- Add foreign key constraints
ALTER TABLE ONLY products ADD CONSTRAINT fk_products_categories FOREIGN KEY (category_id) REFERENCES categories(category_id);
ALTER TABLE ONLY orders ADD CONSTRAINT fk_orders_customers FOREIGN KEY (customer_id) REFERENCES customers(customer_id);
ALTER TABLE ONLY order_details ADD CONSTRAINT fk_order_details_orders FOREIGN KEY (order_id) REFERENCES orders(order_id);
ALTER TABLE ONLY order_details ADD CONSTRAINT fk_order_details_products FOREIGN KEY (product_id) REFERENCES products(product_id);

-- Create indexes
CREATE INDEX idx_products_category ON products(category_id);
CREATE INDEX idx_orders_customer ON orders(customer_id);
CREATE INDEX idx_order_details_order ON order_details(order_id);
CREATE INDEX idx_order_details_product ON order_details(product_id);
"""


@pytest.fixture
def mock_config():
    """
    Mock configuration fixture for testing.

    Provides a mock configuration object with test values
    to avoid dependency on actual environment variables.

    Returns:
        Mock: Mocked configuration object.
    """
    config = Mock()
    config.gemini_api_key = "test_api_key"
    config.db_url = "sqlite:///:memory:"
    config.query_timeout = 5
    config.max_rows = 1000
    config.log_level = "INFO"
    return config


@pytest.fixture
def test_questions():
    """
    Test questions fixture for Text2SQL testing.

    Provides a list of sample natural language questions
    for testing the Text2SQL engine functionality.

    Returns:
        List[str]: List of test questions.
    """
    return [
        "How many customers are there?",
        "What are the top 3 product categories?",
        "Which customer has the most orders?",
        "What is the average order value?",
        "List all discontinued products",
        "How many orders were placed in 1997?",
        "Which products have never been ordered?",
        "What is the total sales by category?",
    ]


@pytest.fixture
def expected_sql_responses():
    """
    Expected SQL responses fixture for testing.

    Provides expected SQL responses for test questions
    to validate Text2SQL generation accuracy.

    Returns:
        Dict[str, str]: Dictionary mapping questions to expected SQL.
    """
    return {
        "How many customers are there?": "SELECT COUNT(*) FROM customers;",
        "What are the top 3 product categories?": "SELECT category_name FROM categories LIMIT 3;",
        "Which customer has the most orders?": "SELECT c.company_name, COUNT(o.order_id) FROM customers c JOIN orders o ON c.customer_id = o.customer_id GROUP BY c.customer_id, c.company_name ORDER BY COUNT(o.order_id) DESC LIMIT 1;",
        "What is the average order value?": "SELECT AVG(unit_price * quantity * (1 - discount)) FROM order_details;",
        "List all discontinued products": "SELECT product_name FROM products WHERE discontinued = 1;",
    }


# Test utilities
def assert_sql_contains(sql: str, expected_elements: List[str]) -> None:
    """
    Assert that SQL contains expected elements.

    Args:
        sql: SQL query to check.
        expected_elements: List of elements that should be present.
    """
    sql_upper = sql.upper()
    for element in expected_elements:
        assert element.upper() in sql_upper, f"Expected '{element}' in SQL: {sql}"


def assert_sql_not_contains(sql: str, forbidden_elements: List[str]) -> None:
    """
    Assert that SQL does not contain forbidden elements.

    Args:
        sql: SQL query to check.
        forbidden_elements: List of elements that should not be present.
    """
    sql_upper = sql.upper()
    for element in forbidden_elements:
        assert (
            element.upper() not in sql_upper
        ), f"Forbidden '{element}' found in SQL: {sql}"


def create_test_dataframe(rows: int = 5) -> pd.DataFrame:
    """
    Create a test DataFrame for testing utilities.

    Args:
        rows: Number of rows to create.

    Returns:
        pd.DataFrame: Test DataFrame.
    """
    data = {
        "id": list(range(1, rows + 1)),
        "name": [f"Test Item {i}" for i in range(1, rows + 1)],
        "value": [i * 10.5 for i in range(1, rows + 1)],
        "active": [True if i % 2 == 0 else False for i in range(1, rows + 1)],
    }
    return pd.DataFrame(data)
