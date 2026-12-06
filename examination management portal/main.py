
import sqlite3
from flask import Flask, render_template, request, redirect, url_for, flash, session

app = Flask(__name__)
app.config['SECRET_KEY'] = 'East'


def get_connection():
    con = sqlite3.connect('examination.db')
    con.execute("PRAGMA foreign_keys = ON")
    return con


@app.route('/')
def home():
    return redirect(url_for('login'))



@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form['name'].strip()
        username = request.form['username'].strip().lower()
        email = request.form['email'].strip().lower()
        password = request.form['password']
        department = request.form['department'].strip()
        role = request.form['role']

        if role not in ['Student', 'Examiner']:
            flash("Please select a valid role")
            return redirect(url_for('register'))

        con = get_connection()
        cur = con.cursor()

        try:
            cur.execute("""
                INSERT INTO users (username, password, role, status)
                VALUES (?, ?, ?, 'Pending')
            """, (username, password, role))

            user_id = cur.lastrowid

            if role == 'Student':
                cur.execute("""
                    INSERT INTO students (user_id, name, email, department)
                    VALUES (?, ?, ?, ?)
                """, (user_id, name, email, department))

            else:
                cur.execute("""
                    INSERT INTO examiners
                    (user_id, name, email, department, status)
                    VALUES (?, ?, ?, ?, 'Pending')
                """, (user_id, name, email, department))

            con.commit()
            flash("Registration successful. Wait for Admin approval.")

        except sqlite3.IntegrityError:
            con.rollback()
            flash("Username or email already exists")

        finally:
            con.close()

        return redirect(url_for('login'))

    return render_template('register.html')



@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username'].strip().lower()
        password = request.form['password']

        con = get_connection()
        cur = con.cursor()

        cur.execute("""
            SELECT u.user_id, u.username, u.password, u.role, u.status
            FROM users u
            LEFT JOIN students s ON u.user_id = s.user_id
            LEFT JOIN examiners e ON u.user_id = e.user_id
            WHERE lower(u.username) = ?
               OR lower(s.email) = ?
               OR lower(e.email) = ?
        """, (username, username, username))

        user = cur.fetchone()
        con.close()

        if user and user[2] == password:

            if user[4] != 'Active':
                flash("Your account is waiting for Admin approval.")
                return redirect(url_for('login'))

            session['user_id'] = user[0]
            session['username'] = user[1]
            session['role'] = user[3]

            return redirect(url_for('dashboard'))

        flash("Invalid username or password")
        return redirect(url_for('login'))

    return render_template('login.html')




@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))



@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        flash("Please login first")
        return redirect(url_for('login'))

    if session['role'] == 'Admin':
        return redirect(url_for('admin_dashboard'))

    elif session['role'] == 'Examiner':
        return redirect(url_for('examiner_dashboard'))

    else:
        return redirect(url_for('student_dashboard'))


@app.route('/admin/dashboard')
def admin_dashboard():

    if 'user_id' not in session or session['role'] != 'Admin':
        flash("Admin login required")
        return redirect(url_for('login'))

    con = get_connection()
    cur = con.cursor()

    cur.execute("SELECT COUNT(*) FROM courses")
    total_courses = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM examinations")
    total_examinations = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM examiners")
    total_examiners = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM students")
    total_students = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM examination_slots")
    total_slots = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM bookings")
    total_bookings = cur.fetchone()[0]

    con.close()

    return render_template(
        'admin_dashboard.html',
        username=session['username'],
        total_courses=total_courses,
        total_examinations=total_examinations,
        total_examiners=total_examiners,
        total_students=total_students,
        total_slots=total_slots,
        total_bookings=total_bookings
    )


@app.route('/admin/approvals')
def admin_approvals():

    if 'user_id' not in session or session['role'] != 'Admin':
        flash("Admin login required")
        return redirect(url_for('login'))

    con = get_connection()
    cur = con.cursor()

    cur.execute("""
        SELECT u.user_id, u.username, u.role,
               s.name, s.email, s.department
        FROM users u
        LEFT JOIN students s ON u.user_id = s.user_id
        LEFT JOIN examiners e ON u.user_id = e.user_id
        WHERE u.status = 'Pending'
        AND u.role IN ('Student', 'Examiner')
        ORDER BY u.user_id DESC
    """)

    pending_users = cur.fetchall()

    con.close()

    return render_template(
        'admin_approvals.html',
        pending_users=pending_users
    )


@app.route('/admin/approve/<int:user_id>', methods=['POST'])
def approve_registration(user_id):

    if 'user_id' not in session or session['role'] != 'Admin':
        flash("Admin login required")
        return redirect(url_for('login'))

    con = get_connection()
    cur = con.cursor()

    cur.execute("""
        UPDATE users
        SET status = 'Active'
        WHERE user_id = ? AND status = 'Pending'
    """, (user_id,))

    cur.execute("""
        UPDATE examiners
        SET status = 'Active'
        WHERE user_id = ?
    """, (user_id,))

    con.commit()
    con.close()

    flash("Registration approved successfully!")
    return redirect(url_for('admin_approvals'))


