#!/usr/bin/env python3
"""
Simple runner script for the Energy Trading Platform
"""
import uvicorn
import os
import sys
from pathlib import Path

def main():
    """Run the Energy Trading Platform server"""
    
    print("🔋 Starting Energy Trading Platform...")
    print("=" * 50)
    
    # Check if main.py exists
    if not Path("main.py").exists():
        print("❌ Error: main.py not found!")
        print("Please ensure you're in the correct directory.")
        sys.exit(1)
    
    # Create templates directory if it doesn't exist
    templates_dir = Path("templates")
    templates_dir.mkdir(exist_ok=True)
    
    # Create static directory if it doesn't exist
    static_dir = Path("static")
    static_dir.mkdir(exist_ok=True)
    
    print("✅ Directory structure verified")
    print("🚀 Starting server on http://localhost:8000")
    print("📊 Dashboard will be available at: http://localhost:8000")
    print("📚 API docs available at: http://localhost:8000/docs")
    print("=" * 50)
    print("Press Ctrl+C to stop the server")
    print()
    
    try:
        uvicorn.run(
            "main:app",
            host="0.0.0.0",
            port=8000,
            reload=True,
            log_level="info",
            access_log=True
        )
    except KeyboardInterrupt:
        print("\n🛑 Server stopped by user")
    except Exception as e:
        print(f"❌ Error starting server: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
