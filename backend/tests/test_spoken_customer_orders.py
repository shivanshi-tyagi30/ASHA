"""Spoken orders must persist one coherent customer/order record, without form entry."""
import pytest
from fastapi.testclient import TestClient
from main import app
from database import SessionLocal
from models import Customer, Order, Payment
from seed_data import reset_database

client = TestClient(app)

@pytest.fixture(autouse=True)
def reset():
    reset_database()


def turn(text, sid=None, request=None):
    response = client.post('/api/voice/turn', json={'user_transcript': text, 'session_id': sid,
        'request_id': request, 'preferred_language': 'English'})
    assert response.status_code == 200, response.text
    return response.json()


def test_one_utterance_then_spoken_yes_saves_customer_measurements_order_payment_and_lists():
    result = turn('Rani Gupta ka blouse 1000 rupaye, Friday delivery, 200 advance, chest 36 inches, waist 30, length 18, address 12 Gandhi Road, Delhi, phone 9876543210')
    assert result['state'] == 'awaiting_confirmation'
    sid = result['session_id']
    with SessionLocal() as db:
        assert db.query(Customer).filter_by(name='Rani Gupta').count() == 0
    preview = result['structured_preview']
    assert preview['total_amount_rupees'] == 1000
    assert preview['remaining_dues_rupees'] == 800
    assert preview['customer_address'] == '12 Gandhi Road, Delhi'
    assert preview['spoken_measurements']['waist'] == 30
    assert 'waist: 30' in result['speech_text']
    assert '9, 8, 7, 6, 5, 4, 3, 2, 1, 0' in result['speech_text']
    result = turn('haan', sid, 'spoken-order-confirm-1')
    assert result['state'] == 'success'
    saved = result['structured_preview']
    customers = client.get('/api/customers').json()
    customer = next(c for c in customers if c['id'] == saved['customer_id'])
    assert customer['name'] == 'Rani Gupta'
    detail = client.get(f"/api/customers/{customer['id']}").json()
    assert detail['address'] == '12 Gandhi Road, Delhi'
    assert detail['phone'] == '9876543210'
    assert detail['measurements']['bust'] == 36
    orders = client.get('/api/orders?status=pending').json()
    order = next(o for o in orders if o['id'] == saved['order_id'])
    assert order['customer_id'] == customer['id']
    assert order['historical_measurements']['waist'] == 30
    assert order['advance_payment_rupees'] == 200
    replay = turn('haan', sid, 'spoken-order-confirm-1')
    assert replay == result
    with SessionLocal() as db:
        assert db.query(Order).filter_by(customer_id=customer['id']).count() == 1
        assert db.query(Payment).filter_by(customer_id=customer['id']).count() == 1


def test_guided_reply_accepts_many_fields_and_never_uses_price_sentence_as_name():
    sid = turn('Naya order')['session_id']
    result = turn('ek hazaar ki baat hui', sid)
    assert result['detected_intent'] == 'ask_customer'
    result = turn('naam Kavita, blouse, Friday, kamar 30, address 18 Park Road', sid)
    assert result['state'] == 'awaiting_confirmation'
    assert result['structured_preview']['customer_name'] == 'Kavita'
    assert result['structured_preview']['total_amount_rupees'] == 1000
    assert result['structured_preview']['spoken_measurements']['waist'] == 30
    assert turn('haan', sid)['state'] == 'success'
    with SessionLocal() as db:
        assert db.query(Customer).filter_by(name='Kavita').count() == 1
        assert db.query(Customer).filter(Customer.name.ilike('%Baat%')).count() == 0


