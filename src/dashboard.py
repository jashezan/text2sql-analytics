#!/usr/bin/env python3
"""
Performance Monitoring Dashboard for the Text2SQL Analytics System.

This module provides a comprehensive dashboard including:
- Real-time performance metrics
- Query execution monitoring
- System health indicators
- Cache performance analytics
- User activity tracking
- Performance trend visualization

Key Features:
- Real-time metrics collection
- Interactive dashboard interface
- Performance alerting
- Historical trend analysis
- System resource monitoring
- Query performance insights

Author: Text2SQL Development Team
Version: 1.0.0
"""

import time
import threading
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
from collections import deque, defaultdict
import statistics

from config import get_logger, get_config
from database import DatabaseManager
from query_history import QueryHistoryManager
from cache_manager import CacheManager


class DashboardError(Exception):
    """Custom exception for dashboard errors."""
    pass


@dataclass
class SystemMetrics:
    """System performance metrics."""
    timestamp: str
    cpu_usage: float
    memory_usage: float
    disk_usage: float
    active_connections: int
    query_queue_size: int
    cache_size: int
    cache_hit_rate: float
    avg_query_time: float
    queries_per_minute: float
    error_rate: float


@dataclass
class QueryMetrics:
    """Query performance metrics."""
    timestamp: str
    total_queries: int
    successful_queries: int
    failed_queries: int
    avg_execution_time: float
    max_execution_time: float
    min_execution_time: float
    cache_hits: int
    cache_misses: int
    unique_users: int
    unique_sessions: int


@dataclass
class PerformanceAlert:
    """Performance alert."""
    alert_id: str
    alert_type: str  # 'performance', 'error', 'resource', 'cache'
    severity: str  # 'low', 'medium', 'high', 'critical'
    message: str
    timestamp: str
    resolved: bool = False
    resolution_time: Optional[str] = None


