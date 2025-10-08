#!/usr/bin/env python3
"""
Startup Script for Text2SQL Analytics System HTTP Server

This script starts the HTTP API server with proper configuration and error handling.
"""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

def main():
    """Start the HTTP server."""
    print("🚀 Starting Text2SQL Analytics System HTTP Server...")
    print("📡 Server will be available at: http://localhost:8000")
    print("📚 API Documentation: http://localhost:8000/docs")
    print("🔍 Health Check: http://localhost:8000/api/v1/health")
    print("\nPress Ctrl+C to stop the server...")
    
    try:
        # Import and run the API server
        from src.api_server import main as api_main
        api_main()
    except KeyboardInterrupt:
        print("\n\n⏹️  Server stopped by user.")
    except Exception as e:
        print(f"\n❌ Server error: {e}")
        print("💡 Make sure:")
        print("   - Database is running (docker-compose up -d)")
        print("   - .env file is configured with GEMINI_API_KEY")
        print("   - All dependencies are installed")
        sys.exit(1)

if __name__ == "__main__":
    main()
