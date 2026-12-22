from datetime import timezone

from flask import Blueprint, abort, g, jsonify, request
from sqlalchemy.exc import IntegrityError
from werkzeug.exceptions import BadRequest, UnsupportedMediaType

from ..auth.decorators import jwt_required
from ..extensions import db
from ..models import Subscription, User
from .validators import validate_subscription_data, validation_error_response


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
    errors = {}
    pagination = {}
    for field, default in (('page', 1), ('per_page', 10)):
        try:
            value = int(request.args.get(field, str(default)))
            if value <= 0 or (field == 'per_page' and value > 50):
                raise ValueError
            pagination[field] = value
        except (ValueError, TypeError):
            errors[field] = [
                'Must be an integer between 1 and 50.'
                if field == 'per_page'
                else 'Must be a positive integer.'
            ]

    if errors:
        return validation_error_response(errors)

    page = pagination['page']
    per_page = pagination['per_page']
    query = Subscription.query.filter_by(user_id=g.current_user_id)
    total = query.count()
    pages = (total + per_page - 1) // per_page
    offset = (page - 1) * per_page
    subscriptions = (
        query.order_by(Subscription.id).offset(offset).limit(per_page).all()
        if offset < total else []
    )

    return jsonify({
        'items': [serialize_subscription(row) for row in subscriptions],
        'page': page,
        'per_page': per_page,
        'total': total,
        'pages': pages,
    }), 200


@subscriptions_bp.get('/<int:subscription_id>')
@jwt_required
def get_subscription(subscription_id):
    subscription = db.session.get(Subscription, subscription_id)
    if subscription is None:
        abort(404, description='Subscription not found')

    if subscription.user_id != g.current_user_id:
        abort(403, description='You do not have access to this subscription')

    return jsonify(serialize_subscription(subscription)), 200


@subscriptions_bp.delete('/<int:subscription_id>')
@jwt_required
def delete_subscription(subscription_id):
    subscription = db.session.get(Subscription, subscription_id)
    if subscription is None:
        abort(404, description='Subscription not found')

    if subscription.user_id != g.current_user_id:
        abort(403, description='You do not have access to this subscription')

    db.session.delete(subscription)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise

    return '', 204


@subscriptions_bp.patch('/<int:subscription_id>')
@jwt_required
def update_subscription(subscription_id):
    subscription = db.session.get(Subscription, subscription_id)
    if subscription is None:
        abort(404, description='Subscription not found')

    if subscription.user_id != g.current_user_id:
        abort(403, description='You do not have access to this subscription')

    try:
        data = request.get_json()
    except (BadRequest, UnsupportedMediaType):
        data = None

    if not isinstance(data, dict):
        return validation_error_response({
            'body': ['Request body must be a valid JSON object.']
        })

    changes, errors = validate_subscription_data(data, partial=True)
    if errors:
        return validation_error_response(errors)

    for field, value in changes.items():
        setattr(subscription, field, value)

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise

    return jsonify(serialize_subscription(subscription)), 200


@subscriptions_bp.post('')
@jwt_required
def create_subscription():
    try:
        data = request.get_json()
    except (BadRequest, UnsupportedMediaType):
        data = None

    if not isinstance(data, dict):
        return validation_error_response({
            'body': ['Request body must be a valid JSON object.']
        })

    validated_data, errors = validate_subscription_data(data)
    if errors:
        return validation_error_response(errors)

    if db.session.get(User, g.current_user_id) is None:
        return jsonify({
            'code': 'UNAUTHORIZED',
            'message': 'A valid access token is required',
        }), 401

    subscription = Subscription(
        user_id=g.current_user_id, **validated_data
    )
    db.session.add(subscription)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise

    return jsonify(serialize_subscription(subscription)), 201
