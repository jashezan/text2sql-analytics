#!/usr/bin/env python3
"""
Query Analyzer for the Text2SQL Analytics System.

This module provides comprehensive query analysis including:
- PostgreSQL execution plan analysis
- Query performance optimization insights
- Index usage recommendations
- Query complexity analysis
- Performance bottleneck identification

Key Features:
- EXPLAIN ANALYZE integration
- Query plan visualization
- Performance metrics extraction
- Optimization recommendations
- Cost analysis and comparison
- Index usage analysis

Author: Text2SQL Development Team
Version: 1.0.0
"""

import re
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, asdict
from datetime import datetime

from config import get_logger, get_config
from database import DatabaseManager


class QueryAnalysisError(Exception):
    """Custom exception for query analysis errors."""
    pass


@dataclass
class QueryPlanNode:
    """Represents a node in the query execution plan."""
    node_type: str
    relation_name: Optional[str] = None
    cost_start: float = 0.0
    cost_end: float = 0.0
    actual_time_start: float = 0.0
    actual_time_end: float = 0.0
    rows_planned: int = 0
    rows_actual: int = 0
    width: int = 0
    index_name: Optional[str] = None
    index_condition: Optional[str] = None
    filter_condition: Optional[str] = None
    join_condition: Optional[str] = None
    sort_key: Optional[str] = None
    group_key: Optional[str] = None
    hash_condition: Optional[str] = None
    nested_loop_condition: Optional[str] = None
    merge_condition: Optional[str] = None


@dataclass
class QueryMetrics:
    """Query performance metrics."""
    total_cost: float = 0.0
    total_time: float = 0.0
    planning_time: float = 0.0
    execution_time: float = 0.0
    rows_returned: int = 0
    buffer_hits: int = 0
    buffer_reads: int = 0
    shared_hits: int = 0
    shared_reads: int = 0
    local_hits: int = 0
    local_reads: int = 0
    temp_reads: int = 0
    temp_writes: int = 0


@dataclass
class OptimizationRecommendation:
    """Query optimization recommendation."""
    type: str  # 'index', 'query_rewrite', 'statistics', 'configuration'
    priority: str  # 'high', 'medium', 'low'
    description: str
    impact: str
    sql_suggestion: Optional[str] = None
    estimated_improvement: Optional[str] = None


@dataclass
class QueryAnalysisResult:
    """Complete query analysis result."""
    query: str
    analysis_timestamp: str
    metrics: QueryMetrics
    plan_nodes: List[QueryPlanNode]
    recommendations: List[OptimizationRecommendation]
    complexity_score: float
    performance_score: float
    index_usage_score: float
    overall_quality: str  # 'excellent', 'good', 'fair', 'poor'


