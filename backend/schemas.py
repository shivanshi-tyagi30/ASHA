from typing import Optional, List, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field, model_validator, field_validator
from decimal import Decimal, ROUND_HALF_UP


# Helper utilities for paise / rupee conversions
def paise_to_rupees(paise: int) -> float:
    return round(paise / 100.0, 2)


def rupees_to_paise(rupees: float) -> int:
    return int((Decimal(str(rupees)) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


class FinancialDraft(BaseModel):
    total_amount_rupees: float = Field(ge=0, allow_inf_nan=False)
    advance_payment_rupees: float = Field(ge=0, allow_inf_nan=False)

    @model_validator(mode="after")
    def check_advance(self):
        if self.advance_payment_rupees > self.total_amount_rupees:
            raise ValueError("Advance cannot exceed total amount")
        return self


# ---------------- CUSTOMER SCHEMAS ----------------
class CustomerMeasurementBase(BaseModel):
    bust: Optional[float] = Field(default=None, gt=0, allow_inf_nan=False)
    waist: Optional[float] = Field(default=None, gt=0, allow_inf_nan=False)
    hips: Optional[float] = Field(default=None, gt=0, allow_inf_nan=False)
    length: Optional[float] = Field(default=None, gt=0, allow_inf_nan=False)
    shoulder: Optional[float] = Field(default=None, gt=0, allow_inf_nan=False)
    sleeves: Optional[float] = Field(default=None, gt=0, allow_inf_nan=False)
    neck_front: Optional[float] = Field(default=None, gt=0, allow_inf_nan=False)
    neck_back: Optional[float] = Field(default=None, gt=0, allow_inf_nan=False)
    armhole: Optional[float] = Field(default=None, gt=0, allow_inf_nan=False)
    inseam: Optional[float] = Field(default=None, gt=0, allow_inf_nan=False)
    custom_json: Optional[str] = None

    @field_validator('bust', 'waist', 'hips', 'length', 'shoulder', 'sleeves', 'neck_front', 'neck_back', 'armhole', 'inseam', mode='before')
    @classmethod
    def unknown_measurement(cls, value):
        # Legacy forms saved zero for missing measurements. Keep old databases
        # readable, while never displaying those zeros as real body measurements.
        return None if value in (0, '0', '0.0', '') else value


class CustomerMeasurementResponse(CustomerMeasurementBase):
    id: int
    customer_id: int
    updated_at: datetime

    class Config:
        from_attributes = True


class CustomerPreferenceBase(BaseModel):
    garment_category: str
    preferred_fit: Optional[str] = None
    preferred_neck: Optional[str] = None
    preferred_sleeves: Optional[str] = None
    fabric_notes: Optional[str] = None


class CustomerPreferenceResponse(CustomerPreferenceBase):
    id: int
    customer_id: int
    updated_at: datetime

    class Config:
        from_attributes = True


class CustomerBase(BaseModel):
    name: str
    phone: Optional[str] = None
    address: Optional[str] = None
    notes: Optional[str] = None


class CustomerCreate(CustomerBase):
    measurements: Optional[CustomerMeasurementBase] = None
    preferences: Optional[List[CustomerPreferenceBase]] = None


class CustomerUpdate(BaseModel):
    name: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    notes: Optional[str] = None
    measurements: Optional[CustomerMeasurementBase] = None


class CustomerResponse(CustomerBase):
    id: int
    is_repeat: bool
    created_at: datetime
    updated_at: datetime
    total_orders_count: int = 0
    total_spent_rupees: float = 0.0
    outstanding_dues_rupees: float = 0.0
    last_order_date: Optional[datetime] = None

    class Config:
        from_attributes = True


class CustomerDetailResponse(CustomerResponse):
    measurements: Optional[CustomerMeasurementResponse] = None
    preferences: List[CustomerPreferenceResponse] = []


# ---------------- ORDER SCHEMAS ----------------
class OrderBase(BaseModel):
    customer_id: int
    garment_type: str
    specifications: Optional[str] = None
    design_preferences: Optional[str] = None
    total_amount_rupees: float = Field(ge=0, allow_inf_nan=False)
    advance_payment_rupees: float = Field(default=0.0, ge=0, allow_inf_nan=False)
    material_expense_rupees: float = Field(default=0.0, ge=0, allow_inf_nan=False)
    labour_hours: float = Field(default=0.0, ge=0, allow_inf_nan=False)
    delivery_date: datetime
    status: str = "pending"
    work_progress_pct: int = 0
    idempotency_key: Optional[str] = None


class OrderCreate(OrderBase):
    custom_measurements_snapshot: Optional[Dict[str, Any]] = None


class OrderUpdate(BaseModel):
    garment_type: Optional[str] = None
    specifications: Optional[str] = None
    design_preferences: Optional[str] = None
    total_amount_rupees: Optional[float] = None
    advance_payment_rupees: Optional[float] = None
    material_expense_rupees: Optional[float] = None
    labour_hours: Optional[float] = None
    delivery_date: Optional[datetime] = None
    status: Optional[str] = None
    work_progress_pct: Optional[int] = None
    cancellation_reason: Optional[str] = None
    refund_amount_rupees: Optional[float] = None


class PaymentResponse(BaseModel):
    id: int
    order_id: Optional[int]
    customer_id: int
    amount_rupees: float
    payment_method: str
    payment_date: datetime
    notes: Optional[str] = None

    class Config:
        from_attributes = True


class ExpenseResponse(BaseModel):
    id: int
    order_id: Optional[int]
    category: str
    description: str
    amount_rupees: float
    expense_date: datetime

    class Config:
        from_attributes = True


class LabourRecordResponse(BaseModel):
    id: int
    order_id: int
    hours_spent: float
    activity_description: Optional[str]
    logged_date: datetime

    class Config:
        from_attributes = True


class OrderResponse(BaseModel):
    id: int
    order_number: str
    customer_id: int
    customer_name: str
    garment_type: str
    specifications: Optional[str]
    design_preferences: Optional[str]
    total_amount_rupees: float
    advance_payment_rupees: float
    remaining_dues_rupees: float
    paid_amount_rupees: float = 0.0
    material_expense_rupees: float
    earnings_after_material_costs_rupees: float
    labour_hours: float
    earnings_per_hour_rupees: float
    delivery_date: datetime
    status: str
    work_progress_pct: int
    cancellation_reason: Optional[str] = None
    refund_amount_rupees: float = 0.0
    historical_measurements: Optional[Dict[str, Any]] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# ---------------- PAYMENT & EXPENSE SCHEMAS ----------------
class PaymentCreate(BaseModel):
    customer_id: int
    order_id: Optional[int] = None
    amount_rupees: float = Field(ge=0, allow_inf_nan=False)
    payment_method: str = "Cash"
    notes: Optional[str] = None
    idempotency_key: Optional[str] = None


class ExpenseCreate(BaseModel):
    order_id: Optional[int] = None
    category: str = "Material"
    description: str
    amount_rupees: float = Field(ge=0, allow_inf_nan=False)
    expense_date: Optional[datetime] = None


class LabourRecordCreate(BaseModel):
    order_id: int
    hours_spent: float = Field(ge=0, allow_inf_nan=False)
    activity_description: Optional[str] = None


# ---------------- REMINDER SCHEMAS ----------------
class ReminderBase(BaseModel):
    customer_id: Optional[int] = None
    order_id: Optional[int] = None
    reminder_type: str
    title: str
    message: str
    draft_whatsapp_text: Optional[str] = None
    due_date: datetime


class ReminderCreate(ReminderBase):
    pass


class ReminderUpdate(BaseModel):
    status: str  # pending, approved, completed, dismissed


class ReminderResponse(ReminderBase):
    id: int
    status: str
    customer_name: Optional[str] = None
    order_number: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


# ---------------- VOCABULARY SCHEMAS ----------------
class VocabularyBase(BaseModel):
    term: str
    definition_description: str
    customer_id: Optional[int] = None
    reference_photo_url: Optional[str] = None


class VocabularyCreate(VocabularyBase):
    pass


class VocabularyResponse(VocabularyBase):
    id: int
    customer_name: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


# ---------------- PROFILE & SETTINGS ----------------
class BusinessProfileResponse(BaseModel):
    id: int
    business_name: str
    owner_name: str
    profession: str
    currency: str
    phone: str
    desired_hourly_earnings_rupees: float
    daily_availability_hours: float
    working_days_per_week: int
    preferred_language: str
    voice_playback_speed: float

    class Config:
        from_attributes = True


class BusinessProfileUpdate(BaseModel):
    business_name: Optional[str] = None
    owner_name: Optional[str] = None
    profession: Optional[str] = None
    phone: Optional[str] = None
    desired_hourly_earnings_rupees: Optional[float] = None
    daily_availability_hours: Optional[float] = None
    working_days_per_week: Optional[int] = None
    preferred_language: Optional[str] = None
    voice_playback_speed: Optional[float] = None


# ---------------- ANALYTICS & BI SCHEMAS ----------------
class CategoryProfitabilityItem(BaseModel):
    category: str
    total_orders: int
    total_revenue_rupees: float
    total_material_expense_rupees: float
    earnings_after_material_costs_rupees: float
    total_labour_hours: float
    earnings_per_hour_rupees: float
    average_order_value_rupees: float
    is_underpriced: bool


class MonthlyEarningsTrendItem(BaseModel):
    month_key: str  # e.g. "2026-06"
    month_name: str  # e.g. "June 2026"
    agreed_order_value_rupees: float
    completed_revenue_rupees: float
    cash_received_rupees: float
    material_expenses_rupees: float
    other_expenses_rupees: float
    earnings_after_recorded_costs_rupees: float
    total_labour_hours: float
    earnings_per_hour_rupees: float


class UnderpricingAlert(BaseModel):
    garment_type: str
    current_hourly_earnings_rupees: float
    desired_hourly_earnings_rupees: float
    shortfall_per_hour_rupees: float
    recommended_price_increase_rupees: float
    explanation: str


class WorkloadCapacityCheckRequest(BaseModel):
    target_date: Optional[datetime] = None
    additional_garment_type: str = "Suit"
    additional_quantity: int = 1


class WorkloadCapacityCheckResponse(BaseModel):
    sufficient_data: bool = True
    assumptions: List[str] = Field(default_factory=list)
    can_fulfill: bool
    target_date: datetime
    available_hours_until_target: float
    committed_pending_hours: float
    new_order_estimated_hours: float
    remaining_hours_surplus_or_deficit: float
    warning_message: Optional[str] = None
    suggested_alternative_date: Optional[datetime] = None
    explanation: str


class PricingRecommendationRequest(BaseModel):
    garment_type: str
    material_expense_rupees: float = Field(ge=0, allow_inf_nan=False)
    estimated_labour_hours: float = Field(ge=0, allow_inf_nan=False)
    desired_hourly_earnings_rupees: Optional[float] = None
    additional_overhead_rupees: float = Field(default=0.0, ge=0, allow_inf_nan=False)


class PricingRecommendationResponse(BaseModel):
    garment_type: str
    recommended_price_rupees: float
    material_expense_rupees: float
    labour_cost_component_rupees: float
    overhead_component_rupees: float
    desired_hourly_rate_rupees: float
    estimated_labour_hours: float
    historical_average_price_rupees: Optional[float] = None
    formula_explanation: str


class OrderAdvisorRequest(BaseModel):
    garment_type: str = "Suit"
    total_amount_rupees: float = 0.0
    material_expense_rupees: float = 0.0
    delivery_date: Optional[str] = None


class PricingAdvisorDetail(BaseModel):
    status: str  # "underpriced", "fair", "profitable"
    is_underpriced: bool
    historical_average_rupees: Optional[float] = None
    recommended_price_rupees: float
    estimated_profit_rupees: float
    estimated_hourly_rate_rupees: float
    desired_hourly_rate_rupees: float
    title: str
    title_hi: str
    message: str
    message_hi: str


class CapacityAdvisorDetail(BaseModel):
    status: str  # "feasible", "tight", "overbooked"
    can_fulfill: bool
    pending_orders_count: int
    pending_hours_needed: float
    available_hours_until_date: float
    hours_deficit: float = 0.0
    suggested_date: Optional[str] = None
    suggested_date_display: Optional[str] = None
    title: str
    title_hi: str
    message: str
    message_hi: str


class OrderAdvisorResponse(BaseModel):
    pricing: PricingAdvisorDetail
    capacity: CapacityAdvisorDetail


class WhatIfSimulationRequest(BaseModel):
    garment_type: str = "Suit"
    current_price_rupees: float = Field(gt=0, allow_inf_nan=False)
    new_price_rupees: float = Field(ge=0, allow_inf_nan=False)
    historical_monthly_volume: Optional[int] = Field(default=None, ge=0)


class WhatIfSimulationResponse(BaseModel):
    sufficient_data: bool = True
    garment_type: str
    current_price_rupees: float
    new_price_rupees: float
    price_change_rupees: float
    price_change_pct: float
    historical_monthly_volume: int
    projected_monthly_revenue_change_rupees: float
    projected_quarterly_gain_rupees: float
    conservative_volume_drop_pct: float
    conservative_monthly_revenue_rupees: float
    explanation: str
    difference_between_revenue_and_profit_note: str


class RetentionMetricsResponse(BaseModel):
    total_customers: int
    repeat_customers_count: int
    repeat_rate_pct: float
    active_customers_count: int
    inactive_customers_count: int
    inactive_threshold_days: int
    inactive_customers_list: List[Dict[str, Any]] = []


class DailyBriefingResponse(BaseModel):
    date_str: str
    greeting: str
    display_text: str
    speech_text: str
    urgent_deliveries_count: int
    overdue_deliveries_count: int
    pending_payments_total_rupees: float
    top_profitable_category: Optional[str] = None
    priority_tasks: List[str] = []
    actionable_recommendations: List[str] = []


class DashboardStatsResponse(BaseModel):
    business_name: str = "Asha"
    today_deliveries_count: int
    active_orders_count: int
    overdue_orders_count: int
    pending_payments_rupees: float
    monthly_agreed_revenue_rupees: float
    monthly_completed_revenue_rupees: float
    monthly_cash_received_rupees: float
    monthly_material_expenses_rupees: float
    monthly_other_expenses_rupees: float
    monthly_earnings_after_recorded_costs_rupees: float
    monthly_labour_hours: float
    monthly_earnings_per_hour_rupees: float
    daily_briefing: DailyBriefingResponse
    priority_tasks: List[Dict[str, Any]]
    recent_activity: List[Dict[str, Any]]
    growth_recommendations: List[Dict[str, Any]]


# ---------------- VOICE & CONVERSATION SCHEMAS ----------------
class VoiceTurnRequest(BaseModel):
    request_id: Optional[str] = Field(default=None, min_length=1, max_length=64)
    session_id: Optional[str] = None
    user_transcript: str = Field(min_length=1, max_length=4000)
    preferred_language: Optional[str] = None


class VoiceTurnResponse(BaseModel):
    session_id: str
    display_text: str
    speech_text: str
    language: str = "Hinglish"
    detected_intent: str
    confidence: Optional[float] = None
    state: str  # ready, listening, processing, speaking, awaiting_confirmation, awaiting_clarification, success, error
    structured_preview: Optional[Dict[str, Any]] = None
    clarification_options: Optional[List[str]] = None
    suggested_quick_replies: Optional[List[str]] = None


class VoiceConfirmRequest(BaseModel):
    request_id: Optional[str] = Field(default=None, min_length=1, max_length=64)
    session_id: str
    preferred_language: Optional[str] = None
    confirmed: bool  # True for "Haan", False for "Mat save karo"
    overrides: Optional[Dict[str, Any]] = None  # for field edits
