#!/usr/bin/env python3
"""
Query History Manager for the Text2SQL Analytics System.

This module provides comprehensive query history tracking including:
- Query execution history storage
- User behavior analysis
- Query pattern recognition
- Learning mechanism for query optimization
- Performance trend analysis

Key Features:
- Persistent query history storage in SQLite
- User session tracking
- Query similarity analysis
- Performance trend monitoring
- Learning from successful queries
- Query recommendation system

Author: Text2SQL Development Team
Version: 1.0.0
"""

import hashlib
import sqlite3
from typing import Dict, Any, List, Optional
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from config import get_logger, get_config
from database import DatabaseManager


class QueryHistoryError(Exception):
    """Custom exception for query history errors."""
    pass


@dataclass
class QueryRecord:
    """Represents a single query execution record."""
    id: str
    question: str
    sql: str
    user_id: Optional[str]
    session_id: Optional[str]
    timestamp: str
    execution_time: float
    success: bool
    rows_returned: int
    error_message: Optional[str]
    cache_hit: bool
    query_complexity: float
    performance_score: float
    index_usage_score: float


@dataclass
class QueryPattern:
    """Represents a discovered query pattern."""
    pattern_id: str
    pattern_type: str
    frequency: int
    avg_performance: float
    sample_questions: List[str]
    sample_sql: List[str]
    success_rate: float
    avg_execution_time: float
    last_updated: str


@dataclass
class LearningInsight:
    """Represents a learning insight from query analysis."""
    insight_type: str
    description: str
    confidence: float
    recommendations: List[str]
    examples: List[str]


