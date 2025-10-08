#!/usr/bin/env python3
"""
Streamlit Dashboard for Text2SQL Analytics System.

This module provides an interactive web dashboard for:
- Real-time performance monitoring
- Query execution analytics
- System health indicators
- Cache performance metrics
- User activity tracking
- Performance trend visualization

Key Features:
- Real-time metrics display
- Interactive charts and graphs
- Performance alerting
- Historical trend analysis
- System resource monitoring
- Query performance insights

Author: Text2SQL Development Team
Version: 1.0.0
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime
import time

# Import our modules
import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent / "src"))

from dashboard import Dashboard, PerformanceMonitor
from query_history import QueryHistoryManager
from cache_manager import CacheManager
from database import DatabaseManager


# Page configuration
st.set_page_config(
    page_title="Text2SQL Analytics Dashboard",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        color: #1f77b4;
        text-align: center;
        margin-bottom: 2rem;
    }
    .metric-card {
        background-color: #f0f2f6;
        padding: 1rem;
        border-radius: 0.5rem;
        border-left: 4px solid #1f77b4;
    }
    .alert-high {
        background-color: #ffebee;
        border-left: 4px solid #f44336;
        padding: 1rem;
        border-radius: 0.5rem;
        margin: 0.5rem 0;
    }
    .alert-medium {
        background-color: #fff3e0;
        border-left: 4px solid #ff9800;
        padding: 1rem;
        border-radius: 0.5rem;
        margin: 0.5rem 0;
    }
    .alert-low {
        background-color: #e8f5e8;
        border-left: 4px solid #4caf50;
        padding: 1rem;
        border-radius: 0.5rem;
        margin: 0.5rem 0;
    }
</style>
""", unsafe_allow_html=True)


@st.cache_resource
def initialize_components():
    """Initialize dashboard components with caching."""
    try:
        monitor = PerformanceMonitor()
        dashboard = Dashboard(monitor)
        history_manager = QueryHistoryManager()
        cache_manager = CacheManager()
        db_manager = DatabaseManager()
        
        return monitor, dashboard, history_manager, cache_manager, db_manager
    except Exception as e:
        st.error(f"Failed to initialize components: {e}")
        return None, None, None, None, None


def display_header():
    """Display the main header."""
    st.markdown('<h1 class="main-header">📊 Text2SQL Analytics Dashboard</h1>', unsafe_allow_html=True)


def display_system_overview(monitor, dashboard):
    """Display system overview metrics."""
    st.subheader("🔍 System Overview")
    
    try:
        # Get current metrics
        current_metrics = monitor.get_current_metrics()
        performance_summary = monitor.get_performance_summary()
        
        if not current_metrics:
            st.warning("No metrics available. Start monitoring to see data.")
            return
        
        # Create columns for metrics
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric(
                label="System Health",
                value=performance_summary.get('health_status', 'unknown').title(),
                delta=None
            )
        
        with col2:
            st.metric(
                label="Active Alerts",
                value=performance_summary.get('active_alerts', 0),
                delta=None
            )
        
        with col3:
            st.metric(
                label="Cache Hit Rate",
                value=f"{current_metrics.get('cache_hit_rate', 0):.1%}",
                delta=None
            )
        
        with col4:
            st.metric(
                label="Avg Query Time",
                value=f"{current_metrics.get('avg_query_time', 0):.3f}s",
                delta=None
            )
        
        # Display health status with color coding
        health_status = performance_summary.get('health_status', 'unknown')
        if health_status == 'excellent':
            st.success("🟢 System is running optimally")
        elif health_status == 'good':
            st.info("🔵 System is running well")
        elif health_status == 'warning':
            st.warning("🟡 System performance needs attention")
        elif health_status == 'critical':
            st.error("🔴 System requires immediate attention")
        else:
            st.info("⚪ System status unknown")
            
    except Exception as e:
        st.error(f"Error displaying system overview: {e}")