@app.route('/admin/reject/<int:user_id>', methods=['POST'])
def reject_registration(user_id):

    if 'user_id' not in session or session['role'] != 'Admin':
        flash("Admin login required")
        return redirect(url_for('login'))

    con = get_connection()
    cur = con.cursor()

    cur.execute("""
        SELECT role FROM users
        WHERE user_id = ? AND status = 'Pending'
    """, (user_id,))

    user = cur.fetchone()

    if user:
        if user[0] == 'Student':
            cur.execute(
                "DELETE FROM students WHERE user_id = ?",
                (user_id,)
            )

        elif user[0] == 'Examiner':
            cur.execute(
                "DELETE FROM examiners WHERE user_id = ?",
                (user_id,)
            )

        cur.execute(
            "DELETE FROM users WHERE user_id = ?",
            (user_id,)
        )

        con.commit()
        flash("Registration rejected and account deleted.")

    else:
        flash("Pending registration not found.")

    con.close()

    return redirect(url_for('admin_approvals'))

@app.route('/admin/courses', methods=['GET', 'POST'])
def manage_courses():

    if 'user_id' not in session or session['role'] != 'Admin':
        flash("Admin login required")
        return redirect(url_for('login'))

    con = get_connection()
    cur = con.cursor()

    if request.method == 'POST':

        course_id = request.form['course_id']
        course_name = request.form['course_name'].strip()
        description = request.form['description'].strip()
        edit_id = request.form.get('edit_id')

        try:

            if edit_id:

                cur.execute("""
                    UPDATE courses
                    SET course_id = ?,
                        course_name = ?,
                        description = ?
                    WHERE course_id = ?
                """, (course_id, course_name, description, edit_id))

                con.commit()
                flash("Course updated successfully!")

            else:

                cur.execute("""
                    INSERT INTO courses
                    (course_id, course_name, description)
                    VALUES (?, ?, ?)
                """, (course_id, course_name, description))

                con.commit()
                flash("Course added successfully!")

        except sqlite3.IntegrityError:

            con.rollback()
            flash("Course ID already exists.")

    cur.execute("""
        SELECT course_id, course_name, description, status
        FROM courses
        ORDER BY course_id
    """)

    courses = cur.fetchall()

    edit_id = request.args.get('edit')
    edit_course = None

    if edit_id:

        cur.execute("""
            SELECT course_id, course_name, description
            FROM courses
            WHERE course_id = ?
        """, (edit_id,))

        edit_course = cur.fetchone()

        if edit_course is None:
            flash("Course not found.")

    con.close()

    return render_template(
        'admin_courses.html',
        courses=courses,
        edit_course=edit_course
    )


@app.route('/admin/courses/delete/<int:course_id>', methods=['POST'])
def delete_course(course_id):

    if 'user_id' not in session or session['role'] != 'Admin':
        flash("Admin login required")
        return redirect(url_for('login'))

    con = get_connection()
    cur = con.cursor()

    try:

        cur.execute("""
            DELETE FROM courses
            WHERE course_id = ?
        """, (course_id,))

        if cur.rowcount == 0:
            flash("Course not found.")

        else:
            con.commit()
            flash("Course deleted successfully.")

    except sqlite3.IntegrityError:

        con.rollback()
        flash("Cannot delete this course because examinations are linked to it.")

    finally:
        con.close()

    return redirect(url_for('manage_courses'))



@app.route('/admin/examinations', methods=['GET', 'POST'])
def manage_examinations():

    if 'user_id' not in session or session['role'] != 'Admin':
        flash("Admin login required")
        return redirect(url_for('login'))

    con = get_connection()
    cur = con.cursor()

    if request.method == 'POST':

        course_id = request.form['course_id']
        exam_name = request.form['exam_name'].strip()
        exam_type = request.form['exam_type'].strip()
        description = request.form['description'].strip()
        edit_id = request.form.get('edit_id')

        try:

            if edit_id:

                cur.execute("""
                    UPDATE examinations
                    SET course_id = ?,
                        exam_name = ?,
                        exam_type = ?,
                        description = ?
                    WHERE exam_id = ?
                """, (course_id, exam_name, exam_type, description, edit_id))

                con.commit()
                flash("Examination updated successfully!")

            else:

                cur.execute("""
                    INSERT INTO examinations
                    (course_id, exam_name, exam_type, description)
                    VALUES (?, ?, ?, ?)
                """, (course_id, exam_name, exam_type, description))

                con.commit()
                flash("Examination added successfully!")

        except sqlite3.IntegrityError:

            con.rollback()
            flash("Please select a valid Course ID.")

    cur.execute("""
        SELECT e.exam_id, e.course_id, c.course_name,
               e.exam_name, e.exam_type, e.description, e.status
        FROM examinations e
        JOIN courses c ON e.course_id = c.course_id
        ORDER BY e.exam_id DESC
    """)

    examinations = cur.fetchall()

    cur.execute("""
        SELECT course_id, course_name
        FROM courses
        WHERE status = 'Active'
        ORDER BY course_id
    """)

    courses = cur.fetchall()

    edit_id = request.args.get('edit')
    edit_exam = None

    if edit_id:

        cur.execute("""
            SELECT exam_id, course_id, exam_name, exam_type, description
            FROM examinations
            WHERE exam_id = ?
        """, (edit_id,))

        edit_exam = cur.fetchone()

        if edit_exam is None:
            flash("Examination not found.")

    con.close()

    return render_template(
        'admin_examinations.html',
        examinations=examinations,
        courses=courses,
        edit_exam=edit_exam
    )


