import io
import os
import random
import string
import datetime
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, send_file
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import mysql.connector

app = Flask(__name__, template_folder='templates', static_folder='static', static_url_path='/static')
app.secret_key = "servicehub_secret_key"

# Configure File Upload Folder & Validation
UPLOAD_FOLDER = os.path.join(app.static_folder, 'uploads')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'webp'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# MySQL Database Configuration for XAMPP
db_config = {
    "host": "localhost",
    "user": "root",
    "password": "",
    "database": "servicehub"
}

def get_db():
    """Establishes and returns a connection and dictionary cursor to the MySQL database."""
    conn = mysql.connector.connect(**db_config)
    cursor = conn.cursor(dictionary=True)
    return conn, cursor

def close_db(conn, cursor=None):
    """Safely closes MySQL cursor and connection."""
    if cursor:
        try:
            cursor.close()
        except Exception:
            pass
    if conn:
        try:
            conn.close()
        except Exception:
            pass

def init_db():
    """Ensures database 'servicehub' and all required tables exist in XAMPP MySQL."""
    try:
        # Initial connection without database selection to ensure DB exists
        conn = mysql.connector.connect(
            host=db_config["host"],
            user=db_config["user"],
            password=db_config["password"]
        )
        cursor = conn.cursor()
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS {db_config['database']}")
        cursor.close()
        conn.close()

        # Connect to servicehub database
        conn, cursor = get_db()

        # 1. users Table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INT AUTO_INCREMENT PRIMARY KEY,
                name VARCHAR(100) NOT NULL,
                email VARCHAR(100) NOT NULL UNIQUE,
                phone VARCHAR(20) NOT NULL,
                password VARCHAR(255) NOT NULL,
                role ENUM('user', 'admin') DEFAULT 'user',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)

        # Check if profile_image column exists in users table
        cursor.execute("SHOW COLUMNS FROM users LIKE %s", ('profile_image',))
        if not cursor.fetchone():
            cursor.execute("ALTER TABLE users ADD COLUMN profile_image VARCHAR(255) DEFAULT NULL AFTER phone")

        # 2. admins Table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS admins (
                id INT AUTO_INCREMENT PRIMARY KEY,
                username VARCHAR(100) NOT NULL UNIQUE,
                password VARCHAR(255) NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)

        # 3. complaint_categories Table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS complaint_categories (
                id INT AUTO_INCREMENT PRIMARY KEY,
                category_name VARCHAR(100) NOT NULL UNIQUE,
                description TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)

        # 4. complaints Table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS complaints (
                id INT AUTO_INCREMENT PRIMARY KEY,
                ticket_number VARCHAR(20) NOT NULL UNIQUE,
                user_id INT NOT NULL,
                company VARCHAR(100) DEFAULT 'LearnSphere',
                category_id INT DEFAULT NULL,
                complaint_category VARCHAR(100) DEFAULT NULL,
                subject VARCHAR(255) NOT NULL,
                description TEXT NOT NULL,
                attachment VARCHAR(255) DEFAULT NULL,
                status ENUM('Pending', 'In Progress', 'Resolved', 'Rejected') DEFAULT 'Pending',
                priority VARCHAR(20) DEFAULT 'Medium',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)

        # Check if company column exists (in case table was created earlier without company)
        cursor.execute("SHOW COLUMNS FROM complaints LIKE %s", ('company',))
        if not cursor.fetchone():
            cursor.execute("ALTER TABLE complaints ADD COLUMN company VARCHAR(100) DEFAULT 'LearnSphere' AFTER user_id")

        # 5. contact_messages Table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS contact_messages (
                id INT AUTO_INCREMENT PRIMARY KEY,
                name VARCHAR(100) NOT NULL,
                email VARCHAR(100) NOT NULL,
                subject VARCHAR(255) DEFAULT NULL,
                message TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)

        # 6. complaint_status_history Table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS complaint_status_history (
                id INT AUTO_INCREMENT PRIMARY KEY,
                complaint_id INT NOT NULL,
                status VARCHAR(50) NOT NULL,
                remarks TEXT,
                updated_by INT DEFAULT NULL,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (complaint_id) REFERENCES complaints(id) ON DELETE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)

        # Seed Complaint Categories (5 LearnSphere + 5 Maison Fleur)
        categories = [
            ("Login & Account Issue", "LearnSphere: Problems with login, password, or account access."),
            ("Course Access Issue", "LearnSphere: An enrolled course is not appearing or cannot be accessed."),
            ("Quiz & Assignment Issue", "LearnSphere: Problems with quizzes, assignments, submission, or results."),
            ("Certificate Issue", "LearnSphere: Certificate is not generating, downloading, or displaying correctly."),
            ("Technical Issue", "LearnSphere: General technical problems with the platform."),
            ("Order Issue", "Maison Fleur: Problems placing an order or incorrect order details."),
            ("Delivery Delay", "Maison Fleur: The flower order has not been delivered within the expected time."),
            ("Damaged/Wilted Flowers", "Maison Fleur: Flowers were delivered damaged, wilted, or in poor condition."),
            ("Payment Issue", "Maison Fleur: Payment failed or payment status was not updated correctly."),
            ("Refund/Replacement Request", "Maison Fleur: Customer wants a refund or replacement for their order.")
        ]
        for name, desc in categories:
            cursor.execute(
                "INSERT IGNORE INTO complaint_categories (category_name, description) VALUES (%s, %s)",
                (name, desc)
            )

        # Seed Default Admin Account in admins table
        cursor.execute("SELECT * FROM admins WHERE username = %s", ("admin",))
        if not cursor.fetchone():
            hashed_pass = generate_password_hash("admin123")
            cursor.execute(
                "INSERT INTO admins (username, password) VALUES (%s, %s)",
                ("admin", hashed_pass)
            )

        # Seed Default Admin Account in users table
        cursor.execute("SELECT * FROM users WHERE email = %s", ("areebahsange28@gmail.com",))
        if not cursor.fetchone():
            hashed_pass = generate_password_hash("admin123")
            cursor.execute(
                "INSERT INTO users (name, email, phone, password, role) VALUES (%s, %s, %s, %s, 'admin')",
                ("Administrator", "areebahsange28@gmail.com", "+1 800 555 0199", hashed_pass)
            )

        # Seed Single Dedicated Test User Account in users table
        cursor.execute("SELECT * FROM users WHERE email = %s", ("testuser@example.com",))
        if not cursor.fetchone():
            hashed_pass = generate_password_hash("user123")
            cursor.execute(
                "INSERT INTO users (name, email, phone, password, role) VALUES (%s, %s, %s, %s, 'user')",
                ("Company Test User", "testuser@example.com", "+1 800 555 0123", hashed_pass)
            )

        conn.commit()
        close_db(conn, cursor)
        print("[Database] XAMPP MySQL 'servicehub' database successfully initialized.")

    except Exception as e:
        print(f"[Database Initialization Error] Could not connect to MySQL XAMPP: {e}")

