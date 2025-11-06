from flask import Flask, render_template, request, jsonify, redirect, url_for, flash, session
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, date
from functools import wraps

# ============================= APP CONFIG =============================
app = Flask(__name__)
app.secret_key = "supersecretkey"

app.config['SQLALCHEMY_DATABASE_URI'] = 'postgresql://postgres:1219@localhost:5432/planstack_db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# make now() available in Jinja templates: use datetime.utcnow for server time
app.jinja_env.globals['now'] = datetime.utcnow

# ============================= MODELS =============================
class Users(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    projects = db.relationship('Projects', backref='user', lazy=True)

class Projects(db.Model):
    __tablename__ = 'projects'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    description = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    tasks = db.relationship('Tasks', backref='project', lazy=True, cascade="all, delete-orphan")

class Tasks(db.Model):
    __tablename__ = 'tasks'
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(120), nullable=False)
    description = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(50), default='To Do')
    due_date = db.Column(db.Date, nullable=True)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), nullable=False)

with app.app_context():
    db.create_all()

# ============================= HELPERS =============================
def login_required(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        if 'user_id' not in session:
            flash("Please login first!", "error")
            return redirect(url_for('login'))
        return func(*args, **kwargs)
    return wrapper

def calculate_project_stats(project_id):
    tasks = Tasks.query.filter_by(project_id=project_id).all()
    total = len(tasks)
    done = len([t for t in tasks if t.status == "Done"])
    percent = int((done / total) * 100) if total > 0 else 0
    return {"total": total, "done": done, "percent": percent}

# ============================= AUTH ROUTES =============================
@app.route('/')
def home():
    return redirect(url_for('login'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username'].strip()
        email = request.form['email'].strip()
        password = request.form['password']
        confirm = request.form['confirm_password']

        if not username or not email or not password:
            flash("All fields required!", "error")
            return redirect(url_for('register'))
        if password != confirm:
            flash("Passwords do not match!", "error")
            return redirect(url_for('register'))
        if Users.query.filter((Users.username == username) | (Users.email == email)).first():
            flash("Username or email already exists!", "error")
            return redirect(url_for('register'))

        hashed = generate_password_hash(password)
        db.session.add(Users(username=username, email=email, password=hashed))
        db.session.commit()
        flash("Registered! Please login.", "success")
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password']
        user = Users.query.filter_by(username=username).first()
        if user and check_password_hash(user.password, password):
            session['user_id'] = user.id
            session['username'] = user.username
            flash("Login successful!", "success")
            return redirect(url_for('dashboard'))
        flash("Invalid credentials!", "error")
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash("Logged out!", "success")
    return redirect(url_for('login'))

# ============================= DASHBOARD =============================
@app.route('/dashboard')
@login_required
def dashboard():
    user_id = session['user_id']
    username = session['username']
    projects = Projects.query.filter_by(user_id=user_id).all()
    project_stats = {p.id: calculate_project_stats(p.id) for p in projects}
    total_projects = len(projects)
    total_tasks = sum(project_stats[p.id]['total'] for p in projects)
    completion_rate = int(
        (sum(project_stats[p.id]['done'] for p in projects) / total_tasks) * 100
    ) if total_tasks > 0 else 0
    return render_template(
        'dashboard.html',
        username=username,
        projects=projects,
        project_stats=project_stats,
        total_projects=total_projects,
        total_tasks=total_tasks,
        completion_rate=completion_rate
    )

@app.route('/add_project', methods=['POST'])
@login_required
def add_project():
    name = request.form['name']
    description = request.form.get('description', '')
    if not name:
        flash("Project name is required!", "error")
        return redirect(url_for('dashboard'))
    db.session.add(Projects(name=name, description=description, user_id=session['user_id']))
    db.session.commit()
    flash("Project added!", "success")
    return redirect(url_for('dashboard'))

@app.route('/delete_project/<int:project_id>')
@login_required
def delete_project(project_id):
    project = Projects.query.get_or_404(project_id)
    db.session.delete(project)
    db.session.commit()
    flash("Project deleted!", "success")
    return redirect(url_for('dashboard'))

# Small helper route (used by front-end save button)
@app.route('/update_project/<int:project_id>', methods=['POST'])
@login_required
def update_project(project_id):
    # Expect JSON body: { name, description }
    data = {}
    if request.is_json:
        data = request.get_json()
    else:
        # support form-encoded as fallback
        data['name'] = request.form.get('name')
        data['description'] = request.form.get('description')

    project = Projects.query.get_or_404(project_id)
    # Only allow owner to update
    if project.user_id != session.get('user_id'):
        return jsonify({'success': False, 'error': 'Unauthorized'}), 403

    if 'name' in data and data['name'] is not None:
        project.name = data['name']
    if 'description' in data and data['description'] is not None:
        project.description = data['description']
    db.session.commit()
    return jsonify({'success': True})

# ============================= PROJECT VIEW =============================
@app.route('/project/<int:project_id>')
@login_required
def view_project(project_id):
    project = Projects.query.get_or_404(project_id)
    # ensure user owns the project
    if project.user_id != session.get('user_id'):
        flash("You don't have access to that project.", "error")
        return redirect(url_for('dashboard'))

    tasks_todo = Tasks.query.filter_by(project_id=project.id, status="To Do").all()
    tasks_inprogress = Tasks.query.filter_by(project_id=project.id, status="In Progress").all()
    tasks_done = Tasks.query.filter_by(project_id=project.id, status="Done").all()
    stats = calculate_project_stats(project.id)
    return render_template(
        'project_ajax.html',
        project=project,
        tasks_todo=tasks_todo,
        tasks_inprogress=tasks_inprogress,
        tasks_done=tasks_done,
        total_tasks=stats['total'],
        completion_percent=stats['percent']
    )

# ============================= FORM TASK ROUTES =============================
@app.route('/add_task/<int:project_id>', methods=['POST'])
@login_required
def add_task(project_id):
    title = request.form.get("title")
    description = request.form.get("description")
    status = request.form.get("status", "To Do")
    due_date_str = request.form.get("due_date")
    due_date = None
    if due_date_str:
        try:
            due_date = datetime.strptime(due_date_str, "%Y-%m-%d").date()
        except Exception:
            due_date = None

    if not title:
        flash("Task title required!", "error")
        return redirect(url_for('view_project', project_id=project_id))

    new_task = Tasks(title=title, description=description, status=status, project_id=project_id, due_date=due_date)
    db.session.add(new_task)
    db.session.commit()
    flash("Task added successfully!", "success")
    return redirect(url_for('view_project', project_id=project_id))

@app.route('/edit_task/<int:task_id>', methods=['POST'])
@login_required
def edit_task(task_id):
    task = Tasks.query.get_or_404(task_id)
    # security: check project owner
    if task.project.user_id != session.get('user_id'):
        flash("Unauthorized", "error")
        return redirect(url_for('dashboard'))

    task.title = request.form.get("title")
    task.description = request.form.get("description")
    task.status = request.form.get("status")
    due_date_str = request.form.get("due_date")
    if due_date_str:
        try:
            task.due_date = datetime.strptime(due_date_str, "%Y-%m-%d").date()
        except Exception:
            pass
    db.session.commit()
    flash("Task updated successfully!", "success")
    return redirect(url_for('view_project', project_id=task.project_id))

@app.route('/delete_task/<int:task_id>')
@login_required
def delete_task(task_id):
    task = Tasks.query.get_or_404(task_id)
    project_id = task.project_id
    # security: ensure owner
    if task.project.user_id != session.get('user_id'):
        flash("Unauthorized", "error")
        return redirect(url_for('dashboard'))
    db.session.delete(task)
    db.session.commit()
    flash("Task deleted successfully!", "success")
    return redirect(url_for('view_project', project_id=project_id))

# ============================= AJAX TASK ROUTES =============================
@app.route('/add_task', methods=['POST'])
@login_required
def add_task_ajax():
    data = request.get_json()
    title = data.get('title')
    description = data.get('description')
    status = data.get('status', 'To Do')
    project_id = data.get('project_id')
    due_date_str = data.get('due_date')
    due_date = None
    if due_date_str:
        try:
            due_date = datetime.strptime(due_date_str, "%Y-%m-%d").date()
        except Exception:
            due_date = None

    if not title or not project_id:
        return jsonify({'success': False, 'error': 'Missing title or project_id'})

    # check project ownership
    project = Projects.query.get(project_id)
    if not project or project.user_id != session.get('user_id'):
        return jsonify({'success': False, 'error': 'Invalid project or unauthorized'}), 403

    new_task = Tasks(title=title, description=description, status=status, project_id=project_id, due_date=due_date)
    db.session.add(new_task)
    db.session.commit()
    return jsonify({'success': True, 'task_id': new_task.id})

@app.route('/edit_task', methods=['POST'])
@login_required
def edit_task_ajax():
    data = request.get_json()
    task_id = data.get('task_id')
    title = data.get('title')
    description = data.get('description')
    status = data.get('status')
    due_date_str = data.get('due_date')

    task = Tasks.query.get(task_id)
    if not task:
        return jsonify({'success': False, 'error': 'Task not found'})

    # check ownership
    if task.project.user_id != session.get('user_id'):
        return jsonify({'success': False, 'error': 'Unauthorized'}), 403

    task.title = title
    task.description = description
    task.status = status
    if due_date_str:
        try:
            task.due_date = datetime.strptime(due_date_str, "%Y-%m-%d").date()
        except Exception:
            pass
    db.session.commit()
    return jsonify({'success': True})

@app.route('/update_task_status', methods=['POST'])
@login_required
def update_task_status():
    data = request.get_json()
    task_id = data.get('task_id')
    new_status = data.get('status')

    task = Tasks.query.get(task_id)
    if not task:
        return jsonify({'success': False})

    # ensure ownership
    if task.project.user_id != session.get('user_id'):
        return jsonify({'success': False, 'error': 'Unauthorized'}), 403

    task.status = new_status
    db.session.commit()
    return jsonify({'success': True})

# ============================= 💬 CHAT ASSISTANT ROUTE =============================
@app.route('/chat_assistant', methods=['POST'])
@login_required
def chat_assistant():
    data = request.get_json()
    message = data.get('message', '').lower().strip()
    project_id = data.get('project_id')

    if not message or not project_id:
        return jsonify({'response': "Please enter a valid message."})

    project = Projects.query.get(project_id)
    if not project:
        return jsonify({'response': "Project not found."})

    # ensure current user owns the project
    if project.user_id != session.get('user_id'):
        return jsonify({'response': "Unauthorized access to this project."})

    tasks = Tasks.query.filter_by(project_id=project.id).all()

    # Basic logic rules (expandable)
    if "pending" in message or "to do" in message:
        pending = [t.title for t in tasks if t.status and t.status.lower() == "to do"]
        if pending:
            return jsonify({'response': "Pending tasks:\n- " + "\n- ".join(pending)})
        else:
            return jsonify({'response': "No pending tasks right now!"})

    elif "in progress" in message:
        inprog = [t.title for t in tasks if t.status and t.status.lower() == "in progress"]
        if inprog:
            return jsonify({'response': "Tasks in progress:\n- " + "\n- ".join(inprog)})
        else:
            return jsonify({'response': "No tasks are in progress."})

    elif "done" in message or "completed" in message:
        done = [t.title for t in tasks if t.status and t.status.lower() == "done"]
        if done:
            return jsonify({'response': "Completed tasks:\n- " + "\n- ".join(done)})
        else:
            return jsonify({'response': "You haven’t completed any tasks yet!"})

    elif "how many" in message or "count" in message:
        total = len(tasks)
        done_count = len([t for t in tasks if t.status == "Done"])
        return jsonify({'response': f"There are {total} tasks, and {done_count} are completed."})

    elif "due today" in message:
        today = datetime.utcnow().date()
        due_today = [t.title for t in tasks if t.due_date == today]
        if due_today:
            return jsonify({'response': "Tasks due today:\n- " + "\n- ".join(due_today)})
        else:
            return jsonify({'response': "No tasks are due today!"})

    elif "overdue" in message:
        today = datetime.utcnow().date()
        overdue = [t.title for t in tasks if t.due_date and t.due_date < today and (not t.status or t.status != "Done")]
        if overdue:
            return jsonify({'response': "Overdue tasks:\n- " + "\n- ".join(overdue)})
        else:
            return jsonify({'response': "You have no overdue tasks. Great job!"})

    else:
        # fallback help text
        return jsonify({'response': "I didn't understand that. Try: 'pending tasks', 'done tasks', 'due today', or 'overdue'."})

# ============================= MAIN =============================
if __name__ == '__main__':
    app.run(debug=True)