@app.route('/admin/examinations/delete/<int:exam_id>', methods=['POST'])
def delete_examination(exam_id):

    if 'user_id' not in session or session['role'] != 'Admin':
        flash("Admin login required")
        return redirect(url_for('login'))

    con = get_connection()
    cur = con.cursor()

    try:

        cur.execute("""
            DELETE FROM examinations
            WHERE exam_id = ?
        """, (exam_id,))

        if cur.rowcount == 0:
            flash("Examination not found.")

        else:
            con.commit()
            flash("Examination deleted successfully.")

    except sqlite3.IntegrityError:

        con.rollback()
        flash("Cannot delete this examination because rubrics or slots are linked to it.")

    finally:
        con.close()

    return redirect(url_for('manage_examinations'))


@app.route('/admin/rubrics', methods=['GET', 'POST'])
def manage_rubrics():

    if 'user_id' not in session or session['role'] != 'Admin':
        flash("Admin login required")
        return redirect(url_for('login'))

    con = get_connection()
    cur = con.cursor()

    if request.method == 'POST':

        exam_id = request.form['exam_id']
        criterion_name = request.form['criterion_name'].strip()
        maximum_marks = request.form['maximum_marks']
        weightage = request.form['weightage']
        description = request.form['description'].strip()
        edit_id = request.form.get('edit_id')

        try:

            if edit_id:

                cur.execute("""
                    UPDATE examination_rubrics
                    SET exam_id = ?,
                        criterion_name = ?,
                        maximum_marks = ?,
                        weightage = ?,
                        description = ?
                    WHERE rubric_id = ?
                """, (exam_id, criterion_name, maximum_marks,
                      weightage, description, edit_id))

                con.commit()
                flash("Rubric updated successfully!")

            else:

                cur.execute("""
                    INSERT INTO examination_rubrics
                    (exam_id, criterion_name, maximum_marks, weightage, description)
                    VALUES (?, ?, ?, ?, ?)
                """, (exam_id, criterion_name, maximum_marks,
                      weightage, description))

                con.commit()
                flash("Rubric added successfully!")

        except (sqlite3.IntegrityError, ValueError):

            con.rollback()
            flash("Please enter valid rubric details.")

    cur.execute("""
        SELECT r.rubric_id, r.exam_id, e.exam_name,
               r.criterion_name, r.maximum_marks,
               r.weightage, r.description
        FROM examination_rubrics r
        JOIN examinations e ON r.exam_id = e.exam_id
        ORDER BY r.rubric_id DESC
    """)

    rubrics = cur.fetchall()

    cur.execute("""
        SELECT exam_id, exam_name
        FROM examinations
        WHERE status = 'Active'
        ORDER BY exam_id
    """)

    examinations = cur.fetchall()

    edit_id = request.args.get('edit')
    edit_rubric = None

    if edit_id:

        cur.execute("""
            SELECT rubric_id, exam_id, criterion_name,
                   maximum_marks, weightage, description
            FROM examination_rubrics
            WHERE rubric_id = ?
        """, (edit_id,))

        edit_rubric = cur.fetchone()

        if edit_rubric is None:
            flash("Rubric not found.")

    con.close()

    return render_template(
        'admin_rubrics.html',
        rubrics=rubrics,
        examinations=examinations,
        edit_rubric=edit_rubric
    )


@app.route('/admin/rubrics/delete/<int:rubric_id>', methods=['POST'])
def delete_rubric(rubric_id):

    if 'user_id' not in session or session['role'] != 'Admin':
        flash("Admin login required")
        return redirect(url_for('login'))

    con = get_connection()
    cur = con.cursor()

    cur.execute("""
        DELETE FROM examination_rubrics
        WHERE rubric_id = ?
    """, (rubric_id,))

    if cur.rowcount == 0:
        flash("Rubric not found.")
    else:
        con.commit()
        flash("Rubric deleted successfully.")

    con.close()

    return redirect(url_for('manage_rubrics'))


@app.route('/admin/assignments', methods=['GET', 'POST'])
def manage_assignments():

    if 'user_id' not in session or session['role'] != 'Admin':
        flash("Admin login required")
        return redirect(url_for('login'))

    con = get_connection()
    cur = con.cursor()

    if request.method == 'POST':

        examiner_id = request.form['examiner_id']
        exam_id = request.form['exam_id']

        try:
            cur.execute("""
                INSERT INTO examiner_examinations
                (examiner_id, exam_id)
                VALUES (?, ?)
            """, (examiner_id, exam_id))

            con.commit()
            flash("Examiner assigned successfully!")

        except sqlite3.IntegrityError:
            con.rollback()
            flash("This examiner is already assigned to this examination.")

    cur.execute("""
        SELECT examiner_id, name
        FROM examiners
        WHERE status = 'Active'
        ORDER BY name
    """)

    examiners = cur.fetchall()

    cur.execute("""
        SELECT exam_id, exam_name
        FROM examinations
        WHERE status = 'Active'
        ORDER BY exam_name
    """)

    examinations = cur.fetchall()

    cur.execute("""
        SELECT ee.assignment_id, e.examiner_id, e.name,
               ex.exam_id, ex.exam_name
        FROM examiner_examinations ee
        JOIN examiners e ON ee.examiner_id = e.examiner_id
        JOIN examinations ex ON ee.exam_id = ex.exam_id
        ORDER BY ee.assignment_id DESC
    """)

    assignments = cur.fetchall()

    con.close()

    return render_template(
        'admin_assignments.html',
        examiners=examiners,
        examinations=examinations,
        assignments=assignments
    )