# Run database setup on server startup
init_db()

# Helper function to generate unique ticket numbers
def generate_ticket_number(cursor=None):
    while True:
        num = ''.join(random.choices(string.digits, k=4))
        ticket_num = f"#{num}"
        if cursor:
            cursor.execute("SELECT id FROM complaints WHERE ticket_number = %s", (ticket_num,))
            if not cursor.fetchone():
                return ticket_num
        else:
            return ticket_num

# Middleware for authentication check
def login_required(role=None):
    def decorator(f):
        def wrapper(*args, **kwargs):
            if 'user_id' not in session:
                flash('Please login to submit a complaint.', 'warning')
                if role == 'admin':
                    return redirect(url_for('admin_login', next=request.url))
                return redirect(url_for('login', next=request.url))
            if role and session.get('role') != role:
                flash('Unauthorized access.', 'danger')
                if session.get('role') == 'admin':
                    return redirect(url_for('admin_dashboard'))
                return redirect(url_for('user_dashboard'))
            return f(*args, **kwargs)
        wrapper.__name__ = f.__name__
        return wrapper
    return decorator

# ==================== PUBLIC ROUTES ====================

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/service.html')
@app.route('/services')
@app.route('/user/services')
def services():
    if 'user_id' not in session:
        return render_template('service.html')
    return render_template('user/services.html', active_page='services')

@app.route('/login', methods=['GET', 'POST'])
@app.route('/login.html', methods=['GET', 'POST'])
def login():
    next_page = request.args.get('next') or request.form.get('next')
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '').strip()

        if not email or not password:
            flash('Please enter email and password.', 'danger')
            return render_template('login.html', next=next_page)

        conn, cursor = get_db()
        
        # 1. Search in users table first
        cursor.execute("SELECT * FROM users WHERE email = %s", (email,))
        user = cursor.fetchone()

        if user and check_password_hash(user['password'], password):
            close_db(conn, cursor)
            session['user_id'] = user['id']
            session['user_name'] = user['name']
            session['role'] = user['role']
            session['email'] = user['email']
            session['profile_image'] = user.get('profile_image')
            flash(f"Welcome back, {user['name']}!", 'success')

            if next_page:
                return redirect(next_page)
            elif user['role'] == 'admin':
                return redirect(url_for('admin_dashboard'))
            else:
                return redirect(url_for('user_dashboard'))

        # 2. Search in admins table (if username used instead of email)
        cursor.execute("SELECT * FROM admins WHERE username = %s", (email,))
        admin = cursor.fetchone()

        if admin and check_password_hash(admin['password'], password):
            cursor.execute("SELECT id, profile_image FROM users WHERE role = 'admin' OR email = 'areebahsange28@gmail.com' LIMIT 1")
            admin_user = cursor.fetchone()
            admin_user_id = admin_user['id'] if admin_user else admin['id']
            profile_img = admin_user.get('profile_image') if admin_user else None
            close_db(conn, cursor)
            session['user_id'] = admin_user_id
            session['user_name'] = admin['username']
            session['role'] = 'admin'
            session['email'] = "areebahsange28@gmail.com"
            session['profile_image'] = profile_img
            flash(f"Welcome back, Administrator!", 'success')

            if next_page:
                return redirect(next_page)
            return redirect(url_for('admin_dashboard'))

        close_db(conn, cursor)
        flash('Invalid email/username or password.', 'danger')

    return render_template('login.html', next=next_page)

