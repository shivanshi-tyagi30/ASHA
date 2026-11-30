import os
import io
import hashlib
import threading
import json
import datetime
from typing import List, Optional, Dict, Any
from fastapi import FastAPI, Depends, HTTPException, Query, Response, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import or_, desc, inspect

from database import engine, Base, get_db
from models import (
    VoiceRequestReceipt,
    Customer,
    CustomerMeasurement,
    CustomerPreference,
    Order,
    HistoricalMeasurementSnapshot,
    Payment,
    Expense,
    LabourRecord,
    PersonalisedVocabulary,
    Reminder,
    BusinessProfile,
)
from schemas import (
    paise_to_rupees,
    rupees_to_paise,
    CustomerCreate,
    CustomerUpdate,
    CustomerResponse,
    CustomerDetailResponse,
    CustomerMeasurementBase,
    OrderCreate,
    OrderUpdate,
    OrderResponse,
    PaymentCreate,
    PaymentResponse,
    ExpenseCreate,
    ExpenseResponse,
    LabourRecordCreate,
    LabourRecordResponse,
    ReminderCreate,
    ReminderUpdate,
    ReminderResponse,
    VocabularyCreate,
    VocabularyResponse,
    BusinessProfileResponse,
    BusinessProfileUpdate,
    CategoryProfitabilityItem,
    UnderpricingAlert,
    WorkloadCapacityCheckRequest,
    WorkloadCapacityCheckResponse,
    PricingRecommendationRequest,
    PricingRecommendationResponse,
    WhatIfSimulationRequest,
    WhatIfSimulationResponse,
    RetentionMetricsResponse,
    DailyBriefingResponse,
    DashboardStatsResponse,
    OrderAdvisorRequest,
    OrderAdvisorResponse,
    VoiceTurnRequest,
    VoiceTurnResponse,
    VoiceConfirmRequest,
)
from conversational_engine import ConversationalEngine
from voice_assistant import VoiceAssistant
from voice_presenter import present
from models import ConversationSession
from voice_providers import synthesize, capabilities, SpeechUnavailable
from pydantic import BaseModel, Field
from typing import Literal
from analytics_engine import (
    calculate_category_profitability,
    get_underpricing_alerts,
    check_workload_capacity,
    calculate_pricing_recommendation,
    simulate_what_if_pricing,
    get_customer_retention_metrics,
    get_daily_briefing,
    get_dashboard_summary,
    get_business_profile,
    get_order_advisor,
)
from excel_export import create_excel_report
from seed_data import seed_database, reset_database

# Seed only a new database. Restarting after an explicit data clear must not
# silently recreate fictional business records. Demo reset remains explicit.
_new_database = not inspect(engine).has_table("customers")
Base.metadata.create_all(bind=engine)
if _new_database:
    seed_database()

app = FastAPI(
    title="Asha — Multilingual Voice-First Platform API",
    description="Backend API for Asha — Tailoring Micro-Enterprise Intelligence Platform",
    version="1.0.0",
)

# Enable CORS for frontend development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health_check():
    return {
        "status": "healthy",
        "app": "Asha",
        "timestamp": datetime.datetime.utcnow().isoformat(),
        "mode": "live_or_deterministic_demo",
    }


# ---------------- VOICE ASSISTANT ENDPOINTS ----------------
# The supported demo is one process/one user. Serialize voice commands so two
# overlapping clicks cannot execute the same request before its receipt exists.
_voice_request_lock = threading.Lock()


def replay_voice_request(req, operation, db, execute):
    with _voice_request_lock:
        return _execute_voice_request(req, operation, db, execute)


def _execute_voice_request(req, operation, db, execute):
    fingerprint = hashlib.sha256((operation + req.model_dump_json()).encode()).hexdigest()
    if req.request_id:
        receipt = db.get(VoiceRequestReceipt, req.request_id)
        if receipt:
            # Confirmation language was added after the first local release.
            # Accept its old signature so an unfinished pre-upgrade retry still
            # replays the saved result instead of inviting a duplicate payment.
            legacy = hashlib.sha256((operation + req.model_dump_json(exclude={'preferred_language'})).encode()).hexdigest() if operation == 'confirm' else fingerprint
            if receipt.fingerprint not in (fingerprint, legacy):
                raise HTTPException(409, "Request ID already used for a different action")
            return VoiceTurnResponse.model_validate_json(receipt.response_json)
    response = execute()
    if req.request_id and response.state != "error":
        db.add(VoiceRequestReceipt(request_id=req.request_id, fingerprint=fingerprint,
                                   response_json=response.model_dump_json()))
        db.commit()
    return response


