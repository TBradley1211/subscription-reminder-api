from datetime import date, timezone
from decimal import Decimal, InvalidOperation

from flask import Blueprint, g, jsonify, request
from sqlalchemy.exc import IntegrityError
from werkzeug.exceptions import BadRequest, UnsupportedMediaType

from ..auth.decorators import jwt_required
from ..extensions import db
from ..models import Subscription, User


subscriptions_bp = Blueprint(
    'subscriptions', __name__, url_prefix='/subscriptions'
)


def serialize_subscription(subscription):
    def utc_iso(value):
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc).isoformat().replace('+00:00', 'Z')

    return {
        'id': subscription.id,
        'user_id': subscription.user_id,
        'service_name': subscription.service_name,
        'amount': format(subscription.amount, '.2f'),
        'billing_date': subscription.billing_date.isoformat(),
        'billing_frequency': subscription.billing_frequency,
        'reminder_enabled': subscription.reminder_enabled,
        'reminder_offset_days': subscription.reminder_offset_days,
        'created_at': utc_iso(subscription.created_at),
        'updated_at': utc_iso(subscription.updated_at),
    }


@subscriptions_bp.get('')
@jwt_required
def list_subscriptions():
    subscriptions = Subscription.query.filter_by(
        user_id=g.current_user_id
    ).order_by(Subscription.id).all()
    return jsonify([serialize_subscription(row) for row in subscriptions]), 200


@subscriptions_bp.get('/<int:subscription_id>')
@jwt_required
def get_subscription(subscription_id):
    subscription = db.session.get(Subscription, subscription_id)
    if subscription is None:
        return jsonify({
            'code': 'NOT_FOUND',
            'message': 'Subscription not found',
        }), 404

    return jsonify(serialize_subscription(subscription)), 200


@subscriptions_bp.post('')
@jwt_required
def create_subscription():
    try:
        data = request.get_json()
    except (BadRequest, UnsupportedMediaType):
        data = None

    if not isinstance(data, dict):
        return jsonify({
            'code': 'VALIDATION_ERROR',
            'message': 'Invalid request body',
            'errors': {'body': ['Request body must be a valid JSON object.']},
        }), 400

    allowed = {
        'service_name', 'amount', 'billing_date', 'billing_frequency',
        'reminder_enabled', 'reminder_offset_days',
    }
    errors = {
        field: ['This field cannot be supplied.']
        for field in data if field not in allowed
    }

    service_name = data.get('service_name')
    if not isinstance(service_name, str) or not 1 <= len(service_name.strip()) <= 120:
        errors['service_name'] = ['Service name must be a string of 1 to 120 characters.']
    else:
        service_name = service_name.strip()

    amount = data.get('amount')
    try:
        if isinstance(amount, bool) or not isinstance(amount, (str, int, float)):
            raise ValueError
        amount = Decimal(str(amount))
        if (
            not amount.is_finite()
            or not Decimal('0') <= amount <= Decimal('99999999.99')
            or amount != amount.quantize(Decimal('0.01'))
        ):
            raise ValueError
    except (InvalidOperation, ValueError):
        errors['amount'] = ['Amount must be between 0 and 99999999.99 with at most two decimal places.']

    billing_date = data.get('billing_date')
    try:
        if not isinstance(billing_date, str):
            raise ValueError
        parsed_date = date.fromisoformat(billing_date)
        if billing_date != parsed_date.isoformat():
            raise ValueError
        billing_date = parsed_date
    except ValueError:
        errors['billing_date'] = ['Billing date must be a valid date in YYYY-MM-DD format.']

    frequency = data.get('billing_frequency')
    if not isinstance(frequency, str) or frequency not in {'weekly', 'monthly', 'yearly'}:
        errors['billing_frequency'] = ['Billing frequency must be weekly, monthly, or yearly.']

    reminder_enabled = data.get('reminder_enabled', True)
    if not isinstance(reminder_enabled, bool):
        errors['reminder_enabled'] = ['Reminder enabled must be a boolean.']

    offset = data.get('reminder_offset_days', 3)
    if type(offset) is not int or not 0 <= offset <= 2147483647:
        errors['reminder_offset_days'] = ['Reminder offset must be an integer between 0 and 2147483647.']

    if errors:
        return jsonify({
            'code': 'VALIDATION_ERROR',
            'message': 'Invalid request body',
            'errors': errors,
        }), 400

    if db.session.get(User, g.current_user_id) is None:
        return jsonify({
            'code': 'UNAUTHORIZED',
            'message': 'A valid access token is required',
        }), 401

    subscription = Subscription(
        user_id=g.current_user_id,
        service_name=service_name,
        amount=amount,
        billing_date=billing_date,
        billing_frequency=frequency,
        reminder_enabled=reminder_enabled,
        reminder_offset_days=offset,
    )
    db.session.add(subscription)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise

    return jsonify(serialize_subscription(subscription)), 201
