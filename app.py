from flask import Flask, render_template, request, redirect, url_for, flash, session, send_file, Response, send_from_directory
from flask_sqlalchemy import SQLAlchemy
from flask_bcrypt import Bcrypt
from flask_login import LoginManager, login_user, login_required, logout_user, current_user
from datetime import datetime, date, time
from werkzeug.utils import secure_filename
import os
import io
from PIL import Image
import base64
import re
from functools import wraps

# Initialize Flask app
app = Flask(__name__)
app.config['SECRET_KEY'] = 'hr-software-secret-key-2024'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///hr_software.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size

# Ensure upload directory exists
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(os.path.join(app.config['UPLOAD_FOLDER'], 'employees'), exist_ok=True)
os.makedirs(os.path.join(app.config['UPLOAD_FOLDER'], 'nominees'), exist_ok=True)

# Initialize extensions
db = SQLAlchemy(app)
bcrypt = Bcrypt(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message = 'Please login to access this page.'

# Custom Jinja2 filters
@app.template_filter('strftime')
def strftime_filter(value, format='%Y-%m-%d'):
    """Format a datetime or date object"""
    if value is None:
        return ''
    if isinstance(value, str):
        try:
            value = datetime.strptime(value, '%Y-%m-%d')
        except:
            return value
    return value.strftime(format)

@app.template_filter('strptime')
def strptime_filter(value, format='%Y-%m-%d'):
    """Parse a string to datetime"""
    if value is None:
        return None
    return datetime.strptime(value, format)

# Role-based access control decorator
def role_required(*allowed_roles):
    def decorator(f):
        @wraps(f)
        @login_required
        def decorated_function(*args, **kwargs):
            if current_user.role not in allowed_roles:
                flash('You do not have permission to access this page.', 'error')
                return redirect(url_for('dashboard'))
            return f(*args, **kwargs)
        return decorated_function
    return decorator

# Admin only decorator
admin_required = role_required('admin')

# Admin or HR decorator
admin_or_hr_required = role_required('admin', 'hr')

# All roles except admin for payroll restriction
def non_admin_only(f):
    @wraps(f)
    @login_required
    def decorated_function(*args, **kwargs):
        if current_user.role == 'admin':
            return f(*args, **kwargs)
        flash('Payroll access is restricted to Admin only.', 'error')
        return redirect(url_for('dashboard'))
    return decorated_function

# Current date only check for attendance
def validate_current_date_only(date_to_check):
    if isinstance(date_to_check, str):
        date_to_check = datetime.strptime(date_to_check, '%Y-%m-%d').date()
    today = date.today()
    return date_to_check == today

# Database Models
class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False)  # admin, hr, manager, employee
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime)
    
    # Relationships
    employee = db.relationship('Employee', backref='user', uselist=False)
    
    def get_id(self):
        return str(self.id)
    
    def is_authenticated(self):
        return True
    
    def is_anonymous(self):
        return False
    
    def check_password(self, password):
        return bcrypt.check_password_hash(self.password_hash, password)

class Department(db.Model):
    __tablename__ = 'departments'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    manager_id = db.Column(db.Integer, db.ForeignKey('employees.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    employees = db.relationship('Employee', foreign_keys='Employee.department_id', backref='department')
    manager = db.relationship('Employee', foreign_keys=[manager_id], post_update=True)

class Employee(db.Model):
    __tablename__ = 'employees'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), unique=True, nullable=True)
    employee_code = db.Column(db.String(20), unique=True, nullable=False)
    
    # Personal Information
    employee_name = db.Column(db.String(100), nullable=False)
    photo_path = db.Column(db.String(255))  # <=100KB compressed
    father_husband_name = db.Column(db.String(100))
    date_of_birth = db.Column(db.Date)
    gender = db.Column(db.String(10))
    marital_status = db.Column(db.String(20))
    qualification = db.Column(db.String(100))
    qualification_doc_path = db.Column(db.String(255))  # <=500KB
    mobile_no = db.Column(db.String(15))
    email_id = db.Column(db.String(120))
    local_address = db.Column(db.Text)
    aadhaar_number = db.Column(db.String(20))
    aadhaar_doc_path = db.Column(db.String(255))  # <=500KB
    pan_card = db.Column(db.String(20))
    pan_doc_path = db.Column(db.String(255))  # <=500KB
    
    # Bank Details
    bank_name = db.Column(db.String(100))
    bank_account_no = db.Column(db.String(50))
    bank_doc_path = db.Column(db.String(255))  # <=500KB
    ifsc_code = db.Column(db.String(20))
    
    # Employment Details
    designation = db.Column(db.String(100))
    department_id = db.Column(db.Integer, db.ForeignKey('departments.id'))
    date_of_joining = db.Column(db.Date)
    esi_number = db.Column(db.String(30))
    esi_dispensary_emp = db.Column(db.String(100))
    esi_dispensary_family = db.Column(db.String(100))
    uan_number = db.Column(db.String(30))
    
    # Salary Details
    basic_salary = db.Column(db.Float, default=0)
    hra = db.Column(db.Float, default=0)
    conveyance = db.Column(db.Float, default=0)
    special_allowance = db.Column(db.Float, default=0)
    misc_allowance = db.Column(db.Float, default=0)
    gross_salary = db.Column(db.Float, default=0)
    
    # Additional Attachments
    attachment1_path = db.Column(db.String(255))  # <=500KB
    attachment2_path = db.Column(db.String(255))  # <=500KB
    
    # Status
    status = db.Column(db.String(20), default='active')  # active, inactive
    offer_letter_downloads = db.Column(db.Integer, default=0)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    nominees = db.relationship('Nominee', backref='employee', lazy='dynamic', cascade='all, delete-orphan')
    family_members = db.relationship('FamilyMember', backref='employee', lazy='dynamic', cascade='all, delete-orphan')
    attendances = db.relationship('Attendance', backref='employee', lazy='dynamic', cascade='all, delete-orphan')
    leaves = db.relationship('Leave', backref='employee', lazy='dynamic', cascade='all, delete-orphan')
    payrolls = db.relationship('Payroll', backref='employee', lazy='dynamic', cascade='all, delete-orphan')
    edit_requests = db.relationship('EditRequest', backref='employee', lazy='dynamic', cascade='all, delete-orphan')

class Nominee(db.Model):
    __tablename__ = 'nominees'
    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.Integer, db.ForeignKey('employees.id'), nullable=False)
    
    # Nominee Type (1-8)
    nominee_type = db.Column(db.Integer, nullable=False)  # 1-8 as per requirements
    nominee_name = db.Column(db.String(100), nullable=False)
    nominee_photo = db.Column(db.String(255))  # <=100KB
    nominee_relation = db.Column(db.String(50))
    nominee_address = db.Column(db.Text)
    nominee_aadhaar = db.Column(db.String(20))
    nominee_aadhaar_doc = db.Column(db.String(255))  # <=500KB
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class FamilyMember(db.Model):
    __tablename__ = 'family_members'
    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.Integer, db.ForeignKey('employees.id'), nullable=False)
    
    # Family Type (1-8)
    family_type = db.Column(db.Integer, nullable=False)  # 1-8 as per requirements
    name = db.Column(db.String(100), nullable=False)
    photo_path = db.Column(db.String(255))  # <=100KB
    relation = db.Column(db.String(50))
    address = db.Column(db.Text)
    aadhaar_number = db.Column(db.String(20))
    aadhaar_doc_path = db.Column(db.String(255))  # <=500KB
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Attendance(db.Model):
    __tablename__ = 'attendance'
    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.Integer, db.ForeignKey('employees.id'), nullable=False)
    date = db.Column(db.Date, nullable=False)
    check_in_time = db.Column(db.Time)
    check_out_time = db.Column(db.Time)
    status = db.Column(db.String(20))  # present, absent, half-day, wfh
    work_hours = db.Column(db.Float, default=0)
    
    # Location tracking
    check_in_lat = db.Column(db.Float)
    check_in_lng = db.Column(db.Float)
    check_out_lat = db.Column(db.Float)
    check_out_lng = db.Column(db.Float)
    
    # Edit request workflow (Employee -> Manager -> HR)
    edit_status = db.Column(db.String(20), default='none')  # none, pending_manager, manager_reviewed, pending_hr, approved, rejected
    edit_remarks = db.Column(db.Text)  # Employee's edit request remarks
    manager_remarks = db.Column(db.Text)  # Manager's review remarks
    hr_remarks = db.Column(db.Text)  # HR's final remarks
    requested_check_in = db.Column(db.Time)  # Requested new check-in time
    requested_check_out = db.Column(db.Time)  # Requested new check-out time
    requested_by = db.Column(db.Integer, db.ForeignKey('users.id'))  # Employee who requested
    manager_reviewed_by = db.Column(db.Integer, db.ForeignKey('users.id'))  # Manager who reviewed
    hr_approved_by = db.Column(db.Integer, db.ForeignKey('users.id'))  # HR who approved
    requested_at = db.Column(db.DateTime)
    manager_reviewed_at = db.Column(db.DateTime)
    hr_approved_at = db.Column(db.DateTime)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    __table_args__ = (db.UniqueConstraint('employee_id', 'date', name='unique_attendance'),)

class Leave(db.Model):
    __tablename__ = 'leaves'
    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.Integer, db.ForeignKey('employees.id'), nullable=False)
    leave_type = db.Column(db.String(50))  # casual, sick, earned, etc.
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    days_requested = db.Column(db.Float, nullable=False)
    reason = db.Column(db.Text)
    approved_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    status = db.Column(db.String(20), default='pending')  # pending, approved, rejected
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    approver = db.relationship('User', foreign_keys=[approved_by])

class Payroll(db.Model):
    __tablename__ = 'payrolls'
    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.Integer, db.ForeignKey('employees.id'), nullable=False)
    month_year = db.Column(db.String(10), nullable=False)  # Format: MM-YYYY
    
    # Attendance Data
    working_days = db.Column(db.Integer, default=0)
    present_days = db.Column(db.Float, default=0)
    leave_days = db.Column(db.Float, default=0)
    
    # Earnings
    basic_salary = db.Column(db.Float, default=0)
    hra = db.Column(db.Float, default=0)
    conveyance = db.Column(db.Float, default=0)
    special_allowance = db.Column(db.Float, default=0)
    misc_allowance = db.Column(db.Float, default=0)
    gross_salary = db.Column(db.Float, default=0)
    
    # Auto Deductions
    esi_deduction = db.Column(db.Float, default=0)  # 0.75% of gross
    pf_deduction = db.Column(db.Float, default=0)  # 12% of basic
    lwf_deduction = db.Column(db.Float, default=0)  # 0.02% of gross, max 34
    
    # Manual Deductions
    tds_deduction = db.Column(db.Float, default=0)
    advance_deduction = db.Column(db.Float, default=0)
    misc_deduction = db.Column(db.Float, default=0)
    
    total_deductions = db.Column(db.Float, default=0)
    net_salary = db.Column(db.Float, default=0)
    
    status = db.Column(db.String(20), default='draft')  # draft, finalized
    generated_at = db.Column(db.DateTime, default=datetime.utcnow)
    generated_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    __table_args__ = (db.UniqueConstraint('employee_id', 'month_year', name='unique_payroll'),)

