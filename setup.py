#!/usr/bin/env python3
"""
Text2SQL Analytics System Setup Configuration.

This module provides the setuptools configuration for the Text2SQL Analytics System,
a comprehensive solution for translating natural language questions to SQL queries
using Google Gemini API and executing them securely on a normalized PostgreSQL database.

The system includes:
- Natural language to SQL translation using Google Gemini API
- Secure query validation and execution on PostgreSQL
- Comprehensive testing suite with accuracy evaluation
- Data normalization and schema enhancement capabilities
- Security features including read-only database access and query sanitization

Author: Text2SQL Development Team
Version: 1.0.0
License: MIT
"""

import os
from pathlib import Path
from setuptools import setup, find_packages

# Read the README file for long description
def read_readme() -> str:
    """Read the README.md file for the long description.
    
    Returns:
        str: The contents of the README.md file, or a default description if not found.
    """
    readme_path = Path(__file__).parent / "README.md"
    if readme_path.exists():
        return readme_path.read_text(encoding="utf-8")
    return "Text2SQL Analytics System - Natural language to SQL translation using AI"

# Read requirements from requirements.txt
def read_requirements() -> list[str]:
    """Read the requirements.txt file and return a list of dependencies.
    
    Returns:
        list[str]: List of package dependencies with version constraints.
    """
    requirements_path = Path(__file__).parent / "requirements.txt"
    if requirements_path.exists():
        with open(requirements_path, 'r', encoding='utf-8') as f:
            return [
                line.strip() 
                for line in f 
                if line.strip() and not line.startswith('#')
            ]
    return []

# Get version from environment or use default
def get_version() -> str:
    """Get the package version from environment variable or use default.
    
    Returns:
        str: The package version.
    """
    return os.getenv("PACKAGE_VERSION", "1.0.0")

setup(
    name="text2sql-analytics",
    version=get_version(),
    author="Text2SQL Development Team",
    author_email="dev@text2sql.com",
    description="Natural language to SQL translation system using Google Gemini API",
    long_description=read_readme(),
    long_description_content_type="text/markdown",
    url="https://github.com/your-org/text2sql-analytics",
    project_urls={
        "Bug Reports": "https://github.com/your-org/text2sql-analytics/issues",
        "Source": "https://github.com/your-org/text2sql-analytics",
        "Documentation": "https://github.com/your-org/text2sql-analytics/blob/main/README.md",
    },
    packages=find_packages(where="src"),
    package_dir={"": "src"},
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: Developers",
        "Intended Audience :: Science/Research",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Topic :: Database",
        "Topic :: Scientific/Engineering :: Artificial Intelligence",
        "Topic :: Software Development :: Libraries :: Python Modules",
        "Topic :: Text Processing :: Linguistic",
    ],
    python_requires=">=3.10",
    install_requires=read_requirements(),
    extras_require={
        "dev": [
            "black>=23.0.0",
            "flake8>=6.0.0",
            "mypy>=1.0.0",
            "pre-commit>=3.0.0",
        ],
        "test": [
            "pytest>=7.0.0",
            "pytest-cov>=4.0.0",
            "pytest-mock>=3.10.0",
        ],
        "api": [
            "fastapi>=0.100.0",
            "uvicorn>=0.20.0",
        ],
        "dashboard": [
            "streamlit>=1.25.0",
        ],
        "cache": [
            "redis>=4.5.0",
        ],
    },
    entry_points={
        "console_scripts": [
            "text2sql-setup=scripts.setup_database:main",
            "text2sql-eval=scripts.run_evaluation:main",
        ],
    },
    include_package_data=True,
    package_data={
        "": ["*.sql", "*.md", "*.txt", "*.yml", "*.yaml"],
    },
    zip_safe=False,
    keywords=[
        "sql", "natural-language", "ai", "gemini", "postgresql", 
        "analytics", "database", "nlp", "text-to-sql"
    ],
    license="MIT",
    platforms=["any"],
)