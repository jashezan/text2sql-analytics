#!/usr/bin/env python3
"""
Startup Script for Text2SQL Analytics System Dashboard

This script starts the Streamlit dashboard with proper configuration.
"""

import sys
import subprocess
from pathlib import Path

def main():
    """Start the dashboard."""
    print("🚀 Starting Text2SQL Analytics System Dashboard...")
    print("📊 Dashboard will be available at: http://localhost:8501")
    print("\nPress Ctrl+C to stop the dashboard...")
    
    try:
        # Check if streamlit is available
        try:
            import importlib.util
            if importlib.util.find_spec("streamlit") is None:
                raise ImportError("streamlit not found")
        except ImportError:
            print("❌ Streamlit not found. Installing...")
            subprocess.run([sys.executable, "-m", "pip", "install", "streamlit"], check=True)
        
        # Start the dashboard
        dashboard_file = Path(__file__).parent.parent / "src" / "dashboard_app.py"
        if not dashboard_file.exists():
            print(f"❌ Dashboard file not found: {dashboard_file}")
            sys.exit(1)
        
        subprocess.run([
            sys.executable, "-m", "streamlit", "run", str(dashboard_file)
        ], check=True)
        
    except KeyboardInterrupt:
        print("\n\n⏹️  Dashboard stopped by user.")
    except subprocess.CalledProcessError as e:
        print(f"\n❌ Dashboard error: {e}")
        print("💡 Make sure:")
        print("   - Streamlit is installed (pip install streamlit)")
        print("   - All dependencies are installed")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
