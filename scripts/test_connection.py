#!/usr/bin/env python3
"""
Test database and Ollama connections for Erica AI Course Tutor
"""

import os
import sys
import psycopg2
import requests
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

def test_database():
    """Test PostgreSQL connection"""
    print("Testing PostgreSQL connection...")
    try:
        conn = psycopg2.connect(
            host="localhost",
            port=5432,
            database="erica_db",
            user="erica",
            password=os.getenv("DB_PASSWORD", "erica_password")
        )
        cur = conn.cursor()
        
        # Test basic query
        cur.execute("SELECT version();")
        version = cur.fetchone()[0]
        print(f"✓ PostgreSQL connected: {version.split(',')[0]}")
        
        # Test pgvector extension
        cur.execute("SELECT extversion FROM pg_extension WHERE extname = 'vector';")
        vector_version = cur.fetchone()[0]
        print(f"✓ pgvector extension: v{vector_version}")
        
        # Count tables
        cur.execute("""
            SELECT COUNT(*) FROM information_schema.tables 
            WHERE table_schema = 'public' AND table_type = 'BASE TABLE';
        """)
        table_count = cur.fetchone()[0]
        print(f"✓ Database tables: {table_count}")
        
        cur.close()
        conn.close()
        return True
    except Exception as e:
        print(f"✗ Database connection failed: {e}")
        return False

def test_ollama():
    """Test Ollama connection"""
    print("\nTesting Ollama connection...")
    try:
        # Check version
        response = requests.get("http://localhost:11434/api/version", timeout=5)
        if response.status_code == 200:
            version = response.json()["version"]
            print(f"✓ Ollama connected: v{version}")
        
        # List available models
        response = requests.get("http://localhost:11434/api/tags", timeout=5)
        if response.status_code == 200:
            models = response.json().get("models", [])
            print(f"✓ Available models: {len(models)}")
            for model in models:
                print(f"  - {model['name']}")
            
            # Check if qwen2.5:7b is available
            qwen_available = any("qwen2.5:7b" in model["name"] for model in models)
            if qwen_available:
                print("✓ Qwen2.5:7b model is ready")
            else:
                print("⚠ Qwen2.5:7b model not found")
        
        return True
    except Exception as e:
        print(f"✗ Ollama connection failed: {e}")
        return False

def main():
    """Run all connection tests"""
    print("=" * 60)
    print("Erica AI Course Tutor - Connection Test")
    print("=" * 60)
    
    db_ok = test_database()
    ollama_ok = test_ollama()
    
    print("\n" + "=" * 60)
    if db_ok and ollama_ok:
        print("✓ All systems operational!")
        print("=" * 60)
        return 0
    else:
        print("✗ Some systems are not operational")
        print("=" * 60)
        return 1

if __name__ == "__main__":
    sys.exit(main())
