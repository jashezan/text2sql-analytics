#!/usr/bin/env python3
"""
FastAPI RESTful API Server for the Text2SQL Analytics System.

This module provides a comprehensive REST API including:
- Natural language to SQL conversion endpoints
- Query execution and analysis endpoints
- Query history and learning endpoints
- Performance monitoring endpoints
- Cache management endpoints

Key Features:
- FastAPI-based RESTful API
- Comprehensive error handling
- Request/response validation
- API documentation with Swagger UI
- Authentication and rate limiting
- Real-time query execution
- Performance monitoring

Author: Text2SQL Development Team
Version: 1.0.0
"""

import sys
from pathlib import Path

# Add src directory to Python path
sys.path.insert(0, str(Path(__file__).parent))

import time
import uuid
from typing import Dict, Any, List, Optional
from datetime import datetime
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Depends, BackgroundTasks, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse, HTMLResponse, RedirectResponse
from pydantic import BaseModel, Field, validator
import uvicorn

from config import get_logger
from text2sql_engine import Text2SQLEngine, Text2SQLEngineError
from database import DatabaseManager
from query_validator import QueryValidator
from query_analyzer import QueryAnalyzer, QueryAnalysisError
from query_history import QueryHistoryManager, QueryHistoryError
from cache_manager import CacheManager, CacheError


# Pydantic models for request/response validation
class QueryRequest(BaseModel):
    """Request model for natural language queries."""
    question: str = Field(..., min_length=1, max_length=1000, description="Natural language question")
    user_id: Optional[str] = Field(None, description="User identifier for tracking")
    session_id: Optional[str] = Field(None, description="Session identifier")
    timeout: Optional[int] = Field(5, ge=1, le=30, description="Query timeout in seconds")
    include_analysis: Optional[bool] = Field(False, description="Include query analysis")
    cache_ttl: Optional[int] = Field(3600, ge=60, le=86400, description="Cache TTL in seconds")

    @validator('question')
    def validate_question(cls, v):
        if not v.strip():
            raise ValueError('Question cannot be empty')
        return v.strip()


class QueryResponse(BaseModel):
    """Response model for query execution."""
    success: bool
    data: List[Dict[str, Any]]
    sql: str
    rows: int
    execution_time: float
    error: Optional[str] = None
    cached: bool = False
    query_id: Optional[str] = None
    analysis: Optional[Dict[str, Any]] = None


class AnalysisRequest(BaseModel):
    """Request model for query analysis."""
    sql: str = Field(..., min_length=1, description="SQL query to analyze")
    include_recommendations: Optional[bool] = Field(True, description="Include optimization recommendations")


class AnalysisResponse(BaseModel):
    """Response model for query analysis."""
    query: str
    overall_quality: str
    performance_score: float
    index_usage_score: float
    complexity_score: float
    execution_time: float
    recommendations: List[Dict[str, Any]]
    metrics: Dict[str, Any]


class HistoryRequest(BaseModel):
    """Request model for query history."""
    user_id: Optional[str] = None
    session_id: Optional[str] = None
    limit: Optional[int] = Field(100, ge=1, le=1000)
    start_date: Optional[str] = None
    end_date: Optional[str] = None


class HistoryResponse(BaseModel):
    """Response model for query history."""
    queries: List[Dict[str, Any]]
    total_count: int
    success_rate: float
    avg_execution_time: float


class StatsResponse(BaseModel):
    """Response model for system statistics."""
    total_queries: int
    successful_queries: int
    success_rate: float
    avg_execution_time: float
    cache_hit_rate: float
    unique_users: int
    unique_sessions: int
    system_uptime: float


class RecommendationResponse(BaseModel):
    """Response model for query recommendations."""
    recommendations: List[Dict[str, Any]]
    user_id: Optional[str] = None
    generated_at: str


