import re
import secrets
import os
import uuid
import csv
from zipfile import BadZipFile
from io import BytesIO
from datetime import datetime, timedelta
from functools import wraps
from flask import Blueprint, render_template, request, jsonify, session, redirect, url_for, send_file, current_app
from werkzeug.utils import secure_filename
from openpyxl.utils.exceptions import InvalidFileException

from models import db, Organization, User, Test, Candidate, Question, Answer, Violation, QuestionBank
from services.scoring import get_ranked_results
from services.excel_export import generate_results_excel
from services.question_import import preview_question_import


organizer_bp = Blueprint('organizer', __name__)


def organizer_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get('organizer_id'):
            if request.path.startswith('/api/organizer'):
                return jsonify({'success': False, 'error': 'Please log in to continue.'}), 401
            return redirect(url_for('organizer.login_page'))
        return f(*args, **kwargs)
    return decorated


def slugify(value):
    slug = re.sub(r'[^a-z0-9]+', '-', value.lower()).strip('-')
    return slug or 'organization'


@organizer_bp.route('/landing')
def landing_page():
    return render_template('landing.html')


@organizer_bp.route('/organizer/register', methods=['GET', 'POST'])
def register_page():
    if request.method == 'GET':
        return render_template('organizer_auth.html', mode='register')

    data = request.get_json(silent=True) or request.form
    full_name = str(data.get('full_name', '')).strip()
    email = str(data.get('email', '')).strip().lower()
    password = str(data.get('password', ''))
    organization_name = str(data.get('organization_name', '')).strip()
    organization_type = str(data.get('organization_type', 'Individual')).strip()
    role = str(data.get('role', 'Owner')).strip()

    if not all([full_name, email, password, organization_name]):
        return jsonify({'success': False, 'error': 'All required fields must be completed.'}), 400
    if len(password) < 8:
        return jsonify({'success': False, 'error': 'Password must contain at least 8 characters.'}), 400
    if not re.match(r'^[^@\s]+@[^@\s]+\.[^@\s]+$', email):
        return jsonify({'success': False, 'error': 'Enter a valid email address.'}), 400
    if User.query.filter_by(email=email).first():
        return jsonify({'success': False, 'error': 'An account with this email already exists.'}), 409

    base_slug = slugify(organization_name)
    slug = base_slug
    suffix = 2
    while Organization.query.filter_by(slug=slug).first():
        slug = f'{base_slug}-{suffix}'
        suffix += 1

    organization = Organization(
        name=organization_name,
        organization_type=organization_type,
        slug=slug
    )
    db.session.add(organization)
    db.session.flush()

    user = User(
        organization_id=organization.id,
        full_name=full_name,
        email=email,
        role=role
    )
    user.set_password(password)
    db.session.add(user)
    db.session.commit()

    session['organizer_id'] = user.id
    session['organizer_name'] = user.full_name
    session['organization_id'] = organization.id
    return jsonify({
        'success': True,
        'redirect': url_for('organizer.dashboard')
    })


@organizer_bp.route('/organizer/login', methods=['GET', 'POST'])
def login_page():
    if request.method == 'GET':
        if session.get('organizer_id'):
            return redirect(url_for('organizer.dashboard'))
        return render_template('organizer_auth.html', mode='login')

    data = request.get_json(silent=True) or request.form
    email = str(data.get('email', '')).strip().lower()
    password = str(data.get('password', ''))
    user = User.query.filter_by(email=email).first()
    if not user or not user.is_active or not user.check_password(password):
        return jsonify({'success': False, 'error': 'Invalid email or password.'}), 401

    session['organizer_id'] = user.id
    session['organizer_name'] = user.full_name
    session['organization_id'] = user.organization_id
    return jsonify({'success': True, 'redirect': url_for('organizer.dashboard')})


@organizer_bp.route('/organizer/logout', methods=['GET', 'POST'])
def logout():
    for key in ('organizer_id', 'organizer_name', 'organization_id'):
        session.pop(key, None)
    return redirect(url_for('organizer.login_page'))