@app.route('/admin/assignments/delete/<int:assignment_id>', methods=['POST'])
def delete_assignment(assignment_id):

    if 'user_id' not in session or session['role'] != 'Admin':
        flash("Admin login required")
        return redirect(url_for('login'))

    con = get_connection()
    cur = con.cursor()

    cur.execute("""
        DELETE FROM examiner_examinations
        WHERE assignment_id = ?
    """, (assignment_id,))

    con.commit()
    con.close()

    flash("Assignment removed successfully.")

    return redirect(url_for('manage_assignments'))

@app.route('/admin/settings', methods=['GET', 'POST'])
def manage_settings():

    if 'user_id' not in session or session['role'] != 'Admin':
        flash("Admin login required")
        return redirect(url_for('login'))

    con = get_connection()
    cur = con.cursor()

    if request.method == 'POST':

        slot_creation = request.form['slot_creation']
        student_booking = request.form['student_booking']

        cur.execute("""
            UPDATE portal_settings
            SET slot_creation = ?,
                student_booking = ?
            WHERE setting_id = 1
        """, (slot_creation, student_booking))

        con.commit()
        flash("Settings updated successfully!")

    cur.execute("""
        SELECT slot_creation, student_booking
        FROM portal_settings
        WHERE setting_id = 1
    """)

    settings = cur.fetchone()

    con.close()

    return render_template('admin_settings.html', settings=settings)

@app.route('/admin/slots')
def view_all_slots():

    if 'user_id' not in session or session['role'] != 'Admin':
        flash("Admin login required")
        return redirect(url_for('login'))

    con = get_connection()
    cur = con.cursor()

    cur.execute("""
        SELECT s.slot_id, s.exam_id, e.exam_name,
               ex.examiner_id, ex.name,
               s.exam_date, s.start_time, s.end_time,
               s.max_capacity, s.available_seats, s.status
        FROM examination_slots s
        JOIN examinations e ON s.exam_id = e.exam_id
        JOIN examiners ex ON s.examiner_id = ex.examiner_id
        ORDER BY s.exam_date, s.start_time
    """)

    slots = cur.fetchall()

    con.close()

    return render_template('admin_slots.html', slots=slots)

@app.route('/admin/bookings')
def view_all_bookings():

    if 'user_id' not in session or session['role'] != 'Admin':
        flash("Admin login required")
        return redirect(url_for('login'))

    con = get_connection()
    cur = con.cursor()

    cur.execute("""
        SELECT b.booking_id,
               s.student_id, s.name,
               e.exam_name,
               ex.name,
               sl.exam_date, sl.start_time, sl.end_time,
               b.booking_date, b.status
        FROM bookings b
        JOIN students s ON b.student_id = s.student_id
        JOIN examination_slots sl ON b.slot_id = sl.slot_id
        JOIN examinations e ON sl.exam_id = e.exam_id
        JOIN examiners ex ON sl.examiner_id = ex.examiner_id
        WHERE b.status = 'Booked'
        ORDER BY b.booking_id DESC
    """)

    bookings = cur.fetchall()

    con.close()

    return render_template('admin_bookings.html', bookings=bookings)

@app.route('/admin/search', methods=['GET', 'POST'])
def admin_search():

    if 'user_id' not in session or session['role'] != 'Admin':
        flash("Admin login required")
        return redirect(url_for('login'))

    con = get_connection()
    cur = con.cursor()

    students = []
    examiners = []

    if request.method == 'POST':

        search = request.form['search'].strip()

        cur.execute("""
            SELECT student_id, name, email, department
            FROM students
            WHERE name LIKE ? OR email LIKE ? OR department LIKE ?
        """, ('%' + search + '%', '%' + search + '%', '%' + search + '%'))

        students = cur.fetchall()

        cur.execute("""
            SELECT examiner_id, name, email, department, status
            FROM examiners
            WHERE name LIKE ? OR email LIKE ? OR department LIKE ?
        """, ('%' + search + '%', '%' + search + '%', '%' + search + '%'))

        examiners = cur.fetchall()

    con.close()

    return render_template(
        'admin_search.html',
        students=students,
        examiners=examiners
    )



