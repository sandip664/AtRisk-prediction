from collections import Counter, defaultdict

from flask import Flask, flash, redirect, render_template, request, session, url_for
from flask_sqlalchemy import SQLAlchemy
from flask_wtf import FlaskForm
from flask_wtf.csrf import CSRFProtect
from werkzeug.security import check_password_hash, generate_password_hash
from wtforms import BooleanField, PasswordField, StringField, SubmitField
from wtforms.validators import DataRequired, Email, EqualTo, Length, Regexp

app = Flask(__name__)
app.config['SECRET_KEY'] = 'dev-key-12345'

# ---  NEW MYSQL CONNECTION ---
app.config['SQLALCHEMY_DATABASE_URI'] = 'mysql+pymysql://root:@localhost/academic_risk_prediction'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
csrf = CSRFProtect(app)


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)


class RegistrationForm(FlaskForm):
    full_name = StringField('Full Name', validators=[DataRequired()])
    email = StringField('Email Address', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[DataRequired(), Length(min=8)])
    confirm_password = PasswordField('Confirm Password', validators=[DataRequired(), EqualTo('password')])
    submit = SubmitField('Create Account')


class LoginForm(FlaskForm):
    email = StringField('Email Address', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[DataRequired()])
    remember = BooleanField('Remember me')
    submit = SubmitField('Sign In')


class PasswordResetRequestForm(FlaskForm):
    email = StringField(
        'Email Address',
        validators=[DataRequired(), Regexp(r'^[^@\s]+@[^@\s]+\.[^@\s]+$',
                                            message='Enter a valid email address.')],
    )
    submit = SubmitField('Request reset link')


INDICATOR_NAMES = (
    'Attendance',
    'Formative Assessment',
    'Assignment Submission',
    'LMS Engagement',
    'Academic Preparedness',
    'Peer Collaboration',
)

SECTIONS = [
    {
        'section_id': 1,
        'section_name': 'B.Ed. Year 2 - Section A',
        'subject_name': 'Foundations of Education',
        'academic_year': '2026/27',
    },
]


def _student(student_id, full_name, roll_no, level, score, driver, impact, recourse, reasons, values, nb_at_risk):
    indicators = [
        {'name': name, 'value': value, 'unit': '%'}
        for name, value in zip(INDICATOR_NAMES, values)
    ]
    return {
        'student': {
            'student_id': student_id,
            'full_name': full_name,
            'roll_no': roll_no,
        },
        'level': level,
        'score': score,
        'reasons': reasons,
        'indicators': indicators,
        'result': {
            'nb_prediction': 'At-Risk' if nb_at_risk else 'On Track',
            'shap_driver': driver,
            'shap_impact': impact,
            'counterfactual_recourse': recourse,
        },
    }


STUDENT_RECORDS = [
    _student(1, 'Aarav Shrestha', '2026-001', 'RED', 86, 'Attendance', 31, 'Attend at least 4 of the next 5 classes.', ['Attendance below 70%', 'Missed 3 consecutive sessions'], [62, 58, 64, 39, 55, 71], True),
    _student(2, 'Sanjita Karki', '2026-004', 'RED', 79, 'Formative Assessment', 27, 'Complete two guided practice sessions this week.', ['Formative assessment average is 48%', 'Two recent assessments are incomplete'], [84, 48, 73, 61, 52, 68], True),
    _student(3, 'Bibek Thapa', '2026-009', 'RED', 73, 'Assignment Submission', 24, 'Submit the outstanding coursework before the next review.', ['Assignment submission rate is 50%', 'Two coursework items are overdue'], [78, 66, 50, 45, 63, 57], True),
    _student(4, 'Nisha Rai', '2026-002', 'YELLOW', 64, 'LMS Engagement', 18, 'Log in to the learning platform twice this week.', ['LMS activity has declined this month', 'Formative assessment average is 62%'], [79, 62, 76, 42, 68, 73], False),
    _student(5, 'Prabin Gurung', '2026-006', 'YELLOW', 57, 'Attendance', 17, 'Review the weekly reading and attend the study group.', ['Academic preparedness check is 58%', 'Recent attendance is inconsistent'], [71, 70, 82, 63, 58, 64], False),
    _student(6, 'Sushma Tamang', '2026-011', 'YELLOW', 49, 'Peer Collaboration', 13, 'Join one peer study activity before the next class.', ['Peer collaboration indicator is below target', 'One assignment remains outstanding'], [88, 74, 67, 71, 76, 49], False),
    _student(7, 'Anish Bista', '2026-003', 'GREEN', 28, 'Attendance', 6, '', [], [91, 82, 93, 85, 88, 79], False),
    _student(8, 'Maya Adhikari', '2026-005', 'GREEN', 22, 'Formative Assessment', 5, '', [], [95, 89, 91, 78, 86, 92], False),
    _student(9, 'Rohan Maharjan', '2026-007', 'GREEN', 18, 'Assignment Submission', 4, '', [], [87, 84, 96, 89, 91, 86], False),
    _student(10, 'Pooja Lama', '2026-008', 'GREEN', 15, 'LMS Engagement', 3, '', [], [94, 92, 89, 96, 90, 88], False),
    _student(11, 'Kiran Poudel', '2026-010', 'GREEN', 11, 'Academic Preparedness', 2, '', [], [98, 91, 94, 88, 96, 90], False),
    _student(12, 'Elina Shahi', '2026-012', 'GREEN', 8, 'Peer Collaboration', 2, '', [], [92, 95, 90, 93, 91, 97], False),
]


@app.context_processor
def inject_current_user():
    user_id = session.get('user_id')
    current_user = db.session.get(User, user_id) if user_id is not None else None
    return {'current_user': current_user}


