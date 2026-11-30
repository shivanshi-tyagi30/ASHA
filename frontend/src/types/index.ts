export interface CustomerMeasurement {
  bust?: number | null;
  waist?: number | null;
  hips?: number | null;
  length?: number | null;
  shoulder?: number | null;
  sleeves?: number | null;
  neck_front?: number | null;
  neck_back?: number | null;
  armhole?: number | null;
  inseam?: number | null;
  custom_json?: string | null;
}

export interface CustomerPreference {
  id?: number;
  customer_id?: number;
  garment_category: string;
  preferred_fit?: string;
  preferred_neck?: string;
  preferred_sleeves?: string;
  fabric_notes?: string;
}

export interface Customer {
  id: number;
  name: string;
  phone?: string;
  address?: string;
  notes?: string;
  is_repeat: boolean;
  total_orders_count: number;
  total_spent_rupees: number;
  outstanding_dues_rupees: number;
  last_order_date?: string;
  created_at: string;
  updated_at: string;
}

export interface CustomerDetail extends Customer {
  measurements?: CustomerMeasurement;
  preferences: CustomerPreference[];
}

export interface Order {
  id: number;
  order_number: string;
  customer_id: number;
  customer_name: string;
  garment_type: string;
  specifications?: string;
  design_preferences?: string;
  total_amount_rupees: number;
  advance_payment_rupees: number;
  remaining_dues_rupees: number;
  paid_amount_rupees?: number;
  material_expense_rupees: number;
  earnings_after_material_costs_rupees: number;
  labour_hours: number;
  earnings_per_hour_rupees: number;
  delivery_date: string;
  status: 'pending' | 'in_progress' | 'completed' | 'delivered' | 'cancelled';
  work_progress_pct: number;
  cancellation_reason?: string;
  refund_amount_rupees: number;
  historical_measurements?: Record<string, any>;
  created_at: string;
  updated_at: string;
}

export interface Payment {
  id: number;
  order_id?: number;
  customer_id: number;
  amount_rupees: number;
  payment_method: string;
  payment_date: string;
  notes?: string;
}

export interface Expense {
  id: number;
  order_id?: number;
  category: string;
  description: string;
  amount_rupees: number;
  expense_date: string;
}

export interface Reminder {
  id: number;
  customer_id?: number;
  order_id?: number;
  customer_name?: string;
  order_number?: string;
  reminder_type: 'delivery' | 'overdue_delivery' | 'payment' | 'workload_conflict' | 'custom';
  title: string;
  message: string;
  draft_whatsapp_text?: string;
  due_date: string;
  status: 'pending' | 'approved' | 'completed' | 'dismissed';
  created_at: string;
}

export interface PersonalisedVocabulary {
  id: number;
  term: string;
  definition_description: string;
  customer_id?: number;
  customer_name?: string;
  reference_photo_url?: string;
  created_at: string;
}

export interface BusinessProfile {
  id: number;
  business_name: string;
  owner_name: string;
  profession: string;
  currency: string;
  phone: string;
  desired_hourly_earnings_rupees: number;
  daily_availability_hours: number;
  working_days_per_week: number;
  preferred_language: string;
  voice_playback_speed: number;
}

export interface DailyBriefing {
  date_str: string;
  greeting: string;
  display_text: string;
  speech_text: string;
  urgent_deliveries_count: number;
  overdue_deliveries_count: number;
  pending_payments_total_rupees: number;
  top_profitable_category?: string;
  priority_tasks: string[];
  actionable_recommendations: string[];
}

export interface DashboardStats {
  business_name?: string;
  today_deliveries_count: number;
  active_orders_count: number;
  overdue_orders_count: number;
  pending_payments_rupees: number;
  monthly_agreed_revenue_rupees: number;
  monthly_completed_revenue_rupees: number;
  monthly_cash_received_rupees: number;
  monthly_material_expenses_rupees: number;
  monthly_other_expenses_rupees: number;
  monthly_earnings_after_recorded_costs_rupees: number;
  monthly_labour_hours: number;
  monthly_earnings_per_hour_rupees: number;
  daily_briefing: DailyBriefing;
  priority_tasks: Array<{
    customer_name?: string;
    garment_type?: string;
    delivery_date?: string;
    id: number;
    order_number: string;
    title: string;
    due_date: string;
    status: string;
    dues: number;
  }>;
  recent_activity: Array<{
    type: string;
    title: string;
    subtitle: string;
    time: string;
  }>;
  growth_recommendations: Array<{
    category: string;
    title: string;
    description: string;
    impact: string;
  }>;
}

