import base64
import datetime as dt
import json
from unittest.mock import Mock
import pytest
from fastapi.testclient import TestClient
from main import app
from database import SessionLocal
from seed_data import reset_database
from models import Customer, Order, Reminder, PersonalisedVocabulary, BusinessProfile

client = TestClient(app)


@pytest.fixture(autouse=True)
def reset():
    reset_database()


def turn(text, session=None, language=None):
    payload = {'user_transcript': text}
    if session:
        payload['session_id'] = session
    if language:
        payload['preferred_language'] = language
    response = client.post('/api/voice/turn', json=payload)
    assert response.status_code == 200, response.text
    return response.json()


def confirm(sid, yes=True, key=None):
    return client.post('/api/voice/confirm', json={'session_id': sid, 'confirmed': yes, 'request_id': key}).json()


def new_order(advance=0):
    draft = turn(f'Neha Sharma ka suit 850, Friday delivery, {advance} advance')
    result = confirm(draft['session_id'])
    assert result['state'] == 'success'
    return draft['session_id']


def test_guided_order_asks_one_question_and_saves_only_after_confirmation():
    with SessionLocal() as db:
        before = db.query(Order).count()
    result = turn('Naya order', language='Hindi')
    sid = result['session_id']
    assert result['detected_intent'] == 'ask_customer'
    assert 'ग्राहक' in result['display_text']
    for text, expected in [('Neha Sharma', 'ask_garment'), ('Suit', 'ask_amount'), ('850', 'ask_day')]:
        result = turn(text, sid)
        assert result['detected_intent'] == expected
    result = turn('kal', sid)
    assert result['state'] == 'awaiting_confirmation'
    assert result['structured_preview']['total_amount_rupees'] == 850
    with SessionLocal() as db:
        assert db.query(Order).count() == before
    assert confirm(sid)['state'] == 'success'
    with SessionLocal() as db:
        assert db.query(Order).count() == before + 1


def test_spoken_number_selects_customer_and_repeat_keeps_draft():
    result = turn('Neha ka suit 850, Friday delivery', language='English')
    sid = result['session_id']
    assert result['clarification_options'] == ['Neha Sharma', 'Neha Verma']
    result = turn('first', sid)
    assert result['structured_preview']['customer_name'] == 'Neha Sharma'
    repeat = turn('repeat that', sid)
    assert repeat['structured_preview'] == result['structured_preview']
    assert repeat['state'] == 'awaiting_confirmation'


def test_language_change_preserves_pending_business_action():
    result = turn('Neha Sharma ka suit 850', language='English')
    sid = result['session_id']
    change = turn('Hindi mein bolo', sid)
    assert change['language'] == 'Hindi'
    assert change['state'] == 'awaiting_confirmation'
    assert change['structured_preview']['total_amount_rupees'] == 850
    assert 'रुपये' in change['display_text']
    result = confirm(sid)
    assert result['state'] == 'success'
    assert result['language'] == 'Hindi'


def test_reminder_asks_time_and_waits_for_confirmation():
    with SessionLocal() as db:
        before = db.query(Reminder).count()
    result = turn('Neha ke paise kal yaad dila dena', language='Hindi')
    sid = result['session_id']
    assert result['detected_intent'] == 'ask_time'
    assert turn('9', sid)['detected_intent'] == 'ask_time'
    result = turn('subah nau baje', sid)
    assert result['state'] == 'awaiting_confirmation'
    due = dt.datetime.fromisoformat(result['structured_preview']['due_date'])
    assert due.hour == 9
    with SessionLocal() as db:
        assert db.query(Reminder).count() == before
    assert confirm(sid, key='reminder-confirm')['state'] == 'success'
    assert confirm(sid, key='reminder-confirm')['state'] == 'success'
    with SessionLocal() as db:
        assert db.query(Reminder).count() == before + 1


def test_reminder_with_amount_does_not_confuse_money_with_time():
    result = turn('Neha ke 300 rupaye kal subah 9 AM yaad dilana')
    assert result['state'] == 'awaiting_confirmation'
    assert dt.datetime.fromisoformat(result['structured_preview']['due_date']).hour == 9