@app.post("/api/voice/turn", response_model=VoiceTurnResponse)
def handle_voice_turn(req: VoiceTurnRequest, db: Session = Depends(get_db)):
    assistant = VoiceAssistant(db)
    return replay_voice_request(req, "turn", db, lambda: assistant.turn(
        req.user_transcript, req.session_id, req.preferred_language,
    ))


@app.post("/api/voice/confirm", response_model=VoiceTurnResponse)
def handle_voice_confirm(req: VoiceConfirmRequest, db: Session = Depends(get_db)):
    assistant = VoiceAssistant(db)
    return replay_voice_request(req, "confirm", db, lambda: assistant.confirm(
        req.session_id, req.confirmed, req.overrides, req.preferred_language,
    ))


class SpeechRequest(BaseModel):
    text: str = Field(min_length=1, max_length=1800)
    language: Literal['English', 'Hindi', 'Hinglish'] = 'Hinglish'
    rate: float = Field(default=1.0, ge=0.5, le=1.5)


@app.get('/api/voice/capabilities')
def voice_capabilities():
    return capabilities()


@app.get('/api/voice/briefing', response_model=VoiceTurnResponse)
def spoken_briefing(language: str = 'Hinglish', db: Session = Depends(get_db)):
    briefing = get_daily_briefing(db)
    response = VoiceTurnResponse(session_id='briefing', detected_intent='daily_briefing', display_text='', speech_text='',
        state='ready', structured_preview={'kind': 'briefing', 'deliveries': briefing.urgent_deliveries_count,
            'overdue': briefing.overdue_deliveries_count, 'dues': briefing.pending_payments_total_rupees})
    return present(response, language)


@app.post('/api/voice/speak')
def voice_speak(req: SpeechRequest):
    try:
        return Response(content=synthesize(req.text, req.language, req.rate), media_type='audio/mpeg',
            headers={'Cache-Control': 'no-store'})
    except SpeechUnavailable:
        raise HTTPException(503, 'Cloud speech is unavailable. Browser speech can be used.')


@app.post("/api/voice/transcribe")
async def transcribe_audio_file(
    file: UploadFile = File(...),
    language: str = Form("en-IN"),
):
    """Server-side audio transcription fallback for browsers/environments where browser SpeechRecognition is blocked."""
    try:
        import speech_recognition as sr
        contents = await file.read()
        if len(contents) < 100:
            return {"transcript": "", "status": "no_audio", "message": "Audio file too small"}

        buf = io.BytesIO(contents)
        r = sr.Recognizer()
        with sr.AudioFile(buf) as source:
            audio = r.record(source)

        target_lang = "hi-IN" if language == "hi-IN" else "en-IN"
        transcript = ""
        try:
            transcript = r.recognize_google(audio, language=target_lang)
        except sr.UnknownValueError:
            alt_lang = "hi-IN" if target_lang == "en-IN" else "en-IN"
            try:
                transcript = r.recognize_google(audio, language=alt_lang)
            except Exception:
                transcript = ""
        except Exception:
            transcript = ""

        return {"transcript": transcript.strip(), "status": "success" if transcript.strip() else "no_speech"}
    except ImportError:
        raise HTTPException(503, "Server transcription unavailable. Use browser dictation or typing.")
    except Exception:
        raise HTTPException(422, "Audio could not be transcribed. Use a valid WAV file or type your message.")


# ---------------- DASHBOARD SUMMARY ----------------
@app.get("/api/dashboard", response_model=DashboardStatsResponse)
def get_dashboard(db: Session = Depends(get_db)):
    return get_dashboard_summary(db)