class QueryHistoryManager:
    """
    Advanced query history manager with learning capabilities using SQLite.
    
    This class provides:
    - Persistent query history storage in SQLite
    - User behavior analysis
    - Query pattern recognition
    - Performance trend analysis
    - Learning and recommendation system
    """
    
    def __init__(self, db_manager: Optional[DatabaseManager] = None):
        """
        Initialize the query history manager.
        
        Args:
            db_manager: DatabaseManager instance. If None, creates a new one.
        """
        self.logger = get_logger()
        self.config = get_config()
        
        # Set up database manager for Northwind queries
        if db_manager is None:
            self.db_manager = DatabaseManager()
        else:
            self.db_manager = db_manager
        
        # Set up SQLite database for query history
        self.db_path = Path("data/query_history.db")
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Initialize database tables
        self._init_database()
        
        # In-memory caches for performance
        self._query_cache = {}
        self._pattern_cache = {}
        self._session_cache = {}
        
        self.logger.info("QueryHistoryManager initialized with SQLite database")
    
    def _init_database(self) -> None:
        """Initialize the SQLite database with required tables."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                # Create queries table
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS queries (
                        id TEXT PRIMARY KEY,
                        question TEXT NOT NULL,
                        sql TEXT NOT NULL,
                        user_id TEXT,
                        session_id TEXT,
                        timestamp TEXT NOT NULL,
                        execution_time REAL NOT NULL,
                        success INTEGER NOT NULL,
                        rows_returned INTEGER,
                        error_message TEXT,
                        cache_hit INTEGER DEFAULT 0,
                        query_complexity REAL DEFAULT 0.0,
                        performance_score REAL DEFAULT 0.0,
                        index_usage_score REAL DEFAULT 0.0
                    )
                """)
                
                # Create sessions table
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS sessions (
                        session_id TEXT PRIMARY KEY,
                        user_id TEXT,
                        start_time TEXT NOT NULL,
                        end_time TEXT,
                        query_count INTEGER DEFAULT 0,
                        total_execution_time REAL DEFAULT 0.0,
                        successful_queries INTEGER DEFAULT 0,
                        failed_queries INTEGER DEFAULT 0
                    )
                """)
                
                # Create patterns table
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS patterns (
                        pattern_id TEXT PRIMARY KEY,
                        pattern_type TEXT NOT NULL,
                        frequency INTEGER NOT NULL,
                        avg_performance REAL NOT NULL,
                        sample_questions TEXT NOT NULL,
                        sample_sql TEXT NOT NULL,
                        success_rate REAL NOT NULL,
                        avg_execution_time REAL NOT NULL,
                        last_updated TEXT NOT NULL
                    )
                """)
                
                # Create indexes for performance
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_queries_timestamp ON queries(timestamp)")
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_queries_user_id ON queries(user_id)")
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_queries_session_id ON queries(session_id)")
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_sessions_user_id ON sessions(user_id)")
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_queries_success ON queries(success)")
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_queries_cache_hit ON queries(cache_hit)")
                
                conn.commit()
                
            self.logger.info("SQLite query history database initialized successfully")
                
        except Exception as e:
            self.logger.error(f"Failed to initialize SQLite database: {e}")
            raise QueryHistoryError(f"Database initialization failed: {e}")
    
    def record_query(self, question: str, sql: str, execution_result: Dict[str, Any],
                    user_id: Optional[str] = None, session_id: Optional[str] = None) -> str:
        """
        Record a query execution in the history.
        
        Args:
            question: Natural language question
            sql: Generated SQL query
            execution_result: Result of query execution
            user_id: Optional user identifier
            session_id: Optional session identifier
            
        Returns:
            str: Unique query record ID
        """
        try:
            # Generate unique ID
            query_id = self._generate_query_id(question, sql, user_id)
            
            # Calculate metrics
            execution_time = execution_result.get('execution_time', 0.0)
            success = execution_result.get('success', False)
            rows_returned = len(execution_result.get('data', [])) if success else 0
            error_message = execution_result.get('error') if not success else None
            cache_hit = execution_result.get('cache_hit', False)
            
            # Calculate complexity and performance scores
            query_complexity = self._calculate_query_complexity(sql)
            performance_score = self._calculate_performance_score(execution_time, success, rows_returned)
            index_usage_score = self._calculate_index_usage_score(sql)
            
            # Create query record
            record = QueryRecord(
                id=query_id,
                question=question,
                sql=sql,
                user_id=user_id,
                session_id=session_id,
                timestamp=datetime.now().isoformat(),
                execution_time=execution_time,
                success=success,
                rows_returned=rows_returned,
                error_message=error_message,
                cache_hit=cache_hit,
                query_complexity=query_complexity,
                performance_score=performance_score,
                index_usage_score=index_usage_score
            )
            
            # Store in database
            self._store_query_record(record)
            
            # Update session if provided
            if session_id:
                self._update_session(session_id, user_id, record)
            
            # Update caches
            self._query_cache[query_id] = record
            
            self.logger.debug(f"Query recorded: {query_id}")
            return query_id
            
        except Exception as e:
            self.logger.error(f"Failed to record query: {e}")
            raise QueryHistoryError(f"Query recording failed: {e}")
    
    def _generate_query_id(self, question: str, sql: str, user_id: Optional[str]) -> str:
        """Generate a unique ID for the query."""
        content = f"{question}:{sql}:{user_id or 'anonymous'}"
        return hashlib.md5(content.encode()).hexdigest()
    
    def _calculate_query_complexity(self, sql: str) -> float:
        """Calculate query complexity score (0.0 to 1.0)."""
        complexity_factors = {
            'JOIN': 0.2,
            'WHERE': 0.1,
            'GROUP BY': 0.15,
            'ORDER BY': 0.1,
            'HAVING': 0.1,
            'SUBQUERY': 0.3,
            'UNION': 0.2,
            'CTE': 0.25,
            'WINDOW': 0.2
        }
        
        sql_upper = sql.upper()
        complexity = 0.0
        
        for keyword, weight in complexity_factors.items():
            if keyword in sql_upper:
                complexity += weight
        
        return min(complexity, 1.0)
    
    def _calculate_performance_score(self, execution_time: float, success: bool, rows_returned: int) -> float:
        """Calculate performance score (0.0 to 1.0)."""
        if not success:
            return 0.0
        
        # Time-based score (faster is better)
        time_score = max(0, 1.0 - (execution_time / 5.0))  # 5 seconds = 0 score
        
        # Row count score (reasonable results are better)
        if rows_returned == 0:
            row_score = 0.5  # No results might be valid
        elif rows_returned <= 100:
            row_score = 1.0  # Good result size
        elif rows_returned <= 1000:
            row_score = 0.8  # Large but acceptable
        else:
            row_score = 0.6  # Very large results
        
        return (time_score * 0.7 + row_score * 0.3)
    
    def _calculate_index_usage_score(self, sql: str) -> float:
        """Calculate index usage score based on query structure."""
        # This is a simplified heuristic
        sql_upper = sql.upper()
        
        if 'WHERE' in sql_upper and any(col in sql_upper for col in ['customer_id', 'order_id', 'product_id']):
            return 1.0  # Likely using primary key indexes
        elif 'WHERE' in sql_upper:
            return 0.7  # Using some indexes
        else:
            return 0.3  # No WHERE clause, likely full table scan
    
    def _store_query_record(self, record: QueryRecord) -> None:
        """Store query record in SQLite database."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                cursor.execute("""
                    INSERT OR REPLACE INTO queries 
                    (id, question, sql, user_id, session_id, timestamp, execution_time, 
                     success, rows_returned, error_message, cache_hit, query_complexity, 
                     performance_score, index_usage_score)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    record.id,
                    record.question,
                    record.sql,
                    record.user_id,
                    record.session_id,
                    record.timestamp,
                    record.execution_time,
                    1 if record.success else 0,
                    record.rows_returned,
                    record.error_message,
                    1 if record.cache_hit else 0,
                    record.query_complexity,
                    record.performance_score,
                    record.index_usage_score
                ))
                
                conn.commit()
            
        except Exception as e:
            self.logger.error(f"Failed to store query record: {e}")
            raise QueryHistoryError(f"Database storage failed: {e}")
    
    def _update_session(self, session_id: str, user_id: Optional[str], record: QueryRecord) -> None:
        """Update session information."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                # Check if session exists
                cursor.execute("SELECT * FROM sessions WHERE session_id = ?", (session_id,))
                existing_session = cursor.fetchone()
                
                if existing_session:
                    # Update existing session
                    cursor.execute("""
                        UPDATE sessions SET
                            query_count = query_count + 1,
                            total_execution_time = total_execution_time + ?,
                            successful_queries = successful_queries + ?,
                            failed_queries = failed_queries + ?,
                            end_time = ?
                        WHERE session_id = ?
                    """, (
                        record.execution_time,
                        1 if record.success else 0,
                        0 if record.success else 1,
                        record.timestamp,
                        session_id
                    ))
                else:
                    # Create new session
                    cursor.execute("""
                        INSERT INTO sessions 
                        (session_id, user_id, start_time, end_time, query_count, 
                         total_execution_time, successful_queries, failed_queries)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        session_id,
                        user_id,
                        record.timestamp,
                        record.timestamp,
                        1,
                        record.execution_time,
                        1 if record.success else 0,
                        0 if record.success else 1
                    ))
                
                conn.commit()
                
        except Exception as e:
            self.logger.error(f"Failed to update session: {e}")
    
    def get_query_history(self, user_id: Optional[str] = None, 
                         session_id: Optional[str] = None,
                         limit: int = 100,
                         days_back: int = 30) -> List[QueryRecord]:
        """
        Retrieve query history with optional filters.
        
        Args:
            user_id: Filter by user ID
            session_id: Filter by session ID
            limit: Maximum number of records to return
            days_back: Number of days to look back
            
        Returns:
            List[QueryRecord]: List of query records
        """
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                
                # Build query with filters
                cutoff_date = datetime.now() - timedelta(days=days_back)
                where_conditions = ["timestamp >= ?"]
                params = [cutoff_date.isoformat()]
                
                if user_id:
                    where_conditions.append("user_id = ?")
                    params.append(user_id)
                
                if session_id:
                    where_conditions.append("session_id = ?")
                    params.append(session_id)
                
                where_clause = " AND ".join(where_conditions)
                
                query_sql = f"""
                    SELECT * FROM queries 
                    WHERE {where_clause}
                    ORDER BY timestamp DESC 
                    LIMIT {limit}
                """
                
                cursor.execute(query_sql, params)
                rows = cursor.fetchall()
                
                records = []
                for row in rows:
                    record = QueryRecord(
                        id=row['id'],
                        question=row['question'],
                        sql=row['sql'],
                        user_id=row['user_id'],
                        session_id=row['session_id'],
                        timestamp=row['timestamp'],
                        execution_time=float(row['execution_time']),
                        success=bool(row['success']),
                        rows_returned=int(row['rows_returned']) if row['rows_returned'] else 0,
                        error_message=row['error_message'],
                        cache_hit=bool(row['cache_hit']),
                        query_complexity=float(row['query_complexity']),
                        performance_score=float(row['performance_score']),
                        index_usage_score=float(row['index_usage_score'])
                    )
                    records.append(record)
                
                return records
            
        except Exception as e:
            self.logger.error(f"Failed to retrieve query history: {e}")
            raise QueryHistoryError(f"History retrieval failed: {e}")
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        Get comprehensive statistics about query history.
        
        Returns:
            Dict[str, Any]: Statistics summary
        """
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                # Basic statistics
                cursor.execute("SELECT COUNT(*) FROM queries")
                total_queries = cursor.fetchone()[0]
                
                # Success rate
                cursor.execute("SELECT COUNT(*) FROM queries WHERE success = 1")
                successful_queries = cursor.fetchone()[0]
                
                # Cache hit rate
                cursor.execute("SELECT COUNT(*) FROM queries WHERE cache_hit = 1")
                cache_hits = cursor.fetchone()[0]
                
                # Average execution time
                cursor.execute("SELECT AVG(execution_time) FROM queries WHERE success = 1")
                avg_execution_time = cursor.fetchone()[0] or 0.0
                
                # Average performance
                cursor.execute("SELECT AVG(performance_score) FROM queries")
                avg_performance = cursor.fetchone()[0] or 0.0
                
                # Unique users and sessions
                cursor.execute("SELECT COUNT(DISTINCT user_id) FROM queries WHERE user_id IS NOT NULL")
                unique_users = cursor.fetchone()[0]
                
                cursor.execute("SELECT COUNT(DISTINCT session_id) FROM queries WHERE session_id IS NOT NULL")
                unique_sessions = cursor.fetchone()[0]
                
                return {
                    'total_queries': total_queries,
                    'successful_queries': successful_queries,
                    'failed_queries': total_queries - successful_queries,
                    'success_rate': successful_queries / total_queries if total_queries > 0 else 0.0,
                    'avg_execution_time': float(avg_execution_time),
                    'avg_performance': float(avg_performance),
                    'cache_hit_rate': cache_hits / total_queries if total_queries > 0 else 0.0,
                    'unique_users': unique_users,
                    'unique_sessions': unique_sessions
                }
            
        except Exception as e:
            self.logger.error(f"Failed to get statistics: {e}")
            return {}


def main() -> None:
    """Main function for testing the QueryHistoryManager."""
    try:
        # Initialize manager
        history_manager = QueryHistoryManager()
        
        # Test recording a query
        test_result = {
            'success': True,
            'data': [{'test': 'data'}],
            'execution_time': 0.5,
            'cache_hit': False
        }
        
        query_id = history_manager.record_query(
            question="Test question",
            sql="SELECT * FROM test",
            execution_result=test_result,
            user_id="test_user",
            session_id="test_session"
        )
        
        print(f"Query recorded with ID: {query_id}")
        
        # Get statistics
        stats = history_manager.get_statistics()
        print(f"Statistics: {stats}")
        
        # Get recent history
        history = history_manager.get_query_history(limit=10)
        print(f"Recent queries: {len(history)}")
        
    except Exception as e:
        print(f"Error: {e}")


if __name__ == "__main__":
    main()