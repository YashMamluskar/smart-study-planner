import os
from flask import Flask, render_template, request, redirect, url_for, flash, session, send_from_directory
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
import pandas as pd
from functools import wraps

import database
import scheduler

app = Flask(__name__)
app.secret_key = 'a_very_secret_key_for_production'

# --- File Upload Configuration ---
UPLOAD_FOLDER = 'uploads'
ALLOWED_EXTENSIONS = {'pdf', 'doc', 'docx', 'txt', 'png', 'jpg', 'jpeg', 'zip'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@app.before_request
def initialize_database():
    database.create_tables()

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash("You must be logged in to view this page.", "warning")
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# --- Main Application Routes ---
@app.route('/dashboard', methods=['GET', 'POST'])
@login_required
def dashboard():
    user_id = session['user_id']
    if request.method == 'POST':
        schedule_plan = scheduler.generate_schedule(user_id)
        session['schedule_plan'] = schedule_plan
        if not schedule_plan or "No tasks" in schedule_plan[0][1]:
             flash("No tasks or reviews to schedule.", "info")
        else:
             flash("Study plan generated successfully!", "success")
    
    all_tasks = database.get_all_tasks_for_user(user_id)
    pending_reviews = database.get_pending_reviews_for_user(user_id)
        
    return render_template('dashboard.html', 
                           tasks=all_tasks, 
                           reviews=pending_reviews, 
                           schedule=session.get('schedule_plan'))

# --- New Assignments Page Route ---
@app.route('/assignments', methods=['GET', 'POST'])
@login_required
def assignments():
    user_id = session['user_id']
    # This route now handles adding a new assignment
    if request.method == 'POST':
        name = request.form.get('name')
        subject = request.form.get('subject')
        due_date = request.form.get('due_date')
        
        if not name or not subject or not due_date:
            flash("All assignment fields are required.", "warning")
        else:
            database.add_assignment(user_id, name, subject, due_date)
            flash("Assignment added successfully!", "success")
        return redirect(url_for('assignments'))

    # For GET requests, just display the page with the list of assignments
    user_assignments = database.get_assignments_for_user(user_id)
    return render_template('assignments.html', assignments=user_assignments)


@app.route('/submit_assignment/<int:assignment_id>', methods=['POST'])
@login_required
def submit_assignment(assignment_id):
    user_id = session['user_id']
    if 'file' not in request.files:
        flash('No file part', 'danger')
        return redirect(url_for('assignments'))
    file = request.files['file']
    if file.filename == '':
        flash('No selected file', 'danger')
        return redirect(url_for('assignments'))
    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        unique_filename = f"{user_id}_{assignment_id}_{filename}"
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)
        file.save(file_path)
        database.submit_assignment_file(assignment_id, user_id, unique_filename)
        flash('Assignment submitted successfully!', 'success')
    else:
        flash('File type not allowed.', 'danger')
    return redirect(url_for('assignments'))

@app.route('/download_assignment/<path:filename>')
@login_required
def download_assignment(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename, as_attachment=True)

# ... (All other routes from the previous version remain the same) ...
@app.route('/')
def landing(): return render_template('landing.html')
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username, password = request.form['username'], request.form['password']
        if database.get_user(username):
            flash("Username already exists.", "danger")
            return redirect(url_for('register'))
        database.add_user(username, generate_password_hash(password))
        flash("Registration successful! Please log in.", "success")
        return redirect(url_for('login'))
    return render_template('register.html')
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username, password = request.form['username'], request.form['password']
        user = database.get_user(username)
        if user and check_password_hash(user['password'], password):
            session['user_id'], session['username'] = user['id'], user['username']
            session.pop('schedule_plan', None)
            return redirect(url_for('dashboard'))
        flash("Invalid username or password.", "danger")
    return render_template('login.html')
@app.route('/logout')
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for('landing'))
@app.route('/calendar')
@login_required
def calendar():
    schedule_plan = session.get('schedule_plan', [])
    user_settings = database.get_user_settings(session['user_id'])
    calendar_events = []
    for time_str, activity in schedule_plan:
        if "No tasks" in activity or "Could not fit" in activity: continue
        start_time = pd.to_datetime(time_str)
        if "BREAK" in activity:
            duration = user_settings.get('long_break', 15) if "Long" in activity else user_settings.get('short_break', 5)
        else:
            duration = user_settings.get('pomodoro_duration', 25)
        end_time = start_time + pd.Timedelta(minutes=duration)
        color = '#34d399'
        if 'BREAK' in activity: color = '#60a5fa'
        if 'REVIEW' in activity: color = '#a78bfa'
        calendar_events.append({'title': activity, 'start': start_time.isoformat(), 'end': end_time.isoformat(), 'color': color, 'borderColor': color})
    return render_template('calendar.html', events=calendar_events)