# ---------------- ORDERS ENDPOINTS ----------------
def _format_order_response(o: Order) -> OrderResponse:
    total_rupees = paise_to_rupees(o.total_amount_paise)
    mat_rupees = paise_to_rupees(o.material_expense_paise)
    earnings_after_mat = round(total_rupees - mat_rupees, 2)
    labour_h = o.labour_hours or 0.0
    rate = round(earnings_after_mat / labour_h, 2) if labour_h > 0 else 0.0

    meas = None
    if o.historical_measurements:
        try:
            import json
            meas = json.loads(o.historical_measurements.snapshot_json)
        except Exception:
            meas = None

    paid_paise = sum(p.amount_paise for p in o.payments) if o.payments else max(0, o.total_amount_paise - o.remaining_dues_paise)
    paid_rupees = paise_to_rupees(paid_paise)

    return OrderResponse(
        id=o.id,
        order_number=o.order_number,
        customer_id=o.customer_id,
        customer_name=o.customer.name,
        garment_type=o.garment_type,
        specifications=o.specifications,
        design_preferences=o.design_preferences,
        total_amount_rupees=total_rupees,
        advance_payment_rupees=paise_to_rupees(o.advance_payment_paise),
        remaining_dues_rupees=paise_to_rupees(o.remaining_dues_paise),
        paid_amount_rupees=paid_rupees,
        material_expense_rupees=mat_rupees,
        earnings_after_material_costs_rupees=earnings_after_mat,
        labour_hours=labour_h,
        earnings_per_hour_rupees=rate,
        delivery_date=o.delivery_date,
        status=o.status,
        work_progress_pct=o.work_progress_pct,
        cancellation_reason=o.cancellation_reason,
        refund_amount_rupees=paise_to_rupees(o.refund_amount_paise or 0),
        historical_measurements=meas,
        created_at=o.created_at,
        updated_at=o.updated_at,
    )


@app.get("/api/orders", response_model=List[OrderResponse])
def get_orders(
    status: Optional[str] = None,
    customer_id: Optional[int] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db),
):
    query = db.query(Order).join(Customer)
    if status and status != "all":
        query = query.filter(Order.status == status)
    if customer_id:
        query = query.filter(Order.customer_id == customer_id)
    if search:
        s = f"%{search}%"
        query = query.filter(
            or_(
                Order.order_number.ilike(s),
                Order.garment_type.ilike(s),
                Order.specifications.ilike(s),
                Customer.name.ilike(s),
            )
        )
    orders = query.order_by(Order.delivery_date.asc()).all()
    return [_format_order_response(o) for o in orders]


@app.get("/api/orders/{order_id}", response_model=OrderResponse)
def get_order_by_id(order_id: int, db: Session = Depends(get_db)):
    o = db.query(Order).filter(Order.id == order_id).first()
    if not o:
        raise HTTPException(status_code=404, detail="Order not found")
    return _format_order_response(o)


@app.post("/api/orders", response_model=OrderResponse)
def create_order(req: OrderCreate, db: Session = Depends(get_db)):
    if req.advance_payment_rupees > req.total_amount_rupees:
        raise HTTPException(422, "Advance cannot exceed the agreed total")
    # Check idempotency
    if req.idempotency_key:
        existing = db.query(Order).filter(Order.idempotency_key == req.idempotency_key).first()
        if existing:
            return _format_order_response(existing)

    customer = db.query(Customer).filter(Customer.id == req.customer_id).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")

    order_count = db.query(Order).count() + 1
    order_num = f"ORD-{datetime.datetime.utcnow().strftime('%Y%m%d')}-{order_count:03d}"

    tot_paise = rupees_to_paise(req.total_amount_rupees)
    adv_paise = rupees_to_paise(req.advance_payment_rupees)
    rem_paise = max(0, tot_paise - adv_paise)
    mat_paise = rupees_to_paise(req.material_expense_rupees)

    order = Order(
        order_number=order_num,
        customer_id=customer.id,
        garment_type=req.garment_type,
        specifications=req.specifications,
        design_preferences=req.design_preferences,
        total_amount_paise=tot_paise,
        advance_payment_paise=adv_paise,
        remaining_dues_paise=rem_paise,
        material_expense_paise=mat_paise,
        labour_hours=req.labour_hours,
        delivery_date=req.delivery_date,
        status=req.status or "pending",
        work_progress_pct=req.work_progress_pct,
        idempotency_key=req.idempotency_key,
    )
    db.add(order)
    db.flush()

    # Save historical snapshot
    import json
    snapshot_data = req.custom_measurements_snapshot
    if not snapshot_data and customer.measurements:
        m = customer.measurements
        snapshot_data = {
            "bust": m.bust, "waist": m.waist, "hips": m.hips,
            "length": m.length, "sleeves": m.sleeves, "shoulder": m.shoulder
        }
    if snapshot_data:
        db.add(
            HistoricalMeasurementSnapshot(
                order_id=order.id,
                snapshot_json=json.dumps(snapshot_data),
            )
        )

    # Save advance payment record
    if adv_paise > 0:
        db.add(
            Payment(
                order_id=order.id,
                customer_id=customer.id,
                amount_paise=adv_paise,
                payment_method="Cash",
                notes="Advance payment on booking",
            )
        )

    # Mark customer as repeat if they now have > 1 order
    if len(customer.orders) > 1:
        customer.is_repeat = True

    db.commit()
    db.refresh(order)
    return _format_order_response(order)