@organizer_bp.route('/organizer/reset-password', methods=['GET', 'POST'])
def reset_password_page():
    if request.method == 'GET':
        return render_template('organizer_auth.html', mode='reset')

    data = request.get_json(silent=True) or request.form
    email = str(data.get('email', '')).strip().lower()
    user = User.query.filter_by(email=email).first()
    if not user:
        return jsonify({'success': True, 'message': 'If the account exists, a reset link will be available.'})

    user.reset_token = secrets.token_urlsafe(32)
    user.reset_token_expiry = datetime.utcnow() + timedelta(hours=1)
    db.session.commit()
    return jsonify({
        'success': True,
        'message': 'Password reset link generated.',
        'reset_url': url_for('organizer.reset_password_confirm', token=user.reset_token, _external=False)
    })


@organizer_bp.route('/organizer/reset-password/<token>', methods=['GET', 'POST'])
def reset_password_confirm(token):
    user = User.query.filter_by(reset_token=token).first()
    if not user or not user.reset_token_expiry or user.reset_token_expiry < datetime.utcnow():
        return render_template('organizer_auth.html', mode='reset', reset_error='This reset link is invalid or expired.'), 400

    if request.method == 'GET':
        return render_template('organizer_auth.html', mode='reset_confirm', reset_token=token)

    data = request.get_json(silent=True) or request.form
    password = str(data.get('password', ''))
    if len(password) < 8:
        return jsonify({'success': False, 'error': 'Password must contain at least 8 characters.'}), 400
    user.set_password(password)
    user.reset_token = None
    user.reset_token_expiry = None
    db.session.commit()
    return jsonify({'success': True, 'redirect': url_for('organizer.login_page')})


@organizer_bp.route('/organizer/profile', methods=['GET', 'POST'])
@organizer_required
def profile_page():
    user = db.session.get(User, session['organizer_id'])
    if request.method == 'GET':
        return render_template('organizer_profile.html', user=user)

    data = request.get_json(silent=True) or request.form
    if 'full_name' in data:
        user.full_name = str(data['full_name']).strip()
    if 'role' in data:
        user.role = str(data['role']).strip()

    current_password = str(data.get('current_password', ''))
    new_password = str(data.get('new_password', ''))
    if current_password or new_password:
        if not user.check_password(current_password):
            return jsonify({'success': False, 'error': 'Current password is incorrect.'}), 400
        if len(new_password) < 8:
            return jsonify({'success': False, 'error': 'New password must contain at least 8 characters.'}), 400
        user.set_password(new_password)

    db.session.commit()
    session['organizer_name'] = user.full_name
    return jsonify({'success': True, 'message': 'Profile updated successfully.'})


@organizer_bp.route('/organizer/dashboard')
@organizer_required
def dashboard():
    organization_id = session['organization_id']
    tests = Test.query.filter_by(organization_id=organization_id).order_by(Test.created_at.desc()).all()
    test_ids = [test.id for test in tests]
    candidates = Candidate.query.filter(Candidate.test_id.in_(test_ids)).all() if test_ids else []
    completed = [c for c in candidates if c.status in ('COMPLETED', 'AUTO_SUBMITTED')]
    scores = [c.percentage for c in completed]

    return render_template(
        'organizer_dashboard.html',
        organization=user_organization(),
        tests=tests,
        candidates=candidates,
        total_tests=len(tests),
        active_tests=len([t for t in tests if t.status == 'ACTIVE' or t.active]),
        completed_tests=len([t for t in tests if t.status == 'COMPLETED']),
        average_score=round(sum(scores) / len(scores), 2) if scores else 0.0
    )


def user_organization():
    organization_id = session.get('organization_id')
    return db.session.get(Organization, organization_id) if organization_id else None


def organization_test(test_id):
    organization_id = session.get('organization_id')
    test = db.session.get(Test, test_id)
    if not test or test.organization_id != organization_id:
        return None
    return test


@organizer_bp.route('/organizer/tests')
@organizer_required
def organizer_tests():
    tests = Test.query.filter_by(organization_id=session['organization_id']).order_by(Test.created_at.desc()).all()
    return render_template('organizer_tests.html', tests=tests)


@organizer_bp.route('/organizer/tests/new')
@organizer_required
def new_test_builder():
    return render_template('test_builder.html', test=None)


