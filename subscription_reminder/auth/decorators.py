from functools import wraps

import jwt
from flask import current_app, g, jsonify, request


def jwt_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        unauthorized = {
            'code': 'UNAUTHORIZED',
            'message': 'A valid access token is required',
        }
        parts = request.headers.get('Authorization', '').split()
        if len(parts) != 2 or parts[0].lower() != 'bearer':
            return jsonify(unauthorized), 401

        secret = current_app.config['JWT_SECRET_KEY']
        if not secret:
            raise RuntimeError('JWT_SECRET_KEY must be configured')

        try:
            payload = jwt.decode(
                parts[1],
                secret,
                algorithms=['HS256'],
                options={'require': ['sub', 'exp']},
            )
            user_id = int(payload['sub'])
            if not 1 <= user_id <= 2**63 - 1:
                return jsonify(unauthorized), 401
        except jwt.ExpiredSignatureError:
            return jsonify({
                'code': 'TOKEN_EXPIRED',
                'message': 'Access token has expired',
            }), 401
        except (jwt.InvalidTokenError, ValueError, TypeError, OverflowError):
            return jsonify(unauthorized), 401

        g.current_user_id = user_id
        return view(*args, **kwargs)

    return wrapped
