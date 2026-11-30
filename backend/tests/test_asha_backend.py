import pytest
from fastapi.testclient import TestClient
import sys
import os

# Add backend directory to sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from main import app
from database import SessionLocal
from seed_data import reset_database
from models import Order, Payment, Customer, PersonalisedVocabulary

client = TestClient(app)


@pytest.fixture(autouse=True)
def setup_and_teardown():
    # Reset database before test runs
    reset_database()
    yield


def test_health_check():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_dashboard_stats():
    response = client.get("/api/dashboard")
    assert response.status_code == 200
    data = response.json()
    assert "active_orders_count" in data
    assert "pending_payments_rupees" in data
    assert "daily_briefing" in data
    assert data["pending_payments_rupees"] > 0


def test_customer_disambiguation():
    # User mentions ambiguous name "Neha"
    res = client.post("/api/voice/turn", json={
        "user_transcript": "Neha ka suit banana hai",
    })
    assert res.status_code == 200
    data = res.json()
    assert data["detected_intent"] == "disambiguate_customer"
    assert "Neha Sharma" in data["clarification_options"]
    assert "Neha Verma" in data["clarification_options"]
    session_id = data["session_id"]

    # Now user clarifies: "Neha Sharma"
    res_clarify = client.post("/api/voice/turn", json={
        "session_id": session_id,
        "user_transcript": "Neha Sharma",
    })
    assert res_clarify.status_code == 200
    data2 = res_clarify.json()
    assert data2["state"] == "awaiting_clarification"
    assert data2["detected_intent"] == "clarify_amount"
    res_price = client.post("/api/voice/turn", json={
        "session_id": session_id, "user_transcript": "850",
    }).json()
    assert res_price["state"] == "awaiting_confirmation"
    assert "Neha Sharma" in res_price["display_text"]


def test_neha_aggrawal_new_customer_and_zero_advance():
    # 1. User says "neha ka gala 450 ya 500"
    res1 = client.post("/api/voice/turn", json={
        "user_transcript": "neha ka gala 450 ya 500",
    })
    assert res1.status_code == 200
    data1 = res1.json()
    assert data1["detected_intent"] == "disambiguate_customer"
    session_id = data1["session_id"]

    # 2. User clarifies with NEW customer name "neha aggrawal"
    res2 = client.post("/api/voice/turn", json={
        "session_id": session_id,
        "user_transcript": "neha aggrawal",
    })
    assert res2.status_code == 200
    data2 = res2.json()
    # A range is ambiguous; ask for a price rather than silently choosing 450.
    assert data2["state"] == "awaiting_clarification"
    assert data2["detected_intent"] == "clarify_amount"
    res_price = client.post("/api/voice/turn", json={
        "session_id": session_id, "user_transcript": "450",
    })
    data2 = res_price.json()
    assert data2["state"] == "awaiting_confirmation"
    assert "Neha Aggrawal" in data2["display_text"]
    preview = data2["structured_preview"]
    assert preview["customer_name"] == "Neha Aggrawal"
    # Total amount must be 450, advance must be 0 (no advance keyword was spoken!), dues 450
    assert preview["total_amount_rupees"] == 450
    assert preview["advance_payment_rupees"] == 0
    assert preview["remaining_dues_rupees"] == 450


def test_verbal_correction_and_cancellation():
    # 1. Start an order
    res = client.post("/api/voice/turn", json={
        "user_transcript": "Sunita ka blouse banana hai, ₹400, Friday delivery, ₹100 advance",
    })
    session_id = res.json()["session_id"]
    assert res.json()["state"] == "awaiting_confirmation"

    # 2. Verbal correction: "Nahi, 500 tha"
    res_correct = client.post("/api/voice/turn", json={
        "session_id": session_id,
        "user_transcript": "Nahi, 500 tha",
    })
    assert res_correct.status_code == 200
    assert "500" in res_correct.json()["display_text"]

    # 3. Verbal cancellation: "Mat save karo"
    res_cancel = client.post("/api/voice/turn", json={
        "session_id": session_id,
        "user_transcript": "Mat save karo",
    })
    assert res_cancel.status_code == 200
    assert res_cancel.json()["detected_intent"] == "cancel"