@organizer_bp.route('/api/organizer/tests', methods=['POST'])
@organizer_required
def create_organizer_test():
    data = request.get_json(silent=True) or request.form
    name = str(data.get('name', '')).strip()
    if not name:
        return jsonify({'success': False, 'error': 'Test name is required.'}), 400
    if len(name) > 128:
        return jsonify({'success': False, 'error': 'Test name must be 128 characters or fewer.'}), 400

    test_id_slug = str(data.get('test_id', '')).strip().upper()
    if not test_id_slug:
        test_id_slug = f"TB-{uuid.uuid4().hex[:8].upper()}"
    if Test.query.filter_by(test_id=test_id_slug).first():
        return jsonify({'success': False, 'error': 'This test ID is already in use.'}), 409

    try:
        duration = int(data.get('duration_minutes', 20))
        max_attempts = int(data.get('max_attempts', 1))
        passing_percentage = float(data.get('passing_percentage', 40))
        negative_marks = float(data.get('negative_marks', 0))
        marks_per_question = float(data.get('marks_per_question', 1))
        max_violations = int(data.get('max_violations', 3))
    except (TypeError, ValueError):
        return jsonify({'success': False, 'error': 'Duration, attempts, marks, and violation limits must be valid numbers.'}), 400
    if duration < 1:
        return jsonify({'success': False, 'error': 'Duration must be at least 1 minute.'}), 400
    if max_attempts < 1 or not 0 <= passing_percentage <= 100 or negative_marks < 0 or marks_per_question <= 0 or max_violations < 1:
        return jsonify({'success': False, 'error': 'One or more test settings are outside the allowed range.'}), 400

    status = 'DRAFT'
    access_code = str(data.get('access_code', '')).strip()
    if len(access_code) > 32:
        return jsonify({'success': False, 'error': 'Access codes must be 32 characters or fewer.'}), 400

    test = Test(
        test_id=test_id_slug,
        name=name,
        description=str(data.get('description', '')).strip(),
        organization_id=session['organization_id'],
        category=str(data.get('category', 'General')).strip(),
        instructions=str(data.get('instructions', '')).strip(),
        visibility=str(data.get('visibility', 'PUBLIC')).upper(),
        duration_minutes=duration,
        status=status,
        active=(status == 'ACTIVE'),
        access_link=uuid.uuid4().hex,
        access_code=access_code or None,
        max_attempts=max_attempts,
        passing_percentage=passing_percentage,
        negative_marking=bool(data.get('negative_marking', False)),
        negative_marks=negative_marks,
        marks_per_question=marks_per_question,
        randomize_questions=bool(data.get('randomize_questions', False)),
        randomize_options=bool(data.get('randomize_options', False)),
        automatic_submission=bool(data.get('automatic_submission', True)),
        fullscreen_required=bool(data.get('fullscreen_required', True)),
        tab_switch_detection=bool(data.get('tab_switch_detection', True)),
        copy_paste_restricted=bool(data.get('copy_paste_restricted', True)),
        results_visible=bool(data.get('results_visible', False)),
        max_violations=max_violations,
        auto_block=bool(data.get('auto_block', True)),
    )
    db.session.add(test)
    db.session.commit()
    return jsonify({'success': True, 'test': test.to_dict()})


@organizer_bp.route('/api/organizer/tests/<int:test_id>/duplicate', methods=['POST'])
@organizer_required
def duplicate_test(test_id):
    source = organization_test(test_id)
    if not source:
        return jsonify({'success': False, 'error': 'Test not found.'}), 404

    duplicate = Test(
        test_id=f"{source.test_id}-COPY-{uuid.uuid4().hex[:6].upper()}",
        name=f"{source.name} (Copy)",
        description=source.description,
        organization_id=source.organization_id,
        category=source.category,
        instructions=source.instructions,
        visibility=source.visibility,
        duration_minutes=source.duration_minutes,
        status='DRAFT',
        active=False,
        access_link=uuid.uuid4().hex,
        access_code=source.access_code,
        max_attempts=source.max_attempts,
        passing_percentage=source.passing_percentage,
        negative_marking=source.negative_marking,
        negative_marks=source.negative_marks,
        marks_per_question=source.marks_per_question,
        randomize_questions=source.randomize_questions,
        randomize_options=source.randomize_options,
        automatic_submission=source.automatic_submission,
        fullscreen_required=source.fullscreen_required,
        tab_switch_detection=source.tab_switch_detection,
        copy_paste_restricted=source.copy_paste_restricted,
        results_visible=source.results_visible,
        max_violations=source.max_violations,
        auto_block=source.auto_block,
    )
    db.session.add(duplicate)
    db.session.flush()
    for index, question in enumerate(source.questions, start=1):
        db.session.add(Question(
            test_id=duplicate.id,
            organization_id=source.organization_id,
            question_text=question.question_text,
            option_a=question.option_a,
            option_b=question.option_b,
            option_c=question.option_c,
            option_d=question.option_d,
            correct_answer=question.correct_answer,
            marks=question.marks,
            topic=question.topic,
            difficulty=question.difficulty,
            explanation=question.explanation,
            order_index=index,
        ))
    db.session.commit()
    return jsonify({'success': True, 'test': duplicate.to_dict()})