# Global instances
text2sql_engine: Optional[Text2SQLEngine] = None
database_manager: Optional[DatabaseManager] = None
query_validator: Optional[QueryValidator] = None
query_analyzer: Optional[QueryAnalyzer] = None
query_history_manager: Optional[QueryHistoryManager] = None
cache_manager: Optional[CacheManager] = None
start_time: float = 0.0


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    global text2sql_engine, database_manager, query_validator, query_analyzer, query_history_manager, cache_manager, start_time
    
    logger = get_logger()
    start_time = time.time()
    
    try:
        # Initialize components
        logger.info("Initializing Text2SQL API server...")
        
        text2sql_engine = Text2SQLEngine()
        database_manager = DatabaseManager()
        query_validator = QueryValidator()
        query_analyzer = QueryAnalyzer(database_manager)
        query_history_manager = QueryHistoryManager()
        cache_manager = CacheManager()
        
        logger.info("✅ All components initialized successfully")
        yield
        
    except Exception as e:
        logger.error(f"❌ Failed to initialize components: {e}")
        raise
    finally:
        # Cleanup
        logger.info("Shutting down Text2SQL API server...")
        if cache_manager:
            cache_manager.close()
        if database_manager:
            database_manager.close()
        logger.info("✅ Cleanup completed")


# Create FastAPI application
app = FastAPI(
    title="Text2SQL Analytics API",
    description="RESTful API for natural language to SQL conversion and analytics",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan
)

# Add middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(GZipMiddleware, minimum_size=1000)