def test_pricing_recommendation_formula_950():
    # ₹150 material expense + 4 hours × ₹200 desired hourly earnings = ₹950 before additional overheads
    res = client.post("/api/analytics/pricing-recommendation", json={
        "garment_type": "Suit",
        "material_expense_rupees": 150.0,
        "estimated_labour_hours": 4.0,
        "desired_hourly_earnings_rupees": 200.0,
        "additional_overhead_rupees": 0.0,
    })
    assert res.status_code == 200
    data = res.json()
    assert data["recommended_price_rupees"] == 950.0
    assert data["labour_cost_component_rupees"] == 800.0
    assert data["material_expense_rupees"] == 150.0


def test_category_profitability_and_underpricing():
    res = client.get("/api/analytics/profitability")
    assert res.status_code == 200
    items = res.json()
    assert len(items) > 0
    # Check that earnings_per_hour_rupees is properly computed
    for item in items:
        assert item["earnings_per_hour_rupees"] >= 0
        assert item["earnings_after_material_costs_rupees"] == round(item["total_revenue_rupees"] - item["total_material_expense_rupees"], 2)

    # Check underpricing alert
    res_alert = client.get("/api/analytics/underpricing")
    assert res_alert.status_code == 200


def test_capacity_estimation():
    res = client.post("/api/analytics/capacity", json={
        "additional_garment_type": "Suit",
        "additional_quantity": 5,
    })
    assert res.status_code == 200
    data = res.json()
    assert "can_fulfill" in data
    assert "available_hours_until_target" in data
    assert "committed_pending_hours" in data


def test_vocabulary_learning_and_reuse():
    # 1. Ask for unknown vocabulary
    res = client.post("/api/voice/turn", json={
        "user_transcript": "Neha wala gala rakhna",
    })
    assert res.status_code == 200
    data = res.json()
    assert data["detected_intent"] == "learn_vocabulary"
    assert data["state"] == "awaiting_clarification"
    assert data["speech_text"]

    # 2. Save definition via API
    res_add = client.post("/api/vocabulary", json={
        "term": "neha wala gala",
        "definition_description": "Deep round neck with golden lace and back latkan",
    })
    assert res_add.status_code == 200

    # 3. Retrieve vocabulary
    res_list = client.get("/api/vocabulary")
    assert any(v["term"] == "neha wala gala" for v in res_list.json())


def test_business_retrieval_queries():
    queries = [
        "Kal kya deliver karna hai?",
        "Mere kitne paise baaki hain?",
        "Neha ke kitne paise baaki hain?",
        "Pichle mahine kitna kamaya?",
        "Sabse zyada fayda kis kaam mein hua?",
        "Kaunse customers kaafi time se nahi aaye?",
    ]
    for q in queries:
        res = client.post("/api/voice/turn", json={"user_transcript": q})
        assert res.status_code == 200
        assert res.json()["confidence"] is None
        if res.json()["state"] == "awaiting_clarification":
            assert res.json()["clarification_options"] == ["Neha Sharma", "Neha Verma"]
            res = client.post("/api/voice/turn", json={"session_id": res.json()["session_id"], "user_transcript": "Neha Sharma"})
        assert res.json()["detected_intent"].startswith("retrieve_")
        assert res.json()["display_text"]
        assert res.json()["speech_text"]


def test_excel_export():
    res = client.get("/api/export/excel")
    assert res.status_code == 200
    assert res.headers["content-type"] == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    assert len(res.content) > 1000  # Valid Excel file bytes


