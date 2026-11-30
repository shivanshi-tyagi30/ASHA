import React, { useState, useEffect } from 'react';
import {
  Wallet,
  IndianRupee,
  TrendingUp,
  CreditCard,
  Plus,
  ArrowDownRight,
  ArrowUpRight,
  Clock,
  Info,
  Calendar,
  AlertTriangle,
  Receipt,
} from 'lucide-react';
import { api } from '../services/api';
import { useLanguage, words } from '../services/preferences';
import { useDialog } from '../components/useDialog';
import { Payment, Expense, Customer, Order } from '../types';

export const FinancePage: React.FC = () => {
  const [language] = useLanguage();
  const t = (en: string, hi: string, hinglish: string) => words(language, en, hi, hinglish);
  const [summary, setSummary] = useState<any>(null);
  const [payments, setPayments] = useState<Payment[]>([]);
  const [expenses, setExpenses] = useState<Expense[]>([]);
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [orders, setOrders] = useState<Order[]>([]);
  const [loading, setLoading] = useState(true);

  // Modals
  const [showPaymentModal, setShowPaymentModal] = useState(false);
  const [showExpenseModal, setShowExpenseModal] = useState(false);

  // Forms
  const [payForm, setPayForm] = useState({
    customer_id: 0,
    order_id: 0,
    amount_rupees: 200,
    payment_method: 'Cash',
    notes: '',
  });

  const [expForm, setExpForm] = useState({
    order_id: 0,
    category: 'Material',
    description: '',
    amount_rupees: 150,
  });

  useDialog(showPaymentModal || showExpenseModal, () => { setShowPaymentModal(false); setShowExpenseModal(false); });

  useEffect(() => {
    loadFinanceData();
  }, []);

  const loadFinanceData = async () => {
    try {
      setLoading(true);
      const [sumData, payData, expData, custData, ordData] = await Promise.all([
        api.getFinanceSummary(),
        api.getPayments(),
        api.getExpenses(),
        api.getCustomers(),
        api.getOrders(),
      ]);
      setSummary(sumData);
      setPayments(payData);
      setExpenses(expData);
      setCustomers(custData);
      setOrders(ordData);
      if (custData.length > 0 && payForm.customer_id === 0) {
        setPayForm((prev) => ({ ...prev, customer_id: custData[0].id }));
      }
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const handleRecordPayment = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.recordPayment({
        customer_id: payForm.customer_id,
        order_id: payForm.order_id || undefined,
        amount_rupees: payForm.amount_rupees,
        payment_method: payForm.payment_method,
        notes: payForm.notes,
      });
      setShowPaymentModal(false);
      loadFinanceData();
    } catch (err: any) {
      alert(err.message || 'Failed to record payment');
    }
  };

  const handleRecordExpense = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.recordExpense({
        order_id: expForm.order_id || undefined,
        category: expForm.category,
        description: expForm.description,
        amount_rupees: expForm.amount_rupees,
      });
      setShowExpenseModal(false);
      loadFinanceData();
    } catch (err: any) {
      alert(err.message || 'Failed to record expense');
    }
  };

  if (loading) {
    return <div className="text-center py-12 text-sm text-textSecondary">Loading financial ledger...</div>;
  }

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-8 pb-24">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-textPrimary tracking-tight">{t('Your money', 'आपका हिसाब', 'Aapka hisaab')}</h1>
          <p className="text-sm text-textSecondary">
            Distinguishing booked value, actual cash in hand, material costs, and hourly earnings
          </p>
        </div>

        <div className="flex items-center space-x-2">
          <button
            onClick={() => setShowExpenseModal(true)}
            className="flex items-center space-x-1.5 px-4 py-2.5 rounded-control border border-controlBorder bg-surface hover:bg-surfaceMuted text-xs font-semibold text-textPrimary transition-colors"
          >
            <Plus className="w-4 h-4 text-error" />
            <span>Record Expense</span>
          </button>
          <button
            onClick={() => setShowPaymentModal(true)}
            className="flex items-center space-x-1.5 px-4 py-2.5 rounded-control bg-accent hover:bg-accent-pressed text-onAccent text-xs font-semibold shadow-subtle transition-colors active:scale-[0.98]"
          >
            <Plus className="w-4 h-4" />
            <span>Record Payment</span>
          </button>
        </div>
      </div>

      {/* Critical Terminology Note Alert Banner */}
      <div className="bg-surfaceMuted rounded-card p-4 border border-borderSubtle text-xs text-textSecondary flex items-start space-x-3">
        <Info className="w-5 h-5 text-accent flex-shrink-0 mt-0.5" />
        <div>
          <span className="font-semibold text-textPrimary">Essential Financial Distinction:</span>
          <p className="mt-0.5 leading-relaxed">
            <strong>Earnings after recorded costs</strong> = Completed revenue minus recorded direct material expenses and overheads.
            It is <em>never</em> mislabeled as "net profit", ensuring transparent micro-business cashflow without confusing accounting jargon.
          </p>
        </div>
      </div>

      {/* 4 Primary Financial Cards */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {/* Actual Cash Received */}
        <div className="bg-surface rounded-card p-5 border border-borderSubtle shadow-subtle">
          <div className="flex items-center justify-between text-textSecondary text-xs font-medium mb-1">
            <span>Actual Cash Received</span>
            <ArrowDownRight className="w-4 h-4 text-success" />
          </div>
          <div className="text-2xl font-bold text-success">
            ₹{summary?.actual_cash_received_rupees?.toLocaleString('en-IN') || 0}
          </div>
          <p className="text-[11px] text-textSecondary mt-1">Realized payments in hand/UPI</p>
        </div>

        {/* Outstanding Market Payments */}
        <div className="bg-surface rounded-card p-5 border border-borderSubtle shadow-subtle">
          <div className="flex items-center justify-between text-textSecondary text-xs font-medium mb-1">
            <span>Pending Market Dues</span>
            <IndianRupee className="w-4 h-4 text-warning" />
          </div>
          <div className="text-2xl font-bold text-warning">
            ₹{summary?.outstanding_payments_rupees?.toLocaleString('en-IN') || 0}
          </div>
          <p className="text-[11px] text-textSecondary mt-1">
            ₹{summary?.overdue_payments_rupees || 0} currently overdue
          </p>
        </div>

        {/* Recorded Costs (Material + Overhead) */}
        <div className="bg-surface rounded-card p-5 border border-borderSubtle shadow-subtle">
          <div className="flex items-center justify-between text-textSecondary text-xs font-medium mb-1">
            <span>Recorded Expenses</span>
            <ArrowUpRight className="w-4 h-4 text-error" />
          </div>
          <div className="text-2xl font-bold text-error">
            ₹{((summary?.material_expenses_rupees || 0) + (summary?.other_recorded_expenses_rupees || 0)).toLocaleString('en-IN')}
          </div>
          <p className="text-[11px] text-textSecondary mt-1">
            Material: ₹{summary?.material_expenses_rupees || 0} • Other: ₹{summary?.other_recorded_expenses_rupees || 0}
          </p>
        </div>

        {/* Earnings Per Working Hour */}
        <div className="bg-surface rounded-card p-5 border border-borderSubtle shadow-subtle">
          <div className="flex items-center justify-between text-textSecondary text-xs font-medium mb-1">
            <span>Yield / Working Hour</span>
            <TrendingUp className="w-4 h-4 text-accent" />
          </div>
          <div className="text-2xl font-bold text-accent">
            ₹{summary?.earnings_per_working_hour_rupees || 0}/hr
          </div>
          <p className="text-[11px] text-textSecondary mt-1">
            Over {summary?.total_labour_hours_logged || 0} logged labour hours
          </p>
        </div>
      </div>

      {/* Two Column Section: Payments Ledger & Recorded Expenses */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Payments Received History */}
        <div className="bg-surface rounded-card p-5 border border-borderSubtle shadow-subtle">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-base font-semibold text-textPrimary flex items-center space-x-2">
              <CreditCard className="w-4 h-4 text-success" />
              <span>Payments Received</span>
            </h2>
            <span className="text-xs text-textSecondary">{payments.length} entries</span>
          </div>

          <div className="space-y-2.5 max-h-[420px] overflow-y-auto pr-1">
            {payments.map((p) => {
              const cust = customers.find((c) => c.id === p.customer_id);
              return (
                <div
                  key={p.id}
                  className="flex items-center justify-between p-3 rounded-control bg-background border border-borderSubtle text-xs"
                >
                  <div>
                    <span className="font-semibold text-textPrimary block">
                      {cust?.name || 'Walk-in Client'}
                    </span>
                    <span className="text-[11px] text-textSecondary">
                      {new Date(p.payment_date).toLocaleDateString('en-IN')} via {p.payment_method}
                      {p.notes ? ` • ${p.notes}` : ''}
                    </span>
                  </div>
                  <span className="text-sm font-bold text-success">+₹{p.amount_rupees}</span>
                </div>
              );
            })}
          </div>
        </div>

        {/* Expenses Incurred History */}
        <div className="bg-surface rounded-card p-5 border border-borderSubtle shadow-subtle">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-base font-semibold text-textPrimary flex items-center space-x-2">
              <Receipt className="w-4 h-4 text-error" />
              <span>Recorded Expenses</span>
            </h2>
            <span className="text-xs text-textSecondary">{expenses.length} entries</span>
          </div>

          <div className="space-y-2.5 max-h-[420px] overflow-y-auto pr-1">
            {expenses.map((e) => (
              <div
                key={e.id}
                className="flex items-center justify-between p-3 rounded-control bg-background border border-borderSubtle text-xs"
              >
                <div>
                  <span className="font-semibold text-textPrimary block">{e.description}</span>
                  <span className="text-[11px] text-textSecondary">
                    {e.category} • {new Date(e.expense_date).toLocaleDateString('en-IN')}
                  </span>
                </div>
                <span className="text-sm font-bold text-error">-₹{e.amount_rupees}</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Record Payment Modal */}
      {showPaymentModal && (
        <div role="dialog" aria-modal="true" tabIndex={-1} className="fixed inset-0 z-50 bg-textPrimary/40 flex items-center justify-center p-4">
          <div className="bg-surface rounded-sheet max-w-sm w-full p-6 shadow-2xl border border-borderSubtle">
            <h3 className="text-lg font-bold text-textPrimary mb-3">Record Received Payment</h3>
            <form onSubmit={handleRecordPayment} className="space-y-3 text-xs">
              <div>
                <label className="font-semibold text-textPrimary block mb-1">Customer</label>
                <select
                  value={payForm.customer_id}
                  onChange={(e) => setPayForm({ ...payForm, customer_id: parseInt(e.target.value) })}
                  className="w-full min-h-[52px] bg-surface border border-controlBorder rounded-control px-3 text-sm text-textPrimary"
                  required
                >
                  {customers.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="font-semibold text-textPrimary block mb-1">Amount Received (₹)</label>
                <input
                  type="number"
                  value={payForm.amount_rupees}
                  onChange={(e) => setPayForm({ ...payForm, amount_rupees: parseFloat(e.target.value) || 0 })}
                  className="w-full min-h-[52px] bg-surface border border-controlBorder rounded-control px-3 text-sm text-textPrimary font-bold text-success"
                  required
                />
              </div>

              <div>
                <label className="font-semibold text-textPrimary block mb-1">Payment Method</label>
                <select
                  value={payForm.payment_method}
                  onChange={(e) => setPayForm({ ...payForm, payment_method: e.target.value })}
                  className="w-full min-h-[52px] bg-surface border border-controlBorder rounded-control px-3 text-sm text-textPrimary"
                >
                  <option value="Cash">Cash</option>
                  <option value="UPI">UPI / GPay / PhonePe</option>
                  <option value="Bank Transfer">Bank Transfer</option>
                </select>
              </div>

              <div>
                <label className="font-semibold text-textPrimary block mb-1">Notes</label>
                <input
                  type="text"
                  value={payForm.notes}
                  onChange={(e) => setPayForm({ ...payForm, notes: e.target.value })}
                  placeholder="e.g. Suit final settlement"
                  className="w-full min-h-[52px] bg-surface border border-controlBorder rounded-control px-3 text-sm text-textPrimary"
                />
              </div>

              <div className="flex justify-end space-x-2 pt-3 border-t border-borderSubtle">
                <button
                  type="button"
                  onClick={() => setShowPaymentModal(false)}
                  className="px-4 py-2 rounded-control border border-borderSubtle"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-5 py-2 rounded-control bg-accent text-onAccent font-semibold"
                >
                  Save Payment
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Record Expense Modal */}
      {showExpenseModal && (
        <div role="dialog" aria-modal="true" tabIndex={-1} className="fixed inset-0 z-50 bg-textPrimary/40 flex items-center justify-center p-4">
          <div className="bg-surface rounded-sheet max-w-sm w-full p-6 shadow-2xl border border-borderSubtle">
            <h3 className="text-lg font-bold text-textPrimary mb-3">Record Workshop Expense</h3>
            <form onSubmit={handleRecordExpense} className="space-y-3 text-xs">
              <div>
                <label className="font-semibold text-textPrimary block mb-1">Expense Category</label>
                <select
                  value={expForm.category}
                  onChange={(e) => setExpForm({ ...expForm, category: e.target.value })}
                  className="w-full min-h-[52px] bg-surface border border-controlBorder rounded-control px-3 text-sm text-textPrimary"
                >
                  <option value="Material">Material (Lining, Lace, Zari)</option>
                  <option value="Thread/Lace">Threads, Needles, Buttons</option>
                  <option value="Maintenance">Machine Repair &amp; Oil</option>
                  <option value="Electricity">Electricity / Workshop Bill</option>
                  <option value="Transport">Delivery / Travel</option>
                  <option value="Other">Other Miscellaneous</option>
                </select>
              </div>

              <div>
                <label className="font-semibold text-textPrimary block mb-1">Description</label>
                <input
                  type="text"
                  value={expForm.description}
                  onChange={(e) => setExpForm({ ...expForm, description: e.target.value })}
                  placeholder="e.g. Cotton lining fabric and zippers"
                  className="w-full min-h-[52px] bg-surface border border-controlBorder rounded-control px-3 text-sm text-textPrimary"
                  required
                />
              </div>

              <div>
                <label className="font-semibold text-textPrimary block mb-1">Amount Spent (₹)</label>
                <input
                  type="number"
                  value={expForm.amount_rupees}
                  onChange={(e) => setExpForm({ ...expForm, amount_rupees: parseFloat(e.target.value) || 0 })}
                  className="w-full min-h-[52px] bg-surface border border-controlBorder rounded-control px-3 text-sm text-textPrimary font-bold text-error"
                  required
                />
              </div>

              <div className="flex justify-end space-x-2 pt-3 border-t border-borderSubtle">
                <button
                  type="button"
                  onClick={() => setShowExpenseModal(false)}
                  className="px-4 py-2 rounded-control border border-borderSubtle"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-5 py-2 rounded-control bg-error text-onAccent font-semibold"
                >
                  Save Expense
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