class QueryAnalyzer:
    """
    Advanced query analyzer for PostgreSQL execution plans.
    
    This class provides:
    - Detailed execution plan analysis
    - Performance metrics extraction
    - Optimization recommendations
    - Query complexity assessment
    - Index usage analysis
    """
    
    def __init__(self, db_manager: Optional[DatabaseManager] = None):
        """
        Initialize the query analyzer.
        
        Args:
            db_manager: Database manager instance. If None, creates a new one.
        """
        self.logger = get_logger()
        self.config = get_config()
        self.db_manager = db_manager or DatabaseManager()
        
        # Performance thresholds
        self.thresholds = {
            'slow_query_time': 1.0,  # seconds
            'high_cost': 1000.0,
            'large_result_set': 10000,
            'poor_selectivity': 0.1,
            'high_buffer_ratio': 0.8
        }
        
        self.logger.info("QueryAnalyzer initialized successfully")
    
    def analyze_query(self, sql: str, explain_format: str = "text") -> QueryAnalysisResult:
        """
        Perform comprehensive analysis of a SQL query.
        
        Args:
            sql: SQL query to analyze
            explain_format: Format for EXPLAIN output ('text', 'json', 'xml')
            
        Returns:
            QueryAnalysisResult: Complete analysis result
            
        Raises:
            QueryAnalysisError: If analysis fails
        """
        self.logger.info(f"Analyzing query: {sql[:100]}...")
        
        try:
            # Get execution plan
            plan_data = self._get_execution_plan(sql, explain_format)
            
            # Parse plan nodes
            plan_nodes = self._parse_plan_nodes(plan_data)
            
            # Extract metrics
            metrics = self._extract_metrics(plan_data)
            
            # Generate recommendations
            recommendations = self._generate_recommendations(plan_nodes, metrics, sql)
            
            # Calculate scores
            complexity_score = self._calculate_complexity_score(plan_nodes, sql)
            performance_score = self._calculate_performance_score(metrics, plan_nodes)
            index_usage_score = self._calculate_index_usage_score(plan_nodes)
            
            # Determine overall quality
            overall_quality = self._determine_overall_quality(
                performance_score, index_usage_score, complexity_score
            )
            
            result = QueryAnalysisResult(
                query=sql,
                analysis_timestamp=datetime.now().isoformat(),
                metrics=metrics,
                plan_nodes=plan_nodes,
                recommendations=recommendations,
                complexity_score=complexity_score,
                performance_score=performance_score,
                index_usage_score=index_usage_score,
                overall_quality=overall_quality
            )
            
            self.logger.info(f"Query analysis completed - Quality: {overall_quality}")
            return result
            
        except Exception as e:
            self.logger.error(f"Query analysis failed: {e}")
            raise QueryAnalysisError(f"Analysis failed: {e}")
    
    def _get_execution_plan(self, sql: str, format_type: str = "text") -> str:
        """
        Get PostgreSQL execution plan for a query.
        
        Args:
            sql: SQL query to analyze
            format_type: Format for EXPLAIN output
            
        Returns:
            str: Execution plan text
        """
        try:
            # Construct EXPLAIN ANALYZE query
            if format_type.lower() == "json":
                explain_sql = f"EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) {sql}"
            elif format_type.lower() == "xml":
                explain_sql = f"EXPLAIN (ANALYZE, BUFFERS, FORMAT XML) {sql}"
            else:
                explain_sql = f"EXPLAIN (ANALYZE, BUFFERS) {sql}"
            
            # Execute explain query
            result = self.db_manager.execute_query(explain_sql, timeout=30)
            
            if not result["success"]:
                raise QueryAnalysisError(f"Failed to get execution plan: {result['error']}")
            
            # Extract plan text from result
            if result["data"]:
                if format_type.lower() == "json":
                    return result["data"][0].get("QUERY PLAN", "")
                else:
                    return "\n".join([row.get("QUERY PLAN", "") for row in result["data"]])
            else:
                raise QueryAnalysisError("No execution plan data returned")
                
        except Exception as e:
            self.logger.error(f"Failed to get execution plan: {e}")
            raise QueryAnalysisError(f"Execution plan retrieval failed: {e}")
    
    def _parse_plan_nodes(self, plan_text: str) -> List[QueryPlanNode]:
        """
        Parse execution plan text into structured nodes.
        
        Args:
            plan_text: Raw execution plan text
            
        Returns:
            List[QueryPlanNode]: Parsed plan nodes
        """
        nodes = []
        lines = plan_text.split('\n')
        
        for line in lines:
            line = line.strip()
            if not line or line.startswith('Planning Time') or line.startswith('Execution Time'):
                continue
            
            # Parse different node types
            node = self._parse_plan_line(line)
            if node:
                nodes.append(node)
        
        return nodes
    
    def _parse_plan_line(self, line: str) -> Optional[QueryPlanNode]:
        """
        Parse a single line of execution plan.
        
        Args:
            line: Single line of execution plan
            
        Returns:
            Optional[QueryPlanNode]: Parsed node or None
        """
        try:
            # Common patterns for different node types
            patterns = {
                'seq_scan': r'Seq Scan on (\w+)\s+\(cost=([\d.]+)\.\.([\d.]+) rows=(\d+) width=(\d+)\)\s+\(actual time=([\d.]+)\.\.([\d.]+) rows=(\d+) loops=(\d+)\)',
                'index_scan': r'Index Scan using (\w+) on (\w+)\s+\(cost=([\d.]+)\.\.([\d.]+) rows=(\d+) width=(\d+)\)\s+\(actual time=([\d.]+)\.\.([\d.]+) rows=(\d+) loops=(\d+)\)',
                'index_only_scan': r'Index Only Scan using (\w+) on (\w+)\s+\(cost=([\d.]+)\.\.([\d.]+) rows=(\d+) width=(\d+)\)\s+\(actual time=([\d.]+)\.\.([\d.]+) rows=(\d+) loops=(\d+)\)',
                'hash_join': r'Hash Join\s+\(cost=([\d.]+)\.\.([\d.]+) rows=(\d+) width=(\d+)\)\s+\(actual time=([\d.]+)\.\.([\d.]+) rows=(\d+) loops=(\d+)\)',
                'nested_loop': r'Nested Loop\s+\(cost=([\d.]+)\.\.([\d.]+) rows=(\d+) width=(\d+)\)\s+\(actual time=([\d.]+)\.\.([\d.]+) rows=(\d+) loops=(\d+)\)',
                'merge_join': r'Merge Join\s+\(cost=([\d.]+)\.\.([\d.]+) rows=(\d+) width=(\d+)\)\s+\(actual time=([\d.]+)\.\.([\d.]+) rows=(\d+) loops=(\d+)\)',
                'sort': r'Sort\s+\(cost=([\d.]+)\.\.([\d.]+) rows=(\d+) width=(\d+)\)\s+\(actual time=([\d.]+)\.\.([\d.]+) rows=(\d+) loops=(\d+)\)',
                'hash_aggregate': r'HashAggregate\s+\(cost=([\d.]+)\.\.([\d.]+) rows=(\d+) width=(\d+)\)\s+\(actual time=([\d.]+)\.\.([\d.]+) rows=(\d+) loops=(\d+)\)',
                'group_aggregate': r'GroupAggregate\s+\(cost=([\d.]+)\.\.([\d.]+) rows=(\d+) width=(\d+)\)\s+\(actual time=([\d.]+)\.\.([\d.]+) rows=(\d+) loops=(\d+)\)',
            }
            
            for node_type, pattern in patterns.items():
                match = re.search(pattern, line)
                if match:
                    groups = match.groups()
                    
                    if node_type == 'seq_scan':
                        return QueryPlanNode(
                            node_type='Seq Scan',
                            relation_name=groups[0],
                            cost_start=float(groups[1]),
                            cost_end=float(groups[2]),
                            rows_planned=int(groups[3]),
                            width=int(groups[4]),
                            actual_time_start=float(groups[5]),
                            actual_time_end=float(groups[6]),
                            rows_actual=int(groups[7])
                        )
                    elif node_type in ['index_scan', 'index_only_scan']:
                        return QueryPlanNode(
                            node_type='Index Scan' if node_type == 'index_scan' else 'Index Only Scan',
                            relation_name=groups[1],
                            index_name=groups[0],
                            cost_start=float(groups[2]),
                            cost_end=float(groups[3]),
                            rows_planned=int(groups[4]),
                            width=int(groups[5]),
                            actual_time_start=float(groups[6]),
                            actual_time_end=float(groups[7]),
                            rows_actual=int(groups[8])
                        )
                    elif node_type in ['hash_join', 'nested_loop', 'merge_join']:
                        return QueryPlanNode(
                            node_type=node_type.replace('_', ' ').title(),
                            cost_start=float(groups[0]),
                            cost_end=float(groups[1]),
                            rows_planned=int(groups[2]),
                            width=int(groups[3]),
                            actual_time_start=float(groups[4]),
                            actual_time_end=float(groups[5]),
                            rows_actual=int(groups[6])
                        )
                    elif node_type in ['sort', 'hash_aggregate', 'group_aggregate']:
                        return QueryPlanNode(
                            node_type=node_type.replace('_', ' ').title(),
                            cost_start=float(groups[0]),
                            cost_end=float(groups[1]),
                            rows_planned=int(groups[2]),
                            width=int(groups[3]),
                            actual_time_start=float(groups[4]),
                            actual_time_end=float(groups[5]),
                            rows_actual=int(groups[6])
                        )
            
            return None
            
        except Exception as e:
            self.logger.debug(f"Failed to parse plan line: {line} - {e}")
            return None
    
    def _extract_metrics(self, plan_text: str) -> QueryMetrics:
        """
        Extract performance metrics from execution plan.
        
        Args:
            plan_text: Raw execution plan text
            
        Returns:
            QueryMetrics: Extracted metrics
        """
        metrics = QueryMetrics()
        
        try:
            # Extract planning and execution time
            planning_match = re.search(r'Planning Time: ([\d.]+) ms', plan_text)
            execution_match = re.search(r'Execution Time: ([\d.]+) ms', plan_text)
            
            if planning_match:
                metrics.planning_time = float(planning_match.group(1)) / 1000.0
            if execution_match:
                metrics.execution_time = float(execution_match.group(1)) / 1000.0
            
            metrics.total_time = metrics.planning_time + metrics.execution_time
            
            # Extract buffer statistics
            buffer_patterns = {
                'buffer_hits': r'Buffers: shared hit=(\d+)',
                'buffer_reads': r'Buffers: shared read=(\d+)',
                'shared_hits': r'Buffers: shared hit=(\d+)',
                'shared_reads': r'Buffers: shared read=(\d+)',
                'local_hits': r'Buffers: local hit=(\d+)',
                'local_reads': r'Buffers: local read=(\d+)',
                'temp_reads': r'Buffers: temp read=(\d+)',
                'temp_writes': r'Buffers: temp written=(\d+)'
            }
            
            for metric_name, pattern in buffer_patterns.items():
                match = re.search(pattern, plan_text)
                if match:
                    setattr(metrics, metric_name, int(match.group(1)))
            
            # Extract total cost (from root node)
            cost_match = re.search(r'\(cost=([\d.]+)\.\.([\d.]+)', plan_text)
            if cost_match:
                metrics.total_cost = float(cost_match.group(2))
            
        except Exception as e:
            self.logger.debug(f"Failed to extract some metrics: {e}")
        
        return metrics
    
    def _generate_recommendations(self, plan_nodes: List[QueryPlanNode], 
                                metrics: QueryMetrics, sql: str) -> List[OptimizationRecommendation]:
        """
        Generate optimization recommendations based on analysis.
        
        Args:
            plan_nodes: Parsed plan nodes
            metrics: Query metrics
            sql: Original SQL query
            
        Returns:
            List[OptimizationRecommendation]: List of recommendations
        """
        recommendations = []
        
        # Check for sequential scans
        seq_scans = [node for node in plan_nodes if node.node_type == 'Seq Scan']
        if seq_scans:
            for scan in seq_scans:
                if scan.relation_name:
                    recommendations.append(OptimizationRecommendation(
                        type='index',
                        priority='high',
                        description=f"Sequential scan detected on table '{scan.relation_name}'",
                        impact="High - Sequential scans are expensive for large tables",
                        sql_suggestion=f"CREATE INDEX idx_{scan.relation_name}_optimized ON {scan.relation_name} (column_name);",
                        estimated_improvement="50-90% performance improvement"
                    ))
        
        # Check for expensive sorts
        sorts = [node for node in plan_nodes if 'Sort' in node.node_type]
        for sort in sorts:
            if sort.cost_end > self.thresholds['high_cost']:
                recommendations.append(OptimizationRecommendation(
                    type='index',
                    priority='medium',
                    description="Expensive sort operation detected",
                    impact="Medium - Consider adding index for ORDER BY clause",
                    sql_suggestion="CREATE INDEX idx_sort_optimized ON table_name (sort_column);",
                    estimated_improvement="30-70% performance improvement"
                ))
        
        # Check for nested loops with large row counts
        nested_loops = [node for node in plan_nodes if 'Nested Loop' in node.node_type]
        for loop in nested_loops:
            if loop.rows_actual > self.thresholds['large_result_set']:
                recommendations.append(OptimizationRecommendation(
                    type='query_rewrite',
                    priority='medium',
                    description="Large nested loop join detected",
                    impact="Medium - Consider using hash join or adding indexes",
                    sql_suggestion="Consider rewriting query or adding appropriate indexes",
                    estimated_improvement="20-60% performance improvement"
                ))
        
        # Check execution time
        if metrics.execution_time > self.thresholds['slow_query_time']:
            recommendations.append(OptimizationRecommendation(
                type='query_rewrite',
                priority='high',
                description=f"Slow query execution time: {metrics.execution_time:.3f}s",
                impact="High - Query exceeds performance threshold",
                sql_suggestion="Review query structure and consider optimization",
                estimated_improvement="Variable based on optimization"
            ))
        
        # Check buffer hit ratio
        total_buffer_access = metrics.buffer_hits + metrics.buffer_reads
        if total_buffer_access > 0:
            hit_ratio = metrics.buffer_hits / total_buffer_access
            if hit_ratio < 0.8:  # Less than 80% hit ratio
                recommendations.append(OptimizationRecommendation(
                    type='configuration',
                    priority='low',
                    description=f"Low buffer hit ratio: {hit_ratio:.1%}",
                    impact="Low - Consider increasing shared_buffers",
                    sql_suggestion="Increase shared_buffers in postgresql.conf",
                    estimated_improvement="10-30% performance improvement"
                ))
        
        return recommendations
    
    def _calculate_complexity_score(self, plan_nodes: List[QueryPlanNode], sql: str) -> float:
        """
        Calculate query complexity score (0-1, higher is more complex).
        
        Args:
            plan_nodes: Parsed plan nodes
            sql: Original SQL query
            
        Returns:
            float: Complexity score
        """
        score = 0.0
        
        # Base complexity from number of nodes
        score += min(len(plan_nodes) * 0.1, 0.3)
        
        # Complexity from node types
        complex_operations = ['Hash Join', 'Merge Join', 'Nested Loop', 'Sort', 'HashAggregate']
        for node in plan_nodes:
            if any(op in node.node_type for op in complex_operations):
                score += 0.1
        
        # Complexity from SQL structure
        sql_upper = sql.upper()
        if 'JOIN' in sql_upper:
            join_count = sql_upper.count('JOIN')
            score += min(join_count * 0.05, 0.2)
        
        if 'GROUP BY' in sql_upper:
            score += 0.1
        
        if 'ORDER BY' in sql_upper:
            score += 0.05
        
        if 'HAVING' in sql_upper:
            score += 0.1
        
        if 'DISTINCT' in sql_upper:
            score += 0.05
        
        # Subqueries
        subquery_count = sql_upper.count('SELECT') - 1
        score += min(subquery_count * 0.1, 0.2)
        
        return min(score, 1.0)
    
    def _calculate_performance_score(self, metrics: QueryMetrics, plan_nodes: List[QueryPlanNode]) -> float:
        """
        Calculate performance score (0-1, higher is better performance).
        
        Args:
            metrics: Query metrics
            plan_nodes: Parsed plan nodes
            
        Returns:
            float: Performance score
        """
        score = 1.0
        
        # Time-based scoring
        if metrics.execution_time > 0:
            if metrics.execution_time > 5.0:
                score -= 0.5
            elif metrics.execution_time > 1.0:
                score -= 0.3
            elif metrics.execution_time > 0.5:
                score -= 0.1
        
        # Cost-based scoring
        if metrics.total_cost > 10000:
            score -= 0.3
        elif metrics.total_cost > 1000:
            score -= 0.2
        elif metrics.total_cost > 100:
            score -= 0.1
        
        # Buffer hit ratio
        total_buffer_access = metrics.buffer_hits + metrics.buffer_reads
        if total_buffer_access > 0:
            hit_ratio = metrics.buffer_hits / total_buffer_access
            if hit_ratio < 0.5:
                score -= 0.2
            elif hit_ratio < 0.8:
                score -= 0.1
        
        # Sequential scan penalty
        seq_scans = [node for node in plan_nodes if node.node_type == 'Seq Scan']
        score -= len(seq_scans) * 0.1
        
        return max(score, 0.0)
    
    def _calculate_index_usage_score(self, plan_nodes: List[QueryPlanNode]) -> float:
        """
        Calculate index usage score (0-1, higher is better index usage).
        
        Args:
            plan_nodes: Parsed plan nodes
            
        Returns:
            float: Index usage score
        """
        if not plan_nodes:
            return 0.0
        
        index_operations = 0
        total_operations = 0
        
        for node in plan_nodes:
            if node.node_type in ['Index Scan', 'Index Only Scan']:
                index_operations += 1
            if node.node_type in ['Seq Scan', 'Index Scan', 'Index Only Scan']:
                total_operations += 1
        
        if total_operations == 0:
            return 1.0
        
        return index_operations / total_operations
    
    def _determine_overall_quality(self, performance_score: float, 
                                 index_usage_score: float, complexity_score: float) -> str:
        """
        Determine overall query quality based on scores.
        
        Args:
            performance_score: Performance score (0-1)
            index_usage_score: Index usage score (0-1)
            complexity_score: Complexity score (0-1)
            
        Returns:
            str: Quality rating
        """
        # Weighted average
        overall_score = (performance_score * 0.5 + index_usage_score * 0.3 + (1 - complexity_score) * 0.2)
        
        if overall_score >= 0.8:
            return 'excellent'
        elif overall_score >= 0.6:
            return 'good'
        elif overall_score >= 0.4:
            return 'fair'
        else:
            return 'poor'
    
    def get_analysis_summary(self, result: QueryAnalysisResult) -> Dict[str, Any]:
        """
        Get a summary of query analysis results.
        
        Args:
            result: Query analysis result
            
        Returns:
            Dict[str, Any]: Analysis summary
        """
        return {
            'query': result.query,
            'timestamp': result.analysis_timestamp,
            'overall_quality': result.overall_quality,
            'scores': {
                'performance': result.performance_score,
                'index_usage': result.index_usage_score,
                'complexity': result.complexity_score
            },
            'metrics': asdict(result.metrics),
            'recommendations_count': len(result.recommendations),
            'high_priority_recommendations': len([r for r in result.recommendations if r.priority == 'high']),
            'plan_nodes_count': len(result.plan_nodes)
        }
    
    def compare_queries(self, results: List[QueryAnalysisResult]) -> Dict[str, Any]:
        """
        Compare multiple query analysis results.
        
        Args:
            results: List of query analysis results
            
        Returns:
            Dict[str, Any]: Comparison summary
        """
        if not results:
            return {}
        
        return {
            'query_count': len(results),
            'best_performance': max(results, key=lambda r: r.performance_score),
            'best_index_usage': max(results, key=lambda r: r.index_usage_score),
            'lowest_complexity': min(results, key=lambda r: r.complexity_score),
            'average_scores': {
                'performance': sum(r.performance_score for r in results) / len(results),
                'index_usage': sum(r.index_usage_score for r in results) / len(results),
                'complexity': sum(r.complexity_score for r in results) / len(results)
            },
            'quality_distribution': {
                'excellent': len([r for r in results if r.overall_quality == 'excellent']),
                'good': len([r for r in results if r.overall_quality == 'good']),
                'fair': len([r for r in results if r.overall_quality == 'fair']),
                'poor': len([r for r in results if r.overall_quality == 'poor'])
            }
        }