def test_no_cancels_pending_reminder_without_saving():
    result = turn('remind me tomorrow at 9 AM')
    sid = result['session_id']
    with SessionLocal() as db:
        before = db.query(Reminder).count()
    assert turn('no', sid)['detected_intent'] == 'cancel'
    with SessionLocal() as db:
        assert db.query(Reminder).count() == before


def test_spoken_reschedule_requires_confirmation_and_updates_reminder():
    sid = new_order()
    with SessionLocal() as db:
        from models import ConversationSession
        oid = db.get(ConversationSession, sid).order_id
        old = db.get(Order, oid).delivery_date
    result = turn('Neha Sharma ki delivery reschedule karo', sid)
    assert result['detected_intent'] == 'ask_day'
    result = turn('day after tomorrow', sid)
    assert result['state'] == 'awaiting_confirmation'
    with SessionLocal() as db:
        assert db.get(Order, oid).delivery_date == old
    expected = dt.datetime.fromisoformat(result['structured_preview']['due_date'])
    assert confirm(sid)['state'] == 'success'
    with SessionLocal() as db:
        assert db.get(Order, oid).delivery_date == expected
        reminder = db.query(Reminder).filter(Reminder.order_id == oid, Reminder.reminder_type == 'delivery').one()
        assert reminder.due_date <= expected


def test_cancel_order_tracks_actual_refund_and_does_not_send_money():
    sid = new_order(300)
    result = turn('Neha Sharma ka order cancel karo', sid)
    assert result['detected_intent'] == 'ask_refund'
    result = turn('0', sid)
    assert result['state'] == 'awaiting_confirmation'
    result = confirm(sid)
    assert result['state'] == 'success'
    with SessionLocal() as db:
        from models import ConversationSession
        order = db.get(Order, db.get(ConversationSession, sid).order_id)
        assert order.status == 'cancelled'
        assert order.refund_amount_paise == 0
        assert sum(p.amount_paise for p in order.payments) == 30000
        assert order.remaining_dues_paise == 0


def test_vocabulary_description_requires_confirmation_and_is_reused():
    result = turn('Neha wala gala rakhna')
    sid = result['session_id']
    result = turn('Deep round neck with gold lace', sid)
    assert result['state'] == 'awaiting_confirmation'
    with SessionLocal() as db:
        assert db.query(PersonalisedVocabulary).count() == 0
    assert confirm(sid)['state'] == 'success'
    result = turn('Neha Sharma ka suit 850, neha wala gala rakhna')
    assert 'gold lace' in result['structured_preview']['specifications']


def test_guided_pricing_is_calculated_by_backend():
    result = turn('Is design ka kitna loon?', language='English')
    sid = result['session_id']
    for text in ['Suit', '150', '4']:
        result = turn(text, sid)
    assert result['detected_intent'] == 'pricing_result'
    assert result['structured_preview']['recommended_price_rupees'] == 950
    assert '950' in result['speech_text']


def test_dues_ambiguity_does_not_choose_first_neha():
    result = turn('Neha ke paise baaki hain?')
    sid = result['session_id']
    assert result['state'] == 'awaiting_clarification'
    result = turn('dusra', sid)
    assert result['detected_intent'] == 'retrieve_customer_dues'
    assert result['structured_preview']['name'] == 'Neha Verma'


def test_english_fallback_handles_number_words_without_ai():
    result = turn('Neha Sharma ka suit eight hundred and fifty rupees, Friday delivery', language='English')
    assert result['structured_preview']['total_amount_rupees'] == 850
    assert result['language'] == 'English'
    assert 'Total' in result['display_text']


def test_unknown_capacity_has_no_invented_hours():
    result = client.post('/api/analytics/capacity', json={'additional_garment_type': 'Unknown garment', 'additional_quantity': 2}).json()
    assert result['sufficient_data'] is False
    assert result['new_order_estimated_hours'] == 0
    assert result['suggested_alternative_date'] is None


def test_zero_availability_is_not_replaced_by_eight_hours():
    with SessionLocal() as db:
        db.query(BusinessProfile).first().daily_availability_hours = 0
        db.commit()
    result = client.post('/api/analytics/capacity', json={'additional_garment_type': 'Suit', 'additional_quantity': 2}).json()
    assert result['sufficient_data'] is False
    assert result['available_hours_until_target'] == 0