@app.route('/examiner/dashboard')
def examiner_dashboard():

    if 'user_id' not in session or session['role'] != 'Examiner':
        flash("Examiner login required")
        return redirect(url_for('login'))

    con = get_connection()
    cur = con.cursor()

    cur.execute("""
        SELECT examiner_id, name
        FROM examiners
        WHERE user_id = ? AND status = 'Active'
    """, (session['user_id'],))

    examiner = cur.fetchone()

    if examiner is None:
        con.close()
        flash("Your account is not approved yet.")
        return redirect(url_for('login'))

    examiner_id = examiner[0]
    examiner_name = examiner[1]

    cur.execute("""
        SELECT COUNT(*)
        FROM examiner_examinations
        WHERE examiner_id = ?
    """, (examiner_id,))

    total_examinations = cur.fetchone()[0]

    cur.execute("""
        SELECT COUNT(*)
        FROM examination_slots
        WHERE examiner_id = ?
    """, (examiner_id,))

    total_slots = cur.fetchone()[0]

    cur.execute("""
        SELECT COUNT(*)
        FROM bookings b
        JOIN examination_slots s ON b.slot_id = s.slot_id
        WHERE s.examiner_id = ? AND b.status = 'Booked'
    """, (examiner_id,))

    total_bookings = cur.fetchone()[0]

    cur.execute("""
        SELECT COUNT(*)
        FROM bookings b
        JOIN examination_slots s ON b.slot_id = s.slot_id
        LEFT JOIN evaluations ev ON b.booking_id = ev.booking_id
        WHERE s.examiner_id = ?
        AND b.status = 'Booked'
        AND (ev.evaluation_id IS NULL OR ev.status = 'Pending')
    """, (examiner_id,))

    pending_evaluations = cur.fetchone()[0]

   
    cur.execute("""
        SELECT e.exam_id, e.exam_name, e.exam_type, c.course_name
        FROM examiner_examinations ee
        JOIN examinations e ON ee.exam_id = e.exam_id
        JOIN courses c ON e.course_id = c.course_id
        WHERE ee.examiner_id = ?
        ORDER BY e.exam_id
    """, (examiner_id,))




    assigned_examinations = cur.fetchall()

    con.close()

    return render_template(
        'examiner_dashboard.html',
        examiner_name=examiner_name,
        total_examinations=total_examinations,
        total_slots=total_slots,
        total_bookings=total_bookings,
        pending_evaluations=pending_evaluations,
        assigned_examinations=assigned_examinations
    )






@app.route('/examiner/slots', methods=['GET', 'POST'])
def examiner_slots():

    if 'user_id' not in session or session['role'] != 'Examiner':
        return redirect(url_for('login'))

    con = get_connection()
    cur = con.cursor()

    cur.execute("""
        SELECT examiner_id FROM examiners
        WHERE user_id = ? AND status = 'Active'
    """, (session['user_id'],))

    examiner = cur.fetchone()

    if examiner is None:
        con.close()
        flash("Account not approved.")
        return redirect(url_for('login'))

    examiner_id = examiner[0]

    cur.execute("""
        SELECT e.exam_id, e.exam_name
        FROM examiner_examinations ee
        JOIN examinations e ON ee.exam_id = e.exam_id
        WHERE ee.examiner_id = ?
    """, (examiner_id,))

    examinations = cur.fetchall()

    cur.execute("""
        SELECT slot_creation FROM portal_settings
        WHERE setting_id = 1
    """)

    setting = cur.fetchone()
    slot_creation = setting[0] if setting else 'Closed'

    if request.method == 'POST':

        action = request.form['action']

        exam_id = request.form['exam_id']
        exam_date = request.form['exam_date']
        start_time = request.form['start_time']
        end_time = request.form['end_time']
        capacity = request.form['max_capacity']

        if start_time >= end_time or not capacity.isdigit() or int(capacity) <= 0:
            flash("Enter valid slot details.")

        elif action == 'create':

            if slot_creation != 'Open':
                flash("Slot creation is closed.")

            else:
                cur.execute("""
                    INSERT INTO examination_slots
                    (exam_id, examiner_id, exam_date, start_time,
                     end_time, max_capacity, available_seats)
                    SELECT ?, ?, ?, ?, ?, ?, ?
                    WHERE EXISTS (
                        SELECT 1 FROM examiner_examinations
                        WHERE examiner_id = ? AND exam_id = ?
                    )
                """, (exam_id, examiner_id, exam_date, start_time,
                      end_time, capacity, capacity, examiner_id, exam_id))

                if cur.rowcount:
                    con.commit()
                    flash("Slot created successfully.")
                else:
                    flash("Select an examination assigned to you.")

        elif action == 'edit':

            slot_id = request.form['slot_id']

            cur.execute("""
                SELECT COUNT(*) FROM bookings
                WHERE slot_id = ? AND status = 'Booked'
            """, (slot_id,))

            bookings = cur.fetchone()[0]

            if bookings > 0:
                flash("Cannot edit a slot after students have booked it.")

            else:
                cur.execute("""
                    UPDATE examination_slots
                    SET exam_id = ?, exam_date = ?, start_time = ?,
                        end_time = ?, max_capacity = ?, available_seats = ?
                    WHERE slot_id = ? AND examiner_id = ?
                    AND EXISTS (
                        SELECT 1 FROM examiner_examinations
                        WHERE examiner_id = ? AND exam_id = ?
                    )
                """, (exam_id, exam_date, start_time, end_time,
                      capacity, capacity, slot_id, examiner_id,
                      examiner_id, exam_id))

                if cur.rowcount:
                    con.commit()
                    flash("Slot updated successfully.")
                else:
                    flash("Unable to update slot.")

        elif action == 'delete':

            slot_id = request.form['slot_id']

            cur.execute("""
                SELECT COUNT(*) FROM bookings
                WHERE slot_id = ? AND status = 'Booked'
            """, (slot_id,))

            bookings = cur.fetchone()[0]

            if bookings > 0:
                flash("Cannot delete a slot after students have booked it.")

            else:
                cur.execute("""
                    DELETE FROM examination_slots
                    WHERE slot_id = ? AND examiner_id = ?
                """, (slot_id, examiner_id))

                con.commit()
                flash("Slot deleted successfully.")

        con.close()
        return redirect(url_for('examiner_slots'))

    edit_slot = None

    if request.args.get('edit'):
        cur.execute("""
            SELECT slot_id, exam_id, exam_date, start_time,
                   end_time, max_capacity
            FROM examination_slots
            WHERE slot_id = ? AND examiner_id = ?
        """, (request.args.get('edit'), examiner_id))

        edit_slot = cur.fetchone()

        if edit_slot:
            cur.execute("""
                SELECT COUNT(*) FROM bookings
                WHERE slot_id = ? AND status = 'Booked'
            """, (edit_slot[0],))

            if cur.fetchone()[0] > 0:
                flash("This slot cannot be edited because students have booked it.")
                edit_slot = None

    cur.execute("""
        SELECT s.slot_id, e.exam_name, s.exam_date, s.start_time,
               s.end_time, s.max_capacity, s.available_seats, s.status
        FROM examination_slots s
        JOIN examinations e ON s.exam_id = e.exam_id
        WHERE s.examiner_id = ?
    """, (examiner_id,))

    slots = cur.fetchall()

    con.close()

    return render_template(
        'examiner_slots.html',
        examinations=examinations,
        slots=slots,
        slot_creation=slot_creation,
        edit_slot=edit_slot
    )



