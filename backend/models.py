import datetime
from sqlalchemy import (
    Column,
    Integer,
    String,
    Float,
    Boolean,
    DateTime,
    ForeignKey,
    Text,
)
from sqlalchemy.orm import relationship
from database import Base


class BusinessProfile(Base):
    __tablename__ = "business_profiles"

    id = Column(Integer, primary_key=True, index=True)
    business_name = Column(String(120), default="Asha Tailoring Studio")
    owner_name = Column(String(120), default="Asha Devi")
    profession = Column(String(80), default="Tailor")
    currency = Column(String(10), default="₹")
    phone = Column(String(20), default="+91 98765 43210")
    desired_hourly_earnings_paise = Column(Integer, default=20000)  # ₹200.00
    daily_availability_hours = Column(Float, default=8.0)
    working_days_per_week = Column(Integer, default=6)
    preferred_language = Column(String(30), default="Hinglish")
    voice_playback_speed = Column(Float, default=1.0)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(
        DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow
    )


class Customer(Base):
    __tablename__ = "customers"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), nullable=False, index=True)
    phone = Column(String(30), nullable=True, index=True)
    address = Column(String(255), nullable=True)
    notes = Column(Text, nullable=True)
    is_repeat = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(
        DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow
    )

    # Relationships
    measurements = relationship("CustomerMeasurement", back_populates="customer", uselist=False, cascade="all, delete-orphan")
    preferences = relationship("CustomerPreference", back_populates="customer", cascade="all, delete-orphan")
    orders = relationship("Order", back_populates="customer", cascade="all, delete-orphan")
    payments = relationship("Payment", back_populates="customer", cascade="all, delete-orphan")
    reminders = relationship("Reminder", back_populates="customer", cascade="all, delete-orphan")
    vocabularies = relationship("PersonalisedVocabulary", back_populates="customer")


class CustomerMeasurement(Base):
    __tablename__ = "customer_measurements"

    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, unique=True)
    bust = Column(Float, nullable=True)
    waist = Column(Float, nullable=True)
    hips = Column(Float, nullable=True)
    length = Column(Float, nullable=True)
    shoulder = Column(Float, nullable=True)
    sleeves = Column(Float, nullable=True)
    neck_front = Column(Float, nullable=True)
    neck_back = Column(Float, nullable=True)
    armhole = Column(Float, nullable=True)
    inseam = Column(Float, nullable=True)
    custom_json = Column(Text, nullable=True)  # JSON dictionary for flexible measurements
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

    customer = relationship("Customer", back_populates="measurements")


class CustomerPreference(Base):
    __tablename__ = "customer_preferences"

    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False)
    garment_category = Column(String(80), nullable=False)
    preferred_fit = Column(String(80), nullable=True)
    preferred_neck = Column(String(80), nullable=True)
    preferred_sleeves = Column(String(80), nullable=True)
    fabric_notes = Column(Text, nullable=True)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow)

    customer = relationship("Customer", back_populates="preferences")


