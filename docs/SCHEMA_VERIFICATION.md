# Database Schema Verification

## Current Schema Status

**Date**: December 5, 2025
**Schema Version**: Simplified Single-Table Schema

## Schema Overview

The Erica database uses a simplified schema with a single table for content storage.

### Tables

#### raw_content
Primary table for storing all scraped content.

**Columns:**
- `id` SERIAL PRIMARY KEY - Auto-incrementing unique identifier
- `url` TEXT UNIQUE NOT NULL - Source URL of the content
- `content_type` VARCHAR(50) NOT NULL - Type: 'web', 'video', 'pdf', 'slide'
- `title` TEXT - Content title
- `raw_content` TEXT - Full text content
- `metadata` JSONB - Flexible metadata storage (links, images, etc.)
- `content_hash` VARCHAR(64) NOT NULL - SHA-256 hash for duplicate detection
- `scraped_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP - Initial scrape timestamp
- `updated_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP - Last update timestamp

**Indexes:**
- `idx_raw_content_type` - On content_type for filtering by type
- `idx_raw_content_hash` - On content_hash for duplicate detection
- `idx_raw_content_url` - On url for lookup performance

**Triggers:**
- `update_raw_content_updated_at` - Automatically updates updated_at on row modifications

## Schema Consistency Verification

### Files Checked
✅ **scripts/init_db.sql** - Contains only raw_content table
✅ **data/exports/erica_db_export_20251202_130048.sql** - Contains only raw_content table
✅ **scripts/export_database.py** - Uses pg_dump (exports all tables automatically)
✅ **scripts/import_database.py** - Configured for raw_content table

### Schema Alignment Status
**STATUS: ✅ FULLY ALIGNED**

All database scripts and export files are consistent with the current simplified schema.

## Export/Import Process

### Export
The export process uses `pg_dump` with these flags:
- `--clean` - Include DROP statements
- `--if-exists` - Use IF EXISTS with DROP statements  
- `--inserts` - Use INSERT statements (portable)
- `--column-inserts` - Include column names in INSERT statements

### Import
The import process uses `psql` to execute the SQL dump file:
- Checks database connection first
- Stops on first error (`-v ON_ERROR_STOP=1`)
- Provides statistics after import

## Database Statistics Function

The `get_database_stats()` function in `import_database.py` queries the following tables:
- raw_content

This list is maintained in the import script and should be updated if new tables are added to the schema.

## Future Schema Changes

If the schema needs to be expanded in the future:

1. Update `scripts/init_db.sql` with new table definitions
2. The export script will automatically include new tables (uses pg_dump)
3. Update the `tables` list in `scripts/import_database.py::get_database_stats()`
4. Update this documentation file
5. Create a migration script if needed for existing deployments

## Backup and Restore Procedures

### Create Backup
```bash
python scripts/export_database.py
```

This creates a timestamped export file in `data/exports/` and a `latest.sql` symlink.

### Restore from Backup
```bash
python scripts/import_database.py data/exports/erica_db_export_TIMESTAMP.sql
# or use the latest
python scripts/import_database.py latest
```

### Data-Only Backup
For quick data backups without schema:
```bash
python scripts/export_database.py --data-only
```

## Notes

- The current schema is intentionally simplified for the MVP phase
- Future iterations may add tables for processed content, embeddings, or graph data
- All timestamps are stored in UTC
- JSONB metadata provides schema flexibility without requiring table changes