@app.route('/examiner/bookings')
def examiner_bookings():

    if 'user_id' not in session or session['role'] != 'Examiner':
        return redirect(url_for('login'))

    con = get_connection()
    cur = con.cursor()

    cur.execute("""
        SELECT examiner_id
        FROM examiners
        WHERE user_id = ? AND status = 'Active'
    """, (session['user_id'],))

    examiner = cur.fetchone()

    if examiner is None:
        con.close()
        flash("Account not approved.")
        return redirect(url_for('login'))

    examiner_id = examiner[0]

    cur.execute("""
        SELECT b.booking_id, st.name, st.email, st.department,
               e.exam_name, s.exam_date, s.start_time,
               s.end_time, b.booking_date, b.status
        FROM bookings b
        JOIN students st ON b.student_id = st.student_id
        JOIN examination_slots s ON b.slot_id = s.slot_id
        JOIN examinations e ON s.exam_id = e.exam_id
        WHERE s.examiner_id = ?
        AND b.status = 'Booked'
        ORDER BY s.exam_date, s.start_time
    """, (examiner_id,))

    bookings = cur.fetchall()

    con.close()

    return render_template(
        'examiner_bookings.html',
        bookings=bookings
    )

@app.route('/examiner/evaluate/<int:booking_id>', methods=['GET', 'POST'])
def examiner_evaluate(booking_id):

    if 'user_id' not in session or session['role'] != 'Examiner':
        return redirect(url_for('login'))

    con = get_connection()
    cur = con.cursor()

    cur.execute("""
        SELECT examiner_id FROM examiners
        WHERE user_id = ? AND status = 'Active'
    """, (session['user_id'],))

    examiner = cur.fetchone()

    if examiner is None:
        con.close()
        return redirect(url_for('login'))

    examiner_id = examiner[0]

    cur.execute("""
        SELECT b.booking_id, st.name, e.exam_name, e.exam_id
        FROM bookings b
        JOIN students st ON b.student_id = st.student_id
        JOIN examination_slots s ON b.slot_id = s.slot_id
        JOIN examinations e ON s.exam_id = e.exam_id
        WHERE b.booking_id = ?
        AND s.examiner_id = ?
        AND b.status = 'Booked'
    """, (booking_id, examiner_id))

    booking = cur.fetchone()

    if booking is None:
        con.close()
        flash("Booking not found.")
        return redirect(url_for('examiner_bookings'))

    cur.execute("""
        SELECT evaluation_id FROM evaluations
        WHERE booking_id = ?
    """, (booking_id,))

    if cur.fetchone():
        con.close()
        flash("This student has already been evaluated.")
        return redirect(url_for('examiner_bookings'))

    cur.execute("""
        SELECT rubric_id, criterion_name, maximum_marks,
               weightage, description
        FROM examination_rubrics
        WHERE exam_id = ?
    """, (booking[3],))

    rubrics = cur.fetchall()

    if request.method == 'POST':

        remarks = request.form['remarks']
        total_marks = 0
        valid = True

        for rubric in rubrics:

            try:
                mark = float(request.form.get('marks_' + str(rubric[0]), ''))

                if mark < 0 or mark > rubric[2]:
                    valid = False
                    break

                total_marks += mark

            except ValueError:
                valid = False
                break

        if not rubrics:
            flash("No rubrics available for this examination.")

        elif not valid:
            flash("Enter valid marks within the maximum marks.")

        else:
            cur.execute("""
                INSERT INTO evaluations
                (booking_id, examiner_id, marks, remarks, status)
                VALUES (?, ?, ?, ?, 'Completed')
            """, (booking_id, examiner_id, total_marks, remarks))

            con.commit()
            con.close()

            flash("Evaluation submitted successfully.")
            return redirect(url_for('examiner_bookings'))

    con.close()

    return render_template(
        'examiner_evaluate.html',
        booking=booking,
        rubrics=rubrics
    )