def test_full_mandatory_neha_scenario():
    """
    Mandatory Acceptance Criteria from Section 7 & 15:
    1. User: "Neha ka Diwali wala suit phir se banana hai, full sleeves, ₹850, Saturday delivery, ₹300 advance mila hai."
       Asha calculates: Total ₹850, Advance ₹300, Baaki ₹550.
       After 'Haan', save order & advance atomically.
    2. User: "Neha ka suit ho gaya, teen ghante lage aur ₹150 material mein kharch hue."
       Update order to completed, 3 labour hours, ₹150 material expense.
    3. User: "Neha ne ₹200 aur de diye."
       Asha: "₹200 aur mile, ab ₹350 baaki rahenge. Save kar doon?"
       Save payment atomically.

    Final State Validation:
    - Exactly one new order.
    - Two payments totalling ₹500 (₹300 advance + ₹200 second payment).
    - ₹350 outstanding.
    - ₹150 material expense.
    - 3 labour hours.
    - ₹700 earnings after material costs (850 - 150 = 700).
    - Approximately ₹233.33 earnings per hour (700 / 3 = 233.33).
    - No duplicate records.
    """
    db = SessionLocal()
    initial_orders_count = db.query(Order).count()

    # Step 1: Repeat Order Voice Command
    res1 = client.post("/api/voice/turn", json={
        "user_transcript": "Neha ka Diwali wala suit phir se banana hai, full sleeves, ₹850, Saturday delivery, ₹300 advance mila hai.",
    })
    assert res1.status_code == 200
    data1 = res1.json()

    # Handle disambiguation if prompted
    if data1["detected_intent"] == "disambiguate_customer":
        res_dis = client.post("/api/voice/turn", json={
            "session_id": data1["session_id"],
            "user_transcript": "Neha Sharma",
        })
        data1 = res_dis.json()

    assert data1["state"] == "awaiting_confirmation"
    session_id1 = data1["session_id"]
    prev1 = data1["structured_preview"]
    assert prev1["total_amount_rupees"] == 850
    assert prev1["advance_payment_rupees"] == 300
    assert prev1["remaining_dues_rupees"] == 550

    # Confirm step 1
    confirm_res1 = client.post("/api/voice/confirm", json={
        "session_id": session_id1,
        "confirmed": True,
    })
    assert confirm_res1.status_code == 200
    assert confirm_res1.json()["state"] == "success"

    # Verify 1 new order created in DB
    new_orders_count = db.query(Order).count()
    assert new_orders_count == initial_orders_count + 1

    neha_s = db.query(Customer).filter(Customer.name == "Neha Sharma").first()
    new_order = (
        db.query(Order)
        .filter(Order.customer_id == neha_s.id)
        .order_by(Order.created_at.desc())
        .first()
    )
    assert new_order is not None
    assert new_order.total_amount_paise == 85000  # ₹850
    assert new_order.advance_payment_paise == 30000  # ₹300
    assert new_order.remaining_dues_paise == 55000  # ₹550
    assert "Full sleeves" in new_order.specifications

    # Step 2: Record completion and expenses
    res2 = client.post("/api/voice/turn", json={
        "user_transcript": "Neha ka suit ho gaya, teen ghante lage aur ₹150 material mein kharch hue.",
    })
    assert res2.status_code == 200
    data2 = res2.json()
    assert data2["state"] == "awaiting_confirmation"
    session_id2 = data2["session_id"]

    # Confirm step 2
    confirm_res2 = client.post("/api/voice/confirm", json={
        "session_id": session_id2,
        "confirmed": True,
    })
    assert confirm_res2.status_code == 200
    assert confirm_res2.json()["state"] == "success"

    db.refresh(new_order)
    assert new_order.status == "completed"
    assert new_order.labour_hours == 3.0
    assert new_order.material_expense_paise == 15000  # ₹150

    # Step 3: Record second payment
    res3 = client.post("/api/voice/turn", json={
        "user_transcript": "Neha ne ₹200 aur de diye.",
    })
    assert res3.status_code == 200
    data3 = res3.json()
    assert data3["state"] == "awaiting_confirmation"
    assert "350" in data3["speech_text"]  # 550 - 200 = 350
    session_id3 = data3["session_id"]

    # Confirm step 3
    confirm_res3 = client.post("/api/voice/confirm", json={
        "session_id": session_id3,
        "confirmed": True,
    })
    assert confirm_res3.status_code == 200
    assert confirm_res3.json()["state"] == "success"

    db.refresh(new_order)

    # FINAL ACCEPTANCE CRITERIA VERIFICATION:
    # 1. Exactly one new order
    assert db.query(Order).count() == initial_orders_count + 1

    # 2. Two payments totalling ₹500
    order_payments = db.query(Payment).filter(Payment.order_id == new_order.id).all()
    total_paid_paise = sum(p.amount_paise for p in order_payments)
    assert len(order_payments) == 2
    assert total_paid_paise == 50000  # ₹500

    # 3. ₹350 outstanding
    assert new_order.remaining_dues_paise == 35000  # ₹350

    # 4. ₹150 material expense
    assert new_order.material_expense_paise == 15000  # ₹150

    # 5. 3 labour hours
    assert new_order.labour_hours == 3.0

    # 6. ₹700 earnings after material costs
    revenue_rupees = new_order.total_amount_paise / 100.0  # 850
    material_rupees = new_order.material_expense_paise / 100.0  # 150
    earnings_after_material = revenue_rupees - material_rupees
    assert earnings_after_material == 700.0

    # 7. Approximately ₹233.33 earnings per hour
    earnings_per_hour = round(earnings_after_material / new_order.labour_hours, 2)
    assert abs(earnings_per_hour - 233.33) < 0.05

    # 8. No duplicate records
    assert len(db.query(Order).filter(Order.id == new_order.id).all()) == 1

    db.close()