@app.route('/', methods=['GET', 'POST'])
@app.route('/register', methods=['GET', 'POST'])
def register():
    form = RegistrationForm()
    if form.validate_on_submit():
        existing_user = User.query.filter_by(email=form.email.data).first()
        if existing_user:
            flash('Email address already registered. Please log in.', 'danger')
            return redirect(url_for('login'))

        hashed_password = generate_password_hash(form.password.data)
        new_user = User(
            full_name=form.full_name.data,
            email=form.email.data,
            password_hash=hashed_password,
        )
        db.session.add(new_user)
        db.session.commit()

        flash('Account created successfully! You can now log in.', 'success')
        return redirect(url_for('login'))
    return render_template('auth/registration.html', form=form)


@app.route('/login', methods=['GET', 'POST'])
def login():
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data).first()
        if user and check_password_hash(user.password_hash, form.password.data):
            session.clear()
            session['user_id'] = user.id
            flash('Logged in successfully!', 'success')
            return redirect(url_for('dashboard'))
        flash('Login failed. Check your email and password.', 'danger')
    return render_template('auth/login.html', form=form)


@app.route('/logout', methods=['POST'])
def logout():
    session.clear()
    flash('You have been logged out.', 'success')
    return redirect(url_for('login'))


@app.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    form = PasswordResetRequestForm()
    notice = None
    if form.validate_on_submit():
        notice = 'Password reset email is not configured yet. Please contact your system administrator.'
    return render_template('auth/forgot_password.html', form=form, notice=notice)


@app.route('/dashboard')
def dashboard():
    current_section = SECTIONS[0]
    section_id = request.args.get('section_id')
    if section_id:
        current_section = next(
            (section for section in SECTIONS if str(section['section_id']) == section_id),
            current_section,
        )

    summary_counts = Counter(student['level'] for student in STUDENT_RECORDS)
    driver_counts = Counter(
        student['result']['shap_driver']
        for student in STUDENT_RECORDS
        if student['level'] != 'GREEN'
    )
    driver_impacts = defaultdict(list)
    for student in STUDENT_RECORDS:
        if student['level'] != 'GREEN':
            driver_impacts[student['result']['shap_driver']].append(
                student['result']['shap_impact']
            )

    top_global_driver = driver_counts.most_common(1)[0][0] if driver_counts else None
    global_top_impact = (
        round(sum(driver_impacts[top_global_driver]) / len(driver_impacts[top_global_driver]))
        if top_global_driver
        else 0
    )
    total = len(STUDENT_RECORDS)
    summary = {
        'total': total,
        'red': summary_counts['RED'],
        'yellow': summary_counts['YELLOW'],
        'green': summary_counts['GREEN'],
        'red_pct': round(summary_counts['RED'] / total * 100) if total else 0,
        'yellow_pct': round(summary_counts['YELLOW'] / total * 100) if total else 0,
        'green_pct': round(summary_counts['GREEN'] / total * 100) if total else 0,
        'top_global_driver': top_global_driver,
        'global_top_impact': global_top_impact,
    }

    filter_level = request.args.get('level', 'ALL').upper()
    if filter_level not in {'ALL', 'RED', 'YELLOW', 'GREEN'}:
        filter_level = 'ALL'
    search_q = request.args.get('q', '').strip()
    sort_by = request.args.get('sort', 'risk_desc')
    if sort_by not in {'risk_desc', 'risk_asc', 'roll_asc', 'name_asc'}:
        sort_by = 'risk_desc'

    students_data = [
        student for student in STUDENT_RECORDS
        if (filter_level == 'ALL' or student['level'] == filter_level)
        and (
            not search_q
            or search_q.casefold() in student['student']['full_name'].casefold()
            or search_q.casefold() in student['student']['roll_no'].casefold()
        )
    ]
    sort_keys = {
        'risk_desc': lambda student: (-student['score'], student['student']['roll_no']),
        'risk_asc': lambda student: (student['score'], student['student']['roll_no']),
        'roll_asc': lambda student: student['student']['roll_no'],
        'name_asc': lambda student: student['student']['full_name'].casefold(),
    }
    students_data.sort(key=sort_keys[sort_by])

    return render_template(
        'dashboard/index.html',
        sections=SECTIONS,
        current_section=current_section,
        summary=summary,
        filter_level=filter_level,
        search_q=search_q,
        sort_by=sort_by,
        students_data=students_data,
    )


def render_placeholder(page_title, page_message):
    return render_template(
        'placeholder.html',
        page_title=page_title,
        page_message=page_message,
    )


@app.route('/record-attendance')
def record_attendance():
    return render_placeholder(
        'Record Attendance',
        'Attendance entry will be available here when the data-entry workflow is implemented.',
    )


@app.route('/assessments')
def assessments_list():
    return render_placeholder(
        'Assessments',
        'Assessment setup and marks entry will be available here soon.',
    )


@app.route('/assignments')
def assignments_list():
    return render_placeholder(
        'Assignments',
        'Coursework and assignment tracking will be available here soon.',
    )


@app.route('/indicators')
def view_indicators():
    return render_placeholder(
        'Extended Indicators',
        'LMS engagement, academic preparedness, and peer collaboration management will be available here soon.',
    )


@app.route('/scoring-settings')
def scoring_settings():
    return render_placeholder(
        'Scoring Rules',
        'Risk thresholds and indicator weights can be configured here in a future update.',
    )


@app.route('/at-risk-report')
def at_risk_report():
    return render_placeholder(
        'At-Risk Report',
        'Detailed diagnostics and report export will be available here soon.',
    )


@app.route('/recalculate', methods=['POST'])
def trigger_recalculate():
    flash('Recalculation is not connected to a scoring engine yet.', 'info')
    return redirect(url_for('dashboard'))


if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True, port=5050)