@app.route('/analytics')
@login_required
def analytics():
    user_id = session['user_id']
    completed_tasks = database.get_completed_tasks_for_user(user_id)
    if not completed_tasks:
        flash("No data to analyze yet. Complete some tasks to see your progress!", "info")
        return render_template('analytics.html', chart_data={})
    df = pd.DataFrame(completed_tasks, columns=['id', 'user_id', 'name', 'subject', 'deadline', 'priority', 'status', 'created_at', 'completed_at', 'estimated_pomodoros', 'completed_pomodoros', 'notes', 'resource_link'])
    df['completed_at'] = pd.to_datetime(df['completed_at'])
    tasks_per_day = df.set_index('completed_at').resample('D').size().reset_index(name='count')
    tasks_per_day['completed_at'] = tasks_per_day['completed_at'].dt.strftime('%Y-%m-%d')
    tasks_by_subject = df['subject'].value_counts().reset_index()
    tasks_by_subject.columns = ['subject', 'count']
    chart_data = {"tasks_per_day": tasks_per_day.to_dict('records'), "tasks_by_subject": tasks_by_subject.to_dict('records')}
    return render_template('analytics.html', chart_data=chart_data)
@app.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    user_id = session['user_id']
    if request.method == 'POST':
        pomodoro = int(request.form.get('pomodoro_duration'))
        short_b = int(request.form.get('short_break'))
        long_b = int(request.form.get('long_break'))
        availability = {}
        for i in range(7):
            day = str(i)
            availability[day] = {"active": request.form.get(f'active-{day}') == 'on', "start": request.form.get(f'start-{day}'), "end": request.form.get(f'end-{day}')}
        database.update_user_settings(user_id, pomodoro, short_b, long_b, availability)
        flash("Your settings have been updated successfully!", "success")
        return redirect(url_for('profile'))
    settings = database.get_user_settings(user_id)
    return render_template('profile.html', settings=settings)
@app.route('/add_task', methods=['POST'])
@login_required
def add_task():
    user_id = session['user_id']
    name, subject, deadline, priority = request.form.get('name'), request.form.get('subject'), request.form.get('deadline'), request.form.get('priority')
    estimated_pomodoros, notes, resource_link = request.form.get('estimated_pomodoros', 1, type=int), request.form.get('notes', ''), request.form.get('resource_link', '')
    database.add_task(user_id, name, subject, deadline, {"Low": 1, "Medium": 2, "High": 3}[priority], estimated_pomodoros, notes, resource_link)
    flash(f"Task '{name}' was added successfully!", "success")
    return redirect(url_for('dashboard'))
@app.route('/complete_session/<int:task_id>')
@login_required
def complete_session(task_id):
    user_id = session['user_id']
    database.increment_task_progress(task_id, user_id)
    task = database.get_task_by_id(task_id, user_id)
    if task['completed_pomodoros'] >= task['estimated_pomodoros']:
        database.update_task_status_to_complete(task_id, user_id)
        database.add_reviews_for_task(user_id, task)
        flash(f"Congratulations! You've completed the task: '{task['name']}'. Future reviews have been scheduled.", "success")
    else:
        progress = f"({task['completed_pomodoros']}/{task['estimated_pomodoros']})"
        flash(f"Great session! Progress for '{task['name']}' is now {progress}.", "info")
    return redirect(url_for('dashboard'))
@app.route('/complete_review/<int:review_id>')
@login_required
def complete_review(review_id):
    database.complete_review(review_id, session['user_id'])
    flash("Review session completed!", "success")
    return redirect(url_for('dashboard'))
@app.route('/delete_task/<int:task_id>')
@login_required
def delete_task(task_id):
    database.delete_task(task_id, session['user_id'])
    flash(f"Task has been deleted.", "warning")
    return redirect(url_for('dashboard'))

if __name__ == '__main__':
    app.run(debug=True)
