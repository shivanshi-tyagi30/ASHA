import {
  DashboardStats,
  Order,
  Customer,
  CustomerDetail,
  Payment,
  Expense,
  Reminder,
  PersonalisedVocabulary,
  BusinessProfile,
  CategoryProfitability,
  UnderpricingAlert,
  CapacityCheckResponse,
  PricingRecommendationResponse,
  WhatIfResponse,
  RetentionMetrics,
  VoiceTurnResponse,
  DailyBriefing,
  OrderAdvisorResponse,
} from '../types';
// Use Vite's proxy in development and the same-origin /api route in staging.
export const API_BASE = (import.meta.env.VITE_API_BASE_URL || '/api').replace(/\/$/, '');

async function voiceError(res: Response): Promise<never> {
  const body = await res.json().catch(() => ({}));
  const message = typeof body.detail === 'string' ? body.detail : `Voice request failed (${res.status})`;
  throw Object.assign(new Error(message), { status: res.status });
}

export const api = {
  getVoiceCapabilities: async (): Promise<{ ai_configured: boolean; ai_model: string; ai_connection: { status: string } }> => {
    const res = await fetch(`${API_BASE}/voice/capabilities`);
    if (!res.ok) throw new Error('Voice connection unavailable');
    return res.json();
  },
  getSpokenBriefing: async (language: string): Promise<VoiceTurnResponse> => {
    const res = await fetch(`${API_BASE}/voice/briefing?language=${encodeURIComponent(language)}`);
    if (!res.ok) throw new Error('Briefing unavailable');
    return res.json();
  },
  // Voice Assistant
  voiceTurn: async (userTranscript: string, sessionId?: string, language?: string, requestId?: string, signal?: AbortSignal): Promise<VoiceTurnResponse> => {
    const res = await fetch(`${API_BASE}/voice/turn`, {
      signal,
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        request_id: requestId,
        user_transcript: userTranscript,
        session_id: sessionId,
        preferred_language: language || 'Hinglish',
      }),
    });
    if (!res.ok) return voiceError(res);
    return res.json();
  },

  voiceConfirm: async (sessionId: string, confirmed: boolean, overrides?: Record<string, any>, requestId?: string, language?: string, signal?: AbortSignal): Promise<VoiceTurnResponse> => {
    const res = await fetch(`${API_BASE}/voice/confirm`, {
      signal,
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        session_id: sessionId,
        request_id: requestId,
        confirmed,
        preferred_language: language,
        overrides,
      }),
    });
    if (!res.ok) return voiceError(res);
    return res.json();
  },

  transcribeAudio: async (audioBlob: Blob, language: string = 'en-IN'): Promise<{ transcript: string; status: string; message?: string }> => {
    const formData = new FormData();
    formData.append('file', audioBlob, 'recording.wav');
    formData.append('language', language);
    const res = await fetch(`${API_BASE}/voice/transcribe`, {
      method: 'POST',
      body: formData,
    });
    if (!res.ok) throw new Error('Failed to transcribe audio on server');
    return res.json();
  },

  // Dashboard
  getDashboard: async (): Promise<DashboardStats> => {
    const res = await fetch(`${API_BASE}/dashboard`);
    if (!res.ok) throw new Error('Failed to fetch dashboard stats');
    return res.json();
  },

  // Orders
  getOrders: async (status?: string, customerId?: number, search?: string): Promise<Order[]> => {
    const params = new URLSearchParams();
    if (status && status !== 'all') params.append('status', status);
    if (customerId) params.append('customer_id', customerId.toString());
    if (search) params.append('search', search);
    const res = await fetch(`${API_BASE}/orders?${params.toString()}`);
    if (!res.ok) throw new Error('Failed to fetch orders');
    return res.json();
  },

  getOrderById: async (id: number): Promise<Order> => {
    const res = await fetch(`${API_BASE}/orders/${id}`);
    if (!res.ok) throw new Error('Order not found');
    return res.json();
  },

  createOrder: async (data: Partial<Order> & { custom_measurements_snapshot?: Record<string, any> }): Promise<Order> => {
    const res = await fetch(`${API_BASE}/orders`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    });
    if (!res.ok) throw new Error('Failed to create order');
    return res.json();
  },

  updateOrder: async (id: number, data: Partial<Order>): Promise<Order> => {
    const res = await fetch(`${API_BASE}/orders/${id}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    });
    if (!res.ok) throw new Error('Failed to update order');
    return res.json();
  },

  rescheduleOrder: async (id: number, newDeliveryDate: string): Promise<Order> => {
    const res = await fetch(`${API_BASE}/orders/${id}/reschedule?new_delivery_date=${encodeURIComponent(newDeliveryDate)}`, {
      method: 'POST',
    });
    if (!res.ok) throw new Error('Failed to reschedule order');
    return res.json();
  },

  cancelOrder: async (id: number, reason: string, refundAmountRupees: number = 0): Promise<Order> => {
    const params = new URLSearchParams({
      reason,
      refund_amount_rupees: refundAmountRupees.toString(),
    });
    const res = await fetch(`${API_BASE}/orders/${id}/cancel?${params.toString()}`, {
      method: 'POST',
    });
    if (!res.ok) throw new Error('Failed to cancel order');
    return res.json();
  },

  // Customers
  getCustomers: async (search?: string): Promise<Customer[]> => {
    const params = search ? `?search=${encodeURIComponent(search)}` : '';
    const res = await fetch(`${API_BASE}/customers${params}`);
    if (!res.ok) throw new Error('Failed to fetch customers');
    return res.json();
  },

  getCustomerById: async (id: number): Promise<CustomerDetail> => {
    const res = await fetch(`${API_BASE}/customers/${id}`);
    if (!res.ok) throw new Error('Customer not found');
    return res.json();
  },

  createCustomer: async (data: Partial<CustomerDetail>): Promise<Customer> => {
    const res = await fetch(`${API_BASE}/customers`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    });
    if (!res.ok) throw new Error('Failed to create customer');
    return res.json();
  },

  updateCustomerMeasurements: async (customerId: number, measurements: Record<string, any>): Promise<CustomerDetail> => {
    const res = await fetch(`${API_BASE}/customers/${customerId}/measurements`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(measurements),
    });
    if (!res.ok) throw new Error('Failed to update measurements');
    return res.json();
  },

  // Finance
  getFinanceSummary: async () => {
    const res = await fetch(`${API_BASE}/finance/summary`);
    if (!res.ok) throw new Error('Failed to fetch finance summary');
    return res.json();
  },

  getPayments: async (customerId?: number): Promise<Payment[]> => {
    const params = customerId ? `?customer_id=${customerId}` : '';
    const res = await fetch(`${API_BASE}/finance/payments${params}`);
    if (!res.ok) throw new Error('Failed to fetch payments');
    return res.json();
  },

  recordPayment: async (data: { customer_id: number; order_id?: number; amount_rupees: number; payment_method: string; notes?: string }): Promise<Payment> => {
    const res = await fetch(`${API_BASE}/finance/payments`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    });
    if (!res.ok) throw new Error('Failed to record payment');
    return res.json();
  },

  getExpenses: async (): Promise<Expense[]> => {
    const res = await fetch(`${API_BASE}/finance/expenses`);
    if (!res.ok) throw new Error('Failed to fetch expenses');
    return res.json();
  },

  recordExpense: async (data: { order_id?: number; category: string; description: string; amount_rupees: number }): Promise<Expense> => {
    const res = await fetch(`${API_BASE}/finance/expenses`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    });
    if (!res.ok) throw new Error('Failed to record expense');
    return res.json();
  },

  // Business Intelligence & Growth
  getProfitability: async (): Promise<CategoryProfitability[]> => {
    const res = await fetch(`${API_BASE}/analytics/profitability`);
    if (!res.ok) throw new Error('Failed to fetch category profitability');
    return res.json();
  },

  getUnderpricingAlerts: async (): Promise<UnderpricingAlert[]> => {
    const res = await fetch(`${API_BASE}/analytics/underpricing`);
    if (!res.ok) throw new Error('Failed to fetch underpricing alerts');
    return res.json();
  },

  checkCapacity: async (targetDate?: string, garmentType: string = 'Suit', quantity: number = 1): Promise<CapacityCheckResponse> => {
    const res = await fetch(`${API_BASE}/analytics/capacity`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        target_date: targetDate,
        additional_garment_type: garmentType,
        additional_quantity: quantity,
      }),
    });
    if (!res.ok) throw new Error('Failed to check workload capacity');
    return res.json();
  },

  getPricingRecommendation: async (garmentType: string, materialExpense: number, labourHours: number, desiredRate?: number): Promise<PricingRecommendationResponse> => {
    const res = await fetch(`${API_BASE}/analytics/pricing-recommendation`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        garment_type: garmentType,
        material_expense_rupees: materialExpense,
        estimated_labour_hours: labourHours,
        desired_hourly_earnings_rupees: desiredRate,
      }),
    });
    if (!res.ok) throw new Error('Failed to compute pricing recommendation');
    return res.json();
  },

  runWhatIf: async (garmentType: string, currentPrice: number, newPrice: number): Promise<WhatIfResponse> => {
    const res = await fetch(`${API_BASE}/analytics/what-if`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        garment_type: garmentType,
        current_price_rupees: currentPrice,
        new_price_rupees: newPrice,
      }),
    });
    if (!res.ok) throw new Error('Failed to run what-if simulation');
    return res.json();
  },

  getOrderAdvisor: async (data: {
    garment_type: string;
    total_amount_rupees: number;
    material_expense_rupees: number;
    delivery_date?: string;
  }): Promise<OrderAdvisorResponse> => {
    const res = await fetch(`${API_BASE}/analytics/order-advisor`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    });
    if (!res.ok) throw new Error('Failed to fetch order advice');
    return res.json();
  },

  getRetentionMetrics: async (inactiveDays: number = 45): Promise<RetentionMetrics> => {
    const res = await fetch(`${API_BASE}/analytics/retention?inactive_days=${inactiveDays}`);
    if (!res.ok) throw new Error('Failed to fetch retention metrics');
    return res.json();
  },

  getDailyBriefing: async (): Promise<DailyBriefing> => {
    const res = await fetch(`${API_BASE}/analytics/daily-briefing`);
    if (!res.ok) throw new Error('Failed to fetch daily briefing');
    return res.json();
  },

  // Reminders
  getReminders: async (): Promise<Reminder[]> => {
    const res = await fetch(`${API_BASE}/reminders`);
    if (!res.ok) throw new Error('Failed to fetch reminders');
    return res.json();
  },

  createReminder: async (data: { title: string; message: string; due_date: string; reminder_type: string; customer_id?: number }): Promise<Reminder> => {
    const res = await fetch(`${API_BASE}/reminders`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    });
    if (!res.ok) throw new Error('Failed to create reminder');
    return res.json();
  },

  updateReminderStatus: async (id: number, status: string): Promise<Reminder> => {
    const res = await fetch(`${API_BASE}/reminders/${id}/status`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ status }),
    });
    if (!res.ok) throw new Error('Failed to update reminder status');
    return res.json();
  },

  // Vocabulary
  getVocabularies: async (): Promise<PersonalisedVocabulary[]> => {
    const res = await fetch(`${API_BASE}/vocabulary`);
    if (!res.ok) throw new Error('Failed to fetch vocabulary');
    return res.json();
  },

  createVocabulary: async (data: { term: string; definition_description: string; customer_id?: number }): Promise<PersonalisedVocabulary> => {
    const res = await fetch(`${API_BASE}/vocabulary`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    });
    if (!res.ok) throw new Error('Failed to create vocabulary entry');
    return res.json();
  },

  // Settings
  getProfile: async (): Promise<BusinessProfile> => {
    const res = await fetch(`${API_BASE}/settings/profile`);
    if (!res.ok) throw new Error('Failed to fetch profile');
    return res.json();
  },

  updateProfile: async (data: Partial<BusinessProfile>): Promise<BusinessProfile> => {
    const res = await fetch(`${API_BASE}/settings/profile`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    });
    if (!res.ok) throw new Error('Failed to update profile');
    return res.json();
  },

  resetDemoData: async () => {
    const res = await fetch(`${API_BASE}/settings/reset-demo`, { method: 'POST' });
    if (!res.ok) throw new Error('Failed to reset demo data');
    return res.json();
  },

  clearAllData: async () => {
    const res = await fetch(`${API_BASE}/settings/clear-data`, { method: 'POST' });
    if (!res.ok) throw new Error('Failed to clear data');
    return res.json();
  },
};
