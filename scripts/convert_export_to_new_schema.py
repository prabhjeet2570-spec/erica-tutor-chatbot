#!/usr/bin/env python3
"""
Convert old database export to new simplified schema format.
Extracts only raw_content table data.
"""

import re
from pathlib import Path

def extract_raw_content_inserts(old_export_path):
    """Extract raw_content INSERT statements from old export."""
    inserts = []
    
    with open(old_export_path, 'r', encoding='utf-8') as f:
        for line in f:
            if line.strip().startswith('INSERT INTO public.raw_content'):
                inserts.append(line)
    
    return inserts

def create_new_export(old_export_path, output_path, init_sql_path):
    """Create new export file with simplified schema."""
    
    # Read the schema from init_db.sql
    with open(init_sql_path, 'r', encoding='utf-8') as f:
        init_schema = f.read()
    
    # Extract INSERT statements
    inserts = extract_raw_content_inserts(old_export_path)
    
    print(f"Found {len(inserts)} raw_content INSERT statements")
    
    # Create the new export file
    with open(output_path, 'w', encoding='utf-8') as f:
        # Write header
        f.write("--\n")
        f.write("-- PostgreSQL database dump (Simplified Schema)\n")
        f.write("-- Generated from: {}\n".format(Path(old_export_path).name))
        f.write("-- Contains only raw_content table\n")
        f.write("--\n\n")
        
        # Write SET commands
        f.write("SET statement_timeout = 0;\n")
        f.write("SET lock_timeout = 0;\n")
        f.write("SET idle_in_transaction_session_timeout = 0;\n")
        f.write("SET client_encoding = 'UTF8';\n")
        f.write("SET standard_conforming_strings = on;\n")
        f.write("SELECT pg_catalog.set_config('search_path', '', false);\n")
        f.write("SET check_function_bodies = false;\n")
        f.write("SET xmloption = content;\n")
        f.write("SET client_min_messages = warning;\n")
        f.write("SET row_security = off;\n\n")
        
        # Write schema from init_db.sql
        f.write("-- ============================================================================\n")
        f.write("-- SCHEMA (from init_db.sql)\n")
        f.write("-- ============================================================================\n\n")
        f.write(init_schema)
        f.write("\n\n")
        
        # Write data section
        f.write("-- ============================================================================\n")
        f.write("-- DATA\n")
        f.write("-- ============================================================================\n\n")
        
        # Reset sequence before inserting data
        f.write("-- Reset sequence\n")
        f.write("SELECT pg_catalog.setval('public.raw_content_id_seq', 1, false);\n\n")
        
        # Write INSERT statements
        f.write("--\n")
        f.write("-- Data for Name: raw_content; Type: TABLE DATA; Schema: public; Owner: erica\n")
        f.write("--\n\n")
        
        for insert in inserts:
            f.write(insert)
        
        # Update sequence to max value
        f.write("\n--\n")
        f.write("-- Name: raw_content_id_seq; Type: SEQUENCE SET; Schema: public; Owner: erica\n")
        f.write("--\n\n")
        f.write("SELECT pg_catalog.setval('public.raw_content_id_seq', (SELECT MAX(id) FROM public.raw_content), true);\n\n")
    
    print(f"✓ New export created: {output_path}")
    print(f"  File size: {Path(output_path).stat().st_size / 1024 / 1024:.2f} MB")

def main():
    """Main entry point."""
    print("=" * 60)
    print("Database Export Schema Converter")
    print("=" * 60)
    print()
    
    old_export = Path('data/exports/erica_db_export_20251202_130048.sql')
    init_sql = Path('scripts/init_db.sql')
    new_export = Path('data/exports/erica_db_export_20251202_130048.sql')
    
    if not old_export.exists():
        print(f"✗ Old export not found: {old_export}")
        return
    
    if not init_sql.exists():
        print(f"✗ init_db.sql not found: {init_sql}")
        return
    
    # Create backup of old file
    backup_path = old_export.with_suffix('.sql.backup')
    print(f"Creating backup: {backup_path}")
    
    import shutil
    shutil.copy2(old_export, backup_path)
    print(f"✓ Backup created")
    print()
    
    # Create new export
    create_new_export(str(old_export), str(new_export), str(init_sql))
    print()
    print("Conversion completed successfully!")
    print(f"\nBackup of old export: {backup_path}")

if __name__ == '__main__':
    main()