def test_cloud_speech_failure_uses_service_unavailable_without_secrets(monkeypatch):
    import main
    from voice_providers import SpeechUnavailable
    monkeypatch.setattr(main, 'synthesize', Mock(side_effect=SpeechUnavailable('private-provider-detail')))
    response = client.post('/api/voice/speak', json={'text': 'नमस्ते', 'language': 'Hindi'})
    assert response.status_code == 503
    assert 'private-provider-detail' not in response.text
    assert client.post('/api/voice/speak', json={'text': 'x' * 2000}).status_code == 422


def test_google_speech_adapter_and_locale(monkeypatch):
    import voice_providers
    monkeypatch.setenv('GOOGLE_TTS_API_KEY', 'test-only-placeholder')
    response = Mock()
    response.json.return_value = {'audioContent': base64.b64encode(b'fake-mp3').decode()}
    post = Mock(return_value=response)
    monkeypatch.setattr(voice_providers.httpx, 'post', post)
    assert voice_providers.synthesize('नमस्ते', 'Hindi') == b'fake-mp3'
    assert post.call_args.kwargs['json']['voice']['languageCode'] == 'hi-IN'


def test_ai_unavailable_falls_back_to_local_workflow(monkeypatch):
    import ai_interpreter
    monkeypatch.setenv('OPENAI_API_KEY', 'test-only-placeholder')
    import openai
    monkeypatch.setattr(openai, 'OpenAI', Mock(side_effect=RuntimeError('network unavailable')))
    result = turn('Neha Sharma ka suit 850')
    assert result['state'] == 'awaiting_confirmation'
    assert result['structured_preview']['total_amount_rupees'] == 850


def test_ai_extraction_rejects_invented_money(monkeypatch):
    import openai
    from ai_interpreter import IntentPlan, interpret
    monkeypatch.setenv('OPENAI_API_KEY', 'test-only-placeholder')
    fake = Mock()
    fake.chat.completions.create.return_value.choices = [Mock(message=Mock(content=IntentPlan(action='order', customer='Neha Sharma', amount=900).model_dump_json()))]
    monkeypatch.setattr(openai, 'OpenAI', Mock(return_value=fake))
    assert interpret('Neha Sharma ka suit 850') is None
    fake.chat.completions.create.return_value.choices[0].message.content = IntentPlan(action='order', customer='Neha Sharma', amount=850).model_dump_json()
    assert interpret('Neha Sharma ka suit 850').amount == 850


def test_all_reply_languages_are_available_without_external_services():
    for language in ['Hindi', 'English', 'Hinglish']:
        result = turn('Mere kitne paise baaki hain?', language=language)
        assert result['language'] == language
        assert result['structured_preview']['kind'] == 'dues'
        if language == 'Hindi':
            assert 'बाकी' in result['display_text']
        elif language == 'English':
            assert 'due' in result['display_text']
        else:
            assert 'baaki' in result['display_text']
            assert 'रुपये' in result['speech_text']


def test_working_hours_are_confirmed_and_persistent():
    result = turn('Main roz chaar ghante kaam karti hoon', language='Hindi')
    sid = result['session_id']
    assert result['state'] == 'awaiting_confirmation'
    with SessionLocal() as db:
        assert db.query(BusinessProfile).first().daily_availability_hours == 8
    assert confirm(sid)['state'] == 'success'
    with SessionLocal() as db:
        assert db.query(BusinessProfile).first().daily_availability_hours == 4


def test_guided_garment_accepts_spoken_number():
    result = turn('Naya order')
    sid = result['session_id']
    turn('Neha Sharma', sid)
    result = turn('2', sid)
    assert result['detected_intent'] == 'ask_amount'
    turn('450', sid)
    result = turn('kal', sid)
    assert result['structured_preview']['garment_type'] == 'Blouse'


def test_pricing_reuses_known_fields_and_hourly_target():
    result = turn('Suit ka kitna loon, 150 material, 4 hours?')
    assert result['detected_intent'] == 'pricing_result'
    assert result['structured_preview']['recommended_price_rupees'] == 950


def test_order_delivery_correction_does_not_save_until_confirmed():
    result = turn('Neha Sharma ka suit 850')
    sid = result['session_id']
    result = turn('delivery kal kar do', sid)
    assert result['state'] == 'awaiting_confirmation'
    assert result['structured_preview']['delivery_is_estimate'] is False
    from analytics_engine import get_current_kolkata_time
    assert dt.datetime.fromisoformat(result['structured_preview']['delivery_date']).date() == (get_current_kolkata_time() + dt.timedelta(days=1)).date()


