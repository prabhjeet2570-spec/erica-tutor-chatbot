# Database Export and Import Guide

This guide explains how to use the database export and import scripts to transfer data between environments.

## Overview

The Erica project includes two Python scripts for database operations:
- `scripts/export_database.py` - Exports all database data to a SQL file
- `scripts/import_database.py` - Imports data from a SQL file into the database

## Prerequisites

1. **PostgreSQL Client Tools**: You need `pg_dump` and `psql` installed:
   ```bash
   # Ubuntu/Debian
   sudo apt-get install postgresql-client
   
   # MacOS
   brew install postgresql
   ```

2. **Python Dependencies**: Ensure you have the required Python packages:
   ```bash
   pip install python-dotenv
   ```

3. **Database Running**: Ensure the PostgreSQL container is running:
   ```bash
   docker-compose up -d postgres
   ```

## Exporting Database

### Full Export (Schema + Data)

Export everything including schema and data:

```bash
python scripts/export_database.py
```

This creates a timestamped file in `data/exports/` directory:
- File format: `erica_db_export_YYYYMMDD_HHMMSS.sql`
- Includes: Schema definitions, all tables, data, indexes, constraints
- Also creates a symlink: `data/exports/latest.sql` pointing to the most recent export

### Data-Only Export

Export only the data without schema:

```bash
python scripts/export_database.py --data-only
```

This is useful when:
- You only need to transfer data, not schema
- The target database already has the schema set up
- You want smaller backup files

### Export Features

- **Automatic timestamps**: Each export is timestamped for easy tracking
- **Latest symlink**: Quick access to the most recent export via `latest.sql`
- **Progress feedback**: Shows file size and location after export
- **Error handling**: Clear error messages if something goes wrong

## Importing Database

### Basic Import

Import from a specific export file:

```bash
python scripts/import_database.py data/exports/erica_db_export_20251202_125000.sql
```

### Import Latest Export

Import the most recent export:

```bash
python scripts/import_database.py latest
```

### Import with Data Replacement

⚠️ **WARNING**: This drops all existing data before importing!

```bash
python scripts/import_database.py data/exports/latest.sql --drop-existing
```

The script will ask for confirmation before proceeding.

### List Available Exports

View all available export files:

```bash
python scripts/import_database.py --list
```

### Import Features

- **Connection check**: Verifies database is accessible before starting
- **Progress feedback**: Shows import progress and statistics
- **Error handling**: Stops immediately if any error occurs
- **Post-import statistics**: Shows row counts for all tables
- **Safety prompts**: Requires confirmation for destructive operations

## Common Use Cases

### 1. Backup Before Major Changes

```bash
# Create backup
python scripts/export_database.py

# Make your changes...

# If something goes wrong, restore:
python scripts/import_database.py latest --drop-existing
```

### 2. Transfer Between Environments

On source machine:
```bash
python scripts/export_database.py
# Copy data/exports/latest.sql to target machine
```

On target machine:
```bash
python scripts/import_database.py /path/to/export_file.sql
```

### 3. Regular Backups

Create a cron job for automated backups:
```bash
# Add to crontab (edit with: crontab -e)
0 2 * * * cd /path/to/ai_project && python scripts/export_database.py
```

### 4. Development Data Refresh

```bash
# Export production data (on production server)
python scripts/export_database.py

# Import to development (on dev machine)
python scripts/import_database.py production_export.sql --drop-existing
```

## File Locations

- **Export Directory**: `data/exports/`
- **Export Files**: `erica_db_export_YYYYMMDD_HHMMSS.sql`
- **Latest Symlink**: `data/exports/latest.sql`

## Database Tables

The scripts handle all tables in the Erica database:

**Core Tables:**
- `raw_content` - Scraped web content
- `concepts` - Knowledge graph concepts
- `resources` - Learning resources
- `examples` - Code examples

**Relationship Tables:**
- `prereq_relationships` - Prerequisite connections
- `explains_relationships` - Resource-concept mappings
- `exemplifies_relationships` - Example-concept mappings
- `near_transfer_relationships` - Concept similarities

**NanoGraphRAG Tables:**
- `nanographrag_chunks` - Text chunks
- `nanographrag_entities` - Extracted entities
- `nanographrag_relationships` - Entity relationships
- `nanographrag_communities` - Hierarchical communities

## Troubleshooting

### "pg_dump command not found"

Install PostgreSQL client tools:
```bash
# Ubuntu/Debian
sudo apt-get install postgresql-client

# MacOS
brew install postgresql
```

### "Cannot connect to database"

1. Check if the container is running:
   ```bash
   docker-compose ps postgres
   ```

2. Start it if needed:
   ```bash
   docker-compose up -d postgres
   ```

3. Verify credentials in `.env` file

### "Import failed"

1. Check the export file exists and is readable
2. Ensure the database is empty or use `--drop-existing`
3. Check the error output for specific SQL errors

### Large Export Files

For very large databases:
- Consider using `--data-only` for smaller files
- Use compression:
  ```bash
  python scripts/export_database.py
  gzip data/exports/latest.sql
  ```
- Transfer compressed files and decompress on target

## Advanced Usage

### Direct PostgreSQL Commands

If you prefer direct PostgreSQL tools:

**Export:**
```bash
PGPASSWORD=erica_password pg_dump -h localhost -U erica -d erica_db > backup.sql
```

**Import:**
```bash
PGPASSWORD=erica_password psql -h localhost -U erica -d erica_db < backup.sql
```

### Selective Table Export

Export specific tables only:
```bash
PGPASSWORD=erica_password pg_dump -h localhost -U erica -d erica_db \
  -t raw_content -t concepts > selective_backup.sql
```

## Security Notes

- Export files contain all database data - protect them accordingly
- Don't commit export files to version control (`.gitignore` includes `data/exports/`)
- Use secure transfer methods (SCP, SFTP) when moving exports between servers
- Consider encrypting sensitive exports:
  ```bash
  python scripts/export_database.py
  gpg -c data/exports/latest.sql
  ```

## Script Configuration

Both scripts read database credentials from:
1. Environment variables in `.env` file
2. Default values if not specified

Configuration variables:
- `DB_PASSWORD` - Database password
- Database name: `erica_db` (hardcoded)
- Database user: `erica` (hardcoded)
- Database host: `localhost` (hardcoded)
- Database port: `5432` (hardcoded)

To modify these, edit the scripts directly or update your `.env` file.
