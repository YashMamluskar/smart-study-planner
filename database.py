import sqlite3
import json
from datetime import datetime, timedelta

# --- DB Setup ---
def get_db_connection():
    conn = sqlite3.connect('study_planner.db')
    conn.row_factory = sqlite3.Row
    return conn

def create_tables():
    conn = get_db_connection()
    try:
        # Existing tables
        conn.execute('CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, password TEXT NOT NULL)')
        conn.execute('CREATE TABLE IF NOT EXISTS user_settings (user_id INTEGER PRIMARY KEY, pomodoro_duration INTEGER NOT NULL, short_break INTEGER NOT NULL, long_break INTEGER NOT NULL, availability TEXT NOT NULL, FOREIGN KEY (user_id) REFERENCES users (id))')
        conn.execute('CREATE TABLE IF NOT EXISTS reviews (id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, original_task_name TEXT NOT NULL, original_subject TEXT NOT NULL, review_date TEXT NOT NULL, status TEXT NOT NULL, FOREIGN KEY (user_id) REFERENCES users (id))')
        conn.execute('CREATE TABLE IF NOT EXISTS tasks (id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, name TEXT NOT NULL, subject TEXT NOT NULL, deadline TEXT NOT NULL, priority INTEGER NOT NULL, status TEXT NOT NULL, created_at TEXT NOT NULL, completed_at TEXT, estimated_pomodoros INTEGER NOT NULL DEFAULT 1, completed_pomodoros INTEGER NOT NULL DEFAULT 0, notes TEXT, resource_link TEXT, FOREIGN KEY (user_id) REFERENCES users (id))')

        # New Assignments Table
        conn.execute('''
            CREATE TABLE IF NOT EXISTS assignments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                subject TEXT NOT NULL,
                due_date TEXT NOT NULL,
                status TEXT NOT NULL, -- 'Pending' or 'Submitted'
                file_path TEXT,
                FOREIGN KEY (user_id) REFERENCES users (id)
            )
        ''')
        conn.commit()
    finally:
        conn.close()

# --- Assignment Functions ---
def add_assignment(user_id, name, subject, due_date):
    """Adds a new assignment entry to the database."""
    conn = get_db_connection()
    conn.execute(
        'INSERT INTO assignments (user_id, name, subject, due_date, status) VALUES (?, ?, ?, ?, ?)',
        (user_id, name, subject, due_date, 'Pending')
    )
    conn.commit()
    conn.close()

def get_assignments_for_user(user_id):
    """Retrieves all assignments for a user."""
    conn = get_db_connection()
    assignments = conn.execute("SELECT * FROM assignments WHERE user_id = ? ORDER BY due_date ASC", (user_id,)).fetchall()
    conn.close()
    return assignments

def submit_assignment_file(assignment_id, user_id, file_path):
    """Updates an assignment with the file path and changes status to 'Submitted'."""
    conn = get_db_connection()
    conn.execute(
        "UPDATE assignments SET file_path = ?, status = 'Submitted' WHERE id = ? AND user_id = ?",
        (file_path, assignment_id, user_id)
    )
    conn.commit()
    conn.close()

# ... (All other functions from the previous version remain the same) ...
def add_user(username, password):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('INSERT INTO users (username, password) VALUES (?, ?)', (username, password))
    user_id = cursor.lastrowid
    default_availability = {"0": {"active": True, "start": "09:00", "end": "17:00"}, "1": {"active": True, "start": "09:00", "end": "17:00"}, "2": {"active": True, "start": "09:00", "end": "17:00"}, "3": {"active": True, "start": "09:00", "end": "17:00"}, "4": {"active": True, "start": "09:00", "end": "17:00"}, "5": {"active": False, "start": "10:00", "end": "14:00"}, "6": {"active": False, "start": "10:00", "end": "14:00"}}
    conn.execute('INSERT INTO user_settings (user_id, pomodoro_duration, short_break, long_break, availability) VALUES (?, ?, ?, ?, ?)', (user_id, 25, 5, 15, json.dumps(default_availability)))
    conn.commit()
    conn.close()
def get_user(username):
    conn = get_db_connection()
    user = conn.execute('SELECT * FROM users WHERE username = ?', (username,)).fetchone()
    conn.close()
    return user
