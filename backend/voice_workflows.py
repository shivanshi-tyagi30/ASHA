"""Guided, confirmed business actions. Every write is performed by deterministic code."""
import datetime as dt
import json
import re
from typing import Optional
from sqlalchemy.orm import Session
from models import Order, Payment, Reminder, ConversationSession, PersonalisedVocabulary, BusinessProfile, Customer
from voice_details import without_details, spoken_name, save_customer_details
from schemas import VoiceTurnResponse, rupees_to_paise, paise_to_rupees
from conversational_engine import ConversationalEngine, normalize_multilingual_transcript, extract_money_amounts, resolve_relative_date
from analytics_engine import get_current_kolkata_time, calculate_pricing_recommendation, get_daily_briefing, check_workload_capacity, simulate_what_if_pricing


def now():
    return get_current_kolkata_time().replace(tzinfo=None)


def day_from(text: str) -> Optional[dt.date]:
    text = normalize_multilingual_transcript(text).lower()
    iso = re.search(r'\b(\d{4}-\d{2}-\d{2})\b', text)
    if iso:
        try:
            return dt.date.fromisoformat(iso[1])
        except ValueError:
            return None
    indian = re.search(r'\b(\d{1,2})/(\d{1,2})/(\d{4})\b', text)
    if indian:
        try:
            return dt.date(int(indian[3]), int(indian[2]), int(indian[1]))
        except ValueError:
            return None
    if re.search(r'\b(today|tomorrow|aaj|kal|parso|monday|tuesday|wednesday|thursday|friday|saturday|sunday|somwar|mangalwar|budhwar|guruwar|shukrawar|shaniwar|raviwar|itwar)\b', text):
        return resolve_relative_date(text).date()
    return None


def clock_from(text: str) -> Optional[dt.time]:
    text = normalize_multilingual_transcript(text).lower()
    patterns = [
        r'\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b',
        r'\b(?:subah|morning|shaam|sham|evening|raat|night|dopahar|afternoon)\s*(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\b',
        r'\b(\d{1,2}):(\d{2})\s*(am|pm)?\b',
        r'\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\s*baje\b',
        r'\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\b',
    ]
    match = next((m for pattern in patterns if (m := re.search(pattern, text))), None)
    if not match:
        return None
    hour, minute = int(match[1]), int(match[2] or 0)
    period = match[3]
    if any(word in text for word in ('shaam', 'sham', 'evening', 'raat', 'night', 'dopahar', 'afternoon')):
        period = 'pm'
    if any(word in text for word in ('subah', 'morning', 'savere')):
        period = 'am'
    if period:
        if not 1 <= hour <= 12:
            return None
        hour = hour % 12 + (12 if period == 'pm' else 0)
    elif not match[2] and (hour < 13 or (not text.strip().isdigit() and 'baje' not in match[0])):
        # "9" does not tell us morning versus evening. Ask instead of guessing.
        return None
    try:
        return dt.time(hour, minute)
    except ValueError:
        return None