class Job(db.Model):
    __tablename__ = 'jobs'
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text)
    requirements = db.Column(db.Text)
    department_id = db.Column(db.Integer, db.ForeignKey('departments.id'))
    location = db.Column(db.String(100))
    salary_range = db.Column(db.String(50))
    posted_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    status = db.Column(db.String(20), default='open')  # open, closed
    posted_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    department = db.relationship('Department')
    poster = db.relationship('User')
    applicants = db.relationship('Applicant', backref='job', lazy='dynamic', cascade='all, delete-orphan')

class Applicant(db.Model):
    __tablename__ = 'applicants'
    id = db.Column(db.Integer, primary_key=True)
    job_id = db.Column(db.Integer, db.ForeignKey('jobs.id'), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120))
    phone = db.Column(db.String(15))
    resume_path = db.Column(db.String(255))
    status = db.Column(db.String(20), default='new')  # new, screened, interviewed, hired, rejected
    interview_date = db.Column(db.DateTime)
    interview_notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class EditRequest(db.Model):
    __tablename__ = 'edit_requests'
    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.Integer, db.ForeignKey('employees.id'), nullable=False)
    requested_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    field_name = db.Column(db.String(50), nullable=False)
    old_value = db.Column(db.Text)
    new_value = db.Column(db.Text)
    reason = db.Column(db.Text)
    status = db.Column(db.String(20), default='pending')  # pending, approved, rejected
    hr_approver_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    resolved_at = db.Column(db.DateTime)
    
    requester = db.relationship('User', foreign_keys=[requested_by])
    approver = db.relationship('User', foreign_keys=[hr_approver_id])

class PerformanceReview(db.Model):
    __tablename__ = 'performance_reviews'
    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.Integer, db.ForeignKey('employees.id'), nullable=False)
    reviewer_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    review_period = db.Column(db.String(20), nullable=False)  # Q1-2024, Q2-2024, etc.
    rating = db.Column(db.Float)  # 1-5 scale
    goals = db.Column(db.Text)
    feedback = db.Column(db.Text)
    status = db.Column(db.String(20), default='draft')  # draft, submitted, acknowledged
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    reviewer = db.relationship('User')


class Reimbursement(db.Model):
    __tablename__ = 'reimbursements'
    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.Integer, db.ForeignKey('employees.id'), nullable=False)
    
    # Reimbursement details
    category = db.Column(db.String(50), nullable=False)  # travel, food, hotel, medical, other
    amount = db.Column(db.Float, nullable=False)
    expense_date = db.Column(db.Date, nullable=False)
    description = db.Column(db.Text)
    supporting_doc_path = db.Column(db.String(255))
    
    # Approval workflow (Employee -> Manager -> HR)
    status = db.Column(db.String(20), default='pending_manager')  # pending_manager, manager_reviewed, pending_hr, approved, rejected
    manager_remarks = db.Column(db.Text)
    hr_remarks = db.Column(db.Text)
    
    # Tracking
    requested_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    manager_reviewed_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    hr_approved_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    requested_at = db.Column(db.DateTime, default=datetime.utcnow)
    manager_reviewed_at = db.Column(db.DateTime)
    hr_approved_at = db.Column(db.DateTime)
    
    # Relationships
    employee = db.relationship('Employee')
    requester = db.relationship('User', foreign_keys=[requested_by])
    manager_reviewer = db.relationship('User', foreign_keys=[manager_reviewed_by])
    hr_approver = db.relationship('User', foreign_keys=[hr_approved_by])


# Login manager user loader
@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


# File compression and upload functions
def compress_image(image_file, max_size_kb=100):
    """Compress image to specified max size in KB"""
    img = Image.open(image_file)
    
    # Convert RGBA to RGB if necessary
    if img.mode in ('RGBA', 'LA', 'P'):
        img = img.convert('RGB')
    
    # Resize if too large (max 800px on longest side)
    max_dimension = 800
    if max(img.size) > max_dimension:
        ratio = max_dimension / max(img.size)
        new_size = tuple(int(dim * ratio) for dim in img.size)
        img = img.resize(new_size, Image.Resampling.LANCZOS)
    
    # Compress with quality reduction until under size limit
    quality = 85
    output = io.BytesIO()
    
    while quality > 20:
        output.seek(0)
        output.truncate()
        img.save(output, format='JPEG', quality=quality, optimize=True)
        
        size_kb = output.tell() / 1024
        if size_kb <= max_size_kb:
            break
        quality -= 5
    
    output.seek(0)
    return output


def save_uploaded_file(file, folder, filename, is_image=False, max_size_kb=100):
    """Save uploaded file with compression"""
    if not file or file.filename == '':
        return None
    
    # Generate unique filename
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    secure_name = secure_filename(file.filename)
    name, ext = os.path.splitext(secure_name)
    unique_filename = f"{name}_{timestamp}{ext}"
    
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], folder, unique_filename)
    
    # Ensure directory exists
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    
    if is_image:
        # Compress image
        compressed = compress_image(file, max_size_kb)
        with open(filepath, 'wb') as f:
            f.write(compressed.getvalue())
    else:
        # For documents, check size
        file.seek(0, os.SEEK_END)
        size_kb = file.tell() / 1024
        file.seek(0)
        
        if size_kb > max_size_kb:
            return None
        
        file.save(filepath)
    
    return filepath


def generate_employee_code():
    """Generate auto-incrementing employee code"""
    last_employee = Employee.query.order_by(Employee.id.desc()).first()
    if last_employee and last_employee.employee_code:
        # Extract number from last code (format: EMP001)
        match = re.search(r'EMP(\d+)', last_employee.employee_code)
        if match:
            next_num = int(match.group(1)) + 1
        else:
            next_num = Employee.query.count() + 1
    else:
        next_num = 1
    
    return f"EMP{next_num:03d}"


def calculate_payroll_deductions(gross_salary, basic_salary):
    """Calculate auto deductions: ESI, PF, LWF"""
    esi = gross_salary * 0.0075  # 0.75%
    pf = basic_salary * 0.12     # 12%
    lwf_calc = gross_salary * 0.0002  # 0.02%
    lwf = min(lwf_calc, 34)      # Max 34 rupees
    
    return {
        'esi': round(esi, 2),
        'pf': round(pf, 2),
        'lwf': round(lwf, 2)
    }


def validate_basic_salary(basic, gross):
    """Validate basic salary is at least 50% of gross"""
    if gross <= 0:
        return False, "Gross salary must be greater than 0"
    
    min_basic = gross * 0.50
    if basic < min_basic:
        return False, f"Basic salary must be at least 50% of gross (₹{min_basic:.2f}). Got ₹{basic:.2f}"
    
    return True, None


# Nominee type mapping
NOMINEE_TYPES = {
    1: 'Spouse',
    2: 'Minor Children (Legitimate or Adopted)',
    3: 'Dependent Son (up to 25 years)',
    4: 'Dependent Unmarried Daughter',
    5: 'Dependent Infirm/Disabled Children',
    6: 'Dependent Parents (Father and Mother)',
    7: 'Widowed Mother',
    8: 'Minor Brother or Sister (if parents are not alive)'
}

# Family member type mapping
FAMILY_TYPES = {
    1: 'Spouse',
    2: 'Minor Children (Legitimate or Adopted)',
    3: 'Dependent Son (up to 25 years)',
    4: 'Dependent Unmarried Daughter',
    5: 'Dependent Infirm/Disabled Children',
    6: 'Dependent Parents (Father and Mother)',
    7: 'Widowed Mother',
    8: 'Minor Brother or Sister (if parents are not alive)'
}


# ==================== ROUTES ====================

@app.route('/init')
def init_db():
    """Initialize database with admin user"""
    with app.app_context():
        db.create_all()
        
        # Create default admin if not exists
        admin = User.query.filter_by(email='admin@hr.com').first()
        if not admin:
            admin = User(
                email='admin@hr.com',
                password_hash=bcrypt.generate_password_hash('admin123').decode('utf-8'),
                role='admin',
                is_active=True
            )
            db.session.add(admin)
            
            # Create default departments
            departments = ['HR', 'IT', 'Finance', 'Sales', 'Operations', 'Marketing']
            for dept_name in departments:
                if not Department.query.filter_by(name=dept_name).first():
                    dept = Department(name=dept_name)
                    db.session.add(dept)
            
            db.session.commit()
            return 'Database initialized with admin user.<br>Email: admin@hr.com<br>Password: admin123'
        
        return 'Database already initialized.'


@app.route('/')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        
        user = User.query.filter_by(email=email).first()
        
        if user and user.check_password(password) and user.is_active:
            login_user(user)
            user.last_login = datetime.utcnow()
            db.session.commit()
            flash('Login successful!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid email or password.', 'error')
    
    return render_template('login.html')


@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('login'))


@app.route('/dashboard')
@login_required
def dashboard():
    """Role-based dashboard"""
    stats = {}
    
    if current_user.role == 'admin':
        stats = {
            'total_employees': Employee.query.filter_by(status='active').count(),
            'total_departments': Department.query.count(),
            'pending_leaves': Leave.query.filter_by(status='pending').count(),
            'today_attendance': Attendance.query.filter_by(date=date.today()).count(),
            'open_jobs': Job.query.filter_by(status='open').count(),
            'pending_edit_requests': EditRequest.query.filter_by(status='pending').count()
        }
    elif current_user.role == 'hr':
        stats = {
            'total_employees': Employee.query.filter_by(status='active').count(),
            'pending_leaves': Leave.query.filter_by(status='pending').count(),
            'today_attendance': Attendance.query.filter_by(date=date.today()).count(),
            'open_jobs': Job.query.filter_by(status='open').count(),
            'pending_edit_requests': EditRequest.query.filter_by(status='pending').count()
        }
    elif current_user.role == 'manager':
        # Get manager's department
        manager_employee = Employee.query.filter_by(user_id=current_user.id).first()
        if manager_employee:
            team_members = Employee.query.filter_by(department_id=manager_employee.department_id).all()
            team_ids = [e.id for e in team_members]
            stats = {
                'team_size': len(team_members),
                'pending_leaves': Leave.query.filter(Leave.employee_id.in_(team_ids), Leave.status=='pending').count(),
                'today_attendance': Attendance.query.filter(Attendance.employee_id.in_(team_ids), Attendance.date==date.today()).count()
            }
        else:
            stats = {'team_size': 0, 'pending_leaves': 0, 'today_attendance': 0}
    else:  # employee
        employee = Employee.query.filter_by(user_id=current_user.id).first()
        if employee:
            stats = {
                'my_leaves': Leave.query.filter_by(employee_id=employee.id).count(),
                'pending_my_leaves': Leave.query.filter_by(employee_id=employee.id, status='pending').count(),
                'today_status': Attendance.query.filter_by(employee_id=employee.id, date=date.today()).first(),
                'edit_requests': EditRequest.query.filter_by(employee_id=employee.id).count(),
                'offer_downloads_left': 2 - employee.offer_letter_downloads
            }
    
    return render_template('dashboard.html', stats=stats)