@app.route('/student/dashboard')
def student_dashboard():

    if 'user_id' not in session or session['role'] != 'Student':
        return redirect(url_for('login'))

    con = get_connection()
    cur = con.cursor()

    cur.execute("""
        SELECT student_id, name
        FROM students
        WHERE user_id = ?
    """, (session['user_id'],))

    student = cur.fetchone()

    if student is None:
        con.close()
        return redirect(url_for('login'))

    student_id = student[0]

    cur.execute("""
        SELECT COUNT(*)
        FROM examinations
        WHERE status = 'Active'
    """)

    exams = cur.fetchone()[0]

    cur.execute("""
        SELECT COUNT(*)
        FROM bookings b
        JOIN examination_slots s ON b.slot_id = s.slot_id
        WHERE b.student_id = ?
        AND b.status = 'Booked'
        AND s.exam_date >= date('now', 'localtime')
    """, (student_id,))

    upcoming = cur.fetchone()[0]

    cur.execute("""
        SELECT COUNT(*)
        FROM bookings
        WHERE student_id = ? AND status = 'Booked'
    """, (student_id,))

    booked = cur.fetchone()[0]

    cur.execute("""
        SELECT COUNT(*)
        FROM evaluations e
        JOIN bookings b ON e.booking_id = b.booking_id
        WHERE b.student_id = ?
        AND e.status = 'Completed'
    """, (student_id,))

    results = cur.fetchone()[0]

    cur.execute("""
        SELECT e.exam_id, e.exam_name, COUNT(s.slot_id)
        FROM examinations e
        LEFT JOIN examination_slots s
        ON e.exam_id = s.exam_id
        AND s.status = 'Available'
        AND s.available_seats > 0
        AND s.exam_date >= date('now', 'localtime')
        WHERE e.status = 'Active'
        GROUP BY e.exam_id, e.exam_name
    """)

    exam_slots = cur.fetchall()

    con.close()

    return render_template(
        'student_dashboard.html',
        student=student,
        exams=exams,
        upcoming=upcoming,
        booked=booked,
        results=results,
        exam_slots=exam_slots
    )


@app.route('/student/examinations')
def student_examinations():

    if 'user_id' not in session or session['role'] != 'Student':
        return redirect(url_for('login'))

    search = request.args.get('search', '')

    con = get_connection()
    cur = con.cursor()

    cur.execute("""
        SELECT e.exam_id, e.exam_name, c.course_name,
               COUNT(s.slot_id)
        FROM examinations e
        JOIN courses c ON e.course_id = c.course_id
        LEFT JOIN examination_slots s
        ON e.exam_id = s.exam_id
        AND s.status = 'Available'
        AND s.available_seats > 0
        AND s.exam_date >= date('now', 'localtime')
        WHERE e.status = 'Active'
        AND (e.exam_name LIKE ? OR c.course_name LIKE ?)
        GROUP BY e.exam_id, e.exam_name, c.course_name
    """, ('%' + search + '%', '%' + search + '%'))

    examinations = cur.fetchall()

    con.close()

    return render_template(
        'student_examinations.html',
        examinations=examinations,
        search=search
    )


@app.route('/student/exam-slots/<int:exam_id>', methods=['GET', 'POST'])
def student_exam_slots(exam_id):

    if 'user_id' not in session or session['role'] != 'Student':
        return redirect(url_for('login'))

    con = get_connection()
    cur = con.cursor()

    cur.execute("""
        SELECT student_id
        FROM students
        WHERE user_id = ?
    """, (session['user_id'],))

    student = cur.fetchone()

    if student is None:
        con.close()
        return redirect(url_for('login'))

    student_id = student[0]

    cur.execute("""
        SELECT exam_name
        FROM examinations
        WHERE exam_id = ? AND status = 'Active'
    """, (exam_id,))

    exam = cur.fetchone()

    if exam is None:
        con.close()
        flash("Examination not found.")
        return redirect(url_for('student_examinations'))

    if request.method == 'POST':

        slot_id = request.form['slot_id']

        cur.execute("""
            SELECT student_booking
            FROM portal_settings
            WHERE setting_id = 1
        """)

        setting = cur.fetchone()

        if setting is None or setting[0] != 'Open':
            flash("Student booking is currently closed.")

        else:
            cur.execute("""
                SELECT booking_id
                FROM bookings
                WHERE student_id = ?
                AND slot_id = ?
                AND status = 'Booked'
            """, (student_id, slot_id))

            existing = cur.fetchone()

            if existing:
                flash("You have already booked this slot.")

            else:
                cur.execute("""
                    UPDATE examination_slots
                    SET available_seats = available_seats - 1
                    WHERE slot_id = ?
                    AND exam_id = ?
                    AND status = 'Available'
                    AND available_seats > 0
                    AND exam_date >= date('now', 'localtime')
                """, (slot_id, exam_id))

                if cur.rowcount == 1:

                    cur.execute("""
                        INSERT INTO bookings
                        (student_id, slot_id, booking_date, status)
                        VALUES (?, ?, datetime('now', 'localtime'), 'Booked')
                    """, (student_id, slot_id))

                    con.commit()
                    flash("Slot booked successfully.")

                else:
                    con.rollback()
                    flash("This slot is no longer available.")

        con.close()
        return redirect(url_for('student_exam_slots', exam_id=exam_id))

    cur.execute("""
        SELECT slot_id, exam_date, start_time, end_time,
               available_seats
        FROM examination_slots
        WHERE exam_id = ?
        AND status = 'Available'
        AND available_seats > 0
        AND exam_date >= date('now', 'localtime')
        ORDER BY exam_date, start_time
    """, (exam_id,))

    slots = cur.fetchall()

    con.close()

    return render_template(
        'student_exam_slots.html',
        exam=exam,
        slots=slots,
        exam_id=exam_id
    )