@pytest.mark.parametrize('phrase,days', [
    ('today', 0), ('aaj', 0), ('tomorrow', 1), ('kal', 1),
    ('day after tomorrow', 2), ('parso', 2), ('Saturday', 5),
])
def test_relative_dates_use_india_calendar(phrase, days):
    import datetime
    from zoneinfo import ZoneInfo
    from conversational_engine import resolve_relative_date
    base = datetime.datetime(2026, 11, 30, 23, 30, tzinfo=ZoneInfo('Asia/Kolkata'))
    result = resolve_relative_date(phrase, base)
    assert result.date() == (base + datetime.timedelta(days=days)).date()
    assert result.hour == 18


def test_cancelled_draft_does_not_create_customer():
    with SessionLocal() as db:
        count = db.query(Customer).count()
    draft = client.post('/api/voice/turn', json={
        'user_transcript': 'Kavita Bansal ka blouse 900, Friday delivery',
    }).json()
    assert draft['state'] == 'awaiting_confirmation'
    client.post('/api/voice/confirm', json={'session_id': draft['session_id'], 'confirmed': False})
    with SessionLocal() as db:
        assert db.query(Customer).count() == count


def test_two_orders_in_one_conversation_and_response_replay():
    session_id = 'regression-two-orders'
    for i in range(2):
        request = {'session_id': session_id, 'request_id': f'turn-{i}',
                   'user_transcript': 'Neha Sharma ka suit 850, Friday delivery, 300 advance'}
        draft = client.post('/api/voice/turn', json=request)
        assert draft.json()['state'] == 'awaiting_confirmation'
        assert client.post('/api/voice/turn', json=request).json() == draft.json()
        confirm = {'session_id': session_id, 'confirmed': True, 'request_id': f'confirm-{i}'}
        saved = client.post('/api/voice/confirm', json=confirm)
        assert saved.json()['state'] == 'success'
        assert client.post('/api/voice/confirm', json=confirm).json() == saved.json()
    with SessionLocal() as db:
        new_orders = db.query(Order).filter(Order.idempotency_key.like(f'order-voice-{session_id}-%')).all()
        assert len(new_orders) == 2
        assert sum(len(o.payments) for o in new_orders) == 2


def test_request_id_cannot_be_reused_for_different_input():
    request = {'request_id': 'same-id', 'user_transcript': 'Neha Sharma ka suit 850'}
    assert client.post('/api/voice/turn', json=request).status_code == 200
    request['user_transcript'] = 'Neha Sharma ka suit 950'
    assert client.post('/api/voice/turn', json=request).status_code == 409


def test_invalid_preview_edits_cannot_mutate_records():
    draft = client.post('/api/voice/turn', json={'user_transcript': 'Neha Sharma ka suit 850'}).json()
    with SessionLocal() as db:
        count = db.query(Order).count()
    for overrides in [{'total_amount_rupees': -10}, {'advance_payment_rupees': 900}, {'customer_id': 999}]:
        res = client.post('/api/voice/confirm', json={
            'session_id': draft['session_id'], 'confirmed': True, 'overrides': overrides,
        })
        assert res.status_code == 422
    with SessionLocal() as db:
        assert db.query(Order).count() == count
    # Validation failures leave the original draft usable.
    res = client.post('/api/voice/confirm', json={
        'session_id': draft['session_id'], 'confirmed': True,
        'overrides': {'total_amount_rupees': 900, 'advance_payment_rupees': 300},
    })
    assert res.json()['state'] == 'success'