def test_details_across_followups_and_reload_persist_after_spoken_confirmation():
    sid = turn('Naya order')['session_id']
    result = turn('Aarti Rao, address 42 Park Road, phone 9876543210, waist 31', sid)
    assert result['detected_intent'] == 'ask_garment'
    result = turn('Blouse 900 rupaye, Friday', sid)
    assert result['state'] == 'awaiting_confirmation'
    assert result['structured_preview']['customer_address'] == '42 Park Road'
    result = turn('chest 37 inches, shoulder 14, total 950', sid)
    assert result['state'] == 'awaiting_confirmation'
    assert result['structured_preview']['total_amount_rupees'] == 950
    result = turn('haan', sid)
    cid = result['structured_preview']['customer_id']
    detail = client.get(f'/api/customers/{cid}').json()
    assert detail['measurements']['waist'] == 31
    assert detail['measurements']['bust'] == 37
    assert detail['measurements']['shoulder'] == 14


def test_no_customer_or_measurement_saved_when_user_says_no():
    sid = turn('Rani Gupta ka blouse 1000 Friday, kamar 30, address 12 Gandhi Road')['session_id']
    assert turn('mat save karo', sid)['state'] == 'ready'
    with SessionLocal() as db:
        assert db.query(Customer).filter_by(name='Rani Gupta').count() == 0


def test_customer_can_be_saved_and_updated_without_an_order_or_form():
    result = turn('new customer name Meena Rao, waist 31, address 42 Park Road, phone 9876543210')
    assert result['detected_intent'] == 'wf_customer'
    with SessionLocal() as db:
        before = db.query(Order).count()
        assert db.query(Customer).filter_by(name='Meena Rao').count() == 0
    saved = turn('haan', result['session_id'])
    cid = saved['structured_preview']['customer_id']
    result = turn('Meena Rao ka waist 32, address 50 Park Road')
    assert result['state'] == 'awaiting_confirmation'
    turn('haan', result['session_id'])
    detail = client.get(f'/api/customers/{cid}').json()
    assert detail['measurements']['waist'] == 32
    assert detail['address'] == '50 Park Road'
    with SessionLocal() as db:
        assert db.query(Order).count() == before
        assert db.query(Customer).filter_by(name='Meena Rao').count() == 1


def test_measurement_and_address_numbers_are_not_prices():
    result = turn('Rani Gupta ka blouse, kamar 30, chest 36, address 1200 Gandhi Road, phone 9876543210')
    assert result['state'] == 'awaiting_clarification'
    result = turn('900 rupaye Friday', result['session_id'])
    assert result['structured_preview']['total_amount_rupees'] == 900


def test_existing_customer_measurements_update_without_changing_past_order_snapshots():
    first = turn('Rani Gupta ka blouse 1000 Friday, kamar 30')
    first = turn('haan', first['session_id'])['structured_preview']
    second = turn('Rani Gupta ka suit 1500 Friday, kamar 32')
    second = turn('haan', second['session_id'])['structured_preview']
    assert first['customer_id'] == second['customer_id']
    detail = client.get(f"/api/customers/{first['customer_id']}").json()
    assert detail['measurements']['waist'] == 32
    old_order = client.get(f"/api/orders/{first['order_id']}").json()
    assert old_order['historical_measurements']['waist'] == 30


def test_hindi_details_saved_and_read_back_in_hindi():
    response = client.post('/api/voice/turn', json={'user_transcript': 'रीना का ब्लाउज 1000 शुक्रवार, कमर तीस इंच, छाती छत्तीस इंच, पता 12 गांधी रोड', 'preferred_language': 'Hindi'}).json()
    assert response['state'] == 'awaiting_confirmation'
    assert response['structured_preview']['spoken_measurements']['waist'] == 30
    assert 'कमर: 30 इंच' in response['speech_text']
    saved = turn('haan', response['session_id'])['structured_preview']
    detail = client.get(f"/api/customers/{saved['customer_id']}").json()
    assert detail['address'] == '12 गांधी रोड'
    assert detail['measurements']['bust'] == 36