@app.route('/student/bookings')
def student_bookings():

    if 'user_id' not in session or session['role'] != 'Student':
        return redirect(url_for('login'))

    con = get_connection()
    cur = con.cursor()

    cur.execute("""
        SELECT student_id
        FROM students
        WHERE user_id = ?
    """, (session['user_id'],))

    student = cur.fetchone()
    student_id = student[0]

    cur.execute("""
        SELECT b.booking_id, e.exam_name, s.exam_date,
               s.start_time, s.end_time, b.booking_date
        FROM bookings b
        JOIN examination_slots s ON b.slot_id = s.slot_id
        JOIN examinations e ON s.exam_id = e.exam_id
        WHERE b.student_id = ?
        AND b.status = 'Booked'
        ORDER BY s.exam_date, s.start_time
    """, (student_id,))

    bookings = cur.fetchall()

    cur.execute("""
        SELECT student_booking
        FROM portal_settings
        WHERE setting_id = 1
    """)

    setting = cur.fetchone()
    booking_open = setting and setting[0] == 'Open'

    con.close()

    return render_template(
        'student_bookings.html',
        bookings=bookings,
        booking_open=booking_open
    )


@app.route('/student/cancel-booking/<int:booking_id>')
def cancel_booking(booking_id):

    if 'user_id' not in session or session['role'] != 'Student':
        return redirect(url_for('login'))

    con = get_connection()
    cur = con.cursor()

    cur.execute("""
        SELECT student_id
        FROM students
        WHERE user_id = ?
    """, (session['user_id'],))

    student = cur.fetchone()

    if student is None:
        con.close()
        return redirect(url_for('login'))

    student_id = student[0]

    cur.execute("""
        SELECT student_booking
        FROM portal_settings
        WHERE setting_id = 1
    """)

    setting = cur.fetchone()

    if setting is None or setting[0] != 'Open':
        flash("Booking cancellation is currently closed.")
        con.close()
        return redirect(url_for('student_bookings'))

    cur.execute("""
        SELECT slot_id
        FROM bookings
        WHERE booking_id = ?
        AND student_id = ?
        AND status = 'Booked'
    """, (booking_id, student_id))

    booking = cur.fetchone()

    if booking:

        cur.execute("""
            UPDATE bookings
            SET status = 'Cancelled'
            WHERE booking_id = ?
            AND student_id = ?
            AND status = 'Booked'
        """, (booking_id, student_id))

        if cur.rowcount == 1:
            cur.execute("""
                UPDATE examination_slots
                SET available_seats = available_seats + 1
                WHERE slot_id = ?
            """, (booking[0],))

            con.commit()
            flash("Booking cancelled successfully.")
        else:
            con.rollback()
            flash("Unable to cancel booking.")

    else:
        flash("Booking not found.")

    con.close()

    return redirect(url_for('student_bookings'))

@app.route('/student/results')
def student_results():

    if 'user_id' not in session or session['role'] != 'Student':
        return redirect(url_for('login'))

    con = get_connection()
    cur = con.cursor()

    cur.execute("""
        SELECT student_id
        FROM students
        WHERE user_id = ?
    """, (session['user_id'],))

    student = cur.fetchone()

    if student is None:
        con.close()
        return redirect(url_for('login'))

    cur.execute("""
        SELECT e.exam_name, ev.marks, ev.remarks
        FROM evaluations ev
        JOIN bookings b ON ev.booking_id = b.booking_id
        JOIN examination_slots s ON b.slot_id = s.slot_id
        JOIN examinations e ON s.exam_id = e.exam_id
        WHERE b.student_id = ?
        AND ev.status = 'Completed'
    """, (student[0],))

    results = cur.fetchall()

    con.close()

    return render_template(
        'student_results.html',
        results=results
    )


@app.route('/student/profile', methods=['GET', 'POST'])
def student_profile():

    if 'user_id' not in session or session['role'] != 'Student':
        return redirect(url_for('login'))

    con = get_connection()
    cur = con.cursor()

    cur.execute("""
        SELECT student_id, name, email, department
        FROM students
        WHERE user_id = ?
    """, (session['user_id'],))

    student = cur.fetchone()

    if student is None:
        con.close()
        return redirect(url_for('login'))

    if request.method == 'POST':

        name = request.form['name']
        email = request.form['email']
        department = request.form['department']

        cur.execute("""
            UPDATE students
            SET name = ?, email = ?, department = ?
            WHERE user_id = ?
        """, (name, email, department, session['user_id']))

        con.commit()
        con.close()

        flash("Profile updated successfully.")
        return redirect(url_for('student_profile'))

    con.close()

    return render_template(
        'student_profile.html',
        student=student
    )


if __name__ == '__main__':
    app.run(debug=True)