class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, index=True)
    order_number = Column(String(50), unique=True, index=True, nullable=False)
    customer_id = Column(Integer, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False)
    garment_type = Column(String(100), nullable=False, index=True)
    specifications = Column(Text, nullable=True)
    design_preferences = Column(Text, nullable=True)
    
    # Financial values in integer paise (₹1 = 100 paise)
    total_amount_paise = Column(Integer, nullable=False, default=0)
    advance_payment_paise = Column(Integer, nullable=False, default=0)
    remaining_dues_paise = Column(Integer, nullable=False, default=0)
    material_expense_paise = Column(Integer, nullable=False, default=0)
    
    labour_hours = Column(Float, default=0.0)
    delivery_date = Column(DateTime, nullable=False, index=True)
    status = Column(String(40), default="pending", index=True)  # pending, in_progress, completed, delivered, cancelled
    work_progress_pct = Column(Integer, default=0)
    cancellation_reason = Column(Text, nullable=True)
    refund_amount_paise = Column(Integer, default=0)
    idempotency_key = Column(String(100), unique=True, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

    # Relationships
    customer = relationship("Customer", back_populates="orders")
    historical_measurements = relationship("HistoricalMeasurementSnapshot", back_populates="order", uselist=False, cascade="all, delete-orphan")
    items = relationship("OrderItem", back_populates="order", cascade="all, delete-orphan")
    payments = relationship("Payment", back_populates="order", cascade="all, delete-orphan")
    expenses = relationship("Expense", back_populates="order", cascade="all, delete-orphan")
    labour_records = relationship("LabourRecord", back_populates="order", cascade="all, delete-orphan")
    reminders = relationship("Reminder", back_populates="order", cascade="all, delete-orphan")


class HistoricalMeasurementSnapshot(Base):
    __tablename__ = "historical_measurement_snapshots"

    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(Integer, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, unique=True)
    snapshot_json = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    order = relationship("Order", back_populates="historical_measurements")


class OrderItem(Base):
    __tablename__ = "order_items"

    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(Integer, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False)
    item_name = Column(String(120), nullable=False)
    quantity = Column(Integer, default=1)
    unit_price_paise = Column(Integer, nullable=False, default=0)

    order = relationship("Order", back_populates="items")


class Payment(Base):
    __tablename__ = "payments"

    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(Integer, ForeignKey("orders.id", ondelete="CASCADE"), nullable=True)
    customer_id = Column(Integer, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False)
    amount_paise = Column(Integer, nullable=False)
    payment_method = Column(String(50), default="Cash")  # Cash, UPI, Bank Transfer
    payment_date = Column(DateTime, default=datetime.datetime.utcnow)
    notes = Column(Text, nullable=True)
    idempotency_key = Column(String(100), unique=True, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    order = relationship("Order", back_populates="payments")
    customer = relationship("Customer", back_populates="payments")


class Refund(Base):
    __tablename__ = "refunds"

    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(Integer, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False)
    customer_id = Column(Integer, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False)
    amount_paise = Column(Integer, nullable=False)
    reason = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)


class Expense(Base):
    __tablename__ = "expenses"

    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(Integer, ForeignKey("orders.id", ondelete="SET NULL"), nullable=True)
    category = Column(String(80), default="Material")  # Material, Thread/Lace, Maintenance, Transport, Rent/Electricity, Other
    description = Column(String(255), nullable=False)
    amount_paise = Column(Integer, nullable=False)
    expense_date = Column(DateTime, default=datetime.datetime.utcnow)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    order = relationship("Order", back_populates="expenses")


class LabourRecord(Base):
    __tablename__ = "labour_records"

    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(Integer, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False)
    hours_spent = Column(Float, nullable=False)
    activity_description = Column(String(255), nullable=True)
    logged_date = Column(DateTime, default=datetime.datetime.utcnow)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    order = relationship("Order", back_populates="labour_records")


class PersonalisedVocabulary(Base):
    __tablename__ = "personalised_vocabularies"

    id = Column(Integer, primary_key=True, index=True)
    term = Column(String(150), unique=True, index=True, nullable=False)
    definition_description = Column(Text, nullable=False)
    customer_id = Column(Integer, ForeignKey("customers.id", ondelete="SET NULL"), nullable=True)
    reference_photo_url = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    customer = relationship("Customer", back_populates="vocabularies")


class Reminder(Base):
    __tablename__ = "reminders"

    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id", ondelete="CASCADE"), nullable=True)
    order_id = Column(Integer, ForeignKey("orders.id", ondelete="CASCADE"), nullable=True)
    reminder_type = Column(String(50), nullable=False)  # delivery, overdue_delivery, payment, workload_conflict, custom
    title = Column(String(200), nullable=False)
    message = Column(Text, nullable=False)
    draft_whatsapp_text = Column(Text, nullable=True)
    due_date = Column(DateTime, nullable=False)
    status = Column(String(30), default="pending")  # pending, approved, completed, dismissed
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    customer = relationship("Customer", back_populates="reminders")
    order = relationship("Order", back_populates="reminders")


class ConversationSession(Base):
    __tablename__ = "conversation_sessions"

    id = Column(String(64), primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id", ondelete="SET NULL"), nullable=True)
    order_id = Column(Integer, ForeignKey("orders.id", ondelete="SET NULL"), nullable=True)
    pending_intent = Column(String(80), nullable=True)
    extracted_fields_json = Column(Text, nullable=True)
    missing_fields_json = Column(Text, nullable=True)
    confirmation_status = Column(String(40), default="idle")  # idle, awaiting_confirmation, awaiting_clarification, confirmed, cancelled
    last_interaction = Column(DateTime, default=datetime.datetime.utcnow)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)


class ConfirmedAction(Base):
    __tablename__ = "confirmed_actions"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String(64), nullable=True)
    action_type = Column(String(80), nullable=False)
    payload_json = Column(Text, nullable=False)
    executed_at = Column(DateTime, default=datetime.datetime.utcnow)
    status = Column(String(40), default="success")


class BusinessRecommendation(Base):
    __tablename__ = "business_recommendations"

    id = Column(Integer, primary_key=True, index=True)
    category = Column(String(60), nullable=False)  # pricing, capacity, retention, profitability
    title = Column(String(200), nullable=False)
    message = Column(Text, nullable=False)
    impact_estimate = Column(String(100), nullable=True)
    is_actionable = Column(Boolean, default=True)
    is_dismissed = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)


class VoiceRequestReceipt(Base):
    """Response replay for sequential retries in the isolated single-user demo."""
    __tablename__ = "voice_request_receipts"
    request_id = Column(String(64), primary_key=True)
    fingerprint = Column(String(64), nullable=False)
    response_json = Column(Text, nullable=False)


class VoiceMemory(Base):
    """Conversational presentation memory, separate from business mutations."""
    __tablename__ = "voice_memory"
    session_id = Column(String(64), primary_key=True)
    language = Column(String(20), default="Hinglish", nullable=False)
    last_response_json = Column(Text, nullable=True)