def test_phone_number_next_to_price_does_not_swallow_the_price():
    result = turn('Rani Gupta ka blouse phone 9876543210 total 1000 Friday chest 36 waist 30')
    assert result['state'] == 'awaiting_confirmation'
    assert result['structured_preview']['total_amount_rupees'] == 1000
    assert result['structured_preview']['customer_phone'] == '9876543210'


def test_customer_name_correction_and_extra_measurements_are_spoken_together():
    result = turn('Rani Gupta ka blouse 1000 Friday')
    result = turn('naam Kavita, kamar 31, total 1100', result['session_id'])
    assert result['state'] == 'awaiting_confirmation'
    assert result['structured_preview']['customer_name'] == 'Kavita'
    assert result['structured_preview']['total_amount_rupees'] == 1100
    saved = turn('haan', result['session_id'])
    assert saved['structured_preview']['customer_name'] == 'Kavita'


def test_only_advance_never_becomes_the_agreed_price():
    result = turn('Rani Gupta ka blouse Friday, 300 advance')
    assert result['state'] == 'awaiting_clarification'
    assert result['detected_intent'] == 'clarify_amount'
    result = turn('1000 rupaye', result['session_id'])
    assert result['structured_preview']['total_amount_rupees'] == 1000
    assert result['structured_preview']['advance_payment_rupees'] == 300


def test_ambiguous_name_correction_must_be_resolved_before_saving():
    result = turn('Rani Gupta ka blouse 1000 Friday, kamar 30')
    result = turn('naam Neha', result['session_id'])
    assert result['state'] == 'awaiting_clarification'
    assert 'Neha Sharma' in result['clarification_options']
    result = turn('Neha Sharma', result['session_id'])
    assert result['structured_preview']['customer_name'] == 'Neha Sharma'
    assert result['structured_preview']['spoken_measurements']['waist'] == 30
    assert turn('haan', result['session_id'])['state'] == 'success'


def test_gpt_receives_pending_order_context_and_reports_actual_provider_status(monkeypatch):
    import json
    from unittest.mock import Mock
    import openai
    from ai_interpreter import IntentPlan
    fake = Mock()
    fake.chat.completions.create.return_value.choices = [Mock(message=Mock(content=IntentPlan(action='order', amount=1000).model_dump_json()))]
    monkeypatch.setenv('OPENAI_API_KEY', 'fictional-test-key')
    monkeypatch.setattr(openai, 'OpenAI', lambda **kwargs: fake)
    sid = turn('Naya order')['session_id']
    result = turn('ek hazaar ki baat hui', sid)
    assert result['detected_intent'] == 'ask_customer'
    messages = fake.chat.completions.create.call_args.kwargs['messages']
    assert any('waiting_for' in message['content'] and 'customer' in message['content'] for message in messages)
    status = client.get('/api/voice/capabilities').json()
    assert status['ai_connection']['status'] == 'connected'
    assert status['ai_model'] == 'gpt-4.1-mini'
    fake.chat.completions.create.side_effect = RuntimeError('provider failure containing a private token')
    result = turn('Sunita Mehta', sid)
    assert result['detected_intent'] == 'ask_garment'
    status = client.get('/api/voice/capabilities').json()
    assert status['ai_connection']['status'] == 'provider_error'
    assert 'private token' not in json.dumps(status)


def test_explicit_new_order_starts_fresh_without_leaking_previous_customer_details():
    draft = turn('Rani Gupta ka blouse 1000 Friday, kamar 30, address 12 Gandhi Road')
    sid = draft['session_id']
    assert turn('Naya order', sid)['detected_intent'] == 'ask_customer'
    fresh = turn('Kavita ka suit 1500 Friday', sid)
    assert fresh['structured_preview']['customer_name'] == 'Kavita'
    assert not fresh['structured_preview'].get('customer_address')
    assert not fresh['structured_preview'].get('spoken_measurements')
    with SessionLocal() as db:
        assert db.query(Customer).filter_by(name='Rani Gupta').count() == 0