@app.route('/register', methods=['GET', 'POST'])
@app.route('/register.html', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip()
        phone = request.form.get('phone', '').strip()
        password = request.form.get('password', '').strip()

        if not name or not email or not phone or not password:
            flash('All fields are required.', 'danger')
            return render_template('register.html')

        conn, cursor = get_db()
        cursor.execute("SELECT id FROM users WHERE email = %s", (email,))
        existing_user = cursor.fetchone()

        if existing_user:
            close_db(conn, cursor)
            flash('An account with this email address already exists.', 'danger')
            return render_template('register.html')

        hashed_pass = generate_password_hash(password)
        cursor.execute(
            "INSERT INTO users (name, email, phone, password, role) VALUES (%s, %s, %s, %s, 'user')",
            (name, email, phone, hashed_pass)
        )
        conn.commit()
        close_db(conn, cursor)

        try:
            from documents.generate_db_records import generate_db_records_doc
            generate_db_records_doc()
        except Exception:
            pass

        flash('Registration successful! Please login with your new account credentials.', 'success')
        return redirect(url_for('login'))

    return render_template('register.html')

@app.route('/contact', methods=['GET', 'POST'])
@app.route('/forms/contact.php', methods=['GET', 'POST'])
def contact():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip()
        subject = request.form.get('subject', '').strip()
        message = request.form.get('message', '').strip()

        if name and email and message:
            conn, cursor = get_db()
            cursor.execute(
                "INSERT INTO contact_messages (name, email, subject, message) VALUES (%s, %s, %s, %s)",
                (name, email, subject, message)
            )
            conn.commit()
            close_db(conn, cursor)
            
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return 'OK'
            
            flash('Thank you for contacting us! Your message has been received.', 'success')
            return redirect(url_for('index') + '#contact')
        
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return 'Please fill in all required fields.'
        flash('Please fill in all required fields.', 'danger')
        return redirect(url_for('index') + '#contact')

    return redirect(url_for('index') + '#contact')

@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out successfully.', 'info')
    return redirect(url_for('login'))

# ==================== ADMIN AUTHENTICATION ====================

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '').strip()

        if not username or not password:
            flash('Please enter username and password.', 'danger')
            return render_template('admin/login.html')

        conn, cursor = get_db()

        # Check admins table first
        cursor.execute("SELECT * FROM admins WHERE username = %s", (username,))
        admin = cursor.fetchone()

        if admin and check_password_hash(admin['password'], password):
            cursor.execute("SELECT id, profile_image FROM users WHERE role = 'admin' OR email = 'areebahsange28@gmail.com' LIMIT 1")
            admin_user = cursor.fetchone()
            admin_user_id = admin_user['id'] if admin_user else admin['id']
            profile_img = admin_user.get('profile_image') if admin_user else None
            close_db(conn, cursor)
            session['user_id'] = admin_user_id
            session['user_name'] = admin['username']
            session['role'] = 'admin'
            session['email'] = f"{admin['username']}@servicehub.com"
            session['profile_image'] = profile_img
            flash('Administrator authenticated successfully.', 'success')
            return redirect(url_for('admin_dashboard'))

        # Fallback check users table with role = 'admin'
        cursor.execute("SELECT * FROM users WHERE (email = %s OR name = %s) AND role = 'admin'", (username, username))
        user_admin = cursor.fetchone()
        close_db(conn, cursor)

        if user_admin and check_password_hash(user_admin['password'], password):
            session['user_id'] = user_admin['id']
            session['user_name'] = user_admin['name']
            session['role'] = 'admin'
            session['email'] = user_admin['email']
            session['profile_image'] = user_admin.get('profile_image')
            flash('Administrator authenticated successfully.', 'success')
            return redirect(url_for('admin_dashboard'))

        flash('Invalid admin credentials.', 'danger')

    return render_template('admin/login.html')

# ==================== USER DASHBOARD ROUTES ====================

@app.route('/hero/submit-complaint')
def hero_submit_complaint():
    if 'user_id' not in session:
        flash('Please login to submit a complaint.', 'warning')
        return redirect(url_for('login', next=url_for('user_dashboard', action='submit')))
    return redirect(url_for('user_dashboard', action='submit'))

@app.route('/hero/track-complaint')
def hero_track_complaint():
    if 'user_id' not in session:
        flash('Please login to track your complaints.', 'warning')
        return redirect(url_for('login', next=url_for('user_track_complaint')))
    return redirect(url_for('user_track_complaint'))

def fetch_complaint_history(cursor, complaint_id):
    cursor.execute("""
        SELECT status, remarks, updated_at 
        FROM complaint_status_history 
        WHERE complaint_id = %s 
        ORDER BY updated_at ASC, id ASC
    """, (complaint_id,))
    rows = cursor.fetchall()
    for row in rows:
        dt = row.get('updated_at')
        if hasattr(dt, 'strftime'):
            row['updated_at'] = dt.strftime('%d %b %Y %I:%M %p')
        elif dt:
            row['updated_at'] = str(dt)
        else:
            row['updated_at'] = ''
    return rows

@app.route('/dashboard')
@app.route('/user/dashboard')
@login_required('user')
def user_dashboard():
    action = request.args.get('action', '').strip()
    if action == 'submit':
        return redirect(url_for('services'))
    elif action == 'track':
        return redirect(url_for('user_track_complaint'))

    user_id = session['user_id']
    conn, cursor = get_db()

    # User statistics from MySQL
    cursor.execute("SELECT COUNT(*) as total FROM complaints WHERE user_id = %s", (user_id,))
    total = cursor.fetchone()['total']

    cursor.execute("SELECT COUNT(*) as pending FROM complaints WHERE user_id = %s AND status = 'Pending'", (user_id,))
    pending = cursor.fetchone()['pending']

    cursor.execute("SELECT COUNT(*) as in_progress FROM complaints WHERE user_id = %s AND status = 'In Progress'", (user_id,))
    in_progress = cursor.fetchone()['in_progress']

    cursor.execute("SELECT COUNT(*) as resolved FROM complaints WHERE user_id = %s AND status = 'Resolved'", (user_id,))
    resolved = cursor.fetchone()['resolved']

    cursor.execute("SELECT COUNT(*) as rejected FROM complaints WHERE user_id = %s AND status = 'Rejected'", (user_id,))
    rejected = cursor.fetchone()['rejected']

    # Fetch user's recent complaints
    cursor.execute("""
        SELECT c.*, COALESCE(cat.category_name, c.complaint_category, 'General') as category_name 
        FROM complaints c 
        LEFT JOIN complaint_categories cat ON c.category_id = cat.id 
        WHERE c.user_id = %s 
        ORDER BY c.created_at DESC LIMIT 5
    """, (user_id,))
    recent_complaints = cursor.fetchall()

    for item in recent_complaints:
        item['history'] = fetch_complaint_history(cursor, item['id'])

    close_db(conn, cursor)

    stats = {
        'total': total,
        'pending': pending,
        'in_progress': in_progress,
        'resolved': resolved,
        'rejected': rejected
    }

    return render_template(
        'user/dashboard.html',
        active_page='user_dashboard',
        stats=stats,
        recent_complaints=recent_complaints
    )