class VoiceWorkflows:
    def __init__(self, db: Session):
        self.db = db
        self.engine = ConversationalEngine(db)

    def response(self, session, intent, text, state='ready', payload=None, choices=None):
        return VoiceTurnResponse(session_id=session.id, detected_intent=intent, display_text=text,
            speech_text=text, state=state, structured_preview=payload,
            clarification_options=choices)

    def ask(self, session, intent, payload, question, choices=None):
        payload.pop('choice_options', None)
        if choices:
            payload['choice_options'] = choices
        session.pending_intent = intent
        session.confirmation_status = 'awaiting_clarification'
        session.extracted_fields_json = json.dumps(payload)
        self.db.commit()
        return self.response(session, payload.get('prompt', 'guided_question'), question,
            'awaiting_clarification', choices=choices)

    def draft(self, session, intent, payload):
        session.pending_intent = intent
        session.confirmation_status = 'awaiting_confirmation'
        session.extracted_fields_json = json.dumps(payload)
        self.db.commit()
        return self.response(session, intent, 'Please check these details. Shall I save?', 'awaiting_confirmation', payload)

    def process(self, session, text) -> Optional[VoiceTurnResponse]:
        normalized = re.sub(r'[,.!?]+', ' ', normalize_multilingual_transcript(text).lower()).strip()
        normalized = re.sub(r'\s+', ' ', normalized)
        # A spoken number/ordinal can select the same choice shown on screen.
        if session.confirmation_status == 'awaiting_clarification':
            data = json.loads(session.extracted_fields_json or '{}')
            options = data.get('choice_options') or data.get('candidate_names') or list(data.get('orders', {}))
            ordinals = {'pehla': 1, 'pehli': 1, 'first': 1, 'dusra': 2, 'dusri': 2, 'second': 2, 'teesra': 3, 'third': 3}
            number = int(normalized) if normalized.isdigit() else ordinals.get(normalized)
            if options and number is not None:
                if 1 <= number <= len(options):
                    text = options[number - 1]
                    normalized = text.lower()
                else:
                    return self.response(session, 'disambiguate_order', 'Please choose one of the listed numbers.', 'awaiting_clarification', choices=options)
            if session.pending_intent == 'learn_vocabulary':
                if len(text.strip()) < 3:
                    return self.response(session, 'clarify_vocabulary', 'Please describe the design.', 'awaiting_clarification')
                data['description'] = text.strip()
                # Existing confirmation executor handles vocabulary writes.
                return self.draft(session, 'learn_vocabulary', data)
            if session.pending_intent and session.pending_intent.startswith('wf_'):
                return self.follow_up(session, text, data)
            if text != normalized and number is not None:
                return self.engine.process_turn(text, session.id)

        if session.confirmation_status == 'awaiting_confirmation':
            if session.pending_intent and session.pending_intent.startswith('wf_'):
                if re.fullmatch(r'(haan|ha|yes|ok|theek hai|thik hai|save|save kar do|haan save kar do|yes save|yes save it)[.! ]*', normalized):
                    return self.confirm(session)
                if re.fullmatch(r'(no|nahi|nahin|mat save karo|cancel|cancel draft)[.! ]*', normalized):
                    return self.cancel_draft(session)
                data = json.loads(session.extracted_fields_json or '{}')
                if session.pending_intent == 'wf_profile':
                    return self.prepare_profile(session, text, data)
                if session.pending_intent == 'wf_cancel_order' and extract_money_amounts(text):
                    return self.follow_up(session, text, data)
                if session.pending_intent in ('wf_reminder', 'wf_reschedule'):
                    return self.prepare_date_action(session, text, data)
                return self.response(session, session.pending_intent, 'Say yes to save, or no to leave it.', 'awaiting_confirmation', data)
            # Bare "no" is a safe cancellation; a numeric correction still goes to the engine.
            if re.fullmatch(r'(no|nahi|nahin)[.! ]*', normalized):
                return self.cancel_draft(session)
            return None

        if session.confirmation_status == 'awaiting_clarification':
            return None
        if re.search(r'\b(capacity|overbooking|ho jayega|ho payega|kar lungi|time milega|can i finish|can i take|can we finish|can i complete)\b', normalized):
            data = {}
            match = re.search(r'(\d+)\s*(?:suits?|blouses?|kurtis?|pieces?)', normalized)
            if match:
                data['quantity'] = int(match[1])
            singular = re.sub(r'\b(suits|blouses|kurtis)\b', lambda m: m[1][:-1], normalized)
            garment, _ = self.engine._extract_garment_and_specs(singular, None)
            if garment != 'Tailoring Work':
                data['garment'] = garment
            day = day_from(normalized)
            if day:
                data['day'] = day.isoformat()
            return self.capacity_question(session, data)
        if re.search(r'\b(roz|daily|per day).*(?:ghante|hours)|\b(hafte|per week).*(?:din|days)|\b(har ghante|per hour|hourly).*(?:kamana|earn|rate|rupaye|target)', normalized):
            field = 'working_days_per_week' if re.search(r'hafte|per week', normalized) else 'daily_availability_hours' if re.search(r'roz|daily|per day', normalized) else 'desired_hourly_earnings_rupees'
            data = {'field': field, 'prompt': 'ask_working_hours' if field == 'daily_availability_hours' else 'ask_working_days' if field == 'working_days_per_week' else 'ask_rate'}
            return self.prepare_profile(session, normalized, data)
        if re.search(r'\b(rate|price|daam)\b', normalized) and re.search(r'badha|agar|raise|increase|change|kar doon', normalized):
            data = {}
            garment, _ = self.engine._extract_garment_and_specs(normalized, None)
            if garment != 'Tailoring Work':
                data['garment'] = garment
            elif session.order_id and self.db.get(Order, session.order_id):
                data['garment'] = self.db.get(Order, session.order_id).garment_type
            relation = re.search(r'₹?\s*(\d+(?:\.\d+)?)\s*(?:rupaye\s*)?(?:se|to|->)\s*₹?\s*(\d+(?:\.\d+)?)', normalized)
            if relation:
                data.update(current_price=float(relation[1]), new_price=float(relation[2]))
            return self.whatif_question(session, data)
        if re.search(r'\b(show|what|dikhao|batao|kaun).*(reminder|yaad)|\b(reminders|yaadein)\b', normalized):
            reminders = self.db.query(Reminder).filter(Reminder.status == 'pending').order_by(Reminder.due_date).limit(10).all()
            return self.response(session, 'retrieve_reminders', '', payload={'kind': 'reminders',
                'items': [f'{r.title}: {r.due_date.strftime("%d/%m %I:%M %p")}' for r in reminders]})
        if re.search(r'\b(aaj ka hisaab|aaj kya karna|daily briefing|today.s plan|plan my day)\b', normalized):
            briefing = get_daily_briefing(self.db)
            return self.response(session, 'daily_briefing', '', payload={'kind': 'briefing',
                'deliveries': briefing.urgent_deliveries_count, 'overdue': briefing.overdue_deliveries_count,
                'dues': briefing.pending_payments_total_rupees})
        if re.search(r'\b(baaki|baki|dues|owes)\b', normalized):
            customer, _, candidates = self.engine._extract_customer(normalize_multilingual_transcript(text))
            if not customer and len(candidates) > 1:
                contextual = next((c for c in candidates if c.id == session.customer_id), None)
                if contextual:
                    return self.engine.process_turn(f'{contextual.name} ke kitne paise baaki', session.id)
                return self.ask(session, 'wf_customer_dues', {'candidate_names': [c.name for c in candidates],
                    'prompt': 'choose_order'}, 'Which customer?', [c.name for c in candidates])

        if (re.search(r'\b(customer|grahak)\b', normalized) and re.search(r'\b(add|save|naya|new|jodo|update|badal|naam)\b', normalized)
                and not re.search(r'\b(order|suit|blouse|kurti|banana|delivery)\b', normalized)):
            return self.customer_draft(session, text, {})
        if re.search(r'\b(remind|reminder|yaad|yaad dilana)\b', normalized):
            return self.prepare_date_action(session, text, {'action': 'reminder', 'message': text})
        if re.search(r'\b(reschedule|postpone|move.*delivery|delivery.*move|delivery.*badal|delivery.*shift|delivery.*change|date.*badal)\b', normalized):
            return self.select_order(session, text, 'reschedule')
        if re.search(r'\b(cancel.*order|order.*cancel|suit.*cancel|order.*radd|kaam.*radd)\b', normalized):
            return self.select_order(session, text, 'cancel_order')
        if re.fullmatch(r'(naya order|naya kaam|new order|add order|order banana hai)[.! ]*', normalized):
            return self.ask(session, 'wf_order', {'step': 'customer', 'prompt': 'ask_customer'}, 'Who is the order for?')
        if re.search(r'\b(kitna loon|kitne loon|price recommend|what.*charge|pricing|kitna charge)\b', normalized):
            return self.start_pricing(session, normalized)
        return None

    def cancel_draft(self, session):
        session.pending_intent = None
        session.confirmation_status = 'cancelled'
        session.extracted_fields_json = '{}'
        self.db.commit()
        return self.response(session, 'cancel', 'Not saved. Your business records are unchanged.')

    def select_order(self, session, text, action):
        customer, new_name, candidates = self.engine._extract_customer(normalize_multilingual_transcript(text))
        query = self.db.query(Order).filter(Order.status.in_(['pending', 'in_progress', 'completed']))
        if customer:
            query = query.filter(Order.customer_id == customer.id)
        elif candidates:
            query = query.filter(Order.customer_id.in_([c.id for c in candidates]))
        elif session.order_id and not new_name:
            query = query.filter(Order.id == session.order_id)
        else:
            # Listing open orders is safer than selecting an unrelated latest order.
            query = query.order_by(Order.delivery_date.asc())
        orders = query.all()
        if not orders:
            return self.response(session, 'order_not_found', 'No open order found. Please tell me the customer and order.')
        contextual = next((o for o in orders if o.id == session.order_id), None)
        selected = contextual or (orders[0] if len(orders) == 1 else None)
        data = {'action': action, 'message': text}
        if not selected:
            data['orders'] = {f'{o.customer.name} — {o.order_number}': o.id for o in orders}
            data['prompt'] = 'choose_order'
            return self.ask(session, 'wf_choose_order', data, 'Which order?', list(data['orders']))
        return self.with_order(session, selected, data)

    def with_order(self, session, order, data):
        data.pop('orders', None)
        data.pop('choice_options', None)
        data.update(order_id=order.id, order_number=order.order_number, customer_name=order.customer.name)
        session.order_id = order.id
        if data['action'] == 'cancel_order':
            received = sum(p.amount_paise for p in order.payments)
            data['received_rupees'] = paise_to_rupees(received)
            if received:
                data.update(prompt='ask_refund', step='refund')
                return self.ask(session, 'wf_cancel_order', data, 'How much have you actually returned? Say 0 if nothing has been returned.')
            data['refund_amount_rupees'] = 0
            return self.draft(session, 'wf_cancel_order', data)
        return self.prepare_date_action(session, data['message'], data)

    def prepare_date_action(self, session, text, data):
        date = day_from(text)
        clock = clock_from(text)
        if date:
            data['day'] = date.isoformat()
        if clock:
            data['clock'] = clock.isoformat()
        action = data['action']
        if not data.get('day'):
            data['prompt'] = 'ask_day'
            return self.ask(session, 'wf_' + action, data, 'Which day? For example, tomorrow or Friday.')
        if action == 'reminder' and not data.get('clock'):
            data['prompt'] = 'ask_time'
            return self.ask(session, 'wf_reminder', data, 'What time? Say morning or evening, for example 9 AM.')
        date_time = dt.datetime.combine(dt.date.fromisoformat(data['day']), dt.time.fromisoformat(data.get('clock', '18:00:00')))
        if date_time <= now():
            data.pop('day', None)
            data.pop('clock', None)
            data['prompt'] = 'ask_future_day'
            return self.ask(session, 'wf_' + action, data, 'That time has passed. Which future day should I use?')
        data['due_date'] = date_time.isoformat()
        return self.draft(session, 'wf_' + action, data)

    def follow_up(self, session, text, data):
        intent = session.pending_intent
        if intent == 'wf_whatif':
            field = data['step']
            if field == 'garment':
                data[field] = text[:100]
            else:
                values = extract_money_amounts(text)
                if len(values) != 1 or field == 'current_price' and values[0] <= 0:
                    return self.response(session, 'ask_' + field, 'Please give one positive price.', 'awaiting_clarification')
                data[field] = values[0]
            return self.whatif_question(session, data)
        if intent == 'wf_capacity':
            field = data['step']
            if field == 'quantity':
                if not text.strip().isdigit() or not 1 <= int(text.strip()) <= 10000:
                    return self.response(session, 'ask_quantity', 'How many garments?', 'awaiting_clarification')
                data[field] = int(text.strip())
            elif field == 'garment':
                data[field] = text[:100]
            else:
                day = day_from(text)
                if not day:
                    return self.response(session, 'ask_day', 'Which delivery day?', 'awaiting_clarification')
                data['day'] = day.isoformat()
            return self.capacity_question(session, data)
        if intent == 'wf_profile':
            return self.prepare_profile(session, text, data)
        if intent == 'wf_customer_dues':
            if text not in data['candidate_names']:
                return self.response(session, 'disambiguate_customer', 'Which customer?', 'awaiting_clarification', choices=data['candidate_names'])
            session.pending_intent = None
            session.confirmation_status = 'idle'
            self.db.commit()
            return self.engine.process_turn(f'{text} ke kitne paise baaki', session.id)
        if intent == 'wf_choose_order':
            matches = [oid for label, oid in data['orders'].items() if text.lower() in label.lower()]
            if len(matches) != 1:
                return self.response(session, 'choose_order', 'Please choose one order or say its number.', 'awaiting_clarification', choices=list(data['orders']))
            order = self.db.get(Order, matches[0])
            if not order:
                return self.response(session, 'order_not_found', 'That order no longer exists.')
            return self.with_order(session, order, data)
        if intent in ('wf_reminder', 'wf_reschedule'):
            return self.prepare_date_action(session, text, data)
        if intent == 'wf_cancel_order':
            amounts = extract_money_amounts(text)
            if not amounts or amounts[0] > data['received_rupees']:
                return self.response(session, 'ask_refund', 'Please say the amount actually returned, up to the amount received.', 'awaiting_clarification')
            data['refund_amount_rupees'] = amounts[0]
            return self.draft(session, intent, data)
        if intent == 'wf_customer':
            return self.customer_draft(session, text, data)
        if intent == 'wf_order':
            return self.guided_order(session, text, data)
        if intent == 'wf_pricing':
            return self.guided_pricing(session, text, data)
        return None

    def customer_draft(self, session, text, data):
        name = spoken_name(without_details(text), bare=data.get('step') == 'customer')
        if name:
            data['customer_name'] = name
        if not data.get('customer_name'):
            data.update(step='customer', prompt='ask_customer')
            return self.ask(session, 'wf_customer', data, 'What is the customer name?')
        existing, _, candidates = self.engine._extract_customer(data['customer_name'] + ' ka')
        if candidates:
            data.update(step='customer', prompt='ask_customer')
            return self.ask(session, 'wf_customer', data, 'Please say the full customer name.', [c.name for c in candidates])
        if existing:
            data.update(customer_name=existing.name, customer_id=existing.id)
        matches = self.db.query(Customer).filter(Customer.name.ilike(data['customer_name'])).all()
        if len(matches) > 1:
            return self.response(session, 'unknown', 'More than one matching customer exists. Please give the full name.')
        if matches:
            data['customer_id'] = matches[0].id
        return self.draft(session, 'wf_customer', data)

    def guided_order(self, session, text, data):
        step = data['step']
        from ai_interpreter import interpret
        plan = interpret(text, context={'task': 'order', 'waiting_for': step,
            'known_fields': {key: data[key] for key in ('customer', 'garment', 'amount', 'advance', 'day') if key in data}})
        clean = without_details(text).strip(' ,.')
        # A reply can answer several questions at once. Only ask for what is missing.
        garment, specs = self.engine._extract_garment_and_specs(clean, None)
        if garment != 'Tailoring Work':
            data['garment'] = garment
            if specs and 'Standard' not in specs:
                data['specifications'] = specs
        amount, advance, _ = self.engine._extract_financials(clean)
        if amount is not None:
            data['amount'] = amount
        if re.search(r'\b(advance|jama|peshgi|token)\b', clean, re.I):
            data['advance'] = advance
        day = day_from(clean)
        if day and day >= now().date():
            data['day'] = day.isoformat()
        explicit = spoken_name(clean)
        customer, candidate, _ = self.engine._extract_customer(clean)
        name = explicit or (customer.name if customer else None)
        if not name and step == 'customer':
            name = spoken_name(clean, bare=True)
            if not name and re.search(r'\b(?:ka|ki|ke)\b', clean, re.I):
                name = candidate
        if name:
            data['customer'] = name
        if plan and plan.action == 'order':
            for key in ('customer', 'garment', 'amount', 'advance', 'specifications'):
                value = getattr(plan, key)
                if value is not None:
                    data[key] = value
            if plan.date_expression and day_from(plan.date_expression):
                data['day'] = day_from(plan.date_expression).isoformat()
        if step == 'garment' and 'garment' not in data and len(clean) >= 2 and not extract_money_amounts(clean):
            data['garment'] = clean
        next_step = next((key for key in ('customer', 'garment', 'amount', 'day') if data.get(key) is None), None)
        if next_step is None:
            day = dt.date.fromisoformat(data['day'])
            session.pending_intent = None
            session.confirmation_status = 'idle'
            session.missing_fields_json = json.dumps({'guided_delivery_day': day.isoformat()})
            self.db.commit()
            canonical = f"{data['customer']} ka {data['garment']} banana hai, {data['amount']} rupaye, {day.strftime('%A')} delivery"
            if data.get('advance') is not None:
                canonical += f", {data['advance']} advance"
            if data.get('specifications'):
                canonical += f", {data['specifications']}"
            response = self.engine.process_turn(canonical, session.id)
            if response.structured_preview:
                payload = json.loads(session.extracted_fields_json)
                payload['delivery_date'] = dt.datetime.combine(day, dt.time(18)).isoformat()
                payload['delivery_day_display'] = day.strftime('%d %b %Y')
                payload['_customer_details'] = data.get('_customer_details', {})
                session.extracted_fields_json = json.dumps(payload)
                self.db.commit()
                response.structured_preview = payload
            return response
        if next_step == 'day' and data.get('day'):
            return self.guided_order(session, data['day'], {**data, 'step': 'day'})
        data.update(step=next_step, prompt='ask_' + next_step)
        questions = {'customer': 'Who is this order for?', 'garment': 'Which garment? For example, suit or blouse.', 'amount': 'What is the agreed total price?', 'day': 'Which day is the delivery?'}
        return self.ask(session, 'wf_order', data, questions[next_step], ['Suit', 'Blouse', 'Kurti'] if next_step == 'garment' else None)

    def whatif_question(self, session, data):
        for field in ('garment', 'current_price', 'new_price'):
            if field not in data:
                data.update(step=field, prompt='ask_' + field)
                return self.ask(session, 'wf_whatif', data, 'Which price should I use?', ['Suit', 'Blouse', 'Kurti'] if field == 'garment' else None)
        if data['current_price'] <= 0:
            data.pop('current_price')
            return self.whatif_question(session, data)
        result = simulate_what_if_pricing(self.db, data['garment'], data['current_price'], data['new_price'])
        session.pending_intent = None
        session.confirmation_status = 'idle'
        self.db.commit()
        return self.response(session, 'simulate_whatif' if result.sufficient_data else 'whatif_missing_data', result.explanation, payload=result.model_dump(mode='json'))

    def capacity_question(self, session, data):
        for field in ('quantity', 'garment', 'day'):
            if field not in data:
                data.update(step=field, prompt={'quantity': 'ask_quantity', 'garment': 'ask_garment', 'day': 'ask_day'}[field])
                return self.ask(session, 'wf_capacity', data, 'Please tell me the missing detail.', ['Suit', 'Blouse', 'Kurti'] if field == 'garment' else None)
        result = check_workload_capacity(self.db, dt.datetime.combine(dt.date.fromisoformat(data['day']), dt.time(18)), data['garment'], data['quantity'])
        session.pending_intent = None
        session.confirmation_status = 'idle'
        self.db.commit()
        return self.response(session, 'check_capacity' if result.sufficient_data else 'capacity_missing_data', result.explanation, payload=result.model_dump(mode='json'))

    def prepare_profile(self, session, text, data):
        numbers = re.findall(r'(?<![\w.-])\d+(?:\.\d+)?', normalize_multilingual_transcript(text))
        field = data['field']
        if len(numbers) != 1:
            return self.ask(session, 'wf_profile', data, 'Please say one number.')
        value = float(numbers[0])
        valid = 0 <= value <= 24 if field == 'daily_availability_hours' else value.is_integer() and 1 <= value <= 7 if field == 'working_days_per_week' else value > 0
        if not valid:
            return self.ask(session, 'wf_profile', data, 'Please check that number and try again.')
        data['value'] = value
        return self.draft(session, 'wf_profile', data)

    def start_pricing(self, session, text):
        data = {}
        garment, _ = self.engine._extract_garment_and_specs(text, None)
        if garment != 'Tailoring Work':
            data['garment'] = garment
        for name, pattern in [('material', r'(\d+(?:\.\d+)?)\s*(?:rupaye\s*)?(?:material|samaan|kapda)'), ('hours', r'(\d+(?:\.\d+)?)\s*(?:hours?|ghante|ghanta)'), ('rate', r'(\d+(?:\.\d+)?)\s*(?:rupaye\s*)?(?:per hour|prati ghanta|hourly)')]:
            match = re.search(pattern, text, re.I)
            if match:
                data[name] = float(match[1])
        profile = self.db.query(BusinessProfile).first()
        if 'rate' not in data and profile and profile.desired_hourly_earnings_paise > 0:
            data['rate'] = paise_to_rupees(profile.desired_hourly_earnings_paise)
        return self.next_price_question(session, data)

    def next_price_question(self, session, data):
        questions = {'customer': 'Who is this order for?', 'garment': 'Which garment?', 'material': 'How much will the materials cost? Say zero if none.', 'hours': 'How many working hours?', 'rate': 'How much would you like to earn per working hour?'}
        for field in ('garment', 'material', 'hours', 'rate'):
            if field not in data:
                data.update(step=field, prompt='ask_' + field)
                return self.ask(session, 'wf_pricing', data, questions[field], ['Suit', 'Blouse', 'Kurti'] if field == 'garment' else None)
        result = calculate_pricing_recommendation(self.db, data['garment'], data['material'], data['hours'], data['rate'], 0)
        session.pending_intent = None
        session.confirmation_status = 'idle'
        self.db.commit()
        return self.response(session, 'pricing_result', result.formula_explanation, payload=result.model_dump(mode='json'))

    def guided_pricing(self, session, text, data):
        field = data['step']
        if field == 'garment':
            data[field] = text[:100]
        else:
            match = re.fullmatch(r'\s*(\d+(?:\.\d+)?)\s*(?:rupaye|rupees|hours?|ghante)?\s*', normalize_multilingual_transcript(text))
            if not match:
                return self.response(session, 'ask_' + field, 'Please say one number.', 'awaiting_clarification')
            value = float(match[1])
            if value < 0 or field in ('hours', 'rate') and value <= 0:
                return self.response(session, 'ask_' + field, 'Please say a positive number.', 'awaiting_clarification')
            data[field] = value
        return self.next_price_question(session, data)

    def confirm(self, session):
        if session.confirmation_status != 'awaiting_confirmation':
            return self.response(session, 'clarification_required', 'Please answer the question first.', 'awaiting_clarification')
        data = json.loads(session.extracted_fields_json or '{}')
        intent = session.pending_intent
        if intent == 'wf_customer':
            customer = self.db.get(Customer, data['customer_id']) if data.get('customer_id') else None
            if customer is None:
                customer = Customer(name=data['customer_name'])
                self.db.add(customer)
                self.db.flush()
            save_customer_details(self.db, customer, data)
            data['customer_id'] = customer.id
        elif intent == 'wf_profile':
            profile = self.db.query(BusinessProfile).first()
            if not profile:
                profile = BusinessProfile(business_name='My business', owner_name='Owner')
                self.db.add(profile)
            field = data['field']
            value = data['value']
            if field == 'desired_hourly_earnings_rupees':
                profile.desired_hourly_earnings_paise = rupees_to_paise(value)
            elif field == 'daily_availability_hours':
                profile.daily_availability_hours = value
            elif field == 'working_days_per_week':
                profile.working_days_per_week = int(value)
        elif intent == 'wf_reminder':
            self.db.add(Reminder(reminder_type='custom', title=data['message'][:200], message=data['message'],
                due_date=dt.datetime.fromisoformat(data['due_date']), status='pending'))
        elif intent in ('wf_reschedule', 'wf_cancel_order'):
            order = self.db.get(Order, data['order_id'])
            if not order or order.status == 'cancelled':
                return self.response(session, 'order_not_found', 'That order is no longer open.')
            if intent == 'wf_reschedule':
                order.delivery_date = dt.datetime.fromisoformat(data['due_date'])
                reminders = self.db.query(Reminder).filter(Reminder.order_id == order.id, Reminder.reminder_type == 'delivery', Reminder.status == 'pending').all()
                reminder_time = max(now(), order.delivery_date.replace(hour=9, minute=0) - dt.timedelta(days=1))
                for reminder in reminders:
                    reminder.due_date = reminder_time
            else:
                received = sum(p.amount_paise for p in order.payments)
                refund = rupees_to_paise(data['refund_amount_rupees'])
                if refund < 0 or refund > received:
                    return self.response(session, 'ask_refund', 'The returned amount is not valid.')
                order.status = 'cancelled'
                order.cancellation_reason = 'Confirmed by business owner through Asha'
                order.refund_amount_paise = refund
                order.remaining_dues_paise = 0
                for reminder in self.db.query(Reminder).filter(Reminder.order_id == order.id, Reminder.status == 'pending'):
                    reminder.status = 'dismissed'
        else:
            return self.response(session, 'unknown', 'I could not save that action.')
        session.pending_intent = None
        session.confirmation_status = 'confirmed'
        session.extracted_fields_json = '{}'
        self.db.commit()
        return self.response(session, intent + '_success', 'Saved.', 'success', data)