@organizer_bp.route('/api/organizer/tests/<int:test_id>/status', methods=['POST'])
@organizer_required
def update_test_status(test_id):
    test = organization_test(test_id)
    if not test:
        return jsonify({'success': False, 'error': 'Test not found.'}), 404
    status = str((request.get_json(silent=True) or {}).get('status', '')).upper()
    if status not in ('DRAFT', 'SCHEDULED', 'ACTIVE', 'COMPLETED', 'ARCHIVED'):
        return jsonify({'success': False, 'error': 'Invalid test status.'}), 400
    if status == 'ACTIVE' and not test.questions:
        return jsonify({'success': False, 'error': 'Add at least one valid question before publishing this test.'}), 400
    test.status = status
    test.active = status == 'ACTIVE'
    db.session.commit()
    return jsonify({
        'success': True,
        'test': test.to_dict(),
        'candidate_link': url_for('candidate.shared_test', access_link=test.access_link, _external=True) if status == 'ACTIVE' else None
    })


@organizer_bp.route('/api/organizer/questions/import-preview', methods=['POST'])
@organizer_required
def import_question_preview():
    if 'file' not in request.files:
        return jsonify({'success': False, 'error': 'Choose an Excel or CSV file.'}), 400
    uploaded = request.files['file']
    filename = secure_filename(uploaded.filename)
    if not filename or os.path.splitext(filename)[1].lower() not in ('.xlsx', '.xls', '.csv'):
        return jsonify({'success': False, 'error': 'Only Excel (.xlsx, .xls) and CSV files are supported.'}), 400

    upload_folder = current_app.config['UPLOAD_FOLDER']
    os.makedirs(upload_folder, exist_ok=True)
    if uploaded.content_length and uploaded.content_length > current_app.config['MAX_CONTENT_LENGTH']:
        return jsonify({'success': False, 'error': 'The question file exceeds the upload size limit.'}), 413
    temp_path = os.path.join(upload_folder, f"{uuid.uuid4().hex}_{filename}")
    try:
        uploaded.save(temp_path)
        result = preview_question_import(temp_path)
        if not result.get('success'):
            return jsonify(result), 400
        return jsonify(result)
    except (OSError, ValueError, csv.Error, BadZipFile, InvalidFileException):
        current_app.logger.exception('Question import preview failed')
        return jsonify({'success': False, 'error': 'Could not read the question file. Use a valid .xlsx or .csv file.'}), 400
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)