# ==================== EMPLOYEE ROUTES ====================

@app.route('/employees')
@login_required
def employees_list():
    """List employees based on role"""
    if current_user.role == 'admin' or current_user.role == 'hr':
        employees = Employee.query.filter_by(status='active').all()
    elif current_user.role == 'manager':
        manager_employee = Employee.query.filter_by(user_id=current_user.id).first()
        if manager_employee:
            employees = Employee.query.filter_by(department_id=manager_employee.department_id, status='active').all()
        else:
            employees = []
    else:
        # Employee can only see themselves
        employee = Employee.query.filter_by(user_id=current_user.id).first()
        employees = [employee] if employee else []
    
    departments = Department.query.all()
    return render_template('employees/list.html', employees=employees, departments=departments)


@app.route('/employees/<int:id>')
@login_required
def employee_detail(id):
    """View employee details"""
    employee = Employee.query.get_or_404(id)
    
    # Check access permissions
    if current_user.role == 'employee' and employee.user_id != current_user.id:
        flash('You can only view your own details.', 'error')
        return redirect(url_for('dashboard'))
    
    if current_user.role == 'manager':
        manager_employee = Employee.query.filter_by(user_id=current_user.id).first()
        if manager_employee and employee.department_id != manager_employee.department_id:
            flash('You can only view your team members.', 'error')
            return redirect(url_for('dashboard'))
    
    return render_template('employees/detail.html', employee=employee, NOMINEE_TYPES=NOMINEE_TYPES, FAMILY_TYPES=FAMILY_TYPES)