def test_cancel_while_answering_question_discards_guided_draft():
    result = turn('Naya order')
    result = turn('cancel', result['session_id'])
    assert result['state'] == 'ready'
    assert result['detected_intent'] == 'cancel'


def test_english_capacity_does_not_become_an_order():
    with SessionLocal() as db:
        count = db.query(Order).count()
    result = turn('Can I finish five suits by Saturday?', language='English')
    assert result['detected_intent'] in ('check_capacity', 'capacity_missing_data')
    with SessionLocal() as db:
        assert db.query(Order).count() == count


def test_capacity_asks_for_missing_quantity_instead_of_assuming_five():
    result = turn('Can I take suits by Saturday?')
    assert result['detected_intent'] == 'ask_quantity'
    result = turn('3', result['session_id'])
    assert result['detected_intent'] in ('check_capacity', 'capacity_missing_data')


def test_repeated_confirmation_without_receipt_does_not_create_another_order():
    result = turn('Neha Sharma ka suit 850, Friday delivery')
    sid = result['session_id']
    assert confirm(sid)['state'] == 'success'
    with SessionLocal() as db:
        count = db.query(Order).count()
    assert confirm(sid)['state'] == 'success'
    with SessionLocal() as db:
        assert db.query(Order).count() == count


def test_missing_measurements_are_unknown_not_fabricated_defaults():
    response = client.post('/api/customers', json={'name': 'Fictional New Customer', 'measurements': {'bust': None, 'waist': 0}})
    assert response.status_code == 200
    detail = client.get(f"/api/customers/{response.json()['id']}").json()
    assert detail['measurements']['bust'] is None
    assert detail['measurements']['waist'] is None
    response = client.put(f"/api/customers/{response.json()['id']}/measurements", json={'bust': -1})
    assert response.status_code == 422


def test_order_date_numbers_are_not_money():
    result = turn('Neha Sharma ka suit 850, 2030-12-05 delivery')
    assert result['structured_preview']['total_amount_rupees'] == 850
    assert result['structured_preview']['delivery_date'].startswith('2030-12-05')


def test_clock_numbers_are_not_money():
    from conversational_engine import extract_money_amounts
    assert extract_money_amounts('5 rupaye, 9 AM reminder') == [5]


def test_price_change_preserves_decrease_direction_and_is_not_profit():
    result = turn('Suit ka rate 600 se 500 kar doon?', language='English')
    assert result['detected_intent'] in ('simulate_whatif', 'whatif_missing_data')
    assert result['structured_preview']['current_price_rupees'] == 600
    assert result['structured_preview']['new_price_rupees'] == 500
    if result['detected_intent'] == 'simulate_whatif':
        assert 'not profit' in result['display_text']


def test_unknown_whatif_volume_is_not_invented():
    result = client.post('/api/analytics/what-if', json={'garment_type': 'Unknown category', 'current_price_rupees': 500, 'new_price_rupees': 600}).json()
    assert result['sufficient_data'] is False
    assert result['historical_monthly_volume'] == 0


def test_unclear_confirmation_retains_editable_preview():
    result = turn('Neha Sharma ka suit 850')
    result = turn('hmm', result['session_id'])
    assert result['state'] == 'awaiting_confirmation'
    assert result['structured_preview']['total_amount_rupees'] == 850


def test_hindi_design_description_is_stored_in_the_original_script():
    result = turn('Neha wala gala rakhna', language='Hindi')
    sid = result['session_id']
    description = 'गोल गला, पीछे डोरी और सुनहरी लेस'
    result = turn(description, sid)
    assert result['state'] == 'awaiting_confirmation'
    assert result['structured_preview']['description'] == description
    confirm(sid)
    with SessionLocal() as db:
        assert db.query(PersonalisedVocabulary).filter(PersonalisedVocabulary.term == 'neha wala gala').one().definition_description == description


def test_reminder_money_cannot_be_mistaken_for_twenty_oclock():
    result = turn('Neha ke 20 rupaye kal 9 baje yaad dilana')
    assert result['state'] == 'awaiting_clarification'
    assert result['detected_intent'] == 'ask_time'