@organizer_bp.route('/api/organizer/questions/import-confirm', methods=['POST'])
@organizer_required
def import_question_confirm():
    data = request.get_json(silent=True) or {}
    test_id = int(data.get('test_id', 0))
    test = organization_test(test_id)
    if not test:
        return jsonify({'success': False, 'error': 'Test not found.'}), 404
    if test.status not in ('DRAFT', 'SCHEDULED'):
        return jsonify({'success': False, 'error': 'Questions cannot be changed after the test becomes active.'}), 409

    records = data.get('records', [])
    if not isinstance(records, list):
        return jsonify({'success': False, 'error': 'Invalid question records.'}), 400
    if not records or len(records) > 500:
        return jsonify({'success': False, 'error': 'Import between 1 and 500 questions at a time.'}), 400

    max_order = db.session.query(db.func.max(Question.order_index)).filter_by(test_id=test.id).scalar() or 0
    created = 0
    for record in records:
        if not isinstance(record, dict):
            return jsonify({'success': False, 'error': 'Each question must be a valid record.'}), 400
        if not record.get('valid', True):
            continue
        correct_answer = str(record.get('correct_answer', '')).upper()
        if len(correct_answer) > 1:
            correct_answer = correct_answer[0]
        question_text = str(record.get('question_text', '')).strip()
        options = [str(record.get(f'option_{letter}', '')).strip() for letter in ('a', 'b', 'c', 'd')]
        try:
            marks = float(record.get('marks', 1))
        except (TypeError, ValueError):
            return jsonify({'success': False, 'error': 'Question marks must be valid numbers.'}), 400
        if not question_text or len(question_text) > 10000 or not all(options) or any(len(option) > 5000 for option in options):
            return jsonify({'success': False, 'error': 'Every question needs text and four options within supported lengths.'}), 400
        if correct_answer not in ('A', 'B', 'C', 'D') or marks < 0:
            return jsonify({'success': False, 'error': 'Every question needs a valid correct answer and non-negative marks.'}), 400
        max_order += 1
        db.session.add(Question(
            test_id=test.id,
            organization_id=session['organization_id'],
            question_text=question_text,
            option_a=options[0],
            option_b=options[1],
            option_c=options[2],
            option_d=options[3],
            correct_answer=correct_answer,
            marks=marks,
            topic=str(record.get('topic', 'General')).strip(),
            difficulty=str(record.get('difficulty', 'Medium')).strip(),
            explanation=str(record.get('explanation', '')).strip(),
            order_index=max_order,
        ))
        created += 1
    test.recalculate_total_marks()
    db.session.commit()
    return jsonify({'success': True, 'created': created, 'total_questions': len(test.questions)})


@organizer_bp.route('/api/organizer/results/<int:candidate_id>/pdf')
@organizer_required
def candidate_scorecard_pdf(candidate_id):
    candidate = db.session.get(Candidate, candidate_id)
    if not candidate or candidate.test.organization_id != session['organization_id']:
        return jsonify({'success': False, 'error': 'Candidate not found.'}), 404

    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.lib import colors
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    except ImportError:
        return jsonify({'success': False, 'error': 'PDF support is not installed. Run pip install -r requirements.txt.'}), 503

    buffer = BytesIO()
    document = SimpleDocTemplate(buffer, pagesize=A4)
    styles = getSampleStyleSheet()
    story = [
        Paragraph('TECHBLITZ 2.0', styles['Title']),
        Paragraph('Candidate Scorecard', styles['Heading1']),
        Spacer(1, 12),
        Table([
            ['Candidate', candidate.name],
            ['Email', candidate.email or '-'],
            ['Test', candidate.test.name],
            ['Marks Obtained', f"{candidate.score:.2f} / {candidate.total_marks:.2f}"],
            ['Percentage', f"{candidate.percentage:.2f}%"],
            ['Status', candidate.status],
            ['Violations', str(len(candidate.violations))],
        ], colWidths=[140, 320], style=TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#4f46e5')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e1')),
            ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f8fafc')),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
        ])),
    ]
    document.build(story)
    buffer.seek(0)
    filename = f"TECHBLITZ_SCORECARD_{candidate.candidate_id[:12]}.pdf"
    return send_file(buffer, as_attachment=True, download_name=filename, mimetype='application/pdf')


@organizer_bp.route('/organizer/tests/<int:test_id>/builder')
@organizer_required
def test_builder(test_id):
    test = organization_test(test_id)
    if not test:
        return redirect(url_for('organizer.dashboard'))
    return render_template('test_builder.html', test=test)


