#!/usr/bin/env python3
"""
Database Import Script
Imports data from a SQL dump file into the Erica PostgreSQL database.
"""

import os
import sys
import subprocess
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()


def check_database_connection():
    """Check if the database is accessible."""
    db_password = os.getenv('DB_PASSWORD', 'erica_password')
    db_name = 'erica_db'
    db_user = 'erica'
    db_host = 'localhost'
    db_port = '5432'
    
    env = os.environ.copy()
    env['PGPASSWORD'] = db_password
    
    try:
        cmd = [
            'psql',
            '-h', db_host,
            '-p', db_port,
            '-U', db_user,
            '-d', db_name,
            '-c', 'SELECT 1;'
        ]
        
        subprocess.run(
            cmd,
            env=env,
            capture_output=True,
            text=True,
            check=True
        )
        return True
    except:
        return False


def import_database(import_file, drop_existing=False):
    """Import data from a SQL dump file."""
    
    # Validate import file
    import_path = Path(import_file)
    if not import_path.exists():
        print(f"✗ Import file not found: {import_file}")
        return False
    
    # Get database connection details
    db_password = os.getenv('DB_PASSWORD', 'erica_password')
    db_name = 'erica_db'
    db_user = 'erica'
    db_host = 'localhost'
    db_port = '5432'
    
    # Set environment variable for password
    env = os.environ.copy()
    env['PGPASSWORD'] = db_password
    
    print(f"Importing database from: {import_file}")
    print(f"File size: {import_path.stat().st_size / 1024 / 1024:.2f} MB")
    print()
    
    # Check database connection
    print("Checking database connection...")
    if not check_database_connection():
        print("✗ Cannot connect to database!")
        print("Please ensure:")
        print("  1. Docker container is running: docker-compose up -d postgres")
        print("  2. Database credentials in .env are correct")
        return False
    print("✓ Database connection successful")
    print()
    
    # Warning about data loss
    if drop_existing:
        print("⚠️  WARNING: This will DROP all existing data!")
        response = input("Are you sure you want to continue? (yes/no): ")
        if response.lower() != 'yes':
            print("Import cancelled.")
            return False
        print()
    
    print("Starting import...")
    print("This may take a few moments...")
    print()
    
    try:
        # Run psql to import the dump file
        cmd = [
            'psql',
            '-h', db_host,
            '-p', db_port,
            '-U', db_user,
            '-d', db_name,
            '-f', str(import_path),
            '-v', 'ON_ERROR_STOP=1'  # Stop on first error
        ]
        
        result = subprocess.run(
            cmd,
            env=env,
            capture_output=True,
            text=True,
            check=True
        )
        
        print("✓ Import successful!")
        
        # Show some statistics
        print("\nGathering database statistics...")
        stats = get_database_stats()
        if stats:
            print("\nDatabase Contents:")
            for table, count in stats.items():
                print(f"  {table}: {count} rows")
        
        return True
        
    except subprocess.CalledProcessError as e:
        print(f"✗ Import failed!")
        print(f"Error output:")
        print(e.stderr)
        return False
    except FileNotFoundError:
        print("✗ psql command not found!")
        print("Please install PostgreSQL client tools:")
        print("  Ubuntu/Debian: sudo apt-get install postgresql-client")
        print("  MacOS: brew install postgresql")
        return False
    except Exception as e:
        print(f"✗ Unexpected error: {e}")
        return False


def get_database_stats():
    """Get row counts for all tables."""
    db_password = os.getenv('DB_PASSWORD', 'erica_password')
    db_name = 'erica_db'
    db_user = 'erica'
    db_host = 'localhost'
    db_port = '5432'
    
    env = os.environ.copy()
    env['PGPASSWORD'] = db_password
    
    # Get list of all tables
    tables = [
        'raw_content',
        'concepts',
        'resources',
        'examples',
        'prereq_relationships',
        'explains_relationships',
        'exemplifies_relationships',
        'near_transfer_relationships',
        'nanographrag_chunks',
        'nanographrag_entities',
        'nanographrag_relationships',
        'nanographrag_communities'
    ]
    
    stats = {}
    for table in tables:
        try:
            cmd = [
                'psql',
                '-h', db_host,
                '-p', db_port,
                '-U', db_user,
                '-d', db_name,
                '-t',  # Tuples only (no headers)
                '-c', f'SELECT COUNT(*) FROM {table};'
            ]
            
            result = subprocess.run(
                cmd,
                env=env,
                capture_output=True,
                text=True,
                check=True
            )
            
            count = int(result.stdout.strip())
            stats[table] = count
        except:
            pass
    
    return stats


def list_available_exports():
    """List all available export files."""
    export_dir = Path('data/exports')
    
    if not export_dir.exists():
        print("No exports directory found.")
        return []
    
    export_files = sorted(export_dir.glob('*.sql'), reverse=True)
    
    if not export_files:
        print("No export files found.")
        return []
    
    print("Available export files:")
    print()
    for i, f in enumerate(export_files, 1):
        size_mb = f.stat().st_size / 1024 / 1024
        print(f"  {i}. {f.name}")
        print(f"     Size: {size_mb:.2f} MB")
        print(f"     Path: {f}")
        print()
    
    return export_files


def main():
    """Main entry point."""
    print("=" * 60)
    print("Erica Database Import Tool")
    print("=" * 60)
    print()
    
    # Check arguments
    if len(sys.argv) < 2:
        print("Usage:")
        print("  python scripts/import_database.py <import_file>")
        print("  python scripts/import_database.py --list")
        print()
        print("Options:")
        print("  --list              List available export files")
        print("  --drop-existing     Drop existing data before import")
        print()
        
        # List available exports
        list_available_exports()
        sys.exit(1)
    
    if sys.argv[1] == '--list':
        list_available_exports()
        return
    
    import_file = sys.argv[1]
    drop_existing = '--drop-existing' in sys.argv
    
    # Handle special case: "latest"
    if import_file == 'latest':
        latest_link = Path('data/exports/latest.sql')
        if latest_link.exists():
            import_file = str(latest_link.resolve())
        else:
            print("✗ No 'latest' export found.")
            print("Run: python scripts/export_database.py")
            sys.exit(1)
    
    success = import_database(import_file, drop_existing)
    
    print()
    if success:
        print("Import completed successfully!")
    else:
        print("Import failed. Please check the error messages above.")
        sys.exit(1)


if __name__ == '__main__':
    main()
