"""Grounded customer details captured from speech; no database writes before confirmation."""
import re
from spoken_numbers import normalize_numbers, normalize_hindi_numbers

MEASUREMENTS = {
    'bust': r'bust|chest|chhati|chati|seena|sina|छाती|सीना|बस्ट',
    'waist': r'waist|kamar|कमर',
    'hips': r'hips?|hip|seat|हिप्स|कूल्हे',
    'length': r'length|lambai|lambaai|लंबाई|लम्बाई',
    'shoulder': r'shoulders?|kandha|कंधा|कंधे',
    'sleeves': r'sleeves?|aasteen|astin|baaju|baju|आस्तीन|बाजू',
    'neck_front': r'front neck|aage ka gala|आगे का गला',
    'neck_back': r'back neck|peeche ka gala|पीछे का गला',
    'armhole': r'armhole|mori|आर्महोल|मोरी',
    'inseam': r'inseam|इनसीम',
}
DETAIL_START = r'(?<!\w)(?:' + '|'.join(MEASUREMENTS.values()) + r'|address|pata|पता|पते|phone|mobile|number(?=\s*\d{10})|फ़ोन|फोन|मोबाइल|नंबर(?=\s*\d{10}))(?!\w)'
PHONE_PATTERN = r'(?:phone|mobile|फ़ोन|फोन|मोबाइल|number|नंबर)\s*(?:number|नंबर)?\s*(?:(?:is|hai|है)(?!\w)|:)?\s*((?:\+?91[ -]?)?(?:\d[ -]?){9}\d)(?!\d)'


def capture_details(text):
    text = normalize_numbers(normalize_hindi_numbers(text))
    details, measurements = {}, {}
    for field, aliases in MEASUREMENTS.items():
        match = re.search(r'(?<!\w)(?:' + aliases + r')(?!\w)\s*(?:(?:is|hai|ka|ki|size|measurement|naap|nap|है|का|की|नाप|साइज|:|=)\s*){0,3}(\d+(?:\.\d+)?)(?:\s*(inch(?:es)?|in|इंच|cm|centimeters?|सेंटीमीटर))?', text, re.I)
        if match:
            value = float(match[1])
            if match[2] and match[2].lower() in ('cm', 'centimeter', 'centimeters', 'सेंटीमीटर'):
                value = round(value / 2.54, 2)
            if 0 < value <= 200:
                measurements[field] = value
    if measurements:
        details['measurements'] = measurements
    phone = re.search(PHONE_PATTERN, text, re.I)
    if phone:
        digits = re.sub(r'[^\d+]', '', phone[1])
        if 10 <= len(digits.lstrip('+')) <= 12:
            details['customer_phone'] = digits
    address = re.search(r'(?<!\w)(?:address|pata|पता|पते)(?!\w)\s*(?:is|hai|है|:)?\s*(.+)', text, re.I)
    if address:
        # Address may include commas: keep them until the next actual field marker.
        tail = re.split(DETAIL_START + r'|\s+(?:delivery|deliver|advance|price|total|rate|kul|कीमत|डिलीवरी)\b', address[1], maxsplit=1, flags=re.I)[0]
        value = re.sub(r'\s+(?:aur|and|और)\s*$', '', tail).strip(' ,;.')
        if value:
            details['customer_address'] = value[:255]
    return details


def merge_details(old, new):
    return {**old, **new, 'measurements': {**old.get('measurements', {}), **new.get('measurements', {})}}


def without_details(text):
    """Do not mistake a waist, house number or telephone number for a price/name."""
    text = normalize_numbers(normalize_hindi_numbers(text))
    text = re.sub(r'(?:address|pata|पता|पते)\s*(?:is|hai|है|:)?\s*.*?(?=' + DETAIL_START + r'|\b(?:delivery|deliver|advance|price|total|rate|kul)\b|$)', ' ', text, flags=re.I)
    text = re.sub(PHONE_PATTERN, ' ', text, flags=re.I)
    for aliases in MEASUREMENTS.values():
        text = re.sub(r'(?<!\w)(?:' + aliases + r')(?!\w)\s*(?:(?:is|hai|ka|ki|size|measurement|naap|nap|है|का|की|नाप|साइज|:|=)\s*){0,3}\d+(?:\.\d+)?\s*(?:inch(?:es)?|इंच|cm|centimeters?|सेंटीमीटर)?', ' ', text, flags=re.I)
    return text


def spoken_name(text, bare=False):
    """An explicit name marker or a short name answer, never an arbitrary sentence."""
    match = re.search(r'(?<!\w)(?:customer(?:\s+name)?|grahak|naam|name|ग्राहक|नाम)(?!\w)\s*(?:(?:ka|ki|is|hai|है|का|की)(?!\w)|:)?\s*([\w]+(?:\s+[\w]+)?)', text, re.I)
    if match:
        value = re.split(r'\s+(?:ka|ki|ke|hai|is|है|का|की)\b', match[1], flags=re.I)[0]
        if value.split()[0].lower() not in ('add', 'save', 'jodo', 'banao', 'update', 'new', 'naya', 'named'):
            return value.strip()
    if bare and re.fullmatch(r'[^\W\d_]+(?:\s+[^\W\d_]+){0,2}', text.strip(), re.UNICODE):
        forbidden = {'hazar', 'hazaar', 'thousand', 'rupaye', 'rupees', 'bhat', 'baat', 'hui', 'hai', 'haan', 'nahi', 'order', 'naya', 'banao', 'blouse', 'suit', 'kurti', 'save', 'price', 'total', 'delivery', 'thik', 'theek'}
        if not any(word.lower() in forbidden for word in text.split()):
            return text.strip()
    return None


def save_customer_details(db, customer, payload):
    from models import CustomerMeasurement
    for key, field in [
        ('customer_address', 'address'),
        ('address', 'address'),
        ('customer_phone', 'phone'),
        ('phone_number', 'phone'),
        ('phone', 'phone'),
        ('notes', 'notes'),
    ]:
        if payload.get(key):
            setattr(customer, field, payload[key])
    measurements = payload.get('spoken_measurements') or {}
    if measurements:
        record = customer.measurements
        if record is None:
            record = CustomerMeasurement(customer_id=customer.id)
            db.add(record)
            customer.measurements = record
        for field, value in measurements.items():
            if field in MEASUREMENTS and isinstance(value, (int, float)) and 0 < value <= 200:
                setattr(record, field, value)
