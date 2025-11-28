from flask import Flask, render_template, redirect, url_for, request, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime

app = Flask(__name__)
app.config['SECRET_KEY'] = 'secret'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///steps.db'

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'


class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(100), nullable=False)
    created_on = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Steps(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    datetime = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    steps = db.Column(db.Integer, nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


@app.route('/')
def index():
    if current_user.is_authenticated:
        steps = Steps.query.filter_by(user_id=current_user.id).order_by(Steps.datetime.desc()).limit(5).all()
        return render_template('index.html', steps=steps)
    return redirect(url_for('login'))


@app.route('/registration', methods=['GET', 'POST'])
def registration():
    if current_user.is_authenticated:
        return redirect(url_for('index'))

    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        if User.query.filter_by(username=username).first():
            flash('Username exists')
            return redirect(url_for('registration'))

        user = User(username=username)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

        flash('Registered')
        return redirect(url_for('login'))

    return render_template('registration.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))

    if request.method == 'POST':
        user = User.query.filter_by(username=request.form['username']).first()
        if user and user.check_password(request.form['password']):
            login_user(user)
            return redirect(url_for('index'))
        flash('Login failed')

    return render_template('login.html')


@app.route('/logout')
def logout():
    logout_user()
    return redirect(url_for('login'))


@app.route('/add_steps', methods=['GET', 'POST'])
@login_required
def add_steps():
    if request.method == 'POST':
        steps_entry = Steps(steps=request.form['steps'], user_id=current_user.id)
        db.session.add(steps_entry)
        db.session.commit()
        flash('Steps added')
        return redirect(url_for('index'))

    return render_template('add_steps.html')


@app.route('/me')
@login_required
def me():
    total_steps = db.session.query(db.func.sum(Steps.steps)).filter_by(user_id=current_user.id).scalar() or 0
    entries_count = Steps.query.filter_by(user_id=current_user.id).count()

    return jsonify({
        'username': current_user.username,
        'created_on': current_user.created_on.isoformat(),
        'total_steps': total_steps,
        'entries_count': entries_count
    })


def get_stats(start_date, end_date, period_name):
    entries = Steps.query.filter(
        Steps.user_id == current_user.id,
        Steps.datetime >= start_date,
        Steps.datetime <= end_date
    ).all()

    if not entries:
        return {'average': 0, 'total': 0, 'period': period_name}

    total = sum(e.steps for e in entries)
    days = len(set(e.datetime.date() for e in entries))

    return {
        'average': round(total / days, 2),
        'total': total,
        'period': period_name
    }


@app.route('/me/week')
@login_required
def current_week():
    today = datetime.utcnow().date()
    start = today.replace(day=today.day - today.weekday())
    end = start.replace(day=start.day + 6)
    return jsonify(get_stats(start, end, 'Current Week'))


@app.route('/me/week/<int:n>')
@login_required
def week_n(n):
    # Simplified week calculation
    today = datetime.utcnow().date()
    start = today.replace(day=today.day - today.weekday() - (7 * n))
    end = start.replace(day=start.day + 6)
    return jsonify(get_stats(start, end, f'Week {n}'))


@app.route('/me/month')
@login_required
def current_month():
    today = datetime.utcnow().date()
    start = today.replace(day=1)
    end = today.replace(day=28)  # Simplified
    return jsonify(get_stats(start, end, 'Current Month'))


@app.route('/me/month/<int:n>')
@login_required
def month_n(n):
    today = datetime.utcnow().date()
    start = today.replace(month=n, day=1)
    end = start.replace(day=28)
    return jsonify(get_stats(start, end, f'Month {n}'))


if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)