@organizer_bp.route('/organizer/tests/<int:test_id>/results')
@organizer_required
def organizer_test_results(test_id):
    test = organization_test(test_id)
    if not test:
        return redirect(url_for('organizer.dashboard'))

    candidates = Candidate.query.filter_by(test_id=test.id).order_by(
        Candidate.submission_time.desc(), Candidate.id.desc()
    ).all()
    completed = [candidate for candidate in candidates if candidate.status in (
        'COMPLETED', 'AUTO_SUBMITTED', 'TERMINATED', 'FLAGGED'
    )]
    ranked = get_ranked_results(test_id=test.id)
    ranks = {item['id']: item['rank'] for item in ranked}
    question_count = len(test.questions)
    result_rows = []
    for candidate in candidates:
        answers = candidate.answers
        correct_count = sum(1 for answer in answers if answer.is_correct)
        incorrect_count = sum(
            1 for answer in answers
            if answer.selected_answer and not answer.is_correct
        )
        unanswered_count = max(0, question_count - correct_count - incorrect_count)
        result_rows.append({
            'candidate': candidate,
            'rank': ranks.get(candidate.id),
            'correct_count': correct_count,
            'incorrect_count': incorrect_count,
            'unanswered_count': unanswered_count,
            'is_complete': candidate.status in ('COMPLETED', 'AUTO_SUBMITTED', 'TERMINATED', 'FLAGGED')
        })

    average_percentage = (
        round(sum(candidate.percentage for candidate in completed) / len(completed), 2)
        if completed else 0
    )
    return render_template(
        'organizer_results.html',
        test=test,
        result_rows=result_rows,
        completed_count=len(completed),
        candidate_count=len(candidates),
        average_percentage=average_percentage,
        highest_percentage=max((candidate.percentage for candidate in completed), default=0),
        lowest_percentage=min((candidate.percentage for candidate in completed), default=0),
        violation_count=sum(len(candidate.violations) for candidate in candidates)
    )


@organizer_bp.route('/organizer/tests/<int:test_id>/results.xlsx')
@organizer_required
def organizer_test_results_excel(test_id):
    test = organization_test(test_id)
    if not test:
        return jsonify({'success': False, 'error': 'Test not found.'}), 404

    workbook = generate_results_excel(test_id=test.id)
    filename = f"TECHBLITZ_RESULTS_{secure_filename(test.test_id)}.xlsx"
    return send_file(
        workbook,
        as_attachment=True,
        download_name=filename,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )


@organizer_bp.route('/organizer/tests/<int:test_id>/results/<int:candidate_id>')
@organizer_required
def organizer_candidate_result(test_id, candidate_id):
    test = organization_test(test_id)
    candidate = db.session.get(Candidate, candidate_id)
    if not test or not candidate or candidate.test_id != test.id:
        return redirect(url_for('organizer.organizer_tests'))

    answers = {answer.question_id: answer for answer in candidate.answers}
    question_results = []
    for question in test.questions:
        answer = answers.get(question.id)
        question_results.append({
            'question': question,
            'selected_answer': answer.selected_answer if answer else None,
            'is_correct': answer.is_correct if answer else False,
            'marks_awarded': answer.marks_awarded if answer else 0
        })
    return render_template(
        'organizer_scorecard.html',
        test=test,
        candidate=candidate,
        question_results=question_results
    )


@organizer_bp.route('/organizer/question-bank')
@organizer_required
def question_bank_page():
    questions = Question.query.filter_by(organization_id=session['organization_id']).order_by(Question.updated_at.desc()).all()
    banks = QuestionBank.query.filter_by(organization_id=session['organization_id']).order_by(QuestionBank.updated_at.desc()).all()
    return render_template('question_bank.html', questions=questions, banks=banks)


@organizer_bp.route('/api/organizer/question-bank/save', methods=['POST'])
@organizer_required
def save_question_bank():
    data = request.get_json(silent=True) or {}
    question_ids = data.get('question_ids', [])
    bank_name = str(data.get('bank_name', 'Reusable Question Bank')).strip()
    if not isinstance(question_ids, list):
        return jsonify({'success': False, 'error': 'Invalid question selection.'}), 400

    bank = QuestionBank(
        organization_id=session['organization_id'],
        name=bank_name,
        subject=str(data.get('subject', 'General')).strip(),
        difficulty=str(data.get('difficulty', 'Medium')).strip()
    )
    db.session.add(bank)
    db.session.flush()
    saved = 0
    for question_id in question_ids:
        question = db.session.get(Question, int(question_id))
        if question and question.organization_id == session['organization_id']:
            question.question_bank_id = bank.id
            saved += 1
    db.session.commit()
    return jsonify({'success': True, 'bank': {'id': bank.id, 'name': bank.name}, 'saved': saved})
