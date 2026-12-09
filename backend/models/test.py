from datetime import datetime
from models import db

class Test(db.Model):
    __tablename__ = 'tests'

    id = db.Column(db.Integer, primary_key=True)
    test_id = db.Column(db.String(64), unique=True, nullable=False, index=True)
    name = db.Column(db.String(128), nullable=False)
    description = db.Column(db.Text, default='')
    duration_minutes = db.Column(db.Integer, default=20, nullable=False)
    total_marks = db.Column(db.Float, default=0.0)
    randomize_questions = db.Column(db.Boolean, default=False)
    randomize_options = db.Column(db.Boolean, default=False)
    max_violations = db.Column(db.Integer, default=3)
    auto_block = db.Column(db.Boolean, default=True)
    auto_terminate = db.Column(db.Boolean, default=False)
    active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    organization_id = db.Column(db.Integer, db.ForeignKey('organizations.id', ondelete='CASCADE'), nullable=True, index=True)
    category = db.Column(db.String(100), default='General')
    instructions = db.Column(db.Text, default='')
    visibility = db.Column(db.String(30), default='PUBLIC')
    status = db.Column(db.String(30), default='ACTIVE')
    access_code = db.Column(db.String(32), nullable=True)
    access_link = db.Column(db.String(64), unique=True, nullable=True, index=True)
    start_at = db.Column(db.DateTime, nullable=True)
    end_at = db.Column(db.DateTime, nullable=True)
    max_attempts = db.Column(db.Integer, default=1)
    passing_percentage = db.Column(db.Float, default=40.0)
    negative_marking = db.Column(db.Boolean, default=False)
    negative_marks = db.Column(db.Float, default=0.0)
    marks_per_question = db.Column(db.Float, default=1.0)
    total_questions = db.Column(db.Integer, nullable=True)
    automatic_submission = db.Column(db.Boolean, default=True)
    fullscreen_required = db.Column(db.Boolean, default=True)
    tab_switch_detection = db.Column(db.Boolean, default=True)
    copy_paste_restricted = db.Column(db.Boolean, default=True)
    results_visible = db.Column(db.Boolean, default=False)

    # Relationships
    questions = db.relationship('Question', backref='test', cascade='all, delete-orphan', order_by='Question.order_index')
    candidates = db.relationship('Candidate', backref='test', cascade='all, delete-orphan')

    def recalculate_total_marks(self):
        self.total_marks = sum(q.marks for q in self.questions)

    def to_dict(self):
        return {
            'id': self.id,
            'test_id': self.test_id,
            'name': self.name,
            'description': self.description,
            'duration_minutes': self.duration_minutes,
            'total_marks': self.total_marks,
            'randomize_questions': self.randomize_questions,
            'randomize_options': self.randomize_options,
            'max_violations': self.max_violations,
            'auto_block': self.auto_block,
            'auto_terminate': self.auto_terminate,
            'active': self.active,
            'question_count': len(self.questions) if self.questions else 0,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'organization_id': self.organization_id,
            'category': self.category,
            'instructions': self.instructions,
            'visibility': self.visibility,
            'status': self.status,
            'access_code': self.access_code,
            'access_link': self.access_link,
            'start_at': self.start_at.isoformat() if self.start_at else None,
            'end_at': self.end_at.isoformat() if self.end_at else None,
            'max_attempts': self.max_attempts,
            'passing_percentage': self.passing_percentage,
            'negative_marking': self.negative_marking,
            'negative_marks': self.negative_marks,
            'marks_per_question': self.marks_per_question,
            'total_questions': self.total_questions,
            'automatic_submission': self.automatic_submission,
            'fullscreen_required': self.fullscreen_required,
            'tab_switch_detection': self.tab_switch_detection,
            'copy_paste_restricted': self.copy_paste_restricted,
            'results_visible': self.results_visible
        }