def test_full_preview_edits_persist_customer_garment_and_delivery():
    draft = client.post('/api/voice/turn', json={'user_transcript': 'Suhanee ka suit 850'}).json()
    sid = draft['session_id']
    res = client.post('/api/voice/confirm', json={
        'session_id': sid,
        'confirmed': True,
        'overrides': {
            'customer_name': 'Neha Aggrawal',
            'garment_type': 'Blouse',
            'specifications': 'Designer neck',
            'total_amount_rupees': 1200,
            'advance_payment_rupees': 400,
            'delivery_day_display': 'Monday',
            'phone_number': '9876543210',
        },
    })
    assert res.status_code == 200
    data = res.json()
    assert data['state'] == 'success'
    with SessionLocal() as db:
        order = db.query(Order).filter(Order.garment_type == 'Blouse').order_by(Order.id.desc()).first()
        assert order is not None
        assert order.specifications == 'Designer neck'
        assert order.total_amount_paise == 120000
        assert order.advance_payment_paise == 40000
        assert order.customer.name == 'Neha Aggrawal'
        assert order.customer.phone == '9876543210'


def test_ambiguous_payment_does_not_choose_another_customer():
    with SessionLocal() as db:
        for name in ['Neha Sharma', 'Neha Verma']:
            customer = db.query(Customer).filter(Customer.name == name).one()
            order = db.query(Order).filter(Order.customer_id == customer.id).first()
            order.remaining_dues_paise = 50000
        db.commit()
    res = client.post('/api/voice/turn', json={'user_transcript': 'Neha ne 200 aur de diye'}).json()
    assert res['state'] == 'awaiting_clarification'
    assert res['detected_intent'] == 'disambiguate_order'
    with SessionLocal() as db:
        count = db.query(Payment).count()
    # Confirming without resolving an order must not execute anything.
    confirm = client.post('/api/voice/confirm', json={'session_id': res['session_id'], 'confirmed': True}).json()
    assert confirm['state'] == 'awaiting_clarification'
    with SessionLocal() as db:
        assert db.query(Payment).count() == count


def test_repeat_order_uses_historical_not_current_measurements():
    from models import CustomerMeasurement
    with SessionLocal() as db:
        customer = db.query(Customer).filter(Customer.name == 'Neha Sharma').one()
        customer.measurements.bust = 44
        customer.measurements.waist = 38
        db.commit()
    draft = client.post('/api/voice/turn', json={
        'user_transcript': 'Neha Sharma ka Diwali wala suit phir se banana hai, full sleeves, 850, Saturday delivery',
    }).json()
    assert draft['structured_preview']['measurements']['bust'] == 36
    assert draft['structured_preview']['measurements']['waist'] == 30
    assert 'full sleeves' in draft['structured_preview']['specifications'].lower()


def test_delivery_query_does_not_substitute_unrelated_dates():
    import datetime
    from analytics_engine import get_current_kolkata_time
    target = get_current_kolkata_time().replace(tzinfo=None) + datetime.timedelta(days=1)
    with SessionLocal() as db:
        db.query(Order).update({'delivery_date': target + datetime.timedelta(days=10)})
        db.commit()
    result = client.post('/api/voice/turn', json={'user_transcript': 'Kal kya deliver karna hai?'}).json()
    assert result['structured_preview']['count'] == 0
    assert result['structured_preview']['names'] == []
    assert '0' in result['speech_text']


def test_payment_retry_is_idempotent_and_bad_customer_is_rejected():
    with SessionLocal() as db:
        order = db.query(Order).filter(Order.remaining_dues_paise >= 20000, Order.status != 'cancelled').first()
        payload = {'customer_id': order.customer_id, 'order_id': order.id,
                   'amount_rupees': 100, 'idempotency_key': 'retry-payment'}
        old_dues = order.remaining_dues_paise
    first = client.post('/api/finance/payments', json=payload)
    assert first.status_code == 200
    assert client.post('/api/finance/payments', json=payload).json() == first.json()
    with SessionLocal() as db:
        assert db.get(Order, payload['order_id']).remaining_dues_paise == old_dues - 10000
    payload.update(idempotency_key='different-payment', customer_id=99999)
    assert client.post('/api/finance/payments', json=payload).status_code == 404


def test_negative_money_and_excess_advance_are_rejected():
    with SessionLocal() as db:
        customer_id = db.query(Customer).first().id
    assert client.post('/api/finance/payments', json={'customer_id': customer_id, 'amount_rupees': -1}).status_code == 422
    request = {'customer_id': customer_id, 'garment_type': 'Suit',
               'total_amount_rupees': 500, 'advance_payment_rupees': 600,
               'delivery_date': '2026-12-05T18:00:00'}
    assert client.post('/api/orders', json=request).status_code == 422