export interface CategoryProfitability {
  category: string;
  total_orders: number;
  total_revenue_rupees: number;
  total_material_expense_rupees: number;
  earnings_after_material_costs_rupees: number;
  total_labour_hours: number;
  earnings_per_hour_rupees: number;
  average_order_value_rupees: number;
  is_underpriced: boolean;
}

export interface UnderpricingAlert {
  garment_type: string;
  current_hourly_earnings_rupees: number;
  desired_hourly_earnings_rupees: number;
  shortfall_per_hour_rupees: number;
  recommended_price_increase_rupees: number;
  explanation: string;
}

export interface CapacityCheckResponse {
  sufficient_data?: boolean;
  assumptions?: string[];
  can_fulfill: boolean;
  target_date: string;
  available_hours_until_target: number;
  committed_pending_hours: number;
  new_order_estimated_hours: number;
  remaining_hours_surplus_or_deficit: number;
  warning_message?: string;
  suggested_alternative_date?: string;
  explanation: string;
}

export interface PricingRecommendationResponse {
  garment_type: string;
  recommended_price_rupees: number;
  material_expense_rupees: number;
  labour_cost_component_rupees: number;
  overhead_component_rupees: number;
  desired_hourly_rate_rupees: number;
  estimated_labour_hours: number;
  historical_average_price_rupees?: number;
  formula_explanation: string;
}

export interface WhatIfResponse {
  sufficient_data?: boolean;
  garment_type: string;
  current_price_rupees: number;
  new_price_rupees: number;
  price_change_rupees: number;
  price_change_pct: number;
  historical_monthly_volume: number;
  projected_monthly_revenue_change_rupees: number;
  projected_quarterly_gain_rupees: number;
  conservative_volume_drop_pct: number;
  conservative_monthly_revenue_rupees: number;
  explanation: string;
  difference_between_revenue_and_profit_note: string;
}

export interface RetentionMetrics {
  total_customers: number;
  repeat_customers_count: number;
  repeat_rate_pct: number;
  active_customers_count: number;
  inactive_customers_count: number;
  inactive_threshold_days: number;
  inactive_customers_list: Array<{
    customer_id: number;
    name: string;
    phone?: string;
    days_since_last_order: number;
    last_order_date: string;
    total_orders: number;
    total_spent_rupees: number;
  }>;
}

export interface VoiceTurnResponse {
  language?: string;
  session_id: string;
  display_text: string;
  speech_text: string;
  detected_intent: string;
  confidence: number | null;
  state: 'ready' | 'listening' | 'processing' | 'speaking' | 'awaiting_confirmation' | 'awaiting_clarification' | 'success' | 'error';
  structured_preview?: Record<string, any>;
  clarification_options?: string[];
  suggested_quick_replies?: string[];
}

export interface PricingAdvisorDetail {
  status: 'underpriced' | 'fair' | 'profitable';
  is_underpriced: boolean;
  historical_average_rupees?: number;
  recommended_price_rupees: number;
  estimated_profit_rupees: number;
  estimated_hourly_rate_rupees: number;
  desired_hourly_rate_rupees: number;
  title: string;
  title_hi: string;
  message: string;
  message_hi: string;
}

export interface CapacityAdvisorDetail {
  status: 'feasible' | 'tight' | 'overbooked';
  can_fulfill: boolean;
  pending_orders_count: number;
  pending_hours_needed: number;
  available_hours_until_date: number;
  hours_deficit: number;
  suggested_date?: string;
  suggested_date_display?: string;
  title: string;
  title_hi: string;
  message: string;
  message_hi: string;
}

export interface OrderAdvisorResponse {
  pricing: PricingAdvisorDetail;
  capacity: CapacityAdvisorDetail;
}