@app.route('/submit_complaint', methods=['GET', 'POST'])
@app.route('/user/submit-complaint', methods=['GET', 'POST'])
@login_required('user')
def user_submit_complaint():
    conn, cursor = get_db()

    if request.method == 'POST':
        user_id = session.get('user_id')
        
        # Verify user_id exists in users table to prevent Foreign Key IntegrityError
        cursor.execute("SELECT id FROM users WHERE id = %s", (user_id,))
        user_row = cursor.fetchone()
        if not user_row:
            user_email = session.get('email')
            if user_email:
                cursor.execute("SELECT id FROM users WHERE email = %s", (user_email,))
                user_row = cursor.fetchone()
            if user_row:
                user_id = user_row['id']
                session['user_id'] = user_id
            else:
                user_name = session.get('user_name', 'Customer User')
                hashed_pass = generate_password_hash('user123')
                phone = '+1 800 555 0199'
                user_email = user_email or f"user_{random.randint(1000,9999)}@servicehub.com"
                cursor.execute(
                    "INSERT INTO users (name, email, phone, password, role) VALUES (%s, %s, %s, %s, 'user')",
                    (user_name, user_email, phone, hashed_pass)
                )
                conn.commit()
                user_id = cursor.lastrowid
                session['user_id'] = user_id

        company = request.form.get('company', 'LearnSphere').strip()
        subject = request.form.get('subject', '').strip()
        description = request.form.get('description', '').strip()
        priority = request.form.get('priority', 'Medium')

        if not subject or not description:
            flash('Subject and description are required.', 'danger')
            close_db(conn, cursor)
            return redirect(url_for('user_submit_complaint'))

        # Resolve category_id and complaint_category cleanly
        category_input = request.form.get('category_id') or request.form.get('complaint_category') or request.form.get('issue') or 'General'
        category_id = None
        complaint_category = "General"

        if isinstance(category_input, int) or (isinstance(category_input, str) and str(category_input).isdigit()):
            cat_id_int = int(category_input)
            cursor.execute("SELECT id, category_name FROM complaint_categories WHERE id = %s", (cat_id_int,))
            cat_row = cursor.fetchone()
            if cat_row:
                category_id = cat_row['id']
                complaint_category = cat_row['category_name']
        else:
            complaint_category = str(category_input).strip()
            cursor.execute("SELECT id, category_name FROM complaint_categories WHERE category_name = %s", (complaint_category,))
            cat_row = cursor.fetchone()
            if cat_row:
                category_id = cat_row['id']
                complaint_category = cat_row['category_name']
            else:
                # Insert missing category to satisfy foreign key requirement
                try:
                    cursor.execute("INSERT INTO complaint_categories (category_name, description) VALUES (%s, %s)", (complaint_category, f"Category for {complaint_category}"))
                    conn.commit()
                    category_id = cursor.lastrowid
                except Exception:
                    cursor.execute("SELECT id FROM complaint_categories WHERE category_name = %s", (complaint_category,))
                    r = cursor.fetchone()
                    if r:
                        category_id = r['id']

        ticket_num = generate_ticket_number(cursor)

        cursor.execute("""
            INSERT INTO complaints (ticket_number, user_id, company, category_id, complaint_category, subject, description, attachment, priority, status)
            VALUES (%s, %s, %s, %s, %s, %s, %s, NULL, %s, 'Pending')
        """, (ticket_num, user_id, company, category_id, complaint_category, subject, description, priority))

        complaint_id = cursor.lastrowid

        # Insert initial status history log
        cursor.execute("""
            INSERT INTO complaint_status_history (complaint_id, status, remarks, updated_by)
            VALUES (%s, 'Pending', 'Complaint submitted by user.', %s)
        """, (complaint_id, user_id))

        conn.commit()
        close_db(conn, cursor)

        flash(f'Complaint ticket {ticket_num} for {company} submitted successfully!', 'success')
        return redirect(url_for('user_dashboard'))

    cursor.execute("SELECT * FROM complaint_categories ORDER BY category_name ASC")
    categories = cursor.fetchall()
    close_db(conn, cursor)

    return render_template('user/submit_complaint.html', active_page='submit_complaint', categories=categories)

@app.route('/my_complaints')
@app.route('/user/my-complaints')
@login_required('user')
def user_my_complaints():
    user_id = session['user_id']
    conn, cursor = get_db()

    cursor.execute("""
        SELECT c.*, COALESCE(cat.category_name, c.complaint_category, 'General') as category_name 
        FROM complaints c 
        LEFT JOIN complaint_categories cat ON c.category_id = cat.id 
        WHERE c.user_id = %s 
        ORDER BY c.created_at DESC
    """, (user_id,))
    complaints = cursor.fetchall()

    # Fetch status history for each complaint
    for item in complaints:
        item['history'] = fetch_complaint_history(cursor, item['id'])

    close_db(conn, cursor)
    return render_template('user/my_complaints.html', active_page='my_complaints', complaints=complaints)

@app.route('/track_complaint')
@app.route('/user/track-complaint')
@login_required('user')
def user_track_complaint():
    user_id = session['user_id']
    conn, cursor = get_db()

    cursor.execute("""
        SELECT c.*, COALESCE(cat.category_name, c.complaint_category, 'General') as category_name 
        FROM complaints c 
        LEFT JOIN complaint_categories cat ON c.category_id = cat.id 
        WHERE c.user_id = %s 
        ORDER BY c.created_at DESC
    """, (user_id,))
    complaints = cursor.fetchall()

    # Fetch status history for each complaint
    for item in complaints:
        item['history'] = fetch_complaint_history(cursor, item['id'])

    close_db(conn, cursor)
    return render_template('user/track_complaint.html', active_page='track_complaint', complaints=complaints)

