import re
from datetime import datetime, timedelta, timezone

import jwt
from flask import Blueprint, current_app, g, jsonify, request
from sqlalchemy.exc import IntegrityError
from werkzeug.exceptions import BadRequest, UnsupportedMediaType
from werkzeug.security import check_password_hash, generate_password_hash

from ..extensions import db
from ..models import User
from .decorators import jwt_required


auth_bp = Blueprint('auth', __name__, url_prefix='/auth')


@auth_bp.post('/register')
def register():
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

    errors = {}
    email = data.get('email')
    password = data.get('password')

    if not isinstance(email, str):
        errors['email'] = ['Email is required and must be a string.']
    else:
        email = email.strip().lower()
        email_errors = []
        if len(email) > 254:
            email_errors.append('Email must be no longer than 254 characters.')
        if not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', email):
            email_errors.append('A valid email address is required.')
        if email_errors:
            errors['email'] = email_errors

    if not isinstance(password, str):
        errors['password'] = ['Password is required and must be a string.']
    else:
        password_errors = []
        if not 12 <= len(password) <= 128:
            password_errors.append('Password must be between 12 and 128 characters.')
        if not password.strip():
            password_errors.append('Password cannot consist entirely of whitespace.')
        if password_errors:
            errors['password'] = password_errors

    if errors:
        return jsonify({
            'code': 'VALIDATION_ERROR',
            'message': 'Invalid request body',
            'errors': errors,
        }), 400

    duplicate_error = {
        'code': 'EMAIL_ALREADY_EXISTS',
        'message': 'An account with this email already exists',
        'errors': {'email': ['This email is already registered.']},
    }
    if User.query.filter_by(email=email).first() is not None:
        return jsonify(duplicate_error), 409

    user = User(
        email=email,
        password_hash=generate_password_hash(password, method='pbkdf2:sha256'),
    )
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        if User.query.filter_by(email=email).first() is not None:
            return jsonify(duplicate_error), 409
        raise

    created_at = user.created_at
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)

    return jsonify({
        'id': user.id,
        'email': user.email,
        'created_at': created_at.astimezone(timezone.utc).isoformat().replace('+00:00', 'Z'),
    }), 201


@auth_bp.post('/login')
def login():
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

    errors = {}
    email = data.get('email')
    password = data.get('password')

    if not isinstance(email, str) or not email.strip():
        errors['email'] = ['Email is required and must be a nonempty string.']
    if not isinstance(password, str) or not password:
        errors['password'] = ['Password is required and must be a nonempty string.']

    if errors:
        return jsonify({
            'code': 'VALIDATION_ERROR',
            'message': 'Invalid request body',
            'errors': errors,
        }), 400

    email = email.strip().lower()
    user = User.query.filter_by(email=email).first()

    if user is None or not check_password_hash(user.password_hash, password):
        return jsonify({
            'code': 'INVALID_CREDENTIALS',
            'message': 'Invalid email or password',
        }), 401

    secret = current_app.config['JWT_SECRET_KEY']
    if not secret:
        raise RuntimeError('JWT_SECRET_KEY must be configured')

    lifetime = current_app.config['JWT_ACCESS_TOKEN_EXPIRES_MINUTES']
    payload = {
        'sub': str(user.id),
        'role': 'user',
        'exp': datetime.now(timezone.utc) + timedelta(minutes=lifetime),
    }
    token = jwt.encode(payload, secret, algorithm='HS256')

    return jsonify({'access_token': token}), 200


@auth_bp.get('/me')
@jwt_required
def me():
    user = db.session.get(User, g.current_user_id)
    if user is None:
        return jsonify({
            'code': 'UNAUTHORIZED',
            'message': 'A valid access token is required',
        }), 401

    created_at = user.created_at
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)

    return jsonify({
        'id': user.id,
        'email': user.email,
        'created_at': created_at.astimezone(timezone.utc).isoformat().replace('+00:00', 'Z'),
    }), 200


@auth_bp.get('/admin/ping')
@jwt_required  # token check
def admin_ping():
    user = db.session.get(User, g.current_user_id)
    if user is None:
        return jsonify({
            'code': 'UNAUTHORIZED',
            'message': 'A valid access token is required',
        }), 401

    if user.role != 'admin':  # role check
        return jsonify({
            'code': 'FORBIDDEN',
            'message': 'Admin access is required',
        }), 403

    return jsonify({'message': 'Admin access confirmed'}), 200


@auth_bp.patch('/me')
@jwt_required
def update_me():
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

    errors = {
        field: ['This field cannot be updated.']
        for field in data if field != 'email'
    }
    email = data.get('email')
    if not isinstance(email, str):
        errors['email'] = ['Email is required and must be a string.']
    else:
        email = email.strip().lower()
        email_errors = []
        if len(email) > 254:
            email_errors.append('Email must be no longer than 254 characters.')
        if not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', email):
            email_errors.append('A valid email address is required.')
        if email_errors:
            errors['email'] = email_errors

    if errors:
        return jsonify({
            'code': 'VALIDATION_ERROR',
            'message': 'Invalid request body',
            'errors': errors,
        }), 400

    user = db.session.get(User, g.current_user_id)
    if user is None:
        return jsonify({
            'code': 'UNAUTHORIZED',
            'message': 'A valid access token is required',
        }), 401

    duplicate_error = {
        'code': 'EMAIL_ALREADY_EXISTS',
        'message': 'An account with this email already exists',
        'errors': {'email': ['This email is already registered.']},
    }
    other_user = User.query.filter(
        User.email == email, User.id != user.id
    ).first()
    if other_user is not None:
        return jsonify(duplicate_error), 409

    user.email = email
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        other_user = User.query.filter(
            User.email == email, User.id != user.id
        ).first()
        if other_user is not None:
            return jsonify(duplicate_error), 409
        raise

    created_at = user.created_at
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)

    return jsonify({
        'id': user.id,
        'email': user.email,
        'created_at': created_at.astimezone(timezone.utc).isoformat().replace('+00:00', 'Z'),
    }), 200
