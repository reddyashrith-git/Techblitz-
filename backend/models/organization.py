from datetime import datetime
from models import db


class Organization(db.Model):
    __tablename__ = 'organizations'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(180), nullable=False)
    organization_type = db.Column(db.String(80), nullable=False, default='Individual')
    slug = db.Column(db.String(180), unique=True, nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    users = db.relationship('User', backref='organization', cascade='all, delete-orphan')
    tests = db.relationship('Test', backref='organization')