@app.route('/user/profile', methods=['GET', 'POST'])
@login_required('user')
def user_profile():
    user_id = session['user_id']
    conn, cursor = get_db()

    if request.method == 'POST':
        action = request.form.get('action', '').strip()

        # Handle Photo Removal
        if action == 'remove_photo':
            cursor.execute("UPDATE users SET profile_image = NULL WHERE id = %s", (user_id,))
            conn.commit()
            session['profile_image'] = None
            close_db(conn, cursor)
            flash('Profile picture removed successfully.', 'info')
            return redirect(url_for('user_profile'))

        name = request.form.get('name', '').strip()
        phone = request.form.get('phone', '').strip()
        new_pass = request.form.get('new_password', '').strip()

        img_filename = None
        if 'profile_image' in request.files:
            file = request.files['profile_image']
            if file and file.filename != '':
                if not allowed_file(file.filename):
                    close_db(conn, cursor)
                    flash('Invalid image format! Only PNG, JPG, JPEG, and WEBP files are allowed.', 'danger')
                    return redirect(url_for('user_profile'))
                
                sec_name = secure_filename(file.filename)
                ext = sec_name.rsplit('.', 1)[1].lower() if '.' in sec_name else 'jpg'
                img_filename = f"profile_user_{user_id}_{int(datetime.datetime.now().timestamp())}.{ext}"
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], img_filename))
                session['profile_image'] = img_filename

        if img_filename and new_pass:
            hashed_pass = generate_password_hash(new_pass)
            cursor.execute("UPDATE users SET name = %s, phone = %s, profile_image = %s, password = %s WHERE id = %s", (name, phone, img_filename, hashed_pass, user_id))
        elif img_filename:
            cursor.execute("UPDATE users SET name = %s, phone = %s, profile_image = %s WHERE id = %s", (name, phone, img_filename, user_id))
        elif new_pass:
            hashed_pass = generate_password_hash(new_pass)
            cursor.execute("UPDATE users SET name = %s, phone = %s, password = %s WHERE id = %s", (name, phone, hashed_pass, user_id))
        else:
            cursor.execute("UPDATE users SET name = %s, phone = %s WHERE id = %s", (name, phone, user_id))

        conn.commit()
        session['user_name'] = name
        close_db(conn, cursor)

        flash('Profile and profile picture updated successfully!', 'success')
        return redirect(url_for('user_profile'))

    cursor.execute("SELECT * FROM users WHERE id = %s", (user_id,))
    user = cursor.fetchone()
    if not user and session.get('email'):
        cursor.execute("SELECT * FROM users WHERE email = %s", (session.get('email'),))
        user = cursor.fetchone()
    if not user:
        user = {
            'id': user_id,
            'name': session.get('user_name', 'User'),
            'email': session.get('email', 'user@example.com'),
            'phone': '+1 800 555 0123',
            'profile_image': session.get('profile_image')
        }

    if user and user.get('profile_image'):
        session['profile_image'] = user['profile_image']
    close_db(conn, cursor)

    return render_template('user/profile.html', active_page='profile', user=user)

# ==================== ADMIN DASHBOARD ROUTES ====================

@app.route('/admin/dashboard')
@login_required('admin')
def admin_dashboard():
    current_status = request.args.get('status', '').strip()
    search_query = request.args.get('search', '').strip()

    conn, cursor = get_db()

    cursor.execute("SELECT COUNT(*) as total_users FROM users WHERE role = 'user'")
    total_users = cursor.fetchone()['total_users']

    cursor.execute("SELECT COUNT(*) as total_complaints FROM complaints")
    total_complaints = cursor.fetchone()['total_complaints']

    cursor.execute("SELECT COUNT(*) as pending FROM complaints WHERE status = 'Pending'")
    pending = cursor.fetchone()['pending']

    cursor.execute("SELECT COUNT(*) as in_progress FROM complaints WHERE status = 'In Progress'")
    in_progress = cursor.fetchone()['in_progress']

    cursor.execute("SELECT COUNT(*) as resolved FROM complaints WHERE status = 'Resolved'")
    resolved = cursor.fetchone()['resolved']

    cursor.execute("SELECT COUNT(*) as rejected FROM complaints WHERE status = 'Rejected'")
    rejected = cursor.fetchone()['rejected']

    query = """
        SELECT c.*, u.name as user_name, u.email as user_email, u.phone as user_phone, 
               COALESCE(cat.category_name, c.complaint_category, 'General') as category_name 
        FROM complaints c 
        JOIN users u ON c.user_id = u.id 
        LEFT JOIN complaint_categories cat ON c.category_id = cat.id 
        WHERE 1=1
    """
    params = []

    if current_status:
        query += " AND c.status = %s"
        params.append(current_status)

    if search_query:
        query += " AND (c.ticket_number LIKE %s OR u.name LIKE %s OR c.subject LIKE %s OR c.company LIKE %s)"
        params.extend([f"%{search_query}%", f"%{search_query}%", f"%{search_query}%", f"%{search_query}%"])

    query += " ORDER BY c.created_at DESC"

    cursor.execute(query, tuple(params))
    recent_complaints = cursor.fetchall()

    close_db(conn, cursor)

    stats = {
        'total_users': total_users,
        'total_complaints': total_complaints,
        'pending': pending,
        'in_progress': in_progress,
        'resolved': resolved,
        'rejected': rejected
    }

    return render_template(
        'admin/dashboard.html',
        active_page='admin_dashboard',
        stats=stats,
        recent_complaints=recent_complaints,
        current_status=current_status,
        search_query=search_query
    )

@app.route('/admin/users')
@app.route('/admin/manage-users')
@login_required('admin')
def admin_manage_users():
    conn, cursor = get_db()
    cursor.execute("""
        SELECT u.*, COUNT(c.id) as complaint_count 
        FROM users u 
        LEFT JOIN complaints c ON u.id = c.user_id 
        GROUP BY u.id 
        ORDER BY u.created_at DESC
    """)
    users = cursor.fetchall()
    close_db(conn, cursor)

    return render_template('admin/manage_users.html', active_page='manage_users', users=users)

