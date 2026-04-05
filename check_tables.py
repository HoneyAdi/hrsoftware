#!/usr/bin/env python3
import sqlite3

conn = sqlite3.connect('hr_software.db')
c = conn.cursor()

# List all tables
c.execute("SELECT name FROM sqlite_master WHERE type='table'")
tables = c.fetchall()
print('Tables in database:')
for t in tables:
    print(f'  - {t[0]}')

# Check if employee table exists
if any(t[0] == 'employee' for t in tables):
    c.execute('SELECT id, name FROM employee LIMIT 5')
    employees = c.fetchall()
    print('\nAvailable employees:')
    for e in employees:
        print(f'  ID {e[0]}: {e[1]}')
else:
    print('\nNo employee table found')

conn.close()
