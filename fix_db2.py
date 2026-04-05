#!/usr/bin/env python3
"""Force recreate attendance table with all columns"""
import os
import sqlite3

# Delete old database
if os.path.exists('hr_software.db'):
    os.remove('hr_software.db')
    print("Deleted old database")

# Create new database with all tables
from app import app, db

with app.app_context():
    db.create_all()
    print("Created all tables")

# Now manually fix attendance table
conn = sqlite3.connect('hr_software.db')
c = conn.cursor()

# Check current columns
c.execute("PRAGMA table_info(attendance)")
columns = c.fetchall()
print(f"Current columns: {[col[1] for col in columns]}")

# If check_in_lat missing, recreate table
if 'check_in_lat' not in [col[1] for col in columns]:
    print("Recreating attendance table with all columns...")
    
    # Drop and recreate
    c.execute("DROP TABLE IF EXISTS attendance")
    c.execute('''
        CREATE TABLE attendance (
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
            FOREIGN KEY(employee_id) REFERENCES employees (id),
            FOREIGN KEY(requested_by) REFERENCES users (id),
            FOREIGN KEY(manager_reviewed_by) REFERENCES users (id),
            FOREIGN KEY(hr_approved_by) REFERENCES users (id),
            UNIQUE (employee_id, date)
        )
    ''')
    conn.commit()
    print("Table recreated!")

# Verify
c.execute("PRAGMA table_info(attendance)")
columns = c.fetchall()
col_names = [col[1] for col in columns]
print(f"Final columns: {col_names}")

if 'check_in_lat' in col_names:
    print("SUCCESS: check_in_lat column exists!")
else:
    print("FAILED")

conn.close()