@app.route('/admin/complaints')
@app.route('/admin/manage-complaints')
@login_required('admin')
def admin_manage_complaints():
    status_filter = request.args.get('status', '').strip()
    conn, cursor = get_db()
    
    if status_filter:
        cursor.execute("""
            SELECT c.*, u.name as user_name, u.email as user_email, u.phone as user_phone, 
                   COALESCE(cat.category_name, c.complaint_category, 'General') as category_name 
            FROM complaints c 
            JOIN users u ON c.user_id = u.id 
            LEFT JOIN complaint_categories cat ON c.category_id = cat.id 
            WHERE c.status = %s
            ORDER BY c.created_at DESC
        """, (status_filter,))
    else:
        cursor.execute("""
            SELECT c.*, u.name as user_name, u.email as user_email, u.phone as user_phone, 
                   COALESCE(cat.category_name, c.complaint_category, 'General') as category_name 
            FROM complaints c 
            JOIN users u ON c.user_id = u.id 
            LEFT JOIN complaint_categories cat ON c.category_id = cat.id 
            ORDER BY c.created_at DESC
        """)
    complaints = cursor.fetchall()
    close_db(conn, cursor)

    return render_template('admin/manage_complaints.html', active_page='manage_complaints', complaints=complaints, current_filter=status_filter)

@app.route('/admin/categories')
@login_required('admin')
def admin_categories():
    flash('Complaint Categories page is no longer available in the Admin Dashboard.', 'info')
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/delete-complaint/<int:complaint_id>')
@login_required('admin')
def admin_delete_complaint(complaint_id):
    conn, cursor = get_db()
    cursor.execute("DELETE FROM complaints WHERE id = %s", (complaint_id,))
    conn.commit()
    close_db(conn, cursor)

    flash('Complaint ticket deleted successfully.', 'success')
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/update-status', methods=['POST'])
@app.route('/admin/update_complaint/<int:complaint_id>', methods=['POST'])
@login_required('admin')
def admin_update_status(complaint_id=None):
    if session.get('role') != 'admin':
        flash('Unauthorized access.', 'danger')
        return redirect(url_for('admin_login'))

    if not complaint_id:
        complaint_id = request.form.get('complaint_id')

    new_status = request.form.get('status')
    remarks = request.form.get('remarks', '').strip()
    admin_id = session.get('user_id')

    if complaint_id and new_status:
        conn, cursor = get_db()
        cursor.execute("UPDATE complaints SET status = %s WHERE id = %s", (new_status, complaint_id))
        cursor.execute("""
            INSERT INTO complaint_status_history (complaint_id, status, remarks, updated_by)
            VALUES (%s, %s, %s, %s)
        """, (complaint_id, new_status, remarks, admin_id))
        conn.commit()
        close_db(conn, cursor)

        flash(f'Complaint ticket status updated to "{new_status}".', 'success')

    return redirect(request.referrer or url_for('admin_dashboard'))

@app.route('/admin/profile', methods=['GET', 'POST'])
@login_required('admin')
def admin_profile():
    admin_id = session['user_id']
    conn, cursor = get_db()

    if request.method == 'POST':
        action = request.form.get('action', '').strip()

        # Handle Photo Removal
        if action == 'remove_photo':
            cursor.execute("UPDATE users SET profile_image = NULL WHERE id = %s", (admin_id,))
            conn.commit()
            session['profile_image'] = None
            close_db(conn, cursor)
            flash('Admin profile picture removed successfully.', 'info')
            return redirect(url_for('admin_profile'))

        name = request.form.get('name', '').strip()
        phone = request.form.get('phone', '').strip()
        new_pass = request.form.get('new_password', '').strip()

        img_filename = None
        if 'profile_image' in request.files:
            file = request.files['profile_image']
            if file and file.filename != '':
                if not allowed_file(file.filename):
                    close_db(conn, cursor)
                    flash('Invalid image format! Only PNG, JPG, JPEG, and WEBP files are allowed.', 'danger')
                    return redirect(url_for('admin_profile'))
                
                sec_name = secure_filename(file.filename)
                ext = sec_name.rsplit('.', 1)[1].lower() if '.' in sec_name else 'jpg'
                img_filename = f"profile_admin_{admin_id}_{int(datetime.datetime.now().timestamp())}.{ext}"
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], img_filename))
                session['profile_image'] = img_filename

        # Update users / admins tables
        if img_filename and new_pass:
            hashed_pass = generate_password_hash(new_pass)
            cursor.execute("UPDATE users SET name = %s, phone = %s, profile_image = %s, password = %s WHERE id = %s", (name, phone, img_filename, hashed_pass, admin_id))
            cursor.execute("UPDATE admins SET password = %s WHERE id = %s", (hashed_pass, admin_id))
        elif img_filename:
            cursor.execute("UPDATE users SET name = %s, phone = %s, profile_image = %s WHERE id = %s", (name, phone, img_filename, admin_id))
        elif new_pass:
            hashed_pass = generate_password_hash(new_pass)
            cursor.execute("UPDATE users SET name = %s, phone = %s, password = %s WHERE id = %s", (name, phone, hashed_pass, admin_id))
            cursor.execute("UPDATE admins SET password = %s WHERE id = %s", (hashed_pass, admin_id))
        else:
            cursor.execute("UPDATE users SET name = %s, phone = %s WHERE id = %s", (name, phone, admin_id))

        conn.commit()
        session['user_name'] = name
        close_db(conn, cursor)

        flash('Admin profile and profile picture updated successfully!', 'success')
        return redirect(url_for('admin_profile'))

    cursor.execute("SELECT * FROM users WHERE id = %s", (admin_id,))
    user = cursor.fetchone()
    if not user:
        cursor.execute("SELECT id, username as name, 'admin@servicehub.com' as email, '+1 800 555 0199' as phone FROM admins WHERE id = %s", (admin_id,))
        user = cursor.fetchone()

    if user and user.get('profile_image'):
        session['profile_image'] = user['profile_image']

    close_db(conn, cursor)
    return render_template('admin/profile.html', active_page='admin_profile', user=user)