def display_performance_metrics(monitor):
    """Display performance metrics charts."""
    st.subheader("📈 Performance Metrics")
    
    try:
        # Get metrics history
        metrics_history = monitor.get_metrics_history(hours=24)
        
        if not metrics_history:
            st.warning("No performance data available.")
            return
        
        # Convert to DataFrame
        df = pd.DataFrame(metrics_history)
        df['timestamp'] = pd.to_datetime(df['timestamp'])
        
        # Create tabs for different metrics
        tab1, tab2, tab3, tab4 = st.tabs(["System Resources", "Query Performance", "Cache Performance", "Error Rates"])
        
        with tab1:
            # System resources chart
            fig = go.Figure()
            fig.add_trace(go.Scatter(
                x=df['timestamp'],
                y=df['cpu_usage'] * 100,
                mode='lines',
                name='CPU Usage (%)',
                line=dict(color='#1f77b4')
            ))
            fig.add_trace(go.Scatter(
                x=df['timestamp'],
                y=df['memory_usage'] * 100,
                mode='lines',
                name='Memory Usage (%)',
                line=dict(color='#ff7f0e')
            ))
            fig.add_trace(go.Scatter(
                x=df['timestamp'],
                y=df['disk_usage'] * 100,
                mode='lines',
                name='Disk Usage (%)',
                line=dict(color='#2ca02c')
            ))
            
            fig.update_layout(
                title="System Resource Usage",
                xaxis_title="Time",
                yaxis_title="Usage (%)",
                hovermode='x unified'
            )
            st.plotly_chart(fig, use_container_width=True)
        
        with tab2:
            # Query performance chart
            fig = go.Figure()
            fig.add_trace(go.Scatter(
                x=df['timestamp'],
                y=df['avg_query_time'],
                mode='lines',
                name='Average Query Time (s)',
                line=dict(color='#d62728')
            ))
            fig.add_trace(go.Scatter(
                x=df['timestamp'],
                y=df['queries_per_minute'],
                mode='lines',
                name='Queries per Minute',
                line=dict(color='#9467bd')
            ))
            
            fig.update_layout(
                title="Query Performance",
                xaxis_title="Time",
                yaxis_title="Performance Metrics",
                hovermode='x unified'
            )
            st.plotly_chart(fig, use_container_width=True)
        
        with tab3:
            # Cache performance chart
            fig = go.Figure()
            fig.add_trace(go.Scatter(
                x=df['timestamp'],
                y=df['cache_hit_rate'] * 100,
                mode='lines',
                name='Cache Hit Rate (%)',
                line=dict(color='#8c564b')
            ))
            fig.add_trace(go.Scatter(
                x=df['timestamp'],
                y=df['cache_size'],
                mode='lines',
                name='Cache Size',
                line=dict(color='#e377c2')
            ))
            
            fig.update_layout(
                title="Cache Performance",
                xaxis_title="Time",
                yaxis_title="Cache Metrics",
                hovermode='x unified'
            )
            st.plotly_chart(fig, use_container_width=True)
        
        with tab4:
            # Error rates chart
            fig = go.Figure()
            fig.add_trace(go.Scatter(
                x=df['timestamp'],
                y=df['error_rate'] * 100,
                mode='lines',
                name='Error Rate (%)',
                line=dict(color='#bcbd22')
            ))
            
            fig.update_layout(
                title="Error Rates",
                xaxis_title="Time",
                yaxis_title="Error Rate (%)",
                hovermode='x unified'
            )
            st.plotly_chart(fig, use_container_width=True)
            
    except Exception as e:
        st.error(f"Error displaying performance metrics: {e}")


