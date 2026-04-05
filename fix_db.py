#!/usr/bin/env python3
"""Fix database schema by adding missing attendance columns"""
import os
import sqlite3

# Delete old database if exists
if os.path.exists('hr_software.db'):
    os.remove('hr_software.db')
    print("Deleted old database")

# Create fresh database
from app import app, db
from sqlalchemy import inspect

with app.app_context():
    db.create_all()
    print("Created all tables")
    
    # Check if columns exist
    inspector = inspect(db.engine)
    cols = inspector.get_columns('attendance')
    col_names = [c['name'] for c in cols]
    print(f"Columns: {col_names}")
    
    if 'check_in_lat' not in col_names:
        print("Adding missing columns via ALTER TABLE...")
        conn = sqlite3.connect('hr_software.db')
        c = conn.cursor()
        
        # Add all missing columns
        columns_to_add = [
            ('check_in_lat', 'FLOAT'),
            ('check_in_lng', 'FLOAT'),
            ('check_out_lat', 'FLOAT'),
            ('check_out_lng', 'FLOAT'),
            ('edit_status', 'VARCHAR(20)'),
            ('edit_remarks', 'TEXT'),
            ('manager_remarks', 'TEXT'),
            ('hr_remarks', 'TEXT'),
            ('requested_check_in', 'TIME'),
            ('requested_check_out', 'TIME'),
            ('requested_by', 'INTEGER'),
            ('manager_reviewed_by', 'INTEGER'),
            ('hr_approved_by', 'INTEGER'),
            ('requested_at', 'DATETIME'),
            ('manager_reviewed_at', 'DATETIME'),
            ('hr_approved_at', 'DATETIME'),
        ]
        
        for col_name, col_type in columns_to_add:
            if col_name not in col_names:
                try:
                    c.execute(f"ALTER TABLE attendance ADD COLUMN {col_name} {col_type}")
                    print(f"  + Added {col_name}")
                except Exception as e:
                    print(f"  ! Error adding {col_name}: {e}")
        
        conn.commit()
        conn.close()
        print("Done!")
    
    # Final verification
    inspector = inspect(db.engine)
    cols = inspector.get_columns('attendance')
    col_names = [c['name'] for c in cols]
    
    if 'check_in_lat' in col_names:
        print("SUCCESS: All columns present!")
    else:
        print("ERROR: Still missing columns")
