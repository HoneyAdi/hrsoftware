#!/usr/bin/env python3
"""Complete database reset and recreation"""
import os
import sys
import glob

print("Step 1: Cleaning up...")

# Delete database
if os.path.exists('hr_software.db'):
    os.remove('hr_software.db')
    print("  - Deleted hr_software.db")

# Clear Python cache
for pyc in glob.glob('**/*.pyc', recursive=True):
    try:
        os.remove(pyc)
    except:
        pass
for pycache in glob.glob('**/__pycache__', recursive=True):
    try:
        import shutil
        shutil.rmtree(pycache)
    except:
        pass
print("  - Cleared Python cache")

print("\nStep 2: Creating new database...")

# Import after cleanup
from app import app, db
from sqlalchemy import inspect, text
import sqlite3

with app.app_context():
    # Create all tables
    db.create_all()
    print("  - Created all tables via SQLAlchemy")
    
    # Now manually verify and fix attendance table
    conn = sqlite3.connect('hr_software.db')
    c = conn.cursor()
    
    # Check current attendance columns
    c.execute("PRAGMA table_info(attendance)")
    columns = c.fetchall()
    col_names = [col[1] for col in columns]
    print(f"\nStep 3: Checking attendance table...")
    print(f"  Current columns: {col_names}")
    
    # If missing columns, recreate table properly
    required_cols = ['check_in_lat', 'check_in_lng', 'check_out_lat', 'check_out_lng', 
                     'edit_status', 'edit_remarks', 'manager_remarks', 'hr_remarks']
    missing = [col for col in required_cols if col not in col_names]
    
    if missing:
        print(f"\n  Missing columns: {missing}")
        print("  Recreating attendance table with correct schema...")
        
        # Drop and recreate with full schema
        c.execute("DROP TABLE IF EXISTS attendance")
        c.execute('''CREATE TABLE attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            employee_id INTEGER NOT NULL,
            date DATE NOT NULL,
            check_in_time TIME,
            check_out_time TIME,
            status VARCHAR(20),
            work_hours FLOAT DEFAULT 0,
            check_in_lat FLOAT,
            check_in_lng FLOAT,
            check_out_lat FLOAT,
            check_out_lng FLOAT,
            edit_status VARCHAR(20) DEFAULT 'none',
            edit_remarks TEXT,
            manager_remarks TEXT,
            hr_remarks TEXT,
            requested_check_in TIME,
            requested_check_out TIME,
            requested_by INTEGER,
            manager_reviewed_by INTEGER,
            hr_approved_by INTEGER,
            requested_at DATETIME,
            manager_reviewed_at DATETIME,
            hr_approved_at DATETIME,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            UNIQUE (employee_id, date)
        )''')
        conn.commit()
        print("  - Table recreated successfully")
    else:
        print("  - All columns present!")
    
    # Final verification
    c.execute("PRAGMA table_info(attendance)")
    final_cols = [col[1] for col in c.fetchall()]
    conn.close()
    
    print(f"\nStep 4: Final verification")
    print(f"  Final columns: {final_cols}")
    
    if 'check_in_lat' in final_cols:
        print("\n[SUCCESS] Database ready!")
        sys.exit(0)
    else:
        print("\n[FAILED] check_in_lat still missing")
        sys.exit(1)