@app.route('/employees/add', methods=['GET', 'POST'])
@role_required('admin', 'hr')
def employee_add():
    """Add new employee with all details and file uploads"""
    if request.method == 'POST':
        try:
            # Validate salary first
            basic = float(request.form.get('basic_salary', 0))
            hra = float(request.form.get('hra', 0))
            conveyance = float(request.form.get('conveyance', 0))
            special = float(request.form.get('special_allowance', 0))
            misc = float(request.form.get('misc_allowance', 0))
            gross = basic + hra + conveyance + special + misc
            
            is_valid, error_msg = validate_basic_salary(basic, gross)
            if not is_valid:
                flash(error_msg, 'error')
                departments = Department.query.all()
                return render_template('employees/add.html', departments=departments, 
                                     form_data=request.form, NOMINEE_TYPES=NOMINEE_TYPES)
            
            # Generate employee code
            employee_code = generate_employee_code()
            
            # Create employee record
            employee = Employee(
                employee_code=employee_code,
                employee_name=request.form.get('employee_name'),
                father_husband_name=request.form.get('father_husband_name'),
                date_of_birth=datetime.strptime(request.form.get('date_of_birth'), '%Y-%m-%d').date() if request.form.get('date_of_birth') else None,
                gender=request.form.get('gender'),
                marital_status=request.form.get('marital_status'),
                qualification=request.form.get('qualification'),
                mobile_no=request.form.get('mobile_no'),
                email_id=request.form.get('email_id'),
                local_address=request.form.get('local_address'),
                aadhaar_number=request.form.get('aadhaar_number'),
                pan_card=request.form.get('pan_card'),
                bank_name=request.form.get('bank_name'),
                bank_account_no=request.form.get('bank_account_no'),
                ifsc_code=request.form.get('ifsc_code'),
                designation=request.form.get('designation'),
                department_id=request.form.get('department_id'),
                date_of_joining=datetime.strptime(request.form.get('date_of_joining'), '%Y-%m-%d').date() if request.form.get('date_of_joining') else None,
                esi_number=request.form.get('esi_number'),
                esi_dispensary_emp=request.form.get('esi_dispensary_emp'),
                esi_dispensary_family=request.form.get('esi_dispensary_family'),
                uan_number=request.form.get('uan_number'),
                basic_salary=basic,
                hra=hra,
                conveyance=conveyance,
                special_allowance=special,
                misc_allowance=misc,
                gross_salary=gross,
                status='active'
            )
            
            db.session.add(employee)
            db.session.flush()  # Get employee ID
            
            # Handle file uploads
            # Employee Photo (<=100KB)
            if 'photo' in request.files:
                photo_file = request.files['photo']
                if photo_file.filename:
                    photo_path = save_uploaded_file(photo_file, 'employees', f"photo_{employee_code}", is_image=True, max_size_kb=100)
                    if photo_path:
                        employee.photo_path = photo_path
                    else:
                        flash('Employee photo must be <=100KB', 'warning')
            
            # Qualification Document (<=500KB)
            if 'qualification_doc' in request.files:
                doc_file = request.files['qualification_doc']
                if doc_file.filename:
                    doc_path = save_uploaded_file(doc_file, 'employees', f"qualification_{employee_code}", is_image=False, max_size_kb=500)
                    if doc_path:
                        employee.qualification_doc_path = doc_path
            
            # Aadhaar Document (<=500KB)
            if 'aadhaar_doc' in request.files:
                doc_file = request.files['aadhaar_doc']
                if doc_file.filename:
                    doc_path = save_uploaded_file(doc_file, 'employees', f"aadhaar_{employee_code}", is_image=False, max_size_kb=500)
                    if doc_path:
                        employee.aadhaar_doc_path = doc_path
            
            # PAN Document (<=500KB)
            if 'pan_doc' in request.files:
                doc_file = request.files['pan_doc']
                if doc_file.filename:
                    doc_path = save_uploaded_file(doc_file, 'employees', f"pan_{employee_code}", is_image=False, max_size_kb=500)
                    if doc_path:
                        employee.pan_doc_path = doc_path
            
            # Bank Document (<=500KB)
            if 'bank_doc' in request.files:
                doc_file = request.files['bank_doc']
                if doc_file.filename:
                    doc_path = save_uploaded_file(doc_file, 'employees', f"bank_{employee_code}", is_image=False, max_size_kb=500)
                    if doc_path:
                        employee.bank_doc_path = doc_path
            
            # Additional Attachments (<=500KB each)
            if 'attachment1' in request.files:
                doc_file = request.files['attachment1']
                if doc_file.filename:
                    doc_path = save_uploaded_file(doc_file, 'employees', f"attachment1_{employee_code}", is_image=False, max_size_kb=500)
                    if doc_path:
                        employee.attachment1_path = doc_path
            
            if 'attachment2' in request.files:
                doc_file = request.files['attachment2']
                if doc_file.filename:
                    doc_path = save_uploaded_file(doc_file, 'employees', f"attachment2_{employee_code}", is_image=False, max_size_kb=500)
                    if doc_path:
                        employee.attachment2_path = doc_path
            
            # Handle Nominee
            if request.form.get('nominee_name'):
                nominee = Nominee(
                    employee_id=employee.id,
                    nominee_type=int(request.form.get('nominee_type')),
                    nominee_name=request.form.get('nominee_name'),
                    nominee_relation=request.form.get('nominee_relation'),
                    nominee_address=request.form.get('nominee_address'),
                    nominee_aadhaar=request.form.get('nominee_aadhaar')
                )
                
                # Nominee Photo (<=100KB)
                if 'nominee_photo' in request.files:
                    photo_file = request.files['nominee_photo']
                    if photo_file.filename:
                        photo_path = save_uploaded_file(photo_file, 'nominees', f"nominee_photo_{employee_code}", is_image=True, max_size_kb=100)
                        if photo_path:
                            nominee.nominee_photo = photo_path
                
                # Nominee Aadhaar (<=500KB)
                if 'nominee_aadhaar_doc' in request.files:
                    doc_file = request.files['nominee_aadhaar_doc']
                    if doc_file.filename:
                        doc_path = save_uploaded_file(doc_file, 'nominees', f"nominee_aadhaar_{employee_code}", is_image=False, max_size_kb=500)
                        if doc_path:
                            nominee.nominee_aadhaar_doc = doc_path
                
                db.session.add(nominee)
            
            # Handle Family Members (multiple)
            family_types = request.form.getlist('family_type[]')
            family_names = request.form.getlist('family_name[]')
            family_relations = request.form.getlist('family_relation[]')
            family_addresses = request.form.getlist('family_address[]')
            family_aadhaars = request.form.getlist('family_aadhaar[]')
            
            for i in range(len(family_names)):
                if family_names[i]:  # Only add if name is provided
                    family_member = FamilyMember(
                        employee_id=employee.id,
                        family_type=int(family_types[i]) if i < len(family_types) else 1,
                        name=family_names[i],
                        relation=family_relations[i] if i < len(family_relations) else '',
                        address=family_addresses[i] if i < len(family_addresses) else '',
                        aadhaar_number=family_aadhaars[i] if i < len(family_aadhaars) else ''
                    )
                    
                    # Family Member Photo (<=100KB)
                    photo_key = f'family_photo_{i}'
                    if photo_key in request.files:
                        photo_file = request.files[photo_key]
                        if photo_file.filename:
                            photo_path = save_uploaded_file(photo_file, 'family', f"family_photo_{employee_code}_{i}", is_image=True, max_size_kb=100)
                            if photo_path:
                                family_member.photo_path = photo_path
                    
                    # Family Member Aadhaar (<=500KB)
                    aadhaar_key = f'family_aadhaar_doc_{i}'
                    if aadhaar_key in request.files:
                        doc_file = request.files[aadhaar_key]
                        if doc_file.filename:
                            doc_path = save_uploaded_file(doc_file, 'family', f"family_aadhaar_{employee_code}_{i}", is_image=False, max_size_kb=500)
                            if doc_path:
                                family_member.aadhaar_doc_path = doc_path
                    
                    db.session.add(family_member)
            
            # Create user account for employee
            user = User(
                email=employee.email_id,
                password_hash=bcrypt.generate_password_hash('employee123').decode('utf-8'),
                role='employee',
                is_active=True
            )
            db.session.add(user)
            db.session.flush()
            employee.user_id = user.id
            
            db.session.commit()
            flash(f'Employee {employee.employee_name} added successfully with code {employee_code}! Login password: employee123', 'success')
            return redirect(url_for('employees_list'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'Error adding employee: {str(e)}', 'error')
            departments = Department.query.all()
            return render_template('employees/add.html', departments=departments, 
                                 form_data=request.form, NOMINEE_TYPES=NOMINEE_TYPES)
    
    departments = Department.query.all()
    return render_template('employees/add.html', departments=departments, 
                         form_data={}, NOMINEE_TYPES=NOMINEE_TYPES)


@app.route('/employees/<int:id>/delete', methods=['POST'])
@role_required('admin', 'hr')
def employee_delete(id):
    """Delete employee - Admin and HR can delete employees"""
    employee = Employee.query.get_or_404(id)
    
    try:
        # Delete associated records first
        Nominee.query.filter_by(employee_id=id).delete()
        FamilyMember.query.filter_by(employee_id=id).delete()
        Attendance.query.filter_by(employee_id=id).delete()
        Leave.query.filter_by(employee_id=id).delete()
        EditRequest.query.filter_by(employee_id=id).delete()
        
        # Delete associated user if exists
        if employee.user_id:
            user = User.query.get(employee.user_id)
            if user:
                db.session.delete(user)
        
        # Delete employee
        db.session.delete(employee)
        db.session.commit()
        flash(f'Employee {employee.employee_name} deleted successfully.', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error deleting employee: {str(e)}', 'error')
    
    return redirect(url_for('employees_list'))


# ==================== ATTENDANCE ROUTES ====================

@app.route('/attendance')
@login_required
def attendance_list():
    """View attendance based on role - full report for admin/HR"""
    today = date.today()
    
    # Get date range filters from request (for admin/HR full report)
    start_date_str = request.args.get('start_date')
    end_date_str = request.args.get('end_date')
    employee_filter = request.args.get('employee_id')
    status_filter = request.args.get('status_filter')
    
    # Parse dates or use defaults
    if start_date_str:
        start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
    else:
        start_date = today  # Default to today for non-admin users
    
    if end_date_str:
        end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()
    else:
        end_date = today  # Default to today
    
    # For admin/HR - allow full historical report with custom date ranges
    if current_user.role == 'admin' or current_user.role == 'hr':
        # Base query
        query = Attendance.query
        
        # Apply date range filter
        if start_date_str or end_date_str:
            query = query.filter(Attendance.date >= start_date, Attendance.date <= end_date)
        else:
            # Default: show last 30 days if no filter specified
            query = query.filter(Attendance.date >= (today.replace(day=1)))
        
        # Apply employee filter
        if employee_filter:
            query = query.filter_by(employee_id=employee_filter)
        
        # Apply status filter
        if status_filter:
            query = query.filter_by(status=status_filter)
        
        attendances = query.order_by(Attendance.date.desc()).all()
        employees = Employee.query.filter_by(status='active').all()
        
    elif current_user.role == 'manager':
        manager_employee = Employee.query.filter_by(user_id=current_user.id).first()
        if manager_employee:
            team_ids = [e.id for e in Employee.query.filter_by(department_id=manager_employee.department_id).all()]
            
            # Apply date range filter for managers too
            if start_date_str or end_date_str:
                attendances = Attendance.query.filter(
                    Attendance.employee_id.in_(team_ids),
                    Attendance.date >= start_date,
                    Attendance.date <= end_date
                ).order_by(Attendance.date.desc()).all()
            else:
                attendances = Attendance.query.filter(
                    Attendance.employee_id.in_(team_ids),
                    Attendance.date == today
                ).all()
            
            employees = Employee.query.filter_by(department_id=manager_employee.department_id, status='active').all()
        else:
            attendances = []
            employees = []
    else:
        # Employee - show their own history
        employee = Employee.query.filter_by(user_id=current_user.id).first()
        attendances = Attendance.query.filter_by(employee_id=employee.id).order_by(Attendance.date.desc()).all() if employee else []
        employees = [employee] if employee else []
    
    # Calculate summary statistics for admin/HR
    summary = None
    if current_user.role in ['admin', 'hr'] and attendances:
        summary = {
            'total_records': len(attendances),
            'present': len([a for a in attendances if a.status == 'present']),
            'absent': len([a for a in attendances if a.status == 'absent']),
            'wfh': len([a for a in attendances if a.status == 'wfh']),
            'half_day': len([a for a in attendances if a.status == 'half-day']),
            'total_work_hours': sum([a.work_hours for a in attendances if a.work_hours])
        }
    
    return render_template('attendance/list.html', 
                         attendances=attendances, 
                         employees=employees, 
                         today=today,
                         start_date=start_date,
                         end_date=end_date,
                         employee_filter=employee_filter,
                         status_filter=status_filter,
                         summary=summary)


@app.route('/attendance/export')
@role_required('admin', 'hr')
def attendance_export():
    """Export attendance report as CSV"""
    from io import StringIO
    import csv
    
    start_date_str = request.args.get('start_date')
    end_date_str = request.args.get('end_date')
    employee_filter = request.args.get('employee_id')
    status_filter = request.args.get('status_filter')
    
    today = date.today()
    
    # Parse dates
    if start_date_str:
        start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
    else:
        start_date = today.replace(day=1)
    
    if end_date_str:
        end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()
    else:
        end_date = today
    
    # Build query
    query = Attendance.query.filter(Attendance.date >= start_date, Attendance.date <= end_date)
    
    if employee_filter:
        query = query.filter_by(employee_id=employee_filter)
    
    if status_filter:
        query = query.filter_by(status=status_filter)
    
    attendances = query.order_by(Attendance.date.desc()).all()
    
    # Generate CSV
    output = StringIO()
    writer = csv.writer(output)
    
    # Write header
    writer.writerow(['Employee Code', 'Employee Name', 'Date', 'Check In', 'Check Out', 
                     'Status', 'Work Hours', 'Department'])
    
    # Write data
    for att in attendances:
        writer.writerow([
            att.employee.employee_code if att.employee else '',
            att.employee.employee_name if att.employee else '',
            att.date.strftime('%d-%m-%Y'),
            att.check_in_time.strftime('%H:%M') if att.check_in_time else '',
            att.check_out_time.strftime('%H:%M') if att.check_out_time else '',
            att.status.replace('-', ' ').title() if att.status else '',
            att.work_hours or '',
            att.employee.department.name if att.employee and att.employee.department else ''
        ])
    
    output.seek(0)
    
    filename = f"attendance_report_{start_date.strftime('%Y%m%d')}_{end_date.strftime('%Y%m%d')}.csv"
    
    return Response(
        output,
        mimetype='text/csv',
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )


@app.route('/attendance/mark', methods=['POST'])
@login_required
def attendance_mark():
    """Mark attendance - only current date allowed for employees"""
    employee_id = request.form.get('employee_id')
    status = request.form.get('status')
    attendance_date = request.form.get('date', date.today().strftime('%Y-%m-%d'))
    
    try:
        attendance_date = datetime.strptime(attendance_date, '%Y-%m-%d').date()
    except:
        attendance_date = date.today()
    
    # Check if employee is marking their own attendance
    if current_user.role == 'employee':
        employee = Employee.query.filter_by(user_id=current_user.id).first()
        if not employee or str(employee.id) != str(employee_id):
            flash('You can only mark your own attendance.', 'error')
            return redirect(url_for('attendance_list'))
        
        # Enforce current date only for employees
        if not validate_current_date_only(attendance_date):
            flash('You can only mark attendance for today. Back or future dates are not allowed.', 'error')
            return redirect(url_for('attendance_list'))
    
    # Check if attendance already exists
    existing = Attendance.query.filter_by(employee_id=employee_id, date=attendance_date).first()
    
    if existing:
        # Update existing
        existing.status = status
        if request.form.get('check_in'):
            existing.check_in_time = datetime.strptime(request.form.get('check_in'), '%H:%M').time()
        if request.form.get('check_out'):
            existing.check_out_time = datetime.strptime(request.form.get('check_out'), '%H:%M').time()
            # Calculate work hours
            if existing.check_in_time and existing.check_out_time:
                check_in = datetime.combine(date.today(), existing.check_in_time)
                check_out = datetime.combine(date.today(), existing.check_out_time)
                work_hours = (check_out - check_in).total_seconds() / 3600
                existing.work_hours = round(work_hours, 2)
    else:
        # Create new
        attendance = Attendance(
            employee_id=employee_id,
            date=attendance_date,
            status=status
        )
        if request.form.get('check_in'):
            attendance.check_in_time = datetime.strptime(request.form.get('check_in'), '%H:%M').time()
        if request.form.get('check_out'):
            attendance.check_out_time = datetime.strptime(request.form.get('check_out'), '%H:%M').time()
        db.session.add(attendance)
    
    db.session.commit()
    flash('Attendance marked successfully!', 'success')
    return redirect(url_for('attendance_list'))


@app.route('/attendance/check-in-out', methods=['POST'])
@login_required
def attendance_check_in_out():
    """Check-in or check-out with geolocation - for employees and managers only"""
    action = request.form.get('action')  # 'check_in' or 'check_out'
    lat = request.form.get('latitude')
    lng = request.form.get('longitude')
    
    # Get employee
    employee = Employee.query.filter_by(user_id=current_user.id).first()
    if not employee:
        flash('Employee record not found.', 'error')
        return redirect(url_for('attendance_list'))
    
    today = date.today()
    now = datetime.now()
    
    # Check if attendance exists for today
    attendance = Attendance.query.filter_by(employee_id=employee.id, date=today).first()
    
    if action == 'check_in':
        if attendance and attendance.check_in_time:
            flash('You have already checked in today.', 'warning')
            return redirect(url_for('attendance_list'))
        
        if not attendance:
            attendance = Attendance(
                employee_id=employee.id,
                date=today,
                status='present'
            )
            db.session.add(attendance)
        
        # Record check-in
        attendance.check_in_time = now.time()
        attendance.check_in_lat = float(lat) if lat else None
        attendance.check_in_lng = float(lng) if lng else None
        
        db.session.commit()
        flash('Check-in successful! Location recorded.', 'success')
        
    elif action == 'check_out':
        if not attendance or not attendance.check_in_time:
            flash('You must check in before checking out.', 'error')
            return redirect(url_for('attendance_list'))
        
        if attendance.check_out_time:
            flash('You have already checked out today.', 'warning')
            return redirect(url_for('attendance_list'))
        
        # Record check-out
        attendance.check_out_time = now.time()
        attendance.check_out_lat = float(lat) if lat else None
        attendance.check_out_lng = float(lng) if lng else None
        
        # Calculate work hours
        check_in = datetime.combine(today, attendance.check_in_time)
        check_out = datetime.combine(today, attendance.check_out_time)
        work_hours = (check_out - check_in).total_seconds() / 3600
        attendance.work_hours = round(work_hours, 2)
        
        db.session.commit()
        flash(f'Check-out successful! Worked {attendance.work_hours} hours.', 'success')
    
    return redirect(url_for('attendance_list'))


@app.route('/attendance/calendar')
@login_required
def attendance_calendar():
    """Calendar view of attendance for employee/manager"""
    from calendar import monthrange
    
    # Get month and year from query params
    month = int(request.args.get('month', datetime.now().month))
    year = int(request.args.get('year', datetime.now().year))
    
    # Get employee
    if current_user.role in ['employee', 'manager']:
        employee = Employee.query.filter_by(user_id=current_user.id).first()
        if not employee:
            flash('Employee record not found.', 'error')
            return redirect(url_for('dashboard'))
        
        # Get attendance for the month
        _, days_in_month = monthrange(year, month)
        first_day = date(year, month, 1)
        last_day = date(year, month, days_in_month)
        
        attendances = Attendance.query.filter(
            Attendance.employee_id == employee.id,
            Attendance.date >= first_day,
            Attendance.date <= last_day
        ).all()
        
        # Create attendance map
        attendance_map = {att.date.day: att for att in attendances}
        
        return render_template('attendance/calendar.html',
                             employee=employee,
                             attendance_map=attendance_map,
                             month=month,
                             year=year,
                             days_in_month=days_in_month,
                             now=datetime.now())
    else:
        flash('Calendar view is for employees and managers only.', 'error')
        return redirect(url_for('attendance_list'))


@app.route('/attendance/request-edit', methods=['POST'])
@login_required
def attendance_request_edit():
    """Request attendance edit - Employee only"""
    if current_user.role not in ['employee', 'manager']:
        flash('Only employees can request attendance edits.', 'error')
        return redirect(url_for('attendance_list'))
    
    attendance_id = request.form.get('attendance_id')
    remarks = request.form.get('remarks')
    requested_check_in = request.form.get('requested_check_in')
    requested_check_out = request.form.get('requested_check_out')
    
    attendance = Attendance.query.get_or_404(attendance_id)
    
    # Verify employee owns this attendance
    employee = Employee.query.filter_by(user_id=current_user.id).first()
    if not employee or attendance.employee_id != employee.id:
        flash('You can only request edits for your own attendance.', 'error')
        return redirect(url_for('attendance_list'))
    
    # Update attendance with request
    attendance.edit_status = 'pending_manager'
    attendance.edit_remarks = remarks
    attendance.requested_by = current_user.id
    attendance.requested_at = datetime.utcnow()
    
    if requested_check_in:
        attendance.requested_check_in = datetime.strptime(requested_check_in, '%H:%M').time()
    if requested_check_out:
        attendance.requested_check_out = datetime.strptime(requested_check_out, '%H:%M').time()
    
    db.session.commit()
    flash('Attendance edit request submitted to your manager for review.', 'success')
    return redirect(url_for('attendance_list'))


@app.route('/attendance/manager-review', methods=['POST'])
@role_required('manager')
def attendance_manager_review():
    """Manager reviews attendance edit request"""
    attendance_id = request.form.get('attendance_id')
    action = request.form.get('action')  # 'forward' or 'reject'
    remarks = request.form.get('manager_remarks')
    
    attendance = Attendance.query.get_or_404(attendance_id)
    
    # Verify employee is in manager's team
    manager_employee = Employee.query.filter_by(user_id=current_user.id).first()
    attendance_employee = Employee.query.get(attendance.employee_id)
    
    if not manager_employee or attendance_employee.department_id != manager_employee.department_id:
        flash('You can only review requests for your team members.', 'error')
        return redirect(url_for('attendance_list'))
    
    if action == 'forward':
        attendance.edit_status = 'pending_hr'
        attendance.manager_remarks = remarks
        attendance.manager_reviewed_by = current_user.id
        attendance.manager_reviewed_at = datetime.utcnow()
        flash('Request forwarded to HR for approval.', 'success')
    else:
        attendance.edit_status = 'rejected'
        attendance.manager_remarks = remarks
        attendance.manager_reviewed_by = current_user.id
        attendance.manager_reviewed_at = datetime.utcnow()
        flash('Request rejected and sent back to employee.', 'success')
    
    db.session.commit()
    return redirect(url_for('attendance_list'))


@app.route('/attendance/hr-approve', methods=['POST'])
@role_required('admin', 'hr')
def attendance_hr_approve():
    """HR approves or rejects attendance edit request"""
    attendance_id = request.form.get('attendance_id')
    action = request.form.get('action')  # 'approve' or 'reject'
    remarks = request.form.get('hr_remarks')
    
    attendance = Attendance.query.get_or_404(attendance_id)
    
    if attendance.edit_status != 'pending_hr':
        flash('This request is not pending HR approval.', 'error')
        return redirect(url_for('attendance_list'))
    
    if action == 'approve':
        # Apply the requested changes
        if attendance.requested_check_in:
            attendance.check_in_time = attendance.requested_check_in
        if attendance.requested_check_out:
            attendance.check_out_time = attendance.requested_check_out
        
        # Recalculate work hours
        if attendance.check_in_time and attendance.check_out_time:
            check_in = datetime.combine(attendance.date, attendance.check_in_time)
            check_out = datetime.combine(attendance.date, attendance.check_out_time)
            work_hours = (check_out - check_in).total_seconds() / 3600
            attendance.work_hours = round(work_hours, 2)
        
        attendance.edit_status = 'approved'
        flash('Attendance edit approved and changes applied.', 'success')
    else:
        attendance.edit_status = 'rejected'
        flash('Attendance edit rejected.', 'info')
    
    attendance.hr_remarks = remarks
    attendance.hr_approved_by = current_user.id
    attendance.hr_approved_at = datetime.utcnow()
    
    db.session.commit()
    return redirect(url_for('attendance_list'))


# ==================== LEAVE ROUTES ====================

@app.route('/leaves')
@login_required
def leaves_list():
    """View leaves based on role"""
    if current_user.role == 'admin' or current_user.role == 'hr':
        leaves = Leave.query.order_by(Leave.created_at.desc()).all()
    elif current_user.role == 'manager':
        manager_employee = Employee.query.filter_by(user_id=current_user.id).first()
        if manager_employee:
            team_ids = [e.id for e in Employee.query.filter_by(department_id=manager_employee.department_id).all()]
            leaves = Leave.query.filter(Leave.employee_id.in_(team_ids)).order_by(Leave.created_at.desc()).all()
        else:
            leaves = []
    else:
        employee = Employee.query.filter_by(user_id=current_user.id).first()
        leaves = Leave.query.filter_by(employee_id=employee.id).order_by(Leave.created_at.desc()).all() if employee else []
    
    return render_template('leaves/list.html', leaves=leaves)


@app.route('/leaves/apply', methods=['GET', 'POST'])
@role_required('employee', 'manager', 'hr', 'admin')
def leave_apply():
    """Apply for leave"""
    if request.method == 'POST':
        employee = Employee.query.filter_by(user_id=current_user.id).first()
        if not employee:
            flash('Employee record not found.', 'error')
            return redirect(url_for('dashboard'))
        
        start_date = datetime.strptime(request.form.get('start_date'), '%Y-%m-%d').date()
        end_date = datetime.strptime(request.form.get('end_date'), '%Y-%m-%d').date()
        days_requested = (end_date - start_date).days + 1
        
        leave = Leave(
            employee_id=employee.id,
            leave_type=request.form.get('leave_type'),
            start_date=start_date,
            end_date=end_date,
            days_requested=days_requested,
            reason=request.form.get('reason'),
            status='pending'
        )
        
        db.session.add(leave)
        db.session.commit()
        flash('Leave application submitted successfully!', 'success')
        return redirect(url_for('leaves_list'))
    
    return render_template('leaves/apply.html')


@app.route('/leaves/<int:id>/approve', methods=['POST'])
@role_required('admin', 'hr', 'manager')
def leave_approve(id):
    """Approve or reject leave"""
    leave = Leave.query.get_or_404(id)
    
    # Check permissions
    if current_user.role == 'manager':
        manager_employee = Employee.query.filter_by(user_id=current_user.id).first()
        if manager_employee:
            employee = Employee.query.get(leave.employee_id)
            if employee.department_id != manager_employee.department_id:
                flash('You can only approve leaves for your team.', 'error')
                return redirect(url_for('leaves_list'))
    
    action = request.form.get('action')
    leave.status = 'approved' if action == 'approve' else 'rejected'
    leave.approved_by = current_user.id
    
    db.session.commit()
    flash(f'Leave {action}d successfully!', 'success')
    return redirect(url_for('leaves_list'))


# ==================== EDIT REQUEST ROUTES ====================

@app.route('/edit-requests', methods=['GET', 'POST'])
@login_required
def edit_requests():
    """Handle edit requests - view for HR/Admin, submit for Employee"""
    if current_user.role in ['admin', 'hr']:
        # View pending requests
        pending_requests = EditRequest.query.filter_by(status='pending').order_by(EditRequest.created_at.desc()).all()
        return render_template('edit_requests/list.html', requests=pending_requests)
    
    # Employee submitting request
    if request.method == 'POST':
        employee = Employee.query.filter_by(user_id=current_user.id).first()
        if not employee:
            flash('Employee record not found.', 'error')
            return redirect(url_for('dashboard'))
        
        edit_request = EditRequest(
            employee_id=employee.id,
            requested_by=current_user.id,
            field_name=request.form.get('field_name'),
            old_value=request.form.get('old_value'),
            new_value=request.form.get('new_value'),
            reason=request.form.get('reason'),
            status='pending'
        )
        
        db.session.add(edit_request)
        db.session.commit()
        flash('Edit request submitted to HR for approval.', 'success')
        return redirect(url_for('employee_detail', id=employee.id))
    
    # Employee viewing own requests
    employee = Employee.query.filter_by(user_id=current_user.id).first()
    my_requests = EditRequest.query.filter_by(employee_id=employee.id).order_by(EditRequest.created_at.desc()).all() if employee else []
    return render_template('edit_requests/my_requests.html', requests=my_requests)


@app.route('/edit-requests/<int:id>/resolve', methods=['POST'])
@role_required('admin', 'hr')
def edit_request_resolve(id):
    """Approve or reject edit request"""
    edit_request = EditRequest.query.get_or_404(id)
    action = request.form.get('action')
    
    if action == 'approve':
        # Update the employee field
        employee = Employee.query.get(edit_request.employee_id)
        if employee:
            field_name = edit_request.field_name
            new_value = edit_request.new_value
            
            # Update field based on name
            if hasattr(employee, field_name):
                if field_name in ['date_of_birth', 'date_of_joining']:
                    new_value = datetime.strptime(new_value, '%Y-%m-%d').date()
                elif field_name in ['basic_salary', 'hra', 'conveyance', 'special_allowance', 'misc_allowance']:
                    new_value = float(new_value)
                
                setattr(employee, field_name, new_value)
                
                # Recalculate gross if salary fields changed
                if field_name in ['basic_salary', 'hra', 'conveyance', 'special_allowance', 'misc_allowance']:
                    employee.gross_salary = employee.basic_salary + employee.hra + employee.conveyance + employee.special_allowance + employee.misc_allowance
        
        edit_request.status = 'approved'
        flash('Edit request approved and changes applied.', 'success')
    else:
        edit_request.status = 'rejected'
        flash('Edit request rejected.', 'info')
    
    edit_request.hr_approver_id = current_user.id
    edit_request.resolved_at = datetime.utcnow()
    db.session.commit()
    
    return redirect(url_for('edit_requests'))


# ==================== PAYROLL ROUTES ====================

@app.route('/payroll')
@login_required
def payroll_list():
    """Payroll access restricted to Admin only"""
    if current_user.role != 'admin':
        flash('Payroll access is restricted to Admin only.', 'error')
        return redirect(url_for('dashboard'))
    
    month_year = request.args.get('month_year', datetime.now().strftime('%m-%Y'))
    payrolls = Payroll.query.filter_by(month_year=month_year).all()
    employees = Employee.query.filter_by(status='active').all()
    
    return render_template('payroll/list.html', payrolls=payrolls, employees=employees, month_year=month_year)


@app.route('/payroll/generate', methods=['POST'])
@login_required
def payroll_generate():
    """Generate payroll for employee - Admin only"""
    if current_user.role != 'admin':
        flash('Payroll access is restricted to Admin only.', 'error')
        return redirect(url_for('dashboard'))
    
    employee_id = request.form.get('employee_id')
    month_year = request.form.get('month_year', datetime.now().strftime('%m-%Y'))
    
    employee = Employee.query.get(employee_id)
    if not employee:
        flash('Employee not found.', 'error')
        return redirect(url_for('payroll_list'))
    
    # Check if payroll already exists
    existing = Payroll.query.filter_by(employee_id=employee_id, month_year=month_year).first()
    if existing:
        flash('Payroll already exists for this employee and month.', 'warning')
        return redirect(url_for('payroll_list'))
    
    # Calculate working days
    year, month = int(month_year.split('-')[1]), int(month_year.split('-')[0])
    from calendar import monthrange
    working_days = monthrange(year, month)[1]  # Total days in month
    
    # Get attendance for the month
    from calendar import monthrange
    _, days_in_month = monthrange(year, month)
    first_day = date(year, month, 1)
    last_day = date(year, month, days_in_month)
    
    attendances = Attendance.query.filter(
        Attendance.employee_id == employee_id,
        Attendance.date >= first_day,
        Attendance.date <= last_day
    ).all()
    
    present_days = len([a for a in attendances if a.status == 'present'])
    leave_days = len([a for a in attendances if a.status in ['half-day', 'leave']])
    
    # Calculate payable amounts based on attendance
    daily_rate = employee.gross_salary / working_days if working_days > 0 else 0
    payable_gross = daily_rate * present_days
    
    # Calculate deductions
    deductions = calculate_payroll_deductions(payable_gross, employee.basic_salary)
    
    # Get manual deductions
    tds = float(request.form.get('tds_deduction', 0))
    advance = float(request.form.get('advance_deduction', 0))
    misc = float(request.form.get('misc_deduction', 0)) if request.form.get('misc_deduction') else 0
    
    total_deductions = deductions['esi'] + deductions['pf'] + deductions['lwf'] + tds + advance + misc
    net_salary = payable_gross - total_deductions
    
    payroll = Payroll(
        employee_id=employee_id,
        month_year=month_year,
        working_days=working_days,
        present_days=present_days,
        leave_days=leave_days,
        basic_salary=employee.basic_salary,
        hra=employee.hra,
        conveyance=employee.conveyance,
        special_allowance=employee.special_allowance,
        misc_allowance=employee.misc_allowance,
        gross_salary=payable_gross,
        esi_deduction=deductions['esi'],
        pf_deduction=deductions['pf'],
        lwf_deduction=deductions['lwf'],
        tds_deduction=tds,
        advance_deduction=advance,
        misc_deduction=misc,
        total_deductions=total_deductions,
        net_salary=net_salary,
        status='finalized',
        generated_by=current_user.id
    )
    
    db.session.add(payroll)
    db.session.commit()
    
    flash('Payroll generated successfully!', 'success')
    return redirect(url_for('payroll_list'))


@app.route('/payslip/<int:id>')
@login_required
def payslip_view(id):
    """View payslip - employees can view their own only"""
    payroll = Payroll.query.get_or_404(id)
    
    # Check access
    if current_user.role == 'employee':
        employee = Employee.query.filter_by(user_id=current_user.id).first()
        if not employee or payroll.employee_id != employee.id:
            flash('You can only view your own payslip.', 'error')
            return redirect(url_for('dashboard'))
    
    return render_template('payroll/payslip.html', payroll=payroll)


# ==================== RECRUITMENT ROUTES ====================

@app.route('/jobs')
@login_required
def jobs_list():
    """View job postings"""
    if current_user.role in ['admin', 'hr']:
        jobs = Job.query.order_by(Job.posted_at.desc()).all()
    else:
        jobs = Job.query.filter_by(status='open').order_by(Job.posted_at.desc()).all()
    
    return render_template('jobs/list.html', jobs=jobs)


@app.route('/jobs/add', methods=['GET', 'POST'])
@role_required('admin', 'hr')
def job_add():
    """Add new job posting"""
    if request.method == 'POST':
        job = Job(
            title=request.form.get('title'),
            description=request.form.get('description'),
            requirements=request.form.get('requirements'),
            department_id=request.form.get('department_id'),
            location=request.form.get('location'),
            salary_range=request.form.get('salary_range'),
            posted_by=current_user.id,
            status='open'
        )
        
        db.session.add(job)
        db.session.commit()
        flash('Job posted successfully!', 'success')
        return redirect(url_for('jobs_list'))
    
    departments = Department.query.all()
    return render_template('jobs/add.html', departments=departments)


@app.route('/jobs/<int:id>/applicants')
@login_required
def job_applicants(id):
    """View applicants for a job"""
    job = Job.query.get_or_404(id)
    applicants = Applicant.query.filter_by(job_id=id).order_by(Applicant.created_at.desc()).all()
    return render_template('jobs/applicants.html', job=job, applicants=applicants)


@app.route('/jobs/<int:id>/apply', methods=['POST'])
def job_apply(id):
    """Apply for a job (public)"""
    applicant = Applicant(
        job_id=id,
        name=request.form.get('name'),
        email=request.form.get('email'),
        phone=request.form.get('phone'),
        status='new'
    )
    
    # Handle resume upload
    if 'resume' in request.files:
        resume_file = request.files['resume']
        if resume_file.filename:
            resume_path = save_uploaded_file(resume_file, 'applicants', f"resume_{applicant.name}", is_image=False, max_size_kb=2000)
            if resume_path:
                applicant.resume_path = resume_path
    
    db.session.add(applicant)
    db.session.commit()
    flash('Application submitted successfully!', 'success')
    return redirect(url_for('jobs_list'))


@app.route('/applicants/<int:id>/update', methods=['POST'])
@role_required('admin', 'hr', 'manager')
def applicant_update(id):
    """Update applicant status"""
    applicant = Applicant.query.get_or_404(id)
    
    applicant.status = request.form.get('status')
    if request.form.get('interview_date'):
        applicant.interview_date = datetime.strptime(request.form.get('interview_date'), '%Y-%m-%dT%H:%M')
    applicant.interview_notes = request.form.get('interview_notes')
    
    db.session.commit()
    flash('Applicant updated successfully!', 'success')
    return redirect(url_for('job_applicants', id=applicant.job_id))


# ==================== OFFER LETTER ROUTE ====================

@app.route('/offer-letter/download/<int:employee_id>')
@login_required
def offer_letter_download(employee_id):
    """Download offer letter - max 2 times for employees"""
    employee = Employee.query.get_or_404(employee_id)
    
    # Check access
    if current_user.role == 'employee' and employee.user_id != current_user.id:
        flash('You can only download your own offer letter.', 'error')
        return redirect(url_for('dashboard'))
    
    # Check download limit for employees
    if current_user.role == 'employee':
        if employee.offer_letter_downloads >= 2:
            flash('You have reached the maximum download limit (2). Contact HR for additional copies.', 'error')
            return redirect(url_for('employee_detail', id=employee.id))
        
        # Increment download count
        employee.offer_letter_downloads += 1
        db.session.commit()
    
    # Generate simple offer letter as text
    offer_content = f"""
    OFFER LETTER
    
    Date: {datetime.now().strftime('%B %d, %Y')}
    
    To,
    {employee.employee_name}
    {employee.local_address or 'Address on file'}
    
    Subject: Offer of Employment
    
    Dear {employee.employee_name},
    
    We are pleased to offer you the position of {employee.designation or 'Employee'} at our organization.
    
    Employee Code: {employee.employee_code}
    Department: {employee.department.name if employee.department else 'N/A'}
    Date of Joining: {employee.date_of_joining.strftime('%B %d, %Y') if employee.date_of_joining else 'TBD'}
    
    Salary Details:
    - Basic Salary: ₹{employee.basic_salary:,.2f}
    - HRA: ₹{employee.hra:,.2f}
    - Conveyance: ₹{employee.conveyance:,.2f}
    - Special Allowance: ₹{employee.special_allowance:,.2f}
    - Misc Allowance: ₹{employee.misc_allowance:,.2f}
    - Gross Salary: ₹{employee.gross_salary:,.2f}
    
    We look forward to welcoming you to our team.
    
    Sincerely,
    HR Department
    """
    
    # Create in-memory file
    from io import BytesIO
    file_buffer = BytesIO()
    file_buffer.write(offer_content.encode('utf-8'))
    file_buffer.seek(0)
    
    return send_file(
        file_buffer,
        mimetype='text/plain',
        as_attachment=True,
        download_name=f'Offer_Letter_{employee.employee_code}.txt'
    )


# ==================== USER MANAGEMENT ROUTES ====================

@app.route('/users')
@login_required
def users_list():
    """User management - Admin can manage all users, HR can only manage employee users"""
    # Check permissions
    if current_user.role not in ['admin', 'hr']:
        flash('You do not have permission to access user management.', 'error')
        return redirect(url_for('dashboard'))
    
    # Get users based on role
    if current_user.role == 'admin':
        # Admin can see all users except themselves
        users = User.query.filter(User.id != current_user.id).order_by(User.created_at.desc()).all()
    else:
        # HR can only see employee role users
        users = User.query.filter_by(role='employee').order_by(User.created_at.desc()).all()
    
    # Get employees for linking
    employees = Employee.query.filter_by(status='active').all()
    
    return render_template('users/list.html', users=users, employees=employees)


@app.route('/users/add', methods=['POST'])
@login_required
def user_add():
    """Add new user - Admin can add any role, HR can only add employees"""
    if current_user.role not in ['admin', 'hr']:
        flash('You do not have permission to add users.', 'error')
        return redirect(url_for('dashboard'))
    
    email = request.form.get('email')
    password = request.form.get('password')
    role = request.form.get('role')
    employee_id = request.form.get('employee_id')
    is_active = request.form.get('is_active') == 'on'
    
    # Check if email already exists
    if User.query.filter_by(email=email).first():
        flash('Email already exists.', 'error')
        return redirect(url_for('users_list'))
    
    # HR can only create employee users
    if current_user.role == 'hr' and role != 'employee':
        flash('HR can only create employee users.', 'error')
        return redirect(url_for('users_list'))
    
    # Validate role
    valid_roles = ['admin', 'hr', 'manager', 'employee']
    if role not in valid_roles:
        flash('Invalid role selected.', 'error')
        return redirect(url_for('users_list'))
    
    try:
        user = User(
            email=email,
            password_hash=bcrypt.generate_password_hash(password).decode('utf-8'),
            role=role,
            is_active=is_active
        )
        db.session.add(user)
        
        # Link to employee if provided
        if employee_id:
            employee = Employee.query.get(employee_id)
            if employee:
                db.session.flush()  # Get user ID
                employee.user_id = user.id
        
        db.session.commit()
        flash(f'User {email} created successfully with role: {role}', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error creating user: {str(e)}', 'error')
    
    return redirect(url_for('users_list'))


@app.route('/users/<int:id>/edit', methods=['POST'])
@login_required
def user_edit(id):
    """Edit user - Admin can edit any user, HR can only edit employees"""
    user = User.query.get_or_404(id)
    
    # Check permissions
    if current_user.role not in ['admin', 'hr']:
        flash('You do not have permission to edit users.', 'error')
        return redirect(url_for('dashboard'))
    
    # HR can only edit employee users
    if current_user.role == 'hr' and user.role != 'employee':
        flash('HR can only edit employee users.', 'error')
        return redirect(url_for('users_list'))
    
    # HR cannot change role to non-employee
    new_role = request.form.get('role')
    if current_user.role == 'hr' and new_role != 'employee':
        flash('HR can only assign employee role.', 'error')
        return redirect(url_for('users_list'))
    
    try:
        user.email = request.form.get('email')
        user.role = new_role
        user.is_active = request.form.get('is_active') == 'on'
        
        # Update password only if provided
        new_password = request.form.get('password')
        if new_password:
            user.password_hash = bcrypt.generate_password_hash(new_password).decode('utf-8')
        
        # Update employee link
        employee_id = request.form.get('employee_id')
        if employee_id:
            employee = Employee.query.get(employee_id)
            if employee:
                # Remove existing link if any
                existing = Employee.query.filter_by(user_id=user.id).first()
                if existing:
                    existing.user_id = None
                employee.user_id = user.id
        else:
            # Remove link
            existing = Employee.query.filter_by(user_id=user.id).first()
            if existing:
                existing.user_id = None
        
        db.session.commit()
        flash(f'User {user.email} updated successfully.', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error updating user: {str(e)}', 'error')
    
    return redirect(url_for('users_list'))


@app.route('/users/<int:id>/delete', methods=['POST'])
@login_required
def user_delete(id):
    """Delete user - Admin can delete any user except self, HR can only delete employees"""
    user = User.query.get_or_404(id)
    
    # Prevent self-deletion
    if user.id == current_user.id:
        flash('You cannot delete your own account.', 'error')
        return redirect(url_for('users_list'))
    
    # Check permissions
    if current_user.role not in ['admin', 'hr']:
        flash('You do not have permission to delete users.', 'error')
        return redirect(url_for('dashboard'))
    
    # HR can only delete employee users
    if current_user.role == 'hr' and user.role != 'employee':
        flash('HR can only delete employee users.', 'error')
        return redirect(url_for('users_list'))
    
    try:
        # Store email for flash message before deletion
        user_email = user.email
        
        # Remove employee link if exists - do this in a separate transaction
        employee = Employee.query.filter_by(user_id=user.id).first()
        if employee:
            employee.user_id = None
            db.session.commit()  # Commit the unlink first
        
        # Now delete the user
        # Re-fetch the user to ensure we have a clean session
        user_to_delete = User.query.get(id)
        if user_to_delete:
            db.session.delete(user_to_delete)
            db.session.commit()
            flash(f'User {user_email} deleted successfully.', 'success')
        else:
            flash('User not found.', 'error')
            
    except Exception as e:
        db.session.rollback()
        import traceback
        traceback.print_exc()  # Print full traceback to console for debugging
        flash(f'Error deleting user: {str(e)}', 'error')
    
    return redirect(url_for('users_list'))


# ==================== ATTENDANCE SUMMARY ROUTE ====================

@app.route('/attendance/summary')
@role_required('admin', 'hr')
def attendance_summary():
    """Employee-wise attendance summary for admin/HR"""
    from calendar import monthrange
    
    # Get filters
    month_year = request.args.get('month_year', datetime.now().strftime('%m-%Y'))
    department_filter = request.args.get('department_id')
    
    try:
        month, year = int(month_year.split('-')[0]), int(month_year.split('-')[1])
    except:
        month, year = datetime.now().month, datetime.now().year
    
    # Get all working days in month
    _, days_in_month = monthrange(year, month)
    working_days = days_in_month  # Total days in month as working days
    
    # Base query for employees
    employees_query = Employee.query.filter_by(status='active')
    if department_filter:
        employees_query = employees_query.filter_by(department_id=department_filter)
    
    employees = employees_query.all()
    
    # Calculate attendance for each employee
    first_day = date(year, month, 1)
    last_day = date(year, month, days_in_month)
    
    employee_summaries = []
    for emp in employees:
        attendances = Attendance.query.filter(
            Attendance.employee_id == emp.id,
            Attendance.date >= first_day,
            Attendance.date <= last_day
        ).all()
        
        present_days = len([a for a in attendances if a.status == 'present'])
        wfh_days = len([a for a in attendances if a.status == 'wfh'])
        half_days = len([a for a in attendances if a.status == 'half-day'])
        absent_days = len([a for a in attendances if a.status == 'absent'])
        
        # Calculate total present (present + wfh + 0.5*half_day)
        total_present = present_days + wfh_days + (half_days * 0.5)
        
        # Calculate attendance percentage
        if working_days > 0:
            attendance_pct = (total_present / working_days) * 100
        else:
            attendance_pct = 0
        
        # Total work hours
        total_hours = sum([a.work_hours for a in attendances if a.work_hours])
        
        employee_summaries.append({
            'employee': emp,
            'present_days': present_days,
            'wfh_days': wfh_days,
            'half_days': half_days,
            'absent_days': absent_days,
            'total_present': total_present,
            'working_days': working_days,
            'attendance_percentage': round(attendance_pct, 2),
            'total_hours': round(total_hours, 2)
        })
    
    # Sort by attendance percentage (descending)
    employee_summaries.sort(key=lambda x: x['attendance_percentage'], reverse=True)
    
    departments = Department.query.all()
    
    return render_template('attendance/summary.html', 
                         summaries=employee_summaries,
                         month_year=month_year,
                         department_filter=department_filter,
                         departments=departments,
                         working_days=working_days)


# ==================== REIMBURSEMENT ROUTES ====================

@app.route('/reimbursements')
@login_required
def reimbursements_list():
    """View reimbursements based on role"""
    if current_user.role in ['admin', 'hr']:
        # HR/Admin sees all pending HR approvals and history
        pending_hr = Reimbursement.query.filter_by(status='pending_hr').order_by(Reimbursement.requested_at.desc()).all()
        recent = Reimbursement.query.filter(Reimbursement.status.in_(['approved', 'rejected'])).order_by(Reimbursement.requested_at.desc()).limit(50).all()
        reimbursements = pending_hr + recent
    elif current_user.role == 'manager':
        # Manager sees pending manager approvals for their team
        manager_employee = Employee.query.filter_by(user_id=current_user.id).first()
        if manager_employee:
            team_ids = [e.id for e in Employee.query.filter_by(department_id=manager_employee.department_id).all()]
            pending_manager = Reimbursement.query.filter(
                Reimbursement.employee_id.in_(team_ids),
                Reimbursement.status == 'pending_manager'
            ).order_by(Reimbursement.requested_at.desc()).all()
            recent = Reimbursement.query.filter(
                Reimbursement.employee_id.in_(team_ids),
                Reimbursement.status.in_(['manager_reviewed', 'pending_hr', 'approved', 'rejected'])
            ).order_by(Reimbursement.requested_at.desc()).limit(30).all()
            reimbursements = pending_manager + recent
        else:
            reimbursements = []
    else:
        # Employee sees their own reimbursements
        employee = Employee.query.filter_by(user_id=current_user.id).first()
        if employee:
            reimbursements = Reimbursement.query.filter_by(employee_id=employee.id).order_by(Reimbursement.requested_at.desc()).all()
        else:
            reimbursements = []
    
    return render_template('reimbursements/list.html', reimbursements=reimbursements)


@app.route('/reimbursements/submit', methods=['GET', 'POST'])
@login_required
def reimbursement_submit():
    """Submit new reimbursement request - Employee only"""
    if current_user.role not in ['employee', 'manager']:
        flash('Only employees can submit reimbursement requests.', 'error')
        return redirect(url_for('reimbursements_list'))
    
    employee = Employee.query.filter_by(user_id=current_user.id).first()
    if not employee:
        flash('Employee record not found.', 'error')
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        try:
            category = request.form.get('category')
            amount = float(request.form.get('amount', 0))
            expense_date = datetime.strptime(request.form.get('expense_date'), '%Y-%m-%d').date()
            description = request.form.get('description')
            
            reimbursement = Reimbursement(
                employee_id=employee.id,
                category=category,
                amount=amount,
                expense_date=expense_date,
                description=description,
                status='pending_manager',
                requested_by=current_user.id
            )
            
            # Handle supporting document upload (max 1MB)
            if 'supporting_doc' in request.files:
                doc_file = request.files['supporting_doc']
                if doc_file.filename:
                    doc_path = save_uploaded_file(doc_file, 'reimbursements', 
                                                  f"reimbursement_{employee.employee_code}", 
                                                  is_image=False, max_size_kb=1000)
                    if doc_path:
                        reimbursement.supporting_doc_path = doc_path
                    else:
                        flash('Document must be less than 1MB', 'warning')
            
            db.session.add(reimbursement)
            db.session.commit()
            flash('Reimbursement request submitted to your manager for review.', 'success')
            return redirect(url_for('reimbursements_list'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'Error submitting reimbursement: {str(e)}', 'error')
    
    return render_template('reimbursements/submit.html')


@app.route('/reimbursements/<int:id>/manager-review', methods=['POST'])
@role_required('manager')
def reimbursement_manager_review(id):
    """Manager reviews reimbursement request"""
    reimbursement = Reimbursement.query.get_or_404(id)
    
    # Verify employee is in manager's team
    manager_employee = Employee.query.filter_by(user_id=current_user.id).first()
    reimbursement_employee = Employee.query.get(reimbursement.employee_id)
    
    if not manager_employee or reimbursement_employee.department_id != manager_employee.department_id:
        flash('You can only review requests for your team members.', 'error')
        return redirect(url_for('reimbursements_list'))
    
    action = request.form.get('action')  # 'forward' or 'reject'
    remarks = request.form.get('manager_remarks')
    
    if action == 'forward':
        reimbursement.status = 'pending_hr'
        flash('Reimbursement forwarded to HR for approval.', 'success')
    else:
        reimbursement.status = 'rejected'
        flash('Reimbursement rejected.', 'info')
    
    reimbursement.manager_remarks = remarks
    reimbursement.manager_reviewed_by = current_user.id
    reimbursement.manager_reviewed_at = datetime.utcnow()
    
    db.session.commit()
    return redirect(url_for('reimbursements_list'))


@app.route('/reimbursements/<int:id>/hr-approve', methods=['POST'])
@role_required('admin', 'hr')
def reimbursement_hr_approve(id):
    """HR approves or rejects reimbursement request"""
    reimbursement = Reimbursement.query.get_or_404(id)
    
    if reimbursement.status != 'pending_hr':
        flash('This request is not pending HR approval.', 'error')
        return redirect(url_for('reimbursements_list'))
    
    action = request.form.get('action')  # 'approve' or 'reject'
    remarks = request.form.get('hr_remarks')
    
    if action == 'approve':
        reimbursement.status = 'approved'
        flash('Reimbursement approved.', 'success')
    else:
        reimbursement.status = 'rejected'
        flash('Reimbursement rejected.', 'info')
    
    reimbursement.hr_remarks = remarks
    reimbursement.hr_approved_by = current_user.id
    reimbursement.hr_approved_at = datetime.utcnow()
    
    db.session.commit()
    return redirect(url_for('reimbursements_list'))


# ==================== REPORTS ROUTES ====================

@app.route('/reports')
@login_required
def reports_dashboard():
    """Reports dashboard with summary cards"""
    today = date.today()
    
    # Base stats based on role
    if current_user.role in ['admin', 'hr']:
        # All employees stats
        total_employees = Employee.query.filter_by(status='active').count()
        total_departments = Department.query.count()
        
        # Attendance stats for today
        today_present = Attendance.query.filter(
            Attendance.date == today,
            Attendance.status.in_(['present', 'wfh'])
        ).count()
        today_absent = Attendance.query.filter(
            Attendance.date == today,
            Attendance.status == 'absent'
        ).count()
        
        # Leave stats
        pending_leaves = Leave.query.filter_by(status='pending').count()
        approved_leaves = Leave.query.filter(
            Leave.status == 'approved',
            Leave.start_date <= today,
            Leave.end_date >= today
        ).count()
        
        # Payroll stats
        current_month = today.strftime('%m-%Y')
        payroll_generated = Payroll.query.filter_by(month_year=current_month).count()
        
        stats = {
            'total_employees': total_employees,
            'total_departments': total_departments,
            'today_present': today_present,
            'today_absent': today_absent,
            'pending_leaves': pending_leaves,
            'approved_leaves': approved_leaves,
            'payroll_generated': payroll_generated
        }
        
    elif current_user.role == 'manager':
        manager_employee = Employee.query.filter_by(user_id=current_user.id).first()
        if manager_employee:
            team_ids = [e.id for e in Employee.query.filter_by(department_id=manager_employee.department_id).all()]
            
            stats = {
                'team_size': len(team_ids),
                'today_present': Attendance.query.filter(
                    Attendance.employee_id.in_(team_ids),
                    Attendance.date == today,
                    Attendance.status.in_(['present', 'wfh'])
                ).count(),
                'today_absent': Attendance.query.filter(
                    Attendance.employee_id.in_(team_ids),
                    Attendance.date == today,
                    Attendance.status == 'absent'
                ).count(),
                'pending_leaves': Leave.query.filter(
                    Leave.employee_id.in_(team_ids),
                    Leave.status == 'pending'
                ).count()
            }
        else:
            stats = {'team_size': 0, 'today_present': 0, 'today_absent': 0, 'pending_leaves': 0}
    else:
        # Employee view
        employee = Employee.query.filter_by(user_id=current_user.id).first()
        if employee:
            stats = {
                'my_attendance_this_month': Attendance.query.filter(
                    Attendance.employee_id == employee.id,
                    Attendance.date >= today.replace(day=1)
                ).count(),
                'my_leaves_taken': Leave.query.filter(
                    Leave.employee_id == employee.id,
                    Leave.status == 'approved'
                ).count(),
                'my_reimbursements': Reimbursement.query.filter_by(employee_id=employee.id).count()
            }
        else:
            stats = {}
    
    return render_template('reports/dashboard.html', stats=stats)


@app.route('/reports/employees')
@login_required
def reports_employees():
    """Employee list report with filters"""
    department_filter = request.args.get('department_id')
    status_filter = request.args.get('status', 'active')
    
    # Base query based on role
    if current_user.role in ['admin', 'hr']:
        query = Employee.query
    elif current_user.role == 'manager':
        manager_employee = Employee.query.filter_by(user_id=current_user.id).first()
        if manager_employee:
            query = Employee.query.filter_by(department_id=manager_employee.department_id)
        else:
            query = Employee.query.filter_by(id=0)  # Empty result
    else:
        query = Employee.query.filter_by(user_id=current_user.id)
    
    # Apply filters
    if department_filter:
        query = query.filter_by(department_id=department_filter)
    if status_filter:
        query = query.filter_by(status=status_filter)
    
    employees = query.all()
    departments = Department.query.all()
    
    return render_template('reports/employees.html', 
                         employees=employees, 
                         departments=departments,
                         department_filter=department_filter,
                         status_filter=status_filter)


@app.route('/reports/leaves')
@login_required
def reports_leaves():
    """Leave summary report"""
    from calendar import monthrange
    
    month = int(request.args.get('month', date.today().month))
    year = int(request.args.get('year', date.today().year))
    
    _, days_in_month = monthrange(year, month)
    first_day = date(year, month, 1)
    last_day = date(year, month, days_in_month)
    
    # Get leaves based on role
    if current_user.role in ['admin', 'hr']:
        leaves = Leave.query.filter(
            Leave.start_date <= last_day,
            Leave.end_date >= first_day
        ).order_by(Leave.created_at.desc()).all()
    elif current_user.role == 'manager':
        manager_employee = Employee.query.filter_by(user_id=current_user.id).first()
        if manager_employee:
            team_ids = [e.id for e in Employee.query.filter_by(department_id=manager_employee.department_id).all()]
            leaves = Leave.query.filter(
                Leave.employee_id.in_(team_ids),
                Leave.start_date <= last_day,
                Leave.end_date >= first_day
            ).order_by(Leave.created_at.desc()).all()
        else:
            leaves = []
    else:
        employee = Employee.query.filter_by(user_id=current_user.id).first()
        leaves = Leave.query.filter(
            Leave.employee_id == employee.id if employee else 0,
            Leave.start_date <= last_day,
            Leave.end_date >= first_day
        ).order_by(Leave.created_at.desc()).all() if employee else []
    
    # Calculate summary
    summary = {
        'total': len(leaves),
        'pending': len([l for l in leaves if l.status == 'pending']),
        'approved': len([l for l in leaves if l.status == 'approved']),
        'rejected': len([l for l in leaves if l.status == 'rejected']),
        'total_days': sum([l.days_requested for l in leaves if l.status == 'approved'])
    }
    
    return render_template('reports/leaves.html', 
                         leaves=leaves, 
                         summary=summary,
                         month=month,
                         year=year)


@app.route('/reports/detailed')
@role_required('admin', 'hr', 'manager')
def reports_detailed():
    """Detailed attendance report with filters and export"""
    from io import StringIO
    import csv
    
    # Get filters
    start_date_str = request.args.get('start_date')
    end_date_str = request.args.get('end_date')
    employee_filter = request.args.get('employee_id')
    department_filter = request.args.get('department_id')
    status_filter = request.args.get('status_filter')
    
    today = date.today()
    
    # Parse dates
    if start_date_str:
        start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
    else:
        start_date = today.replace(day=1)
    
    if end_date_str:
        end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()
    else:
        end_date = today
    
    # Build attendance query
    query = Attendance.query.filter(Attendance.date >= start_date, Attendance.date <= end_date)
    
    if employee_filter:
        query = query.filter_by(employee_id=employee_filter)
    
    if status_filter:
        query = query.filter_by(status=status_filter)
    
    # Role-based filtering
    if current_user.role == 'manager':
        manager_employee = Employee.query.filter_by(user_id=current_user.id).first()
        if manager_employee:
            team_ids = [e.id for e in Employee.query.filter_by(department_id=manager_employee.department_id).all()]
            query = query.filter(Attendance.employee_id.in_(team_ids))
    
    attendances = query.order_by(Attendance.date.desc()).all()
    
    # Handle CSV export
    if request.args.get('export') == 'csv':
        output = StringIO()
        writer = csv.writer(output)
        
        # Header
        writer.writerow(['Date', 'Employee Code', 'Employee Name', 'Department', 'Status', 
                        'Check In', 'Check Out', 'Work Hours', 'Edit Status'])
        
        # Data
        for att in attendances:
            writer.writerow([
                att.date.strftime('%d-%m-%Y'),
                att.employee.employee_code if att.employee else '',
                att.employee.employee_name if att.employee else '',
                att.employee.department.name if att.employee and att.employee.department else '',
                att.status.replace('-', ' ').title() if att.status else '',
                att.check_in_time.strftime('%H:%M') if att.check_in_time else '',
                att.check_out_time.strftime('%H:%M') if att.check_out_time else '',
                att.work_hours or '',
                att.edit_status.replace('_', ' ').title() if att.edit_status != 'none' else ''
            ])
        
        output.seek(0)
        filename = f"detailed_report_{start_date.strftime('%Y%m%d')}_{end_date.strftime('%Y%m%d')}.csv"
        
        return Response(
            output,
            mimetype='text/csv',
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )
    
    # Get employees for filter dropdown
    if current_user.role in ['admin', 'hr']:
        employees = Employee.query.filter_by(status='active').all()
        departments = Department.query.all()
    elif current_user.role == 'manager':
        manager_employee = Employee.query.filter_by(user_id=current_user.id).first()
        if manager_employee:
            employees = Employee.query.filter_by(department_id=manager_employee.department_id, status='active').all()
            departments = [manager_employee.department] if manager_employee.department else []
        else:
            employees = []
            departments = []
    else:
        employees = []
        departments = []
    
    # Calculate summary
    summary = {
        'total_records': len(attendances),
        'present': len([a for a in attendances if a.status == 'present']),
        'wfh': len([a for a in attendances if a.status == 'wfh']),
        'absent': len([a for a in attendances if a.status == 'absent']),
        'half_day': len([a for a in attendances if a.status == 'half-day']),
        'total_hours': sum([a.work_hours for a in attendances if a.work_hours])
    }
    
    return render_template('reports/detailed.html',
                         attendances=attendances,
                         employees=employees,
                         departments=departments,
                         start_date=start_date,
                         end_date=end_date,
                         employee_filter=employee_filter,
                         department_filter=department_filter,
                         status_filter=status_filter,
                         summary=summary)


@app.route('/my-requests')
@login_required
def my_requests():
    """My Requests page - shows all requests with stage-wise status for employee/manager"""
    employee = Employee.query.filter_by(user_id=current_user.id).first()
    if not employee:
        flash('Employee record not found.', 'error')
        return redirect(url_for('dashboard'))
    
    # Get attendance edit requests
    attendance_requests = Attendance.query.filter(
        Attendance.employee_id == employee.id,
        Attendance.edit_status != 'none'
    ).order_by(Attendance.requested_at.desc()).all()
    
    # Get reimbursement requests
    reimbursement_requests = Reimbursement.query.filter_by(
        employee_id=employee.id
    ).order_by(Reimbursement.requested_at.desc()).all()
    
    # Get leave requests
    leave_requests = Leave.query.filter_by(
        employee_id=employee.id
    ).order_by(Leave.created_at.desc()).all()
    
    return render_template('requests/my_requests.html',
                         attendance_requests=attendance_requests,
                         reimbursement_requests=reimbursement_requests,
                         leave_requests=leave_requests)


# ==================== FILE SERVING ROUTE ====================

@app.route('/uploads/<path:filename>')
@login_required
def uploaded_file(filename):
    """Serve uploaded files - requires login"""
    # Normalize path separators for Windows
    filename = filename.replace('\\', '/')
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)


# ==================== MAIN ====================

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True, host='0.0.0.0', port=5000)