def test_rupees_round_to_integer_paise():
    from schemas import rupees_to_paise
    assert rupees_to_paise(1.005) == 101
    assert rupees_to_paise(850.25) == 85025


def test_invalid_audio_is_reported_as_failure():
    res = client.post('/api/voice/transcribe', files={'file': ('invalid.wav', b'x' * 120, 'audio/wav')})
    assert res.status_code == 422


def test_pending_orders_do_not_inflate_historical_hourly_earnings():
    before = client.get('/api/analytics/profitability').json()
    with SessionLocal() as db:
        customer_id = db.query(Customer).first().id
    result = client.post('/api/orders', json={
        'customer_id': customer_id, 'garment_type': 'Suit',
        'total_amount_rupees': 100000, 'delivery_date': '2026-12-05T18:00:00',
    })
    assert result.status_code == 200
    assert client.get('/api/analytics/profitability').json() == before


def test_completion_asks_for_missing_hours_and_costs():
    draft = client.post('/api/voice/turn', json={
        'user_transcript': 'Neha Sharma ka suit 850, Friday delivery', 'preferred_language': 'English',
    }).json()
    sid = draft['session_id']
    client.post('/api/voice/confirm', json={'session_id': sid, 'confirmed': True})
    def turn(text):
        return client.post('/api/voice/turn', json={'session_id': sid, 'user_transcript': text}).json()
    res = turn('Neha ka suit ho gaya')
    assert res['state'] == 'awaiting_clarification'
    assert 'hours' in res['display_text']
    res = turn('3')
    assert res['state'] == 'awaiting_clarification'
    assert 'materials' in res['display_text']
    res = turn('0')
    assert res['state'] == 'awaiting_confirmation'
    assert res['structured_preview']['labour_hours'] == 3
    assert res['structured_preview']['material_expense_rupees'] == 0
    assert res['confidence'] is None


def test_small_and_fractional_amounts_are_not_confused_with_hours():
    from conversational_engine import extract_money_amounts, ConversationalEngine
    assert extract_money_amounts('3 ghante, ₹1.50 material') == [1.5]
    assert extract_money_amounts('0 rupaye material') == [0]
    with SessionLocal() as db:
        total, advance, dues = ConversationalEngine(db)._extract_financials('850.25 total, 100.25 advance')
    assert total == 850.25
    assert advance == 100.25
    assert dues == 750


def test_order_advisor_underpricing_and_capacity_warnings():
    import datetime
    # 1. Underpriced test: Suit for Rs. 200 (way below historical average of Rs. 850 and target Rs. 200/hr)
    res_under = client.post('/api/analytics/order-advisor', json={
        'garment_type': 'Suit',
        'total_amount_rupees': 200.0,
        'material_expense_rupees': 50.0,
        'delivery_date': '2026-12-10T00:00:00Z',
    })
    assert res_under.status_code == 200
    data_under = res_under.json()
    assert data_under['pricing']['is_underpriced'] is True
    assert data_under['pricing']['status'] == 'underpriced'
    assert 'Too cheap' in data_under['pricing']['title'] or 'दाम बहुत कम' in data_under['pricing']['title_hi']
    assert data_under['pricing']['recommended_price_rupees'] > 200

    # 2. Profitable test: Lehenga for Rs. 4000
    res_profit = client.post('/api/analytics/order-advisor', json={
        'garment_type': 'Lehenga',
        'total_amount_rupees': 4000.0,
        'material_expense_rupees': 500.0,
        'delivery_date': '2026-12-25T00:00:00Z',
    })
    assert res_profit.status_code == 200
    data_profit = res_profit.json()
    assert data_profit['pricing']['status'] == 'profitable'
    assert data_profit['pricing']['is_underpriced'] is False

    # 3. Capacity overload test: Order due immediately with 0 time
    res_overload = client.post('/api/analytics/order-advisor', json={
        'garment_type': 'Suit',
        'total_amount_rupees': 850.0,
        'delivery_date': datetime.datetime.utcnow().isoformat(),
    })
    assert res_overload.status_code == 200
    data_overload = res_overload.json()
    assert data_overload['capacity']['status'] in ['overbooked', 'tight']