@app.route('/admin/delete-user/<int:user_id>')
@login_required('admin')
def admin_delete_user(user_id):
    conn, cursor = get_db()
    cursor.execute("SELECT role, name FROM users WHERE id = %s", (user_id,))
    target_user = cursor.fetchone()

    if not target_user:
        close_db(conn, cursor)
        flash('User account not found.', 'danger')
        return redirect(url_for('admin_manage_users'))

    if target_user['role'] == 'admin':
        close_db(conn, cursor)
        flash('Action prohibited: Administrator account cannot be deleted.', 'danger')
        return redirect(url_for('admin_manage_users'))

    # Delete complaints of target user first to prevent foreign key errors
    cursor.execute("DELETE FROM complaints WHERE user_id = %s", (user_id,))
    cursor.execute("DELETE FROM users WHERE id = %s", (user_id,))
    conn.commit()
    close_db(conn, cursor)

    flash(f"User account '{target_user['name']}' deleted successfully.", 'success')
    return redirect(url_for('admin_manage_users'))

@app.route('/admin/reports')
@login_required('admin')
def admin_reports():
    conn, cursor = get_db()

    cursor.execute("SELECT COUNT(*) as total_users FROM users WHERE role = 'user'")
    total_users = cursor.fetchone()['total_users']

    cursor.execute("SELECT COUNT(*) as total_complaints FROM complaints")
    total_complaints = cursor.fetchone()['total_complaints']

    cursor.execute("SELECT COUNT(*) as pending FROM complaints WHERE status = 'Pending'")
    pending = cursor.fetchone()['pending']
    cursor.execute("SELECT COUNT(*) as in_progress FROM complaints WHERE status = 'In Progress'")
    in_progress = cursor.fetchone()['in_progress']
    cursor.execute("SELECT COUNT(*) as resolved FROM complaints WHERE status = 'Resolved'")
    resolved = cursor.fetchone()['resolved']
    cursor.execute("SELECT COUNT(*) as rejected FROM complaints WHERE status = 'Rejected'")
    rejected = cursor.fetchone()['rejected']

    status_counts = {
        'pending': pending,
        'in_progress': in_progress,
        'resolved': resolved,
        'rejected': rejected
    }

    cursor.execute("SELECT COUNT(*) as cnt FROM complaints WHERE company = 'LearnSphere'")
    ls_count = cursor.fetchone()['cnt']
    cursor.execute("SELECT COUNT(*) as cnt FROM complaints WHERE company = 'Maison Fleur'")
    mf_count = cursor.fetchone()['cnt']

    platform_stats = {
        'learnsphere': ls_count,
        'maison_fleur': mf_count
    }

    cursor.execute("""
        SELECT cat.category_name,
               COUNT(c.id) as total,
               SUM(CASE WHEN c.status = 'Pending' THEN 1 ELSE 0 END) as pending,
               SUM(CASE WHEN c.status = 'In Progress' THEN 1 ELSE 0 END) as in_progress,
               SUM(CASE WHEN c.status = 'Resolved' THEN 1 ELSE 0 END) as resolved,
               SUM(CASE WHEN c.status = 'Rejected' THEN 1 ELSE 0 END) as rejected
        FROM complaint_categories cat
        LEFT JOIN complaints c ON cat.id = c.category_id
        GROUP BY cat.id, cat.category_name
        ORDER BY total DESC
    """)
    category_stats = cursor.fetchall()
    close_db(conn, cursor)

    return render_template(
        'admin/reports.html',
        active_page='reports',
        total_users=total_users,
        total_complaints=total_complaints,
        status_counts=status_counts,
        platform_stats=platform_stats,
        category_stats=category_stats
    )

