
import sqlite3

connection = sqlite3.connect("examination.db")
connection.execute("PRAGMA foreign_keys = ON")

cursor = connection.cursor()


cursor.execute("""
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_name TEXT UNIQUE NOT NULL,
    password TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('Admin', 'Examiner', 'Student')),
    status TEXT DEFAULT 'Active'
)
""")


cursor.execute("""
CREATE TABLE IF NOT EXISTS students (
    student_id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER UNIQUE NOT NULL,
    name TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL,
    department TEXT,
    FOREIGN KEY (user_id) REFERENCES users(user_id)
)
""")


cursor.execute("""
CREATE TABLE IF NOT EXISTS examiners (
    examiner_id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER UNIQUE NOT NULL,
    name TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL,
    department TEXT,
    status TEXT DEFAULT 'Pending',
    FOREIGN KEY (user_id) REFERENCES users(user_id)
)
""")


cursor.execute("""
CREATE TABLE IF NOT EXISTS courses (
    course_id INTEGER PRIMARY KEY,
    course_name TEXT NOT NULL,
    description TEXT,
    status TEXT DEFAULT 'Active'
)
""")


cursor.execute("""
CREATE TABLE IF NOT EXISTS examinations (
    exam_id INTEGER PRIMARY KEY AUTOINCREMENT,
    course_id INTEGER NOT NULL,
    exam_name TEXT NOT NULL,
    exam_type TEXT NOT NULL,
    description TEXT,
    status TEXT DEFAULT 'Active',
    FOREIGN KEY (course_id) REFERENCES courses(course_id)
)
""")


cursor.execute("""
CREATE TABLE IF NOT EXISTS examination_rubrics (
    rubric_id INTEGER PRIMARY KEY AUTOINCREMENT,
    exam_id INTEGER NOT NULL,
    criterion_name TEXT NOT NULL,
    maximum_marks REAL NOT NULL,
    weightage REAL DEFAULT 0,
    description TEXT,
    FOREIGN KEY (exam_id) REFERENCES examinations(exam_id)
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS examiner_examinations (
    assignment_id INTEGER PRIMARY KEY AUTOINCREMENT,
    examiner_id INTEGER NOT NULL,
    exam_id INTEGER NOT NULL,
    UNIQUE(examiner_id, exam_id),
    FOREIGN KEY (examiner_id) REFERENCES examiners(examiner_id),
    FOREIGN KEY (exam_id) REFERENCES examinations(exam_id)
)
""")


cursor.execute("""
CREATE TABLE IF NOT EXISTS examination_slots (
    slot_id INTEGER PRIMARY KEY AUTOINCREMENT,
    exam_id INTEGER NOT NULL,
    examiner_id INTEGER NOT NULL,
    exam_date TEXT NOT NULL,
    start_time TEXT NOT NULL,
    end_time TEXT NOT NULL,
    max_capacity INTEGER NOT NULL,
    available_seats INTEGER NOT NULL,
    status TEXT DEFAULT 'Available',
    FOREIGN KEY (exam_id) REFERENCES examinations(exam_id),
    FOREIGN KEY (examiner_id) REFERENCES examiners(examiner_id)
)
""")


cursor.execute("""
CREATE TABLE IF NOT EXISTS bookings (
    booking_id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    slot_id INTEGER NOT NULL,
    booking_date TEXT NOT NULL,
    status TEXT DEFAULT 'Booked',
    FOREIGN KEY (student_id) REFERENCES students(student_id),
    FOREIGN KEY (slot_id) REFERENCES examination_slots(slot_id)
)
""")


cursor.execute("""
CREATE TABLE IF NOT EXISTS evaluations (
    evaluation_id INTEGER PRIMARY KEY AUTOINCREMENT,
    booking_id INTEGER NOT NULL UNIQUE,
    examiner_id INTEGER NOT NULL,
    marks REAL,
    remarks TEXT,
    status TEXT DEFAULT 'Pending',
    FOREIGN KEY (booking_id) REFERENCES bookings(booking_id),
    FOREIGN KEY (examiner_id) REFERENCES examiners(examiner_id)
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS portal_settings (
    setting_id INTEGER PRIMARY KEY,
    slot_creation TEXT DEFAULT 'Open',
    student_booking TEXT DEFAULT 'Open'
)
""")


cursor.execute("""
INSERT OR IGNORE INTO users (username, password, role, status)
VALUES ('admin', 'admin123', 'Admin', 'Active')
""")



connection.commit()
connection.close()

print("Database and tables created successfully!")