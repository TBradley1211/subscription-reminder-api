from datetime import date
from decimal import Decimal, InvalidOperation

from flask import jsonify


FIELD_ERRORS = {
    'service_name': 'Service name must be a string of 1 to 120 characters.',
    'amount': (
        'Amount must be between 0 and 99999999.99 '
        'with at most two decimal places.'
    ),
    'billing_date': 'Billing date must be a valid date in YYYY-MM-DD format.',
    'billing_frequency': 'Billing frequency must be weekly, monthly, or yearly.',
    'reminder_enabled': 'Reminder enabled must be a boolean.',
    'reminder_offset_days': (
        'Reminder offset must be an integer between 0 and 2147483647.'
    ),
}
DEFAULTS = {'reminder_enabled': True, 'reminder_offset_days': 3}


def validation_error_response(errors):
    return jsonify({
        'code': 'VALIDATION_ERROR',
        'message': 'Invalid request body',
        'errors': errors,
    }), 400


def validate_subscription_data(data, partial=False):
    """Validate a dict without mutating it; return parsed values or errors."""
    if partial and not data:
        return None, {'body': ['At least one field must be supplied.']}

    errors = {
        field: ['This field cannot be supplied.']
        for field in data if field not in FIELD_ERRORS
    }
    validated_data = {}

    for field, message in FIELD_ERRORS.items():
        if partial and field not in data:
            continue

        value = data.get(field, DEFAULTS.get(field))
        try:
            if field == 'service_name':
                if (
                    not isinstance(value, str)
                    or not 1 <= len(value.strip()) <= 120
                ):
                    raise ValueError
                value = value.strip()

            elif field == 'amount':
                if isinstance(value, bool) or not isinstance(
                    value, (str, int, float)
                ):
                    raise ValueError
                value = Decimal(str(value))
                if (
                    not value.is_finite()
                    or not Decimal('0') <= value <= Decimal('99999999.99')
                    or value != value.quantize(Decimal('0.01'))
                ):
                    raise ValueError

            elif field == 'billing_date':
                if not isinstance(value, str):
                    raise ValueError
                parsed_date = date.fromisoformat(value)
                if value != parsed_date.isoformat():
                    raise ValueError
                value = parsed_date

            elif field == 'billing_frequency':
                if (
                    not isinstance(value, str)
                    or value not in {'weekly', 'monthly', 'yearly'}
                ):
                    raise ValueError

            elif field == 'reminder_enabled':
                if not isinstance(value, bool):
                    raise ValueError

            elif field == 'reminder_offset_days':
                if type(value) is not int or not 0 <= value <= 2147483647:
                    raise ValueError

            validated_data[field] = value
        except (ValueError, InvalidOperation):
            errors[field] = [message]

    if errors:
        return None, errors
    return validated_data, None