@app.route('/admin/reports/download')
@app.route('/admin/download-report')
@login_required('admin')
def admin_download_report():
    from reportlab.lib.pagesizes import letter
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib import colors

    conn, cursor = get_db()

    cursor.execute("SELECT COUNT(*) as total_users FROM users WHERE role = 'user'")
    total_users = cursor.fetchone()['total_users']

    cursor.execute("SELECT COUNT(*) as total_complaints FROM complaints")
    total_complaints = cursor.fetchone()['total_complaints']

    cursor.execute("SELECT COUNT(*) as pending FROM complaints WHERE status = 'Pending'")
    pending = cursor.fetchone()['pending']
    cursor.execute("SELECT COUNT(*) as in_progress FROM complaints WHERE status = 'In Progress'")
    in_progress = cursor.fetchone()['in_progress']
    cursor.execute("SELECT COUNT(*) as resolved FROM complaints WHERE status = 'Resolved'")
    resolved = cursor.fetchone()['resolved']
    cursor.execute("SELECT COUNT(*) as rejected FROM complaints WHERE status = 'Rejected'")
    rejected = cursor.fetchone()['rejected']

    cursor.execute("SELECT COUNT(*) as cnt FROM complaints WHERE company = 'LearnSphere'")
    ls_count = cursor.fetchone()['cnt']
    cursor.execute("SELECT COUNT(*) as cnt FROM complaints WHERE company = 'Maison Fleur'")
    mf_count = cursor.fetchone()['cnt']

    cursor.execute("""
        SELECT cat.category_name,
               COUNT(c.id) as total,
               SUM(CASE WHEN c.status = 'Pending' THEN 1 ELSE 0 END) as pending,
               SUM(CASE WHEN c.status = 'In Progress' THEN 1 ELSE 0 END) as in_progress,
               SUM(CASE WHEN c.status = 'Resolved' THEN 1 ELSE 0 END) as resolved,
               SUM(CASE WHEN c.status = 'Rejected' THEN 1 ELSE 0 END) as rejected
        FROM complaint_categories cat
        LEFT JOIN complaints c ON cat.id = c.category_id
        GROUP BY cat.id, cat.category_name
        ORDER BY total DESC
    """)
    category_stats = cursor.fetchall()
    close_db(conn, cursor)

    resolution_rate = round((resolved / total_complaints * 100), 1) if total_complaints > 0 else 0.0

    # Create PDF document buffer
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle('DocTitle', parent=styles['Heading1'], fontSize=20, leading=24, textColor=colors.HexColor('#0f172a'), spaceAfter=4)
    subtitle_style = ParagraphStyle('DocSubtitle', parent=styles['Normal'], fontSize=10, leading=13, textColor=colors.HexColor('#64748b'), spaceAfter=15)
    section_style = ParagraphStyle('DocSection', parent=styles['Heading2'], fontSize=12, leading=16, textColor=colors.HexColor('#1e293b'), spaceAfter=8, spaceBefore=12)
    text_style = ParagraphStyle('DocText', parent=styles['Normal'], fontSize=9, leading=12, textColor=colors.HexColor('#334155'))
    bold_text = ParagraphStyle('BoldText', parent=text_style, fontName='Helvetica-Bold')

    story = []

    # Report Header
    now_str = datetime.datetime.now().strftime('%B %d, %Y - %I:%M %p')
    story.append(Paragraph("ServiceHub CRM", title_style))
    story.append(Paragraph(f"Admin Complaint Management Report &bull; Generated: {now_str}", subtitle_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#cbd5e1'), spaceAfter=15))

    # Executive Overview Table
    story.append(Paragraph("1. Key System Metrics & Platform Performance", section_style))
    overview_data = [
        [Paragraph("Metric Name", bold_text), Paragraph("Value", bold_text), Paragraph("Metric Name", bold_text), Paragraph("Value", bold_text)],
        [Paragraph("Total Registered Users", text_style), Paragraph(str(total_users), text_style), Paragraph("LearnSphere Complaints", text_style), Paragraph(str(ls_count), text_style)],
        [Paragraph("Total Submitted Complaints", text_style), Paragraph(str(total_complaints), text_style), Paragraph("Maison Fleur Complaints", text_style), Paragraph(str(mf_count), text_style)],
        [Paragraph("Resolution Rate", text_style), Paragraph(f"{resolution_rate}%", text_style), Paragraph("Report Source", text_style), Paragraph("Live MySQL Audit", text_style)]
    ]
    t_overview = Table(overview_data, colWidths=[140, 110, 150, 140])
    t_overview.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#f1f5f9')),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#e2e8f0')),
        ('ALIGN', (1,0), (1,-1), 'CENTER'),
        ('ALIGN', (3,0), (3,-1), 'CENTER'),
        ('BOTTOMPADDING', (0,0), (-1,-1), 6),
        ('TOPPADDING', (0,0), (-1,-1), 6),
    ]))
    story.append(t_overview)

    # Status Breakdown Table
    story.append(Spacer(1, 10))
    story.append(Paragraph("2. Complaints by Status Breakdown", section_style))
    status_data = [
        [Paragraph("Status", bold_text), Paragraph("Description", bold_text), Paragraph("Ticket Count", bold_text)],
        [Paragraph("Pending", text_style), Paragraph("New complaints awaiting admin review", text_style), Paragraph(str(pending), text_style)],
        [Paragraph("In Progress", text_style), Paragraph("Tickets currently under active investigation", text_style), Paragraph(str(in_progress), text_style)],
        [Paragraph("Resolved", text_style), Paragraph("Complaints successfully resolved and closed", text_style), Paragraph(str(resolved), text_style)],
        [Paragraph("Rejected", text_style), Paragraph("Invalid or duplicate complaint submissions", text_style), Paragraph(str(rejected), text_style)],
    ]
    t_status = Table(status_data, colWidths=[120, 300, 120])
    t_status.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#f1f5f9')),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#e2e8f0')),
        ('ALIGN', (2,0), (2,-1), 'CENTER'),
        ('BOTTOMPADDING', (0,0), (-1,-1), 6),
        ('TOPPADDING', (0,0), (-1,-1), 6),
    ]))
    story.append(t_status)

    # Category Breakdown Table
    story.append(Spacer(1, 10))
    story.append(Paragraph("3. Category Breakdown", section_style))
    cat_data = [[
        Paragraph("Category Name", bold_text),
        Paragraph("Total", bold_text),
        Paragraph("Pending", bold_text),
        Paragraph("In Progress", bold_text),
        Paragraph("Resolved", bold_text),
        Paragraph("Rejected", bold_text)
    ]]

    for cat in category_stats:
        cat_data.append([
            Paragraph(str(cat['category_name']), text_style),
            Paragraph(str(cat['total']), text_style),
            Paragraph(str(cat['pending'] or 0), text_style),
            Paragraph(str(cat['in_progress'] or 0), text_style),
            Paragraph(str(cat['resolved'] or 0), text_style),
            Paragraph(str(cat['rejected'] or 0), text_style)
        ])

    t_cat = Table(cat_data, colWidths=[190, 70, 70, 70, 70, 70])
    t_cat.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#f1f5f9')),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#e2e8f0')),
        ('ALIGN', (1,0), (-1,-1), 'CENTER'),
        ('BOTTOMPADDING', (0,0), (-1,-1), 5),
        ('TOPPADDING', (0,0), (-1,-1), 5),
    ]))
    story.append(t_cat)

    doc.build(story)
    buffer.seek(0)

    filename = f"ServiceHub_CRM_Report_{datetime.date.today().strftime('%Y-%m-%d')}.pdf"
    return send_file(
        buffer,
        as_attachment=True,
        download_name=filename,
        mimetype='application/pdf'
    )

if __name__ == '__main__':
    print("[ServiceHub CRM] Starting Flask application on http://localhost:5000...")
    app.run(debug=True, port=5000)
