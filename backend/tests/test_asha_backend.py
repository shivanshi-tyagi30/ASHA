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
    assert data2["state"] == "awaiting_confirmation"
    assert "Neha Sharma" in data2["display_text"]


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
    assert "Kaunsa gala" in data["speech_text"]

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
        assert res.json()["confidence"] >= 0.8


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
