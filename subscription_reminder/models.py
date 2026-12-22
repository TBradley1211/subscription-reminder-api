from datetime import datetime, timezone

from .extensions import db


class User(db.Model):
    subscriptions = db.relationship('Subscription', back_populates='user')

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(254), unique=True, nullable=False)
    password_hash = db.Column(db.String(512), nullable=False)
    role = db.Column(
        db.String(20), nullable=False, default='user', server_default='user'
    )
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )


class Subscription(db.Model):
    __tablename__ = 'subscription'
    __table_args__ = (
        db.CheckConstraint('amount >= 0', name='ck_subscription_amount_nonnegative'),
        db.CheckConstraint(
            'reminder_offset_days >= 0',
            name='ck_subscription_reminder_offset_nonnegative',
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    user = db.relationship('User', back_populates='subscriptions')
    service_name = db.Column(db.String(120), nullable=False)
    amount = db.Column(db.Numeric(10, 2), nullable=False)
    billing_date = db.Column(db.Date, nullable=False)
    billing_frequency = db.Column(db.String(20), nullable=False)
    reminder_enabled = db.Column(db.Boolean, nullable=False, default=True)
    reminder_offset_days = db.Column(db.Integer, nullable=False, default=3)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