def main() -> None:
    """Test the query analyzer functionality."""
    logger = get_logger()
    logger.info("Testing query analyzer...")
    
    try:
        analyzer = QueryAnalyzer()
        
        # Test queries
        test_queries = [
            "SELECT COUNT(*) FROM customers",
            "SELECT * FROM customers WHERE country = 'Germany'",
            "SELECT c.company_name, COUNT(o.order_id) FROM customers c JOIN orders o ON c.customer_id = o.customer_id GROUP BY c.company_name ORDER BY COUNT(o.order_id) DESC"
        ]
        
        results = []
        for query in test_queries:
            try:
                result = analyzer.analyze_query(query)
                results.append(result)
                
                summary = analyzer.get_analysis_summary(result)
                logger.info("✅ Query analysis completed:")
                logger.info(f"   Quality: {summary['overall_quality']}")
                logger.info(f"   Performance: {summary['scores']['performance']:.2f}")
                logger.info(f"   Index Usage: {summary['scores']['index_usage']:.2f}")
                logger.info(f"   Complexity: {summary['scores']['complexity']:.2f}")
                logger.info(f"   Recommendations: {summary['recommendations_count']}")
                
            except QueryAnalysisError as e:
                logger.error(f"❌ Query analysis failed: {e}")
        
        # Compare results
        if len(results) > 1:
            comparison = analyzer.compare_queries(results)
            logger.info("✅ Query comparison completed:")
            logger.info(f"   Best performance: {comparison['best_performance'].query[:50]}...")
            logger.info(f"   Average performance: {comparison['average_scores']['performance']:.2f}")
        
        logger.info("Query analyzer test completed successfully")
        
    except Exception as e:
        logger.error(f"Query analyzer test failed: {e}")


if __name__ == "__main__":
    main()