@pytest.mark.parametrize('spoken,amount', [('पंद्रह', 15), ('पचहत्तर', 75), ('साढ़े आठ सौ', 850), ('डेढ़ हजार', 1500)])
def test_hindi_spoken_amounts_do_not_require_typing_digits(spoken, amount):
    result = turn(f'Neha Sharma ka suit {spoken} rupaye, Friday delivery', language='Hindi')
    assert result['structured_preview']['total_amount_rupees'] == amount


def test_ai_partial_order_asks_missing_customer_without_losing_known_fields(monkeypatch):
    import voice_assistant
    from ai_interpreter import IntentPlan
    monkeypatch.setattr(voice_assistant, 'interpret', lambda text: IntentPlan(action='order', garment='Suit', amount=850, advance=300, date_expression='Friday'))
    result = turn('Please book a suit with full sleeves, 850, 300 advance, Friday', language='English')
    sid = result['session_id']
    assert result['detected_intent'] == 'ask_customer'
    result = turn('Neha Sharma', sid)
    assert result['state'] == 'awaiting_confirmation'
    assert result['structured_preview']['total_amount_rupees'] == 850
    assert result['structured_preview']['advance_payment_rupees'] == 300
    assert 'full sleeves' in result['structured_preview']['specifications'].lower()


def test_optional_ai_does_not_drop_spoken_sleeves_or_repeat_reference(monkeypatch):
    import voice_assistant
    from ai_interpreter import IntentPlan
    monkeypatch.setattr(voice_assistant, 'interpret', lambda text: IntentPlan(action='order', customer='Neha Sharma', garment='Suit', amount=850, advance=300, date_expression='Friday'))
    result = turn('Please book Neha Sharma a Diwali suit with full sleeves, 850, 300 advance, Friday')
    assert result['state'] == 'awaiting_confirmation'
    assert 'full sleeves' in result['structured_preview']['specifications'].lower()
    assert result['structured_preview']['measurements']['bust'] == 36


def test_confirmation_receipt_from_previous_release_still_replays():
    import hashlib
    from models import VoiceRequestReceipt
    draft = turn('Neha Sharma ka suit 850, Friday delivery')
    sid = draft['session_id']
    result = confirm(sid)
    legacy_request = {'request_id': 'pre-upgrade-confirm', 'session_id': sid, 'confirmed': True, 'overrides': None}
    signature = hashlib.sha256(('confirm' + json.dumps(legacy_request, separators=(',', ':'))).encode()).hexdigest()
    with SessionLocal() as db:
        count = db.query(Order).count()
        db.add(VoiceRequestReceipt(request_id=legacy_request['request_id'], fingerprint=signature, response_json=json.dumps(result)))
        db.commit()
    response = client.post('/api/voice/confirm', json=legacy_request)
    assert response.status_code == 200
    assert response.json() == result
    with SessionLocal() as db:
        assert db.query(Order).count() == count


def test_cancelling_work_does_not_erase_recorded_costs():
    from models import ConversationSession
    sid = new_order(300)
    with SessionLocal() as db:
        oid = db.get(ConversationSession, sid).order_id
        db.get(Order, oid).material_expense_paise = 15000
        db.commit()
    before = client.get('/api/finance/summary').json()
    result = client.post(f'/api/orders/{oid}/cancel', params={'refund_amount_rupees': 300})
    assert result.status_code == 200
    assert result.json()['remaining_dues_rupees'] == 0
    after = client.get('/api/finance/summary').json()
    assert after['material_expenses_rupees'] == before['material_expenses_rupees']
    assert after['cash_returned_rupees'] == before['cash_returned_rupees'] + 300
    assert after['cash_after_returns_rupees'] == round(after['actual_cash_received_rupees'] - after['cash_returned_rupees'], 2)


def test_manual_cancellation_cannot_record_a_refund_larger_than_received():
    from models import ConversationSession
    sid = new_order(300)
    with SessionLocal() as db:
        oid = db.get(ConversationSession, sid).order_id
    assert client.post(f'/api/orders/{oid}/cancel', params={'refund_amount_rupees': 301}).status_code == 422
    with SessionLocal() as db:
        assert db.get(Order, oid).status == 'pending'
