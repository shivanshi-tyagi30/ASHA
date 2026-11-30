"""Voice orchestration: interpret, guide, confirm and present; never let AI write records."""
import datetime as dt
import json
import re
from models import VoiceMemory, Order
from schemas import VoiceTurnResponse
from conversational_engine import ConversationalEngine, normalize_multilingual_transcript, extract_money_amounts
from voice_workflows import VoiceWorkflows, day_from
from voice_presenter import present, language_name
from ai_interpreter import interpret, canonical_command, order_details
from spoken_numbers import normalize_numbers, normalize_hindi_numbers
from voice_details import capture_details, merge_details, without_details, spoken_name


class VoiceAssistant:
    def __init__(self, db):
        self.db = db
        self.engine = ConversationalEngine(db)
        self.workflows = VoiceWorkflows(db)

    def memory(self, session_id):
        memory = self.db.get(VoiceMemory, session_id)
        if not memory:
            memory = VoiceMemory(session_id=session_id, language='Hinglish')
            self.db.add(memory)
            self.db.flush()
        return memory

    def finish(self, session, response, language):
        memory = self.memory(session.id)
        if session.pending_intent and (session.pending_intent.startswith('create_order') or session.pending_intent in ('wf_order', 'wf_customer')):
            payload = json.loads(session.extracted_fields_json or '{}')
            details = merge_details(payload.get('_customer_details', {}), getattr(self, 'customer_details', {}))
            payload['_customer_details'] = details
            if response.state == 'awaiting_confirmation':
                for key in ('customer_address', 'customer_phone'):
                    if details.get(key):
                        payload[key] = details[key]
                if details.get('measurements'):
                    payload['spoken_measurements'] = details['measurements']
                    payload['measurements'] = {**payload.get('measurements', {}), **details['measurements']}
                response.structured_preview = payload
            session.extracted_fields_json = json.dumps(payload)
        if response.state == 'awaiting_confirmation' and not response.structured_preview:
            response.structured_preview = json.loads(session.extracted_fields_json or '{}')
        metadata = json.loads(session.missing_fields_json or '[]')
        if isinstance(metadata, dict) and metadata.get('guided_delivery_day') and response.structured_preview and 'delivery_date' in response.structured_preview:
            day = dt.date.fromisoformat(metadata['guided_delivery_day'])
            payload = json.loads(session.extracted_fields_json)
            payload.update(delivery_date=dt.datetime.combine(day, dt.time(18)).isoformat(), delivery_day_display=day.strftime('%d/%m/%Y'))
            session.extracted_fields_json = json.dumps(payload)
            response.structured_preview = payload
        response = present(response, language)
        memory.language = response.language
        memory.last_response_json = response.model_dump_json()
        if response.state in ('success', 'ready'):
            session.missing_fields_json = '[]'
        self.db.commit()
        return response

    def turn(self, transcript, session_id=None, language=None):
        session = self.engine.get_or_create_session(session_id)
        memory = self.memory(session.id)
        previous_payload = json.loads(session.extracted_fields_json or '{}')
        self.customer_details = merge_details(previous_payload.get('_customer_details', {}), capture_details(transcript))
        language = language_name(language or memory.language)
        text = normalize_numbers(normalize_multilingual_transcript(normalize_hindi_numbers(without_details(transcript)))).strip()
        lowered = text.lower()
        if session.pending_intent and re.fullmatch(r'(naya order|naya kaam|new order|add order)[.! ]*', lowered):
            self.workflows.cancel_draft(session)
            session.missing_fields_json = '[]'
            self.customer_details = capture_details(transcript)
        selected_language = None
        if re.search(r'\b(hindi|english|hinglish)\b', lowered) and re.search(r'\b(bolo|boliye|speak|language|bhasha|mein)\b', lowered):
            selected_language = next((name for name in ('Hinglish', 'English', 'Hindi') if name.lower() in lowered), None)
        if selected_language:
            memory.language = selected_language
            if session.pending_intent and memory.last_response_json:
                return self.finish(session, VoiceTurnResponse.model_validate_json(memory.last_response_json), selected_language)
            response = VoiceTurnResponse(session_id=session.id, detected_intent='language_changed', state='ready',
                display_text={'Hindi': 'अब मैं हिंदी में बोलूँगी। क्या करना है?', 'English': 'I will speak English. What would you like to do?', 'Hinglish': 'Ab main Hinglish mein baat karoongi. Kya karna hai?'}[selected_language],
                speech_text={'Hindi': 'अब मैं हिंदी में बोलूँगी। क्या करना है?', 'English': 'I will speak English. What would you like to do?', 'Hinglish': 'अब मैं हिंदी और अंग्रेज़ी मिलाकर बात करूँगी। क्या करना है?'}[selected_language])
            return self.finish(session, response, selected_language)
        if re.fullmatch(r'(repeat|repeat that|dobara|dobara bolo|phir se bolo|fir se bolo|what did you say)[.! ]*', lowered):
            if memory.last_response_json:
                return self.finish(session, VoiceTurnResponse.model_validate_json(memory.last_response_json), language)
        if session.pending_intent and re.fullmatch(r"(mat save karo|mat karo|cancel|cancel draft|radd karo|rok do|chhod do|nahi chahiye|no thank you|(?:no[, ]*)?(?:do not|don't|dont) save(?: it)?)[.! ]*", lowered):
            return self.finish(session, self.workflows.cancel_draft(session), language)
        if re.fullmatch(r'(help|madad|kaise|kaise karna hai)[?! .]*', lowered):
            return self.finish(session, VoiceTurnResponse(session_id=session.id, detected_intent='unknown', display_text='', speech_text=''), language)

        # Adding a measurement/address to a preview is a correction, never a save.
        if session.confirmation_status == 'awaiting_confirmation' and session.pending_intent in ('create_order', 'create_repeat_order', 'wf_customer') and (capture_details(transcript) or spoken_name(text)):
            clean = without_details(text)
            name = spoken_name(clean)
            if name:
                customer, new_name, candidates = self.engine._extract_customer(name + ' ka')
                if candidates:
                    data = {'step': 'customer', 'prompt': 'ask_customer', '_customer_details': self.customer_details}
                    if session.pending_intent != 'wf_customer':
                        data.update(garment=previous_payload['garment_type'], amount=previous_payload['total_amount_rupees'],
                            advance=previous_payload['advance_payment_rupees'], day=previous_payload['delivery_date'][:10],
                            specifications=previous_payload.get('specifications'))
                    return self.finish(session, self.workflows.ask(session,
                        'wf_customer' if session.pending_intent == 'wf_customer' else 'wf_order', data,
                        'Please say the full customer name.', [c.name for c in candidates]), language)
                previous_payload.update(customer_id=customer.id if customer else None,
                    customer_name=customer.name if customer else name)
                session.customer_id = customer.id if customer else None
                known = {}
                if customer and customer.measurements:
                    from voice_details import MEASUREMENTS
                    known = {key: getattr(customer.measurements, key) for key in MEASUREMENTS if getattr(customer.measurements, key)}
                previous_payload['measurements'] = {**known, **self.customer_details.get('measurements', {})}
                session.extracted_fields_json = json.dumps(previous_payload)
            if session.pending_intent != 'wf_customer':
                amount, advance, _ = self.engine._extract_financials(clean)
                if amount is not None:
                    if re.search(r'\b(advance|jama|peshgi|token)\b', clean, re.I) and len(extract_money_amounts(clean)) == 1:
                        previous_payload['advance_payment_rupees'] = amount
                    else:
                        previous_payload['total_amount_rupees'] = amount
                        if re.search(r'\b(advance|jama|peshgi|token)\b', clean, re.I):
                            previous_payload['advance_payment_rupees'] = advance
                    previous_payload['remaining_dues_rupees'] = round(previous_payload['total_amount_rupees'] - previous_payload['advance_payment_rupees'], 2)
                garment, _ = self.engine._extract_garment_and_specs(clean, None)
                if garment != 'Tailoring Work':
                    previous_payload['garment_type'] = garment
                day = day_from(clean)
                if day:
                    previous_payload.update(delivery_date=dt.datetime.combine(day, dt.time(18)).isoformat(),
                        delivery_day_display=day.strftime('%d/%m/%Y'), delivery_is_estimate=False)
                    session.missing_fields_json = '[]'
            session.extracted_fields_json = json.dumps(previous_payload)
            return self.finish(session, VoiceTurnResponse(session_id=session.id,
                detected_intent=session.pending_intent, state='awaiting_confirmation',
                display_text='', speech_text='', structured_preview=previous_payload), language)

        if session.confirmation_status not in ('awaiting_confirmation', 'awaiting_clarification') and capture_details(transcript):
            clean = without_details(text)
            garment, _ = self.engine._extract_garment_and_specs(clean, None)
            if garment == 'Tailoring Work' and not re.search(r'\b(order|kaam|banana)\b', clean, re.I):
                customer, new_name, candidates = self.engine._extract_customer(clean)
                name = customer.name if customer else spoken_name(clean)
                if name and not candidates:
                    return self.finish(session, self.workflows.customer_draft(session, clean,
                        {'customer_name': name}), language)

        if session.confirmation_status == 'awaiting_confirmation' and session.pending_intent in ('create_order', 'create_repeat_order'):
            corrected_day = day_from(text)
            if corrected_day and not re.search(r'\b(suit|blouse|kurti|lehenga|order)\b', lowered):
                payload = json.loads(session.extracted_fields_json)
                payload.update(delivery_date=dt.datetime.combine(corrected_day, dt.time(18)).isoformat(),
                    delivery_day_display=corrected_day.strftime('%d/%m/%Y'), delivery_is_estimate=False)
                session.extracted_fields_json = json.dumps(payload)
                session.missing_fields_json = '[]'
                return self.finish(session, VoiceTurnResponse(session_id=session.id, detected_intent='correct_field',
                    display_text='', speech_text='', state='awaiting_confirmation', structured_preview=payload), language)

        workflow_text = transcript.strip() if session.pending_intent == 'learn_vocabulary' and session.confirmation_status == 'awaiting_clarification' else text
        response = self.workflows.process(session, workflow_text)
        if response is None and session.confirmation_status not in ('awaiting_clarification', 'awaiting_confirmation'):
            bulk = re.search(r'(\d+)\s*(?:suits|blouses|kurtis|pieces)\b', lowered)
            if bulk and int(bulk[1]) > 1:
                return self.finish(session, VoiceTurnResponse(session_id=session.id, detected_intent='multiple_garments',
                    display_text='', speech_text='', state='ready'), language)
        if response is None:
            if session.confirmation_status not in ('awaiting_clarification', 'awaiting_confirmation'):
                plan = interpret(text)
                if plan:
                    model_details = {key: getattr(plan, key) for key in ('customer_address', 'customer_phone') if getattr(plan, key, None)}
                    model_details['measurements'] = {key: getattr(plan, key) for key in ('bust', 'waist', 'hips', 'length', 'shoulder', 'sleeves') if getattr(plan, key, None) is not None}
                    self.customer_details = merge_details(model_details, self.customer_details)
                    if plan.date_expression and plan.action == 'order':
                        exact_day = day_from(plan.date_expression)
                        if exact_day:
                            session.missing_fields_json = json.dumps({'guided_delivery_day': exact_day.isoformat()})
                            plan = plan.model_copy(update={'date_expression': exact_day.strftime('%A')})
                    if plan.action == 'order':
                        values = {'customer': plan.customer, 'garment': plan.garment, 'amount': plan.amount,
                            'advance': plan.advance, 'specifications': order_details(plan, text) or None, 'day': day_from(plan.date_expression).isoformat() if plan.date_expression and day_from(plan.date_expression) else None}
                        # The plan's date may now be a weekday; retain the exact original date.
                        saved_day = json.loads(session.missing_fields_json or '[]')
                        if isinstance(saved_day, dict) and saved_day.get('guided_delivery_day'):
                            values['day'] = saved_day['guided_delivery_day']
                        missing = next((field for field in ('customer', 'garment', 'amount', 'day') if values[field] is None), None)
                        if missing:
                            data = {key: value for key, value in values.items() if value is not None}
                            data.update(step=missing, prompt='ask_' + missing)
                            return self.finish(session, self.workflows.ask(session, 'wf_order', data,
                                'Please tell me the missing detail.', ['Suit', 'Blouse', 'Kurti'] if missing == 'garment' else None), language)
                    if plan.action in ('reminder', 'reschedule', 'cancel_order', 'pricing', 'capacity'):
                        prefix = {'reminder': 'remind ', 'reschedule': 'reschedule ', 'cancel_order': 'cancel order ', 'pricing': 'pricing ', 'capacity': 'capacity '}[plan.action]
                        guided = self.workflows.process(session, prefix + text)
                        if guided:
                            return self.finish(session, guided, language)
                    canonical = canonical_command(plan, text)
                    if plan.action == 'unknown':
                        return self.finish(session, VoiceTurnResponse(session_id=session.id, detected_intent='unknown',
                            state='ready', display_text='', speech_text=''), language)
                    if canonical:
                        text = canonical
                        guided = self.workflows.process(session, text)
                        if guided:
                            return self.finish(session, guided, language)
                text = self.english_aliases(text)
            response = self.engine.process_turn(text, session.id, language)
        return self.finish(session, response, language)

    def confirm(self, session_id, confirmed, overrides=None, language=None):
        session = self.engine.get_or_create_session(session_id)
        language = language_name(language or self.memory(session.id).language)
        if confirmed and not session.pending_intent and session.confirmation_status == 'confirmed':
            memory = self.memory(session.id)
            previous = VoiceTurnResponse.model_validate_json(memory.last_response_json) if memory.last_response_json else None
            response = previous if previous and previous.state == 'success' else VoiceTurnResponse(
                session_id=session.id, detected_intent='already_saved', state='success',
                display_text='Your previous action was already saved. Nothing was added twice.',
                speech_text='Your previous action was already saved. Nothing was added twice.')
        elif not confirmed:
            response = self.workflows.cancel_draft(session)
        elif session.pending_intent and session.pending_intent.startswith('wf_'):
            response = self.workflows.confirm(session)
        else:
            response = self.engine.confirm_and_execute(session.id, overrides)
        return self.finish(session, response, language)

    @staticmethod
    def english_aliases(text):
        # Useful offline English commands; amounts and names remain untouched.
        lower = text.lower()
        if re.search(r'\b(what|which).*(deliver|due today|due tomorrow)', lower):
            return ('kal' if 'tomorrow' in lower else 'aaj') + ' kya deliver karna hai'
        if re.search(r'\b(how much|total|what).*(owed|outstanding|due|unpaid)', lower) and not re.search(r'\b[a-z]+\s+(owes|owes me)\b', lower):
            return 'mere kitne paise baaki hain'
        if re.search(r'\b(last month|previous month).*(earn|make|income)', lower) or re.search(r'\bearn.*(last|previous) month', lower):
            return 'pichle mahine kitna kamaya'
        if re.search(r'\b(best paying|most profitable|earns most|highest earning)', lower):
            return 'sabse zyada fayda kis kaam mein hua'
        text = re.sub(r'\b(?:received|paid me|gave me|has paid)\b', 'aur de diye', text, flags=re.I)
        text = re.sub(r'\b(?:finished|is ready|is complete)\b', 'ho gaya', text, flags=re.I)
        text = re.sub(r'\b(?:spent|expense|cost me)\b', 'kharcha', text, flags=re.I)
        text = re.sub(r'\bfor\s+([A-Za-z]+(?:\s+[A-Za-z]+)?)(?=\s*[,.;]|$)', lambda m: m[1] + ' ka', text, flags=re.I)
        return text