@app.put("/api/orders/{order_id}", response_model=OrderResponse)
def update_order(order_id: int, req: OrderUpdate, db: Session = Depends(get_db)):
    o = db.query(Order).filter(Order.id == order_id).first()
    if not o:
        raise HTTPException(status_code=404, detail="Order not found")

    if req.garment_type is not None:
        o.garment_type = req.garment_type
    if req.specifications is not None:
        o.specifications = req.specifications
    if req.design_preferences is not None:
        o.design_preferences = req.design_preferences
    if req.total_amount_rupees is not None:
        o.total_amount_paise = rupees_to_paise(req.total_amount_rupees)
        o.remaining_dues_paise = max(0, o.total_amount_paise - o.advance_payment_paise)
    if req.material_expense_rupees is not None:
        o.material_expense_paise = rupees_to_paise(req.material_expense_rupees)
    if req.labour_hours is not None:
        o.labour_hours = req.labour_hours
    if req.delivery_date is not None:
        o.delivery_date = req.delivery_date
    if req.status is not None:
        o.status = req.status
        if req.status == "completed":
            o.work_progress_pct = 100
    if req.work_progress_pct is not None:
        o.work_progress_pct = req.work_progress_pct
    if req.cancellation_reason is not None:
        o.cancellation_reason = req.cancellation_reason
    if req.refund_amount_rupees is not None:
        o.refund_amount_paise = rupees_to_paise(req.refund_amount_rupees)

    db.commit()
    db.refresh(o)
    return _format_order_response(o)


@app.post("/api/orders/{order_id}/reschedule", response_model=OrderResponse)
def reschedule_order(order_id: int, new_delivery_date: datetime.datetime = Query(...), db: Session = Depends(get_db)):
    o = db.query(Order).filter(Order.id == order_id).first()
    if not o:
        raise HTTPException(status_code=404, detail="Order not found")
    o.delivery_date = new_delivery_date
    db.commit()
    db.refresh(o)
    return _format_order_response(o)


@app.post("/api/orders/{order_id}/cancel", response_model=OrderResponse)
def cancel_order(
    order_id: int,
    reason: str = Query("Customer request"),
    refund_amount_rupees: float = Query(0.0, ge=0, allow_inf_nan=False),
    db: Session = Depends(get_db),
):
    o = db.query(Order).filter(Order.id == order_id).first()
    if not o:
        raise HTTPException(status_code=404, detail="Order not found")
    returned = rupees_to_paise(refund_amount_rupees)
    if returned > sum(payment.amount_paise for payment in o.payments):
        raise HTTPException(422, "Returned money cannot exceed the recorded payments")
    if o.status == 'cancelled':
        if returned != (o.refund_amount_paise or 0):
            raise HTTPException(409, "This order is already cancelled; its return record has not been changed")
        return _format_order_response(o)
    o.status = "cancelled"
    o.cancellation_reason = reason
    o.refund_amount_paise = returned
    o.remaining_dues_paise = 0
    for reminder in db.query(Reminder).filter(Reminder.order_id == o.id, Reminder.status == 'pending'):
        reminder.status = 'dismissed'
    db.commit()
    db.refresh(o)
    return _format_order_response(o)


# ---------------- CUSTOMERS ENDPOINTS ----------------
def _format_customer_response(c: Customer) -> CustomerResponse:
    total_spent = sum(paise_to_rupees(o.total_amount_paise) for o in c.orders if o.status != "cancelled")
    dues = sum(paise_to_rupees(o.remaining_dues_paise) for o in c.orders if o.status != "cancelled")
    last_order = max((o.created_at for o in c.orders), default=None)
    return CustomerResponse(
        id=c.id,
        name=c.name,
        phone=c.phone,
        address=c.address,
        notes=c.notes,
        is_repeat=c.is_repeat or len(c.orders) > 1,
        created_at=c.created_at,
        updated_at=c.updated_at,
        total_orders_count=len(c.orders),
        total_spent_rupees=round(total_spent, 2),
        outstanding_dues_rupees=round(dues, 2),
        last_order_date=last_order,
    )


@app.get("/api/customers", response_model=List[CustomerResponse])
def get_customers(search: Optional[str] = None, db: Session = Depends(get_db)):
    query = db.query(Customer)
    if search:
        s = f"%{search}%"
        query = query.filter(or_(Customer.name.ilike(s), Customer.phone.ilike(s), Customer.address.ilike(s)))
    customers = query.order_by(Customer.name.asc()).all()
    return [_format_customer_response(c) for c in customers]