class PerformanceMonitor:
    """
    Real-time performance monitoring system.
    
    This class provides:
    - Real-time metrics collection
    - Performance alerting
    - Historical data storage
    - System health monitoring
    """
    
    def __init__(self, history_manager: Optional[QueryHistoryManager] = None,
                 cache_manager: Optional[CacheManager] = None,
                 db_manager: Optional[DatabaseManager] = None):
        """
        Initialize the performance monitor.
        
        Args:
            history_manager: Query history manager instance
            cache_manager: Cache manager instance
            db_manager: Database manager instance
        """
        self.logger = get_logger()
        self.config = get_config()
        
        self.history_manager = history_manager or QueryHistoryManager()
        self.cache_manager = cache_manager or CacheManager()
        self.db_manager = db_manager or DatabaseManager()
        
        # Metrics storage
        self.metrics_history = deque(maxlen=1440)  # 24 hours of minute-level data
        self.query_metrics_history = deque(maxlen=1440)
        self.alerts = []
        
        # Real-time counters
        self.query_counters = {
            'total': 0,
            'successful': 0,
            'failed': 0,
            'cache_hits': 0,
            'cache_misses': 0
        }
        
        self.execution_times = deque(maxlen=1000)  # Last 1000 queries
        self.error_messages = defaultdict(int)
        
        # Monitoring thread
        self.monitoring_active = False
        self.monitoring_thread = None
        
        # Alert thresholds
        self.thresholds = {
            'high_error_rate': 0.1,  # 10%
            'slow_query_time': 5.0,  # 5 seconds
            'low_cache_hit_rate': 0.5,  # 50%
            'high_memory_usage': 0.8,  # 80%
            'high_cpu_usage': 0.8,  # 80%
            'low_disk_space': 0.9  # 90%
        }
        
        self.logger.info("PerformanceMonitor initialized successfully")
    
    def start_monitoring(self, interval: int = 60) -> None:
        """
        Start real-time monitoring.
        
        Args:
            interval: Monitoring interval in seconds
        """
        if self.monitoring_active:
            self.logger.warning("Monitoring is already active")
            return
        
        self.monitoring_active = True
        self.monitoring_thread = threading.Thread(
            target=self._monitoring_loop,
            args=(interval,),
            daemon=True
        )
        self.monitoring_thread.start()
        self.logger.info(f"Performance monitoring started (interval: {interval}s)")
    
    def stop_monitoring(self) -> None:
        """Stop real-time monitoring."""
        self.monitoring_active = False
        if self.monitoring_thread:
            self.monitoring_thread.join(timeout=5)
        self.logger.info("Performance monitoring stopped")
    
    def _monitoring_loop(self, interval: int) -> None:
        """Main monitoring loop."""
        while self.monitoring_active:
            try:
                # Collect metrics
                system_metrics = self._collect_system_metrics()
                query_metrics = self._collect_query_metrics()
                
                # Store metrics
                self.metrics_history.append(system_metrics)
                self.query_metrics_history.append(query_metrics)
                
                # Check for alerts
                self._check_alerts(system_metrics, query_metrics)
                
                # Reset counters
                self._reset_counters()
                
            except Exception as e:
                self.logger.error(f"Error in monitoring loop: {e}")
            
            time.sleep(interval)
    
    def _collect_system_metrics(self) -> SystemMetrics:
        """Collect system performance metrics."""
        try:
            # Get cache statistics
            cache_stats = self.cache_manager.get_stats()
            
            # Calculate query metrics
            total_queries = self.query_counters['total']
            failed_queries = self.query_counters['failed']
            
            # Calculate rates
            cache_hit_rate = 0.0
            if self.query_counters['cache_hits'] + self.query_counters['cache_misses'] > 0:
                cache_hit_rate = self.query_counters['cache_hits'] / (
                    self.query_counters['cache_hits'] + self.query_counters['cache_misses']
                )
            
            error_rate = 0.0
            if total_queries > 0:
                error_rate = failed_queries / total_queries
            
            # Calculate average query time
            avg_query_time = 0.0
            if self.execution_times:
                avg_query_time = statistics.mean(self.execution_times)
            
            # Simulate system metrics (in real implementation, use psutil or similar)
            cpu_usage = self._get_cpu_usage()
            memory_usage = self._get_memory_usage()
            disk_usage = self._get_disk_usage()
            
            return SystemMetrics(
                timestamp=datetime.now().isoformat(),
                cpu_usage=cpu_usage,
                memory_usage=memory_usage,
                disk_usage=disk_usage,
                active_connections=self._get_active_connections(),
                query_queue_size=0,  # Would be implemented with actual queue
                cache_size=cache_stats.get('cache_size', 0),
                cache_hit_rate=cache_hit_rate,
                avg_query_time=avg_query_time,
                queries_per_minute=total_queries,  # Per monitoring interval
                error_rate=error_rate
            )
            
        except Exception as e:
            self.logger.error(f"Failed to collect system metrics: {e}")
            return SystemMetrics(
                timestamp=datetime.now().isoformat(),
                cpu_usage=0.0,
                memory_usage=0.0,
                disk_usage=0.0,
                active_connections=0,
                query_queue_size=0,
                cache_size=0,
                cache_hit_rate=0.0,
                avg_query_time=0.0,
                queries_per_minute=0.0,
                error_rate=0.0
            )
    
    def _collect_query_metrics(self) -> QueryMetrics:
        """Collect query performance metrics."""
        try:
            # Get recent query history
            recent_queries = self.history_manager.get_query_history(limit=100)
            
            if not recent_queries:
                return QueryMetrics(
                    timestamp=datetime.now().isoformat(),
                    total_queries=0,
                    successful_queries=0,
                    failed_queries=0,
                    avg_execution_time=0.0,
                    max_execution_time=0.0,
                    min_execution_time=0.0,
                    cache_hits=0,
                    cache_misses=0,
                    unique_users=0,
                    unique_sessions=0
                )
            
            # Calculate metrics
            total_queries = len(recent_queries)
            successful_queries = sum(1 for q in recent_queries if q.success)
            failed_queries = total_queries - successful_queries
            
            execution_times = [q.execution_time for q in recent_queries if q.execution_time > 0]
            avg_execution_time = statistics.mean(execution_times) if execution_times else 0.0
            max_execution_time = max(execution_times) if execution_times else 0.0
            min_execution_time = min(execution_times) if execution_times else 0.0
            
            cache_hits = sum(1 for q in recent_queries if q.cache_hit)
            cache_misses = total_queries - cache_hits
            
            unique_users = len(set(q.user_id for q in recent_queries if q.user_id))
            unique_sessions = len(set(q.session_id for q in recent_queries if q.session_id))
            
            return QueryMetrics(
                timestamp=datetime.now().isoformat(),
                total_queries=total_queries,
                successful_queries=successful_queries,
                failed_queries=failed_queries,
                avg_execution_time=avg_execution_time,
                max_execution_time=max_execution_time,
                min_execution_time=min_execution_time,
                cache_hits=cache_hits,
                cache_misses=cache_misses,
                unique_users=unique_users,
                unique_sessions=unique_sessions
            )
            
        except Exception as e:
            self.logger.error(f"Failed to collect query metrics: {e}")
            return QueryMetrics(
                timestamp=datetime.now().isoformat(),
                total_queries=0,
                successful_queries=0,
                failed_queries=0,
                avg_execution_time=0.0,
                max_execution_time=0.0,
                min_execution_time=0.0,
                cache_hits=0,
                cache_misses=0,
                unique_users=0,
                unique_sessions=0
            )
    
    def _get_cpu_usage(self) -> float:
        """Get CPU usage percentage (simulated)."""
        # In real implementation, use psutil.cpu_percent()
        import random
        return random.uniform(0.1, 0.8)
    
    def _get_memory_usage(self) -> float:
        """Get memory usage percentage (simulated)."""
        # In real implementation, use psutil.virtual_memory().percent
        import random
        return random.uniform(0.2, 0.7)
    
    def _get_disk_usage(self) -> float:
        """Get disk usage percentage (simulated)."""
        # In real implementation, use psutil.disk_usage('/').percent
        import random
        return random.uniform(0.3, 0.6)
    
    def _get_active_connections(self) -> int:
        """Get number of active database connections."""
        try:
            # In real implementation, query database for active connections
            return 5  # Simulated
        except Exception as e:
            self.logger.error(f"Failed to get active connections: {e}")
            return 0
    
    def _check_alerts(self, system_metrics: SystemMetrics, query_metrics: QueryMetrics) -> None:
        """Check for performance alerts."""
        current_time = datetime.now().isoformat()
        
        # Check error rate
        if system_metrics.error_rate > self.thresholds['high_error_rate']:
            self._create_alert(
                alert_type='error',
                severity='high',
                message=f"High error rate: {system_metrics.error_rate:.1%}",
                timestamp=current_time
            )
        
        # Check query performance
        if system_metrics.avg_query_time > self.thresholds['slow_query_time']:
            self._create_alert(
                alert_type='performance',
                severity='medium',
                message=f"Slow query performance: {system_metrics.avg_query_time:.2f}s average",
                timestamp=current_time
            )
        
        # Check cache performance
        if system_metrics.cache_hit_rate < self.thresholds['low_cache_hit_rate']:
            self._create_alert(
                alert_type='cache',
                severity='low',
                message=f"Low cache hit rate: {system_metrics.cache_hit_rate:.1%}",
                timestamp=current_time
            )
        
        # Check system resources
        if system_metrics.memory_usage > self.thresholds['high_memory_usage']:
            self._create_alert(
                alert_type='resource',
                severity='high',
                message=f"High memory usage: {system_metrics.memory_usage:.1%}",
                timestamp=current_time
            )
        
        if system_metrics.cpu_usage > self.thresholds['high_cpu_usage']:
            self._create_alert(
                alert_type='resource',
                severity='medium',
                message=f"High CPU usage: {system_metrics.cpu_usage:.1%}",
                timestamp=current_time
            )
        
        if system_metrics.disk_usage > self.thresholds['low_disk_space']:
            self._create_alert(
                alert_type='resource',
                severity='critical',
                message=f"Low disk space: {system_metrics.disk_usage:.1%} used",
                timestamp=current_time
            )
    
    def _create_alert(self, alert_type: str, severity: str, message: str, timestamp: str) -> None:
        """Create a new performance alert."""
        alert_id = f"{alert_type}_{severity}_{int(time.time())}"
        
        # Check if similar alert already exists
        for alert in self.alerts:
            if (alert.alert_type == alert_type and 
                alert.severity == severity and 
                alert.message == message and 
                not alert.resolved):
                return  # Don't create duplicate alerts
        
        alert = PerformanceAlert(
            alert_id=alert_id,
            alert_type=alert_type,
            severity=severity,
            message=message,
            timestamp=timestamp
        )
        
        self.alerts.append(alert)
        self.logger.warning(f"Performance alert: {message}")
    
    def _reset_counters(self) -> None:
        """Reset query counters for next monitoring interval."""
        self.query_counters = {
            'total': 0,
            'successful': 0,
            'failed': 0,
            'cache_hits': 0,
            'cache_misses': 0
        }
    
    def record_query_execution(self, success: bool, execution_time: float, 
                             cache_hit: bool = False, error_message: Optional[str] = None) -> None:
        """Record a query execution for monitoring."""
        self.query_counters['total'] += 1
        
        if success:
            self.query_counters['successful'] += 1
            self.execution_times.append(execution_time)
        else:
            self.query_counters['failed'] += 1
            if error_message:
                self.error_messages[error_message] += 1
        
        if cache_hit:
            self.query_counters['cache_hits'] += 1
        else:
            self.query_counters['cache_misses'] += 1
    
    def get_current_metrics(self) -> Dict[str, Any]:
        """Get current system metrics."""
        if not self.metrics_history:
            return {}
        
        latest_metrics = self.metrics_history[-1]
        return asdict(latest_metrics)
    
    def get_metrics_history(self, hours: int = 24) -> List[Dict[str, Any]]:
        """Get metrics history for specified hours."""
        cutoff_time = datetime.now() - timedelta(hours=hours)
        
        filtered_metrics = []
        for metrics in self.metrics_history:
            metrics_time = datetime.fromisoformat(metrics.timestamp)
            if metrics_time >= cutoff_time:
                filtered_metrics.append(asdict(metrics))
        
        return filtered_metrics
    
    def get_query_metrics_history(self, hours: int = 24) -> List[Dict[str, Any]]:
        """Get query metrics history for specified hours."""
        cutoff_time = datetime.now() - timedelta(hours=hours)
        
        filtered_metrics = []
        for metrics in self.query_metrics_history:
            metrics_time = datetime.fromisoformat(metrics.timestamp)
            if metrics_time >= cutoff_time:
                filtered_metrics.append(asdict(metrics))
        
        return filtered_metrics
    
    def get_active_alerts(self) -> List[Dict[str, Any]]:
        """Get active (unresolved) alerts."""
        active_alerts = [alert for alert in self.alerts if not alert.resolved]
        return [asdict(alert) for alert in active_alerts]
    
    def resolve_alert(self, alert_id: str) -> bool:
        """Resolve an alert."""
        for alert in self.alerts:
            if alert.alert_id == alert_id and not alert.resolved:
                alert.resolved = True
                alert.resolution_time = datetime.now().isoformat()
                self.logger.info(f"Alert resolved: {alert_id}")
                return True
        return False
    
    def get_performance_summary(self) -> Dict[str, Any]:
        """Get comprehensive performance summary."""
        try:
            # Get current metrics
            current_metrics = self.get_current_metrics()
            
            # Get recent trends (last hour)
            recent_metrics = self.get_metrics_history(hours=1)
            
            # Calculate trends
            trends = {}
            if len(recent_metrics) >= 2:
                latest = recent_metrics[-1]
                previous = recent_metrics[-2]
                
                trends = {
                    'cpu_trend': latest['cpu_usage'] - previous['cpu_usage'],
                    'memory_trend': latest['memory_usage'] - previous['memory_usage'],
                    'query_time_trend': latest['avg_query_time'] - previous['avg_query_time'],
                    'cache_hit_rate_trend': latest['cache_hit_rate'] - previous['cache_hit_rate']
                }
            
            # Get system health
            health_status = self._calculate_health_status(current_metrics)
            
            # Get top errors
            top_errors = sorted(
                self.error_messages.items(),
                key=lambda x: x[1],
                reverse=True
            )[:5]
            
            return {
                'current_metrics': current_metrics,
                'trends': trends,
                'health_status': health_status,
                'active_alerts': len(self.get_active_alerts()),
                'top_errors': [{'error': error, 'count': count} for error, count in top_errors],
                'monitoring_active': self.monitoring_active,
                'last_updated': datetime.now().isoformat()
            }
            
        except Exception as e:
            self.logger.error(f"Failed to get performance summary: {e}")
            return {}
    
    def _calculate_health_status(self, metrics: Dict[str, Any]) -> str:
        """Calculate overall system health status."""
        if not metrics:
            return 'unknown'
        
        # Check critical thresholds
        if (metrics.get('error_rate', 0) > 0.2 or 
            metrics.get('memory_usage', 0) > 0.9 or
            metrics.get('disk_usage', 0) > 0.95):
            return 'critical'
        
        # Check warning thresholds
        if (metrics.get('error_rate', 0) > 0.1 or
            metrics.get('avg_query_time', 0) > 3.0 or
            metrics.get('cache_hit_rate', 0) < 0.3 or
            metrics.get('memory_usage', 0) > 0.8 or
            metrics.get('cpu_usage', 0) > 0.8):
            return 'warning'
        
        # Check good thresholds
        if (metrics.get('error_rate', 0) < 0.05 and
            metrics.get('avg_query_time', 0) < 1.0 and
            metrics.get('cache_hit_rate', 0) > 0.7 and
            metrics.get('memory_usage', 0) < 0.7 and
            metrics.get('cpu_usage', 0) < 0.7):
            return 'excellent'
        
        return 'good'