def get_user_settings(user_id):
    conn = get_db_connection()
    settings = conn.execute('SELECT * FROM user_settings WHERE user_id = ?', (user_id,)).fetchone()
    conn.close()
    if settings:
        settings_dict = dict(settings)
        settings_dict['availability'] = json.loads(settings_dict['availability'])
        return settings_dict
    return None
def update_user_settings(user_id, pomodoro, short_b, long_b, availability):
    conn = get_db_connection()
    conn.execute('UPDATE user_settings SET pomodoro_duration = ?, short_break = ?, long_break = ?, availability = ? WHERE user_id = ?', (pomodoro, short_b, long_b, json.dumps(availability), user_id))
    conn.commit()
    conn.close()
def add_task(user_id, name, subject, deadline, priority, estimated_pomodoros, notes, resource_link):
    conn = get_db_connection()
    conn.execute('INSERT INTO tasks (user_id, name, subject, deadline, priority, estimated_pomodoros, notes, resource_link, status, created_at, completed_pomodoros) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)', (user_id, name, subject, deadline, priority, estimated_pomodoros, notes, resource_link, 'To-Do', datetime.now().isoformat(), 0))
    conn.commit()
    conn.close()
def increment_task_progress(task_id, user_id):
    conn = get_db_connection()
    conn.execute("UPDATE tasks SET completed_pomodoros = completed_pomodoros + 1 WHERE id = ? AND user_id = ?", (task_id, user_id))
    conn.commit()
    conn.close()
def get_task_by_id(task_id, user_id):
    conn = get_db_connection()
    task = conn.execute("SELECT * FROM tasks WHERE id = ? AND user_id = ?", (task_id, user_id)).fetchone()
    conn.close()
    return task
def update_task_status_to_complete(task_id, user_id):
    conn = get_db_connection()
    conn.execute("UPDATE tasks SET status = 'Completed', completed_at = ? WHERE id = ? AND user_id = ?", (datetime.now().isoformat(), task_id, user_id))
    conn.commit()
    conn.close()
def get_all_tasks_for_user(user_id):
    conn = get_db_connection()
    tasks = conn.execute('SELECT * FROM tasks WHERE user_id = ? ORDER BY deadline ASC', (user_id,)).fetchall()
    conn.close()
    return tasks
def get_incomplete_tasks_for_user(user_id):
    conn = get_db_connection()
    tasks = conn.execute("SELECT * FROM tasks WHERE user_id = ? AND status = 'To-Do' ORDER BY deadline ASC, priority DESC", (user_id,)).fetchall()
    conn.close()
    return tasks
def get_completed_tasks_for_user(user_id):
    conn = get_db_connection()
    tasks = conn.execute("SELECT * FROM tasks WHERE user_id = ? AND status = 'Completed' AND completed_at IS NOT NULL", (user_id,)).fetchall()
    conn.close()
    return tasks
def delete_task(task_id, user_id):
    conn = get_db_connection()
    conn.execute('DELETE FROM tasks WHERE id = ? AND user_id = ?', (task_id, user_id))
    conn.commit()
    conn.close()
def add_reviews_for_task(user_id, task):
    conn = get_db_connection()
    intervals = [1, 3, 7] 
    today = datetime.now()
    for day in intervals:
        review_date = (today + timedelta(days=day)).strftime('%Y-%m-%d')
        conn.execute('INSERT INTO reviews (user_id, original_task_name, original_subject, review_date, status) VALUES (?, ?, ?, ?, ?)',(user_id, task['name'], task['subject'], review_date, 'Pending'))
    conn.commit()
    conn.close()
def get_pending_reviews_for_user(user_id):
    conn = get_db_connection()
    reviews = conn.execute("SELECT * FROM reviews WHERE user_id = ? AND status = 'Pending' ORDER BY review_date ASC", (user_id,)).fetchall()
    conn.close()
    return reviews
def complete_review(review_id, user_id):
    conn = get_db_connection()
    conn.execute("UPDATE reviews SET status = 'Completed' WHERE id = ? AND user_id = ?", (review_id, user_id))
    conn.commit()
    conn.close()