def display_alerts(monitor):
    """Display active alerts."""
    st.subheader("🚨 Active Alerts")
    
    try:
        alerts = monitor.get_active_alerts()
        
        if not alerts:
            st.success("✅ No active alerts")
            return
        
        # Group alerts by severity
        high_alerts = [alert for alert in alerts if alert['severity'] == 'high' or alert['severity'] == 'critical']
        medium_alerts = [alert for alert in alerts if alert['severity'] == 'medium']
        low_alerts = [alert for alert in alerts if alert['severity'] == 'low']
        
        # Display high priority alerts
        if high_alerts:
            st.markdown("### 🔴 High Priority")
            for alert in high_alerts:
                st.markdown(f"""
                <div class="alert-high">
                    <strong>{alert['alert_type'].title()}</strong><br>
                    {alert['message']}<br>
                    <small>Time: {alert['timestamp']}</small>
                </div>
                """, unsafe_allow_html=True)
        
        # Display medium priority alerts
        if medium_alerts:
            st.markdown("### 🟡 Medium Priority")
            for alert in medium_alerts:
                st.markdown(f"""
                <div class="alert-medium">
                    <strong>{alert['alert_type'].title()}</strong><br>
                    {alert['message']}<br>
                    <small>Time: {alert['timestamp']}</small>
                </div>
                """, unsafe_allow_html=True)
        
        # Display low priority alerts
        if low_alerts:
            st.markdown("### 🟢 Low Priority")
            for alert in low_alerts:
                st.markdown(f"""
                <div class="alert-low">
                    <strong>{alert['alert_type'].title()}</strong><br>
                    {alert['message']}<br>
                    <small>Time: {alert['timestamp']}</small>
                </div>
                """, unsafe_allow_html=True)
                
    except Exception as e:
        st.error(f"Error displaying alerts: {e}")


def display_query_analytics(history_manager):
    """Display query analytics."""
    st.subheader("📊 Query Analytics")
    
    try:
        # Get query patterns
        patterns = history_manager.analyze_query_patterns(days_back=7)
        
        if not patterns:
            st.warning("No query patterns available.")
            return
        
        # Create patterns DataFrame
        patterns_df = pd.DataFrame([
            {
                'Pattern Type': pattern.pattern_type.title(),
                'Frequency': pattern.frequency,
                'Success Rate': f"{pattern.success_rate:.1%}",
                'Avg Performance': f"{pattern.avg_performance:.2f}",
                'Avg Execution Time': f"{pattern.avg_execution_time:.3f}s"
            }
            for pattern in patterns
        ])
        
        # Display patterns table
        st.dataframe(patterns_df, use_container_width=True)
        
        # Create patterns chart
        fig = px.bar(
            patterns_df,
            x='Pattern Type',
            y='Frequency',
            title='Query Pattern Frequency',
            color='Avg Performance',
            color_continuous_scale='Viridis'
        )
        st.plotly_chart(fig, use_container_width=True)
        
        # Display learning insights
        st.markdown("### 💡 Learning Insights")
        insights = history_manager.get_learning_insights(days_back=7)
        
        if insights:
            for insight in insights:
                with st.expander(f"{insight.insight_type.title()} - Confidence: {insight.confidence:.1%}"):
                    st.write(insight.description)
                    st.markdown("**Recommendations:**")
                    for rec in insight.recommendations:
                        st.write(f"• {rec}")
        else:
            st.info("No insights available yet. More data needed for analysis.")
            
    except Exception as e:
        st.error(f"Error displaying query analytics: {e}")


def display_cache_analytics(cache_manager):
    """Display cache analytics."""
    st.subheader("💾 Cache Analytics")
    
    try:
        # Get cache statistics
        cache_stats = cache_manager.get_stats()
        
        if not cache_stats:
            st.warning("No cache statistics available.")
            return
        
        # Display cache metrics
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric(
                label="Cache Hits",
                value=cache_stats.get('hits', 0),
                delta=None
            )
        
        with col2:
            st.metric(
                label="Cache Misses",
                value=cache_stats.get('misses', 0),
                delta=None
            )
        
        with col3:
            st.metric(
                label="Hit Rate",
                value=f"{cache_stats.get('hit_rate', 0):.1%}",
                delta=None
            )
        
        with col4:
            st.metric(
                label="Cache Size",
                value=cache_stats.get('cache_size', 0),
                delta=None
            )
        
        # Display cache entries
        st.markdown("### 📋 Recent Cache Entries")
        cache_entries = cache_manager.get_cache_entries(limit=10)
        
        if cache_entries:
            entries_df = pd.DataFrame([
                {
                    'Key': entry.get('key', '')[:50] + '...' if len(entry.get('key', '')) > 50 else entry.get('key', ''),
                    'Created': entry.get('created_at', ''),
                    'Expires': entry.get('expires_at', ''),
                    'Access Count': entry.get('access_count', 0),
                    'Last Accessed': entry.get('last_accessed', '')
                }
                for entry in cache_entries
            ])
            st.dataframe(entries_df, use_container_width=True)
        else:
            st.info("No cache entries available.")
            
    except Exception as e:
        st.error(f"Error displaying cache analytics: {e}")