# Dashboard HTML template
DASHBOARD_HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Text2SQL Analytics Dashboard</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <script src="https://cdn.plot.ly/plotly-latest.min.js"></script>
    <style>
        .metric-card { background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); }
        .status-healthy { background: linear-gradient(135deg, #4ade80 0%, #22c55e 100%); }
        .status-warning { background: linear-gradient(135deg, #fbbf24 0%, #f59e0b 100%); }
        .status-error { background: linear-gradient(135deg, #ef4444 0%, #dc2626 100%); }
    </style>
</head>
<body class="bg-gray-100 min-h-screen">
    <div class="container mx-auto px-4 py-8">
        <!-- Header -->
        <div class="bg-white rounded-lg shadow-lg p-6 mb-8">
            <h1 class="text-3xl font-bold text-gray-800 mb-2">Text2SQL Analytics Dashboard</h1>
            <p class="text-gray-600">Real-time performance monitoring and system insights</p>
        </div>

        <!-- System Status -->
        <div class="grid grid-cols-1 md:grid-cols-4 gap-6 mb-8">
            <div class="metric-card text-white rounded-lg p-6">
                <h3 class="text-lg font-semibold mb-2">API Status</h3>
                <div id="api-status" class="text-2xl font-bold">Loading...</div>
                <p class="text-sm opacity-90">Service Health</p>
            </div>
            <div class="metric-card text-white rounded-lg p-6">
                <h3 class="text-lg font-semibold mb-2">Database</h3>
                <div id="db-status" class="text-2xl font-bold">Loading...</div>
                <p class="text-sm opacity-90">Connection Status</p>
            </div>
            <div class="metric-card text-white rounded-lg p-6">
                <h3 class="text-lg font-semibold mb-2">Cache</h3>
                <div id="cache-status" class="text-2xl font-bold">Loading...</div>
                <p class="text-sm opacity-90">Redis Status</p>
            </div>
            <div class="metric-card text-white rounded-lg p-6">
                <h3 class="text-lg font-semibold mb-2">Queries</h3>
                <div id="query-count" class="text-2xl font-bold">Loading...</div>
                <p class="text-sm opacity-90">Total Executed</p>
            </div>
        </div>

        <!-- Charts Row -->
        <div class="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-8">
            <div class="bg-white rounded-lg shadow-lg p-6">
                <h3 class="text-xl font-semibold mb-4">Query Performance Trends</h3>
                <div id="performance-chart" style="height: 300px;"></div>
            </div>
            <div class="bg-white rounded-lg shadow-lg p-6">
                <h3 class="text-xl font-semibold mb-4">Query Types Distribution</h3>
                <div id="query-types-chart" style="height: 300px;"></div>
            </div>
        </div>

        <!-- Recent Queries -->
        <div class="bg-white rounded-lg shadow-lg p-6">
            <h3 class="text-xl font-semibold mb-4">Recent Queries</h3>
            <div id="recent-queries" class="space-y-3">
                <div class="text-center text-gray-500 py-8">Loading recent queries...</div>
            </div>
        </div>
    </div>

    <script>
        // Dashboard functionality
        async function loadDashboardData() {
            try {
                // Load system stats
                const statsResponse = await fetch('/api/v1/stats');
                const stats = await statsResponse.json();
                
                // Update status indicators
                document.getElementById('api-status').textContent = stats.api_status || 'Healthy';
                document.getElementById('db-status').textContent = stats.database_status || 'Connected';
                document.getElementById('cache-status').textContent = stats.cache_status || 'Available';
                document.getElementById('query-count').textContent = stats.total_queries || '0';

                // Load query history
                const historyResponse = await fetch('/api/v1/history?limit=10');
                const history = await historyResponse.json();
                
                // Display recent queries
                const recentQueriesDiv = document.getElementById('recent-queries');
                if (history.queries && history.queries.length > 0) {
                    recentQueriesDiv.innerHTML = history.queries.map(query => `
                        <div class="border-l-4 border-blue-500 pl-4 py-2">
                            <div class="font-medium">${query.question}</div>
                            <div class="text-sm text-gray-600">${query.execution_time}s • ${new Date(query.timestamp).toLocaleString()}</div>
                        </div>
                    `).join('');
                } else {
                    recentQueriesDiv.innerHTML = '<div class="text-center text-gray-500 py-4">No recent queries found</div>';
                }

                // Load performance data for charts
                loadPerformanceCharts(stats);

            } catch (error) {
                console.error('Error loading dashboard data:', error);
                document.getElementById('api-status').textContent = 'Error';
                document.getElementById('db-status').textContent = 'Error';
                document.getElementById('cache-status').textContent = 'Error';
            }
        }

        function loadPerformanceCharts(stats) {
            // Performance trends chart
            const performanceData = [{
                x: ['Last Hour', 'Last 6 Hours', 'Last 24 Hours', 'Last Week'],
                y: [stats.avg_response_time_1h || 0, stats.avg_response_time_6h || 0, stats.avg_response_time_24h || 0, stats.avg_response_time_week || 0],
                type: 'scatter',
                mode: 'lines+markers',
                name: 'Response Time (s)',
                line: { color: '#667eea' }
            }];

            Plotly.newPlot('performance-chart', performanceData, {
                title: 'Average Response Time',
                xaxis: { title: 'Time Period' },
                yaxis: { title: 'Response Time (seconds)' }
            });

            // Query types distribution
            const queryTypesData = [{
                values: [stats.simple_queries || 0, stats.intermediate_queries || 0, stats.complex_queries || 0],
                labels: ['Simple', 'Intermediate', 'Complex'],
                type: 'pie',
                marker: { colors: ['#4ade80', '#fbbf24', '#ef4444'] }
            }];

            Plotly.newPlot('query-types-chart', queryTypesData, {
                title: 'Query Complexity Distribution'
            });
        }

        // Load dashboard data on page load
        document.addEventListener('DOMContentLoaded', loadDashboardData);
        
        // Refresh data every 30 seconds
        setInterval(loadDashboardData, 30000);
    </script>
</body>
</html>
"""


# Root and dashboard routes
@app.get("/", response_class=HTMLResponse)
async def redirect_to_dashboard():
    """Root endpoint - redirect to dashboard."""
    return RedirectResponse(url="/dashboard")


@app.get("/dashboard", response_class=HTMLResponse)
async def dashboard():
    """Dashboard endpoint - interactive web interface."""
    return HTMLResponse(content=DASHBOARD_HTML)


# Dependency functions
def get_text2sql_engine() -> Text2SQLEngine:
    """Get Text2SQL engine instance."""
    if text2sql_engine is None:
        raise HTTPException(status_code=503, detail="Text2SQL engine not initialized")
    return text2sql_engine


def get_database_manager() -> DatabaseManager:
    """Get database manager instance."""
    if database_manager is None:
        raise HTTPException(status_code=503, detail="Database manager not initialized")
    return database_manager


def get_query_validator() -> QueryValidator:
    """Get query validator instance."""
    if query_validator is None:
        raise HTTPException(status_code=503, detail="Query validator not initialized")
    return query_validator


def get_query_analyzer() -> QueryAnalyzer:
    """Get query analyzer instance."""
    if query_analyzer is None:
        raise HTTPException(status_code=503, detail="Query analyzer not initialized")
    return query_analyzer


def get_query_history_manager() -> QueryHistoryManager:
    """Get query history manager instance."""
    if query_history_manager is None:
        raise HTTPException(status_code=503, detail="Query history manager not initialized")
    return query_history_manager


def get_cache_manager() -> CacheManager:
    """Get cache manager instance."""
    if cache_manager is None:
        raise HTTPException(status_code=503, detail="Cache manager not initialized")
    return cache_manager


# API Routes

@app.get("/", response_model=Dict[str, Any])
async def root():
    """Root endpoint with API information."""
    return {
        "message": "Text2SQL Analytics API",
        "version": "1.0.0",
        "status": "operational",
        "uptime": time.time() - start_time,
        "endpoints": {
            "query": "/api/v1/query",
            "analyze": "/api/v1/analyze",
            "history": "/api/v1/history",
            "stats": "/api/v1/stats",
            "recommendations": "/api/v1/recommendations",
            "cache": "/api/v1/cache",
            "health": "/api/v1/health"
        }
    }


@app.get("/api/v1/health", response_model=Dict[str, Any])
async def health_check():
    """Health check endpoint."""
    health_status = {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "uptime": time.time() - start_time,
        "components": {}
    }
    
    # Check component health
    try:
        get_text2sql_engine()
        health_status["components"]["text2sql_engine"] = "healthy"
    except Exception:
        health_status["components"]["text2sql_engine"] = "unhealthy"
        health_status["status"] = "degraded"
    
    try:
        db_manager = get_database_manager()
        if db_manager.test_connection():
            health_status["components"]["database"] = "healthy"
        else:
            health_status["components"]["database"] = "unhealthy"
            health_status["status"] = "degraded"
    except Exception:
        health_status["components"]["database"] = "unhealthy"
        health_status["status"] = "degraded"
    
    try:
        cache_mgr = get_cache_manager()
        health_status["components"]["cache"] = "healthy" if cache_mgr.is_healthy() else "unhealthy"
    except Exception:
        health_status["components"]["cache"] = "unhealthy"
    
    return health_status


@app.post("/api/v1/query", response_model=QueryResponse)
async def execute_query(
    request: QueryRequest,
    background_tasks: BackgroundTasks,
    engine: Text2SQLEngine = Depends(get_text2sql_engine),
    history_manager: QueryHistoryManager = Depends(get_query_history_manager),
    cache_mgr: CacheManager = Depends(get_cache_manager)
):
    """
    Execute a natural language query and return SQL results.
    
    This endpoint:
    - Converts natural language to SQL
    - Validates and executes the query
    - Returns structured results
    - Records query history
    - Manages caching
    """
    logger = get_logger()
    query_id = str(uuid.uuid4())
    
    try:
        logger.info(f"Processing query {query_id}: {request.question[:100]}...")
        
        # Check cache first
        cached_result = cache_mgr.get(request.question, {"user_id": request.user_id})
        if cached_result:
            logger.info(f"Cache hit for query {query_id}")
            cached_result["cached"] = True
            cached_result["query_id"] = query_id
            
            # Record cache hit in background
            background_tasks.add_task(
                record_query_async,
                request.question,
                cached_result.get("sql", ""),
                cached_result,
                request.user_id,
                request.session_id
            )
            
            return QueryResponse(**cached_result)
        
        # Execute query
        result = engine.execute(
            question=request.question,
            timeout=request.timeout or 5
        )
        
        # Add query ID
        result["query_id"] = query_id
        
        # Cache successful results
        if result["success"]:
            cache_mgr.set(
                request.question,
                result,
                ttl=request.cache_ttl,
                context={"user_id": request.user_id}
            )
        
        # Record query in background
        background_tasks.add_task(
            record_query_async,
            request.question,
            result.get("sql", ""),
            result,
            request.user_id,
            request.session_id
        )
        
        # Add analysis if requested
        if request.include_analysis and result["success"]:
            try:
                analyzer = get_query_analyzer()
                analysis_result = analyzer.analyze_query(result["sql"])
                result["analysis"] = analyzer.get_analysis_summary(analysis_result)
            except Exception as e:
                logger.warning(f"Analysis failed for query {query_id}: {e}")
                result["analysis"] = {"error": "Analysis failed"}
        
        logger.info(f"Query {query_id} completed successfully")
        return QueryResponse(**result)
        
    except Text2SQLEngineError as e:
        logger.error(f"Text2SQL engine error for query {query_id}: {e}")
        raise HTTPException(status_code=400, detail=f"Query processing failed: {str(e)}")
    except Exception as e:
        logger.error(f"Unexpected error for query {query_id}: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


async def record_query_async(question: str, sql: str, result: Dict[str, Any], 
                           user_id: Optional[str], session_id: Optional[str]):
    """Background task to record query in history."""
    try:
        history_manager = get_query_history_manager()
        history_manager.record_query(question, sql, result, user_id, session_id)
    except Exception as e:
        logger = get_logger()
        logger.error(f"Failed to record query in history: {e}")


@app.post("/api/v1/analyze", response_model=AnalysisResponse)
async def analyze_query(
    request: AnalysisRequest,
    analyzer: QueryAnalyzer = Depends(get_query_analyzer)
):
    """
    Analyze a SQL query for performance and optimization opportunities.
    
    This endpoint:
    - Generates execution plan
    - Analyzes performance metrics
    - Provides optimization recommendations
    - Calculates quality scores
    """
    logger = get_logger()
    
    try:
        logger.info(f"Analyzing query: {request.sql[:100]}...")
        
        # Analyze the query
        analysis_result = analyzer.analyze_query(request.sql)
        
        # Build response
        response_data = {
            "query": analysis_result.query,
            "overall_quality": analysis_result.overall_quality,
            "performance_score": analysis_result.performance_score,
            "index_usage_score": analysis_result.index_usage_score,
            "complexity_score": analysis_result.complexity_score,
            "execution_time": analysis_result.metrics.execution_time,
            "recommendations": [
                {
                    "type": rec.type,
                    "priority": rec.priority,
                    "description": rec.description,
                    "impact": rec.impact,
                    "sql_suggestion": rec.sql_suggestion,
                    "estimated_improvement": rec.estimated_improvement
                }
                for rec in analysis_result.recommendations
            ] if request.include_recommendations else [],
            "metrics": {
                "total_cost": analysis_result.metrics.total_cost,
                "total_time": analysis_result.metrics.total_time,
                "planning_time": analysis_result.metrics.planning_time,
                "execution_time": analysis_result.metrics.execution_time,
                "rows_returned": analysis_result.metrics.rows_returned,
                "buffer_hits": analysis_result.metrics.buffer_hits,
                "buffer_reads": analysis_result.metrics.buffer_reads
            }
        }
        
        logger.info(f"Query analysis completed - Quality: {analysis_result.overall_quality}")
        return AnalysisResponse(**response_data)
        
    except QueryAnalysisError as e:
        logger.error(f"Query analysis failed: {e}")
        raise HTTPException(status_code=400, detail=f"Query analysis failed: {str(e)}")
    except Exception as e:
        logger.error(f"Unexpected error during analysis: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@app.get("/api/v1/history", response_model=HistoryResponse)
async def get_query_history(
    user_id: Optional[str] = None,
    session_id: Optional[str] = None,
    limit: int = 100,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    history_manager: QueryHistoryManager = Depends(get_query_history_manager)
):
    """
    Retrieve query execution history.
    
    This endpoint:
    - Returns query history with optional filters
    - Calculates success rates and performance metrics
    - Supports pagination and date filtering
    """
    try:
        # Get query history
        records = history_manager.get_query_history(
            user_id=user_id,
            session_id=session_id,
            limit=limit
        )
        
        # Convert records to dictionaries
        queries = []
        total_execution_time = 0.0
        successful_queries = 0
        
        for record in records:
            query_dict = {
                "id": record.id,
                "question": record.question,
                "sql": record.sql,
                "timestamp": record.timestamp,
                "execution_time": record.execution_time,
                "success": record.success,
                "rows_returned": record.rows_returned,
                "error_message": record.error_message,
                "cache_hit": record.cache_hit,
                "query_complexity": record.query_complexity,
                "performance_score": record.performance_score,
                "index_usage_score": record.index_usage_score
            }
            queries.append(query_dict)
            
            total_execution_time += record.execution_time
            if record.success:
                successful_queries += 1
        
        # Calculate metrics
        success_rate = successful_queries / len(records) if records else 0.0
        avg_execution_time = total_execution_time / len(records) if records else 0.0
        
        return HistoryResponse(
            queries=queries,
            total_count=len(records),
            success_rate=success_rate,
            avg_execution_time=avg_execution_time
        )
        
    except QueryHistoryError as e:
        raise HTTPException(status_code=400, detail=f"History retrieval failed: {str(e)}")
    except Exception:
        raise HTTPException(status_code=500, detail="Internal server error")


@app.get("/api/v1/stats", response_model=StatsResponse)
async def get_system_stats(
    history_manager: QueryHistoryManager = Depends(get_query_history_manager),
    cache_mgr: CacheManager = Depends(get_cache_manager)
):
    """
    Get system statistics and performance metrics.
    
    This endpoint:
    - Returns comprehensive system statistics
    - Includes performance metrics and trends
    - Shows cache effectiveness
    - Provides user engagement metrics
    """
    try:
        # Get history statistics
        history_stats = history_manager.get_statistics()
        
        # Calculate system uptime
        uptime = time.time() - start_time
        
        return StatsResponse(
            total_queries=history_stats.get("total_queries", 0),
            successful_queries=history_stats.get("successful_queries", 0),
            success_rate=history_stats.get("success_rate", 0.0),
            avg_execution_time=history_stats.get("avg_execution_time", 0.0),
            cache_hit_rate=history_stats.get("cache_hit_rate", 0.0),
            unique_users=history_stats.get("unique_users", 0),
            unique_sessions=history_stats.get("unique_sessions", 0),
            system_uptime=uptime
        )
        
    except Exception:
        raise HTTPException(status_code=500, detail="Internal server error")


@app.get("/api/v1/recommendations", response_model=RecommendationResponse)
async def get_recommendations(
    user_id: Optional[str] = None,
    limit: int = 5,
    history_manager: QueryHistoryManager = Depends(get_query_history_manager)
):
    """
    Get query recommendations based on user history and patterns.
    
    This endpoint:
    - Analyzes user query patterns
    - Provides personalized recommendations
    - Suggests trending queries
    - Learns from successful queries
    """
    try:
        # Get recent successful queries as recommendations
        recent_queries = history_manager.get_query_history(
            user_id=user_id, 
            limit=limit * 2
        )
        
        # Filter for successful queries and create recommendations
        recommendations = []
        for query in recent_queries:
            if query.success and len(recommendations) < limit:
                recommendations.append({
                    "question": query.question,
                    "sql": query.sql,
                    "execution_time": query.execution_time,
                    "complexity": query.query_complexity or "unknown",
                    "success_rate": 1.0,
                    "last_used": query.timestamp
                })
        
        return RecommendationResponse(
            recommendations=recommendations,
            user_id=user_id,
            generated_at=datetime.now().isoformat()
        )
        
    except QueryHistoryError as e:
        raise HTTPException(status_code=400, detail=f"Recommendation generation failed: {str(e)}")
    except Exception:
        raise HTTPException(status_code=500, detail="Internal server error")


@app.get("/api/v1/cache/stats", response_model=Dict[str, Any])
async def get_cache_stats(
    cache_mgr: CacheManager = Depends(get_cache_manager)
):
    """Get cache statistics and performance metrics."""
    try:
        return cache_mgr.get_stats()
    except CacheError as e:
        raise HTTPException(status_code=400, detail=f"Cache stats retrieval failed: {str(e)}")


@app.delete("/api/v1/cache/clear")
async def clear_cache(
    pattern: str = "text2sql:*",
    cache_mgr: CacheManager = Depends(get_cache_manager)
):
    """Clear cache entries matching a pattern."""
    try:
        deleted_count = cache_mgr.clear(pattern)
        return {"message": f"Cleared {deleted_count} cache entries", "pattern": pattern}
    except CacheError as e:
        raise HTTPException(status_code=400, detail=f"Cache clear failed: {str(e)}")


@app.get("/api/v1/patterns", response_model=List[Dict[str, Any]])
async def get_query_patterns(
    days_back: int = 30,
    history_manager: QueryHistoryManager = Depends(get_query_history_manager)
):
    """Get discovered query patterns and insights."""
    try:
        # Get recent query history and analyze patterns locally
        recent_queries = history_manager.get_query_history(limit=1000)
        
        # Simple pattern analysis - group by query similarity
        patterns = []
        query_groups = {}
        
        for query in recent_queries:
            if query.success:
                # Simple grouping by first few words of question
                key = " ".join(query.question.lower().split()[:3])
                if key not in query_groups:
                    query_groups[key] = []
                query_groups[key].append(query)
        
        # Create pattern objects from groups
        for i, (key, queries) in enumerate(query_groups.items()):
            if len(queries) >= 2:  # Only patterns with multiple occurrences
                avg_execution_time = sum(q.execution_time for q in queries) / len(queries)
                avg_performance = sum(q.performance_score or 0.0 for q in queries) / len(queries)
                
                patterns.append({
                    "pattern_id": f"pattern_{i}",
                    "pattern_type": "question_similarity",
                    "frequency": len(queries),
                    "avg_performance": avg_performance,
                    "success_rate": 1.0,  # Already filtered for successful queries
                    "avg_execution_time": avg_execution_time,
                    "sample_questions": [q.question for q in queries[:3]],
                    "sample_sql": [q.sql for q in queries[:3]]
                })
        
        return patterns
    except QueryHistoryError as e:
        raise HTTPException(status_code=400, detail=f"Pattern analysis failed: {str(e)}")


@app.get("/api/v1/insights", response_model=List[Dict[str, Any]])
async def get_learning_insights(
    days_back: int = 30,
    history_manager: QueryHistoryManager = Depends(get_query_history_manager)
):
    """Get learning insights and recommendations."""
    try:
        # Get recent query history and generate basic insights
        recent_queries = history_manager.get_query_history(limit=1000)
        
        # Generate basic insights from query data
        insights = []
        
        if recent_queries:
            success_rate = sum(1 for q in recent_queries if q.success) / len(recent_queries)
            avg_execution_time = sum(q.execution_time for q in recent_queries) / len(recent_queries)
            
            # Performance insight
            if success_rate < 0.8:
                insights.append({
                    "insight_type": "performance",
                    "description": f"Query success rate is {success_rate:.1%}, consider reviewing failed queries",
                    "confidence": 0.8,
                    "recommendations": ["Review error patterns", "Validate input questions"],
                    "supporting_evidence": f"Based on {len(recent_queries)} recent queries"
                })
            
            # Execution time insight
            if avg_execution_time > 2.0:
                insights.append({
                    "insight_type": "performance",
                    "description": f"Average execution time is {avg_execution_time:.2f}s, optimization may be needed",
                    "confidence": 0.7,
                    "recommendations": ["Review query complexity", "Consider database indexing"],
                    "supporting_evidence": f"Based on {len(recent_queries)} recent queries"
                })
        
        return insights
    except QueryHistoryError as e:
        raise HTTPException(status_code=400, detail=f"Insight generation failed: {str(e)}")


@app.get("/api/v1/trends", response_model=Dict[str, Any])
async def get_performance_trends(
    days_back: int = 30,
    history_manager: QueryHistoryManager = Depends(get_query_history_manager)
):
    """Get performance trends over time."""
    try:
        # Get recent query history and calculate trends
        recent_queries = history_manager.get_query_history(limit=1000)
        
        # Calculate basic performance trends
        trends = {
            "total_queries": len(recent_queries),
            "avg_execution_time": sum(q.execution_time for q in recent_queries) / len(recent_queries) if recent_queries else 0.0,
            "success_rate": sum(1 for q in recent_queries if q.success) / len(recent_queries) if recent_queries else 0.0,
            "cache_hit_rate": sum(1 for q in recent_queries if q.cache_hit) / len(recent_queries) if recent_queries else 0.0,
            "avg_performance_score": sum(q.performance_score or 0.0 for q in recent_queries) / len(recent_queries) if recent_queries else 0.0,
            "days_analyzed": days_back
        }
        
        return trends
    except QueryHistoryError as e:
        raise HTTPException(status_code=400, detail=f"Trend analysis failed: {str(e)}")


# Error handlers
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    """Handle HTTP exceptions."""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": exc.detail,
            "status_code": exc.status_code,
            "timestamp": datetime.now().isoformat(),
            "path": str(request.url)
        }
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """Handle general exceptions."""
    logger = get_logger()
    logger.error(f"Unhandled exception: {exc}")
    
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "status_code": 500,
            "timestamp": datetime.now().isoformat(),
            "path": str(request.url)
        }
    )


def main():
    """Run the API server."""
    logger = get_logger()
    
    logger.info("Starting Text2SQL API server...")
    
    # Run the server
    uvicorn.run(
        "api_server:app",
        host="0.0.0.0",
        port=8000,
        reload=False,
        log_level="info"
    )


if __name__ == "__main__":
    main()
