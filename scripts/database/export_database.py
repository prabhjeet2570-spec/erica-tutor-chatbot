#!/usr/bin/env python3
"""
Database Export Script
Exports all data from the Erica PostgreSQL database to a SQL dump file.
"""

import os
import sys
import subprocess
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

def export_database():
    """Export the entire database using pg_dump."""
    
    # Get database connection details from environment
    db_password = os.getenv('DB_PASSWORD', 'erica_password')
    db_name = 'erica_db'
    db_user = 'erica'
    db_host = 'localhost'
    db_port = '5432'
    
    # Create exports directory if it doesn't exist
    export_dir = Path('data/exports')
    export_dir.mkdir(parents=True, exist_ok=True)
    
    # Generate filename with timestamp
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    export_file = export_dir / f'erica_db_export_{timestamp}.sql'
    
    # Set environment variable for password
    env = os.environ.copy()
    env['PGPASSWORD'] = db_password
    
    print(f"Exporting database to: {export_file}")
    print("This may take a few moments...")
    
    try:
        # Run pg_dump command
        # --clean: Include DROP statements before CREATE
        # --if-exists: Use IF EXISTS with DROP statements
        # --create: Include CREATE DATABASE statement
        # --inserts: Use INSERT statements instead of COPY (more portable)
        # --column-inserts: Include column names in INSERT statements
        cmd = [
            'pg_dump',
            '-h', db_host,
            '-p', db_port,
            '-U', db_user,
            '-d', db_name,
            '--clean',
            '--if-exists',
            '--inserts',
            '--column-inserts',
            '-f', str(export_file)
        ]
        
        result = subprocess.run(
            cmd,
            env=env,
            capture_output=True,
            text=True,
            check=True
        )
        
        print(f"✓ Export successful!")
        print(f"  File: {export_file}")
        print(f"  Size: {export_file.stat().st_size / 1024 / 1024:.2f} MB")
        
        # Create a latest symlink
        latest_link = export_dir / 'latest.sql'
        if latest_link.exists() or latest_link.is_symlink():
            latest_link.unlink()
        latest_link.symlink_to(export_file.name)
        print(f"  Latest link: {latest_link}")
        
        return True
        
    except subprocess.CalledProcessError as e:
        print(f"✗ Export failed!")
        print(f"Error: {e.stderr}")
        return False
    except FileNotFoundError:
        print("✗ pg_dump command not found!")
        print("Please install PostgreSQL client tools:")
        print("  Ubuntu/Debian: sudo apt-get install postgresql-client")
        print("  MacOS: brew install postgresql")
        return False
    except Exception as e:
        print(f"✗ Unexpected error: {e}")
        return False


def export_data_only():
    """Export only data (no schema) for quick backups."""
    
    # Get database connection details
    db_password = os.getenv('DB_PASSWORD', 'erica_password')
    db_name = 'erica_db'
    db_user = 'erica'
    db_host = 'localhost'
    db_port = '5432'
    
    # Create exports directory
    export_dir = Path('data/exports')
    export_dir.mkdir(parents=True, exist_ok=True)
    
    # Generate filename
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    export_file = export_dir / f'erica_db_data_only_{timestamp}.sql'
    
    # Set environment variable for password
    env = os.environ.copy()
    env['PGPASSWORD'] = db_password
    
    print(f"Exporting data only to: {export_file}")
    
    try:
        # --data-only: Only export data, not schema
        cmd = [
            'pg_dump',
            '-h', db_host,
            '-p', db_port,
            '-U', db_user,
            '-d', db_name,
            '--data-only',
            '--inserts',
            '--column-inserts',
            '-f', str(export_file)
        ]
        
        result = subprocess.run(
            cmd,
            env=env,
            capture_output=True,
            text=True,
            check=True
        )
        
        print(f"✓ Data export successful!")
        print(f"  File: {export_file}")
        print(f"  Size: {export_file.stat().st_size / 1024 / 1024:.2f} MB")
        
        return True
        
    except Exception as e:
        print(f"✗ Data export failed: {e}")
        return False


def main():
    """Main entry point."""
    print("=" * 60)
    print("Erica Database Export Tool")
    print("=" * 60)
    print()
    
    if len(sys.argv) > 1 and sys.argv[1] == '--data-only':
        success = export_data_only()
    else:
        success = export_database()
    
    print()
    if success:
        print("Export completed successfully!")
        print("\nTo import this data, use:")
        print("  python scripts/import_database.py <export_file>")
    else:
        print("Export failed. Please check the error messages above.")
        sys.exit(1)


if __name__ == '__main__':
    main()