def display_system_health(db_manager):
    """Display system health indicators."""
    st.subheader("🏥 System Health")
    
    try:
        # Test database connection
        if db_manager.test_connection():
            st.success("✅ Database connection healthy")
        else:
            st.error("❌ Database connection failed")
        
        # Get table information
        table_info = db_manager.get_table_info()
        if table_info and 'tables' in table_info:
            st.info(f"📊 Database contains {len(table_info['tables'])} tables")
            
            # Display table information
            tables_df = pd.DataFrame(table_info['tables'])
            st.dataframe(tables_df, use_container_width=True)
        else:
            st.warning("No table information available")
            
    except Exception as e:
        st.error(f"Error checking system health: {e}")


def main():
    """Main dashboard application."""
    display_header()
    
    # Initialize components
    monitor, dashboard, history_manager, cache_manager, db_manager = initialize_components()
    
    if not all([monitor, dashboard, history_manager, cache_manager, db_manager]):
        st.error("Failed to initialize dashboard components. Please check the system configuration.")
        return
    
    # Start monitoring if not already started
    if monitor and not monitor.monitoring_active:
        if st.button("Start Monitoring"):
            monitor.start_monitoring(interval=60)
            st.success("Monitoring started!")
            st.rerun()
    
    # Sidebar controls
    with st.sidebar:
        st.header("🎛️ Dashboard Controls")
        
        # Auto-refresh toggle
        auto_refresh = st.checkbox("Auto Refresh", value=True)
        if auto_refresh:
            refresh_interval = st.slider("Refresh Interval (seconds)", 10, 300, 60)
            time.sleep(refresh_interval)
            st.rerun()
        
        # Manual refresh button
        if st.button("🔄 Refresh Now"):
            st.rerun()
        
        # Monitoring controls
        st.header("📊 Monitoring")
        if monitor and monitor.monitoring_active:
            st.success("✅ Monitoring Active")
            if st.button("⏹️ Stop Monitoring"):
                monitor.stop_monitoring()
                st.success("Monitoring stopped!")
                st.rerun()
        else:
            st.warning("⚠️ Monitoring Inactive")
            if monitor and st.button("▶️ Start Monitoring"):
                monitor.start_monitoring(interval=60)
                st.success("Monitoring started!")
                st.rerun()
        
        # Cache controls
        st.header("💾 Cache Management")
        if st.button("🗑️ Clear Cache"):
            if cache_manager:
                deleted_count = cache_manager.clear()
                st.success(f"Cleared {deleted_count} cache entries!")
            else:
                st.error("Cache manager not available")
        
        # System info
        st.header("ℹ️ System Info")
        try:
            if monitor and hasattr(monitor, 'monitoring_active') and monitor.monitoring_active:
                st.write("**Status:** Monitoring Active")
            else:
                st.write("**Status:** Monitoring Inactive")
        except Exception:
            st.write("**Status:** Unknown")
        st.write(f"**Last Update:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    # Main dashboard content
    tab1, tab2, tab3, tab4, tab5 = st.tabs([
        "📊 Overview", "📈 Performance", "🚨 Alerts", "📊 Analytics", "💾 Cache"
    ])
    
    with tab1:
        display_system_overview(monitor, dashboard)
        display_system_health(db_manager)
    
    with tab2:
        display_performance_metrics(monitor)
    
    with tab3:
        display_alerts(monitor)
    
    with tab4:
        display_query_analytics(history_manager)
    
    with tab5:
        display_cache_analytics(cache_manager)


if __name__ == "__main__":
    main()