class Dashboard:
    """
    Interactive dashboard for performance monitoring.
    
    This class provides:
    - Dashboard data aggregation
    - Real-time updates
    - Performance visualization data
    - Alert management
    """
    
    def __init__(self, monitor: Optional[PerformanceMonitor] = None):
        """
        Initialize the dashboard.
        
        Args:
            monitor: Performance monitor instance
        """
        self.logger = get_logger()
        self.monitor = monitor or PerformanceMonitor()
        
        self.logger.info("Dashboard initialized successfully")
    
    def get_dashboard_data(self) -> Dict[str, Any]:
        """Get comprehensive dashboard data."""
        try:
            # Get performance summary
            performance_summary = self.monitor.get_performance_summary()
            
            # Get recent query history for basic patterns
            # Note: recent_queries would be used for pattern analysis (future implementation)
            patterns = []  # Placeholder for future pattern analysis implementation
            
            # Get learning insights (if available)
            insights = []  # Method not implemented yet
            
            # Get performance trends (if available)
            try:
                # Use existing metrics history to calculate basic trends
                metrics_history = self.monitor.get_metrics_history(hours=24 * 7)  # 7 days
                if len(metrics_history) > 1:
                    trends = self._calculate_basic_trends(metrics_history)
                else:
                    trends = {}
            except Exception:
                trends = {}  # Failed to calculate trends
            
            # Get cache statistics
            cache_stats = self.monitor.cache_manager.get_stats()
            
            return {
                'performance': performance_summary,
                'patterns': [
                    {
                        'type': pattern.pattern_type,
                        'frequency': pattern.frequency,
                        'avg_performance': pattern.avg_performance,
                        'success_rate': pattern.success_rate
                    }
                    for pattern in patterns
                ],
                'insights': [
                    {
                        'type': insight.insight_type,
                        'description': insight.description,
                        'confidence': insight.confidence,
                        'recommendations': insight.recommendations
                    }
                    for insight in insights
                ],
                'trends': trends,
                'cache': cache_stats,
                'timestamp': datetime.now().isoformat()
            }
        except Exception as e:
            self.logger.error(f"Failed to get dashboard data: {e}")
            return {}
    
    def _calculate_basic_trends(self, metrics_history: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Calculate basic performance trends from metrics history."""
        try:
            if len(metrics_history) < 2:
                return {}
            
            # Calculate trends for key metrics
            first_half = metrics_history[:len(metrics_history)//2]
            second_half = metrics_history[len(metrics_history)//2:]
            
            def avg_metric(data: List[Dict[str, Any]], metric: str) -> float:
                values = [d.get(metric, 0) for d in data if d.get(metric) is not None]
                return sum(values) / len(values) if values else 0
            
            trends = {}
            for metric in ['cpu_usage', 'memory_usage', 'avg_query_time', 'error_rate', 'cache_hit_rate']:
                first_avg = avg_metric(first_half, metric)
                second_avg = avg_metric(second_half, metric)
                trends[f'{metric}_trend'] = second_avg - first_avg
            
            return trends
        except Exception as e:
            self.logger.error(f"Failed to calculate trends: {e}")
            return {}
    
    def get_real_time_metrics(self) -> Dict[str, Any]:
        """Get real-time metrics for dashboard updates."""
        return {
            'current_metrics': self.monitor.get_current_metrics(),
            'active_alerts': self.monitor.get_active_alerts(),
            'timestamp': datetime.now().isoformat()
        }
    
    def get_historical_data(self, metric: str, hours: int = 24) -> List[Dict[str, Any]]:
        """Get historical data for a specific metric."""
        try:
            if metric in ['cpu_usage', 'memory_usage', 'disk_usage', 'cache_hit_rate', 'avg_query_time']:
                return self.monitor.get_metrics_history(hours=hours)
            elif metric in ['total_queries', 'successful_queries', 'failed_queries']:
                return self.monitor.get_query_metrics_history(hours=hours)
            else:
                return []
        except Exception as e:
            self.logger.error(f"Failed to get historical data for {metric}: {e}")
            return []


def main() -> None:
    """Test the performance monitoring dashboard."""
    logger = get_logger()
    logger.info("Testing performance monitoring dashboard...")
    
    try:
        # Initialize components
        monitor = PerformanceMonitor()
        dashboard = Dashboard(monitor)
        
        # Start monitoring
        monitor.start_monitoring(interval=10)  # 10 second intervals for testing
        
        # Simulate some query executions
        for i in range(5):
            monitor.record_query_execution(
                success=True,
                execution_time=0.5 + i * 0.1,
                cache_hit=(i % 2 == 0)
            )
        
        # Record a failed query
        monitor.record_query_execution(
            success=False,
            execution_time=0.0,
            error_message="Query timeout"
        )
        
        # Wait for monitoring to collect data
        time.sleep(15)
        
        # Test dashboard data
        dashboard_data = dashboard.get_dashboard_data()
        logger.info(f"✅ Dashboard data retrieved: {len(dashboard_data)} sections")
        
        # Test real-time metrics
        real_time_metrics = dashboard.get_real_time_metrics()
        logger.info(f"✅ Real-time metrics retrieved: {len(real_time_metrics)} metrics")
        
        # Test performance summary
        performance_summary = monitor.get_performance_summary()
        logger.info(f"✅ Performance summary retrieved: {performance_summary.get('health_status', 'unknown')} status")
        
        # Test alerts
        active_alerts = monitor.get_active_alerts()
        logger.info(f"✅ Active alerts: {len(active_alerts)}")
        
        # Test historical data
        historical_data = dashboard.get_historical_data('cpu_usage', hours=1)
        logger.info(f"✅ Historical data retrieved: {len(historical_data)} data points")
        
        # Stop monitoring
        monitor.stop_monitoring()
        
        logger.info("Performance monitoring dashboard test completed successfully")
        
    except Exception as e:
        logger.error(f"Performance monitoring dashboard test failed: {e}")


if __name__ == "__main__":
    main()
