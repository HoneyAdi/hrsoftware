# HR Software - Complete Human Resource Management System

A full-fledged HR Software built with Python Flask, SQLite, and TailwindCSS.

## Features

### Employee Management
- Add employees with complete information (Personal, Bank, Employment, Salary, Nominee)
- Auto-generated Employee Code
- File uploads with automatic compression (Photos ≤100KB, Documents ≤500KB)
- Salary validation (Basic must be ≥50% of Gross)
- View employee profiles with document downloads

### Attendance & Time Tracking
- Mark attendance (Current date only for employees)
- Check-in/Check-out with work hours calculation
- Role-based access (Admin/HR/Manager can mark for any date, employees only today)

### Leave Management
- Apply for leave
- Approve/Reject workflow (HR can approve all, Manager can approve team only)

### Payroll (Admin Only)
- Auto-calculations:
  - ESI: 0.75% of Gross (Auto, non-editable)
  - PF: 12% of Basic (Auto, non-editable)
  - LWF: 0.02% of Gross, Max ₹34 (Auto, non-editable)
  - TDS, Advance, Misc: Manual input
- Payslip generation and download

### Edit Request System
- Employees can request data changes
- HR can approve/reject requests
- Changes are applied automatically upon approval

### Recruitment
- Job postings
- Applicant tracking with resume uploads
- Interview scheduling and notes

### User Roles
- **Admin**: Full access including payroll
- **HR**: All access except payroll (can approve edit requests)
- **Manager**: Team oversight, approve team leaves
- **Employee**: Self-service, current-date attendance only, 2 offer letter downloads max

## Installation

1. Install Python 3.8+ from https://python.org

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Run the application:
```bash
python app.py
```

4. Open browser and go to: http://localhost:5000

5. Initialize the database:
   - Visit http://localhost:5000/init
   - This creates the admin user and default departments

## Default Login

- **Admin**: admin@hr.com / admin123
- **Employee**: (Set when adding employee - default password: employee123)

## File Structure

```
HR_Software_New/
├── app.py              # Main Flask application
├── requirements.txt    # Python dependencies
├── hr_software.db      # SQLite database (created automatically)
├── uploads/            # File uploads directory (created automatically)
│   ├── employees/
│   ├── nominees/
│   └── applicants/
└── templates/
    ├── base.html
    ├── login.html
    ├── dashboard.html
    ├── employees/
    │   ├── list.html
    │   ├── add.html
    │   └── detail.html
    ├── attendance/
    │   └── list.html
    ├── leaves/
    │   ├── list.html
    │   └── apply.html
    ├── payroll/
    │   ├── list.html
    │   └── payslip.html
    ├── edit_requests/
    │   ├── list.html
    │   └── my_requests.html
    └── jobs/
        ├── list.html
        ├── add.html
        └── applicants.html
```

## Usage Guide

### Adding an Employee
1. Login as Admin or HR
2. Go to Employees → Add Employee
3. Fill all sections:
   - Personal Information (with photo and documents)
   - Bank Details
   - Employment Details
   - Salary Details (Basic must be ≥50% of Gross)
   - Nominee Details
   - Additional Attachments
4. Submit - Employee code and login will be auto-generated

### Processing Payroll
1. Login as Admin only
2. Go to Payroll
3. Select employee and month
4. Enter manual deductions (TDS, Advance, Misc if needed)
5. Auto-calculations will be applied
6. Generate and view payslip

### Employee Self-Service
1. Login with your email (provided by HR)
2. View your profile
3. Mark attendance (today only)
4. Apply for leave
5. Download offer letter (max 2 times)
6. Request data changes if needed

## Technical Details

- **Backend**: Flask (Python)
- **Database**: SQLite
- **Frontend**: TailwindCSS (via CDN)
- **Icons**: Font Awesome
- **File Compression**: Pillow for images
- **Security**: Bcrypt for password hashing, Flask-Login for session management

## Support

For issues or questions, please contact the development team.
