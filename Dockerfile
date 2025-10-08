# Multi-stage Dockerfile for Text2SQL Analytics System
# Optimized for production with debugging capabilities

# Stage 1: Base Python environment
FROM python:3.12-slim as base

# Set environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Create app user for security
RUN groupadd -r appuser && useradd -r -g appuser appuser

# Set work directory
WORKDIR /app

# Stage 2: Dependencies
FROM base as dependencies

# Copy requirements first for better caching
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Stage 3: Development (for debugging)
FROM dependencies as development

# Install development tools
RUN pip install --no-cache-dir \
    ipdb \
    debugpy \
    pytest \
    pytest-cov

# Copy source code
COPY . .

# Create necessary directories
RUN mkdir -p /app/data /app/logs /app/htmlcov

# Set permissions
RUN chown -R appuser:appuser /app

# Switch to app user
USER appuser

# Expose ports for debugging and services
EXPOSE 8000 8501 5678

# Default command for development
CMD ["python", "-m", "debugpy", "--listen", "0.0.0.0:5678", "--wait-for-client", "-m", "src.api_server"]

# Stage 4: Production
FROM dependencies as production

# Copy source code
COPY . .

# Create necessary directories
RUN mkdir -p /app/data /app/logs /app/htmlcov

# Set permissions
RUN chown -R appuser:appuser /app

# Switch to app user
USER appuser

# Expose ports
EXPOSE 8000 8501

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/api/v1/health || exit 1

# Default command for production
CMD ["python", "-m", "src.api_server"]