@app.get("/api/customers/{customer_id}", response_model=CustomerDetailResponse)
def get_customer_by_id(customer_id: int, db: Session = Depends(get_db)):
    c = db.query(Customer).filter(Customer.id == customer_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Customer not found")

    base = _format_customer_response(c)
    meas = None
    if c.measurements:
        meas = c.measurements
    prefs = c.preferences or []

    return CustomerDetailResponse(
        **base.dict(),
        measurements=meas,
        preferences=prefs,
    )


@app.post("/api/customers", response_model=CustomerResponse)
def create_customer(req: CustomerCreate, db: Session = Depends(get_db)):
    c = Customer(
        name=req.name,
        phone=req.phone,
        address=req.address,
        notes=req.notes,
    )
    db.add(c)
    db.flush()

    if req.measurements:
        m = CustomerMeasurement(
            customer_id=c.id,
            **req.measurements.dict(),
        )
        db.add(m)

    if req.preferences:
        for p in req.preferences:
            pref = CustomerPreference(customer_id=c.id, **p.dict())
            db.add(pref)

    db.commit()
    db.refresh(c)
    return _format_customer_response(c)


@app.put("/api/customers/{customer_id}/measurements", response_model=CustomerDetailResponse)
def update_customer_measurements(customer_id: int, req: CustomerMeasurementBase, db: Session = Depends(get_db)):
    c = db.query(Customer).filter(Customer.id == customer_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Customer not found")

    if c.measurements:
        for key, val in req.dict(exclude_unset=True).items():
            setattr(c.measurements, key, val)
    else:
        m = CustomerMeasurement(customer_id=c.id, **req.dict())
        db.add(m)

    db.commit()
    return get_customer_by_id(customer_id, db)


# ---------------- FINANCE & EXPENSES ENDPOINTS ----------------
@app.get("/api/finance/summary")
def get_finance_summary(db: Session = Depends(get_db)):
    orders = db.query(Order).filter(Order.status != "cancelled").all()
    completed_orders = [o for o in orders if o.status in ["completed", "delivered"]]

    agreed_value = sum(paise_to_rupees(o.total_amount_paise) for o in orders)
    completed_rev = sum(paise_to_rupees(o.total_amount_paise) for o in completed_orders)

    payments = db.query(Payment).all()
    cash_received = sum(paise_to_rupees(p.amount_paise) for p in payments)

    unpaid_orders = [o for o in orders if o.remaining_dues_paise > 0]
    outstanding_dues = sum(paise_to_rupees(o.remaining_dues_paise) for o in unpaid_orders)

    now = datetime.datetime.utcnow()
    overdue_orders = [o for o in unpaid_orders if o.delivery_date < now]
    overdue_dues = sum(paise_to_rupees(o.remaining_dues_paise) for o in overdue_orders)

    # Cancelling work does not undo money already spent on its materials.
    all_orders = db.query(Order).all()
    material_expenses = sum(paise_to_rupees(o.material_expense_paise) for o in all_orders)
    cash_returned = sum(paise_to_rupees(o.refund_amount_paise or 0) for o in all_orders)

    general_expenses = db.query(Expense).filter(or_(Expense.order_id == None, Expense.category != 'Material')).all()
    other_expenses = sum(paise_to_rupees(e.amount_paise) for e in general_expenses)

    total_recorded_costs = material_expenses + other_expenses
    earnings_after_costs = round(completed_rev - total_recorded_costs, 2)

    total_labour_hours = sum(o.labour_hours or 0.0 for o in completed_orders)
    earnings_per_hour = (
        round(earnings_after_costs / total_labour_hours, 2)
        if total_labour_hours > 0
        else 0.0
    )

    return {
        "agreed_order_value_rupees": round(agreed_value, 2),
        "completed_revenue_rupees": round(completed_rev, 2),
        "actual_cash_received_rupees": round(cash_received, 2),
        "cash_returned_rupees": round(cash_returned, 2),
        "cash_after_returns_rupees": round(cash_received - cash_returned, 2),
        "outstanding_payments_rupees": round(outstanding_dues, 2),
        "overdue_payments_rupees": round(overdue_dues, 2),
        "material_expenses_rupees": round(material_expenses, 2),
        "other_recorded_expenses_rupees": round(other_expenses, 2),
        "earnings_after_recorded_costs_rupees": earnings_after_costs,
        "total_labour_hours_logged": round(total_labour_hours, 2),
        "earnings_per_working_hour_rupees": earnings_per_hour,
        "terminology_notes": {
            "earnings_after_costs": "Agreed completed revenue minus recorded materials and general overhead. Not labeled net profit.",
            "cash_received": "Actual realized cash or UPI payments recorded in ledger."
        }
    }


@app.post("/api/finance/payments", response_model=PaymentResponse)
def record_payment(req: PaymentCreate, db: Session = Depends(get_db)):
    if req.idempotency_key:
        existing = db.query(Payment).filter(Payment.idempotency_key == req.idempotency_key).first()
        if existing:
            if existing.customer_id != req.customer_id or existing.order_id != req.order_id or existing.amount_paise != rupees_to_paise(req.amount_rupees):
                raise HTTPException(409, "Payment key already used with different details")
            return PaymentResponse(id=existing.id, order_id=existing.order_id, customer_id=existing.customer_id,
                amount_rupees=paise_to_rupees(existing.amount_paise), payment_method=existing.payment_method,
                payment_date=existing.payment_date, notes=existing.notes)
    if not db.get(Customer, req.customer_id):
        raise HTTPException(404, "Customer not found")
    pay_paise = rupees_to_paise(req.amount_rupees)
    if pay_paise <= 0:
        raise HTTPException(422, "Payment must be positive")
    order = db.get(Order, req.order_id) if req.order_id else None
    if req.order_id and not order:
        raise HTTPException(404, "Order not found")
    if order:
        if order.customer_id != req.customer_id or order.status == "cancelled":
            raise HTTPException(422, "Payment does not match an active customer order")
        if pay_paise > order.remaining_dues_paise:
            raise HTTPException(422, "Payment cannot exceed remaining dues")
        order.remaining_dues_paise -= pay_paise

    payment = Payment(
        customer_id=req.customer_id,
        order_id=order.id if order else None,
        amount_paise=pay_paise,
        payment_method=req.payment_method,
        notes=req.notes,
        idempotency_key=req.idempotency_key,
    )
    db.add(payment)
    db.commit()
    db.refresh(payment)

    return PaymentResponse(
        id=payment.id,
        order_id=payment.order_id,
        customer_id=payment.customer_id,
        amount_rupees=paise_to_rupees(payment.amount_paise),
        payment_method=payment.payment_method,
        payment_date=payment.payment_date,
        notes=payment.notes,
    )


@app.get("/api/finance/payments", response_model=List[PaymentResponse])
def get_payments(customer_id: Optional[int] = None, db: Session = Depends(get_db)):
    query = db.query(Payment)
    if customer_id:
        query = query.filter(Payment.customer_id == customer_id)
    payments = query.order_by(Payment.payment_date.desc()).all()
    return [
        PaymentResponse(
            id=p.id,
            order_id=p.order_id,
            customer_id=p.customer_id,
            amount_rupees=paise_to_rupees(p.amount_paise),
            payment_method=p.payment_method,
            payment_date=p.payment_date,
            notes=p.notes,
        )
        for p in payments
    ]


@app.post("/api/finance/expenses", response_model=ExpenseResponse)
def record_expense(req: ExpenseCreate, db: Session = Depends(get_db)):
    expense = Expense(
        order_id=req.order_id,
        category=req.category,
        description=req.description,
        amount_paise=rupees_to_paise(req.amount_rupees),
        expense_date=req.expense_date or datetime.datetime.utcnow(),
    )
    db.add(expense)

    # If associated with an order, increment order's material expense
    if req.order_id and req.category == "Material":
        o = db.query(Order).filter(Order.id == req.order_id).first()
        if o:
            o.material_expense_paise += rupees_to_paise(req.amount_rupees)

    db.commit()
    db.refresh(expense)

    return ExpenseResponse(
        id=expense.id,
        order_id=expense.order_id,
        category=expense.category,
        description=expense.description,
        amount_rupees=paise_to_rupees(expense.amount_paise),
        expense_date=expense.expense_date,
    )


@app.get("/api/finance/expenses", response_model=List[ExpenseResponse])
def get_expenses(db: Session = Depends(get_db)):
    expenses = db.query(Expense).order_by(Expense.expense_date.desc()).all()
    return [
        ExpenseResponse(
            id=e.id,
            order_id=e.order_id,
            category=e.category,
            description=e.description,
            amount_rupees=paise_to_rupees(e.amount_paise),
            expense_date=e.expense_date,
        )
        for e in expenses
    ]


# ---------------- BUSINESS INTELLIGENCE ENDPOINTS ----------------
@app.get("/api/analytics/profitability", response_model=List[CategoryProfitabilityItem])
def get_profitability(db: Session = Depends(get_db)):
    return calculate_category_profitability(db)


@app.get("/api/analytics/underpricing", response_model=List[UnderpricingAlert])
def get_underpricing(db: Session = Depends(get_db)):
    return get_underpricing_alerts(db)


@app.post("/api/analytics/capacity", response_model=WorkloadCapacityCheckResponse)
def check_capacity(req: WorkloadCapacityCheckRequest, db: Session = Depends(get_db)):
    return check_workload_capacity(
        db,
        target_date=req.target_date,
        garment_type=req.additional_garment_type,
        quantity=req.additional_quantity,
    )


@app.post("/api/analytics/pricing-recommendation", response_model=PricingRecommendationResponse)
def get_pricing_recommendation(req: PricingRecommendationRequest, db: Session = Depends(get_db)):
    return calculate_pricing_recommendation(
        db,
        garment_type=req.garment_type,
        material_expense_rupees=req.material_expense_rupees,
        estimated_labour_hours=req.estimated_labour_hours,
        desired_hourly_rate_rupees=req.desired_hourly_earnings_rupees,
        additional_overhead_rupees=req.additional_overhead_rupees,
    )


@app.post("/api/analytics/what-if", response_model=WhatIfSimulationResponse)
def run_what_if(req: WhatIfSimulationRequest, db: Session = Depends(get_db)):
    return simulate_what_if_pricing(
        db,
        garment_type=req.garment_type,
        current_price_rupees=req.current_price_rupees,
        new_price_rupees=req.new_price_rupees,
        historical_monthly_volume=req.historical_monthly_volume,
    )


@app.post("/api/analytics/order-advisor", response_model=OrderAdvisorResponse)
def get_order_advisor_endpoint(req: OrderAdvisorRequest, db: Session = Depends(get_db)):
    deliv_dt = None
    if req.delivery_date:
        try:
            deliv_dt = datetime.datetime.fromisoformat(req.delivery_date.replace("Z", "+00:00"))
        except Exception:
            deliv_dt = None
    return get_order_advisor(
        db,
        garment_type=req.garment_type,
        total_amount_rupees=req.total_amount_rupees,
        material_expense_rupees=req.material_expense_rupees,
        delivery_date=deliv_dt,
    )


@app.get("/api/analytics/retention", response_model=RetentionMetricsResponse)
def get_retention(inactive_days: int = 45, db: Session = Depends(get_db)):
    return get_customer_retention_metrics(db, inactive_threshold_days=inactive_days)


@app.get("/api/analytics/daily-briefing", response_model=DailyBriefingResponse)
def get_briefing(db: Session = Depends(get_db)):
    return get_daily_briefing(db)


# ---------------- REMINDERS ENDPOINTS ----------------
@app.get("/api/reminders", response_model=List[ReminderResponse])
def get_reminders(db: Session = Depends(get_db)):
    rems = db.query(Reminder).order_by(Reminder.due_date.asc()).all()
    results = []
    for r in rems:
        results.append(
            ReminderResponse(
                id=r.id,
                customer_id=r.customer_id,
                order_id=r.order_id,
                reminder_type=r.reminder_type,
                title=r.title,
                message=r.message,
                draft_whatsapp_text=r.draft_whatsapp_text,
                due_date=r.due_date,
                status=r.status,
                customer_name=r.customer.name if r.customer else None,
                order_number=r.order.order_number if r.order else None,
                created_at=r.created_at,
            )
        )
    return results


@app.post("/api/reminders", response_model=ReminderResponse)
def create_reminder(req: ReminderCreate, db: Session = Depends(get_db)):
    r = Reminder(
        customer_id=req.customer_id,
        order_id=req.order_id,
        reminder_type=req.reminder_type,
        title=req.title,
        message=req.message,
        draft_whatsapp_text=req.draft_whatsapp_text,
        due_date=req.due_date,
        status="pending",
    )
    db.add(r)
    db.commit()
    db.refresh(r)
    return ReminderResponse(
        id=r.id,
        customer_id=r.customer_id,
        order_id=r.order_id,
        reminder_type=r.reminder_type,
        title=r.title,
        message=r.message,
        draft_whatsapp_text=r.draft_whatsapp_text,
        due_date=r.due_date,
        status=r.status,
        customer_name=r.customer.name if r.customer else None,
        order_number=r.order.order_number if r.order else None,
        created_at=r.created_at,
    )


@app.put("/api/reminders/{reminder_id}/status", response_model=ReminderResponse)
def update_reminder_status(reminder_id: int, req: ReminderUpdate, db: Session = Depends(get_db)):
    r = db.query(Reminder).filter(Reminder.id == reminder_id).first()
    if not r:
        raise HTTPException(status_code=404, detail="Reminder not found")
    r.status = req.status
    db.commit()
    db.refresh(r)
    return ReminderResponse(
        id=r.id,
        customer_id=r.customer_id,
        order_id=r.order_id,
        reminder_type=r.reminder_type,
        title=r.title,
        message=r.message,
        draft_whatsapp_text=r.draft_whatsapp_text,
        due_date=r.due_date,
        status=r.status,
        customer_name=r.customer.name if r.customer else None,
        order_number=r.order.order_number if r.order else None,
        created_at=r.created_at,
    )


# ---------------- VOCABULARY ENDPOINTS ----------------
@app.get("/api/vocabulary", response_model=List[VocabularyResponse])
def get_vocabularies(db: Session = Depends(get_db)):
    vocabs = db.query(PersonalisedVocabulary).order_by(PersonalisedVocabulary.created_at.desc()).all()
    return [
        VocabularyResponse(
            id=v.id,
            term=v.term,
            definition_description=v.definition_description,
            customer_id=v.customer_id,
            customer_name=v.customer.name if v.customer else None,
            reference_photo_url=v.reference_photo_url,
            created_at=v.created_at,
        )
        for v in vocabs
    ]


@app.post("/api/vocabulary", response_model=VocabularyResponse)
def create_vocabulary(req: VocabularyCreate, db: Session = Depends(get_db)):
    v = PersonalisedVocabulary(
        term=req.term.lower().strip(),
        definition_description=req.definition_description,
        customer_id=req.customer_id,
        reference_photo_url=req.reference_photo_url,
    )
    db.add(v)
    db.commit()
    db.refresh(v)
    return VocabularyResponse(
        id=v.id,
        term=v.term,
        definition_description=v.definition_description,
        customer_id=v.customer_id,
        customer_name=v.customer.name if v.customer else None,
        reference_photo_url=v.reference_photo_url,
        created_at=v.created_at,
    )


# ---------------- SETTINGS & PROFILE ----------------
@app.get("/api/settings/profile", response_model=BusinessProfileResponse)
def get_profile(db: Session = Depends(get_db)):
    p = get_business_profile(db)
    return BusinessProfileResponse(
        id=p.id,
        business_name=p.business_name,
        owner_name=p.owner_name,
        profession=p.profession,
        currency=p.currency,
        phone=p.phone,
        desired_hourly_earnings_rupees=paise_to_rupees(p.desired_hourly_earnings_paise),
        daily_availability_hours=p.daily_availability_hours,
        working_days_per_week=p.working_days_per_week,
        preferred_language=p.preferred_language,
        voice_playback_speed=p.voice_playback_speed,
    )


@app.put("/api/settings/profile", response_model=BusinessProfileResponse)
def update_profile(req: BusinessProfileUpdate, db: Session = Depends(get_db)):
    p = get_business_profile(db)
    if req.business_name is not None:
        p.business_name = req.business_name
    if req.owner_name is not None:
        p.owner_name = req.owner_name
    if req.profession is not None:
        p.profession = req.profession
    if req.phone is not None:
        p.phone = req.phone
    if req.desired_hourly_earnings_rupees is not None:
        p.desired_hourly_earnings_paise = rupees_to_paise(req.desired_hourly_earnings_rupees)
    if req.daily_availability_hours is not None:
        p.daily_availability_hours = req.daily_availability_hours
    if req.working_days_per_week is not None:
        p.working_days_per_week = req.working_days_per_week
    if req.preferred_language is not None:
        p.preferred_language = req.preferred_language
    if req.voice_playback_speed is not None:
        p.voice_playback_speed = req.voice_playback_speed

    db.commit()
    db.refresh(p)
    return get_profile(db)


@app.post("/api/settings/reset-demo")
def reset_demo_data():
    reset_database()
    return {"message": "Demo data reset successfully with 6 months realistic tailoring records."}


@app.post("/api/settings/clear-data")
def clear_all_data(db: Session = Depends(get_db)):
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    get_business_profile(db)
    return {"message": "All data cleared. Clean instance initialized."}


# ---------------- EXCEL EXPORT ----------------
@app.get("/api/export/excel")
def export_excel(db: Session = Depends(get_db)):
    excel_stream = create_excel_report(db)
    filename = f"Asha_Business_Report_{datetime.datetime.utcnow().strftime('%Y%m%d_%H%M')}.xlsx"
    return StreamingResponse(
        excel_stream,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )
