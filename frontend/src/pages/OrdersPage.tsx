import React, { useState, useEffect } from 'react';
import {
  Scissors,
  Plus,
  Search,
  Filter,
  Calendar,
  IndianRupee,
  Clock,
  CheckCircle,
  AlertTriangle,
  RotateCcw,
  Edit,
  XCircle,
  Eye,
  User,
  ArrowUpDown,
} from 'lucide-react';
import { api } from '../services/api';
import { useLanguage, words } from '../services/preferences';
import { useDialog } from '../components/useDialog';
import { Order, Customer } from '../types';

export const OrdersPage: React.FC = () => {
  const [language] = useLanguage();
  const t = (en: string, hi: string, hinglish: string) => words(language, en, hi, hinglish);
  const [orders, setOrders] = useState<Order[]>([]);
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [loading, setLoading] = useState(true);
  const [statusFilter, setStatusFilter] = useState('all');
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedOrder, setSelectedOrder] = useState<Order | null>(null);

  // Modal states
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [showEditModal, setShowEditModal] = useState(false);
  const [showRescheduleModal, setShowRescheduleModal] = useState(false);
  const [showCancelModal, setShowCancelModal] = useState(false);

  // Form states
  const [formData, setFormData] = useState({
    customer_id: 0,
    garment_type: 'Suit',
    specifications: '',
    design_preferences: '',
    total_amount_rupees: 850,
    advance_payment_rupees: 0,
    material_expense_rupees: 0,
    labour_hours: 0,
    delivery_date: new Date(Date.now() + 4 * 86400000).toISOString().split('T')[0],
  });

  const [rescheduleDate, setRescheduleDate] = useState('');
  const [cancelReason, setCancelReason] = useState('Customer request');
  const [cancelRefund, setCancelRefund] = useState(0);

  useDialog(showCreateModal || showRescheduleModal || showCancelModal, () => { setShowCreateModal(false); setShowRescheduleModal(false); setShowCancelModal(false); });

  useEffect(() => {
    loadData();
  }, [statusFilter, searchQuery]);

  const loadData = async () => {
    try {
      setLoading(true);
      const [ordersData, customersData] = await Promise.all([
        api.getOrders(statusFilter, undefined, searchQuery),
        api.getCustomers(),
      ]);
      setOrders(ordersData);
      setCustomers(customersData);
      if (customersData.length > 0 && formData.customer_id === 0) {
        setFormData((prev) => ({ ...prev, customer_id: customersData[0].id }));
      }
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const handleCreateOrder = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.createOrder({
        customer_id: formData.customer_id,
        garment_type: formData.garment_type,
        specifications: formData.specifications,
        design_preferences: formData.design_preferences,
        total_amount_rupees: formData.total_amount_rupees,
        advance_payment_rupees: formData.advance_payment_rupees,
        material_expense_rupees: formData.material_expense_rupees,
        labour_hours: formData.labour_hours,
        delivery_date: new Date(formData.delivery_date).toISOString(),
      });
      setShowCreateModal(false);
      loadData();
    } catch (err: any) {
      alert(err.message || 'Failed to create order');
    }
  };

  const handleRepeatOrder = (order: Order) => {
    setFormData({
      customer_id: order.customer_id,
      garment_type: order.garment_type,
      specifications: `${order.specifications || ''} (Repeat Order)`,
      design_preferences: order.design_preferences || '',
      total_amount_rupees: order.total_amount_rupees,
      advance_payment_rupees: 0,
      material_expense_rupees: order.material_expense_rupees,
      labour_hours: order.labour_hours,
      delivery_date: new Date(Date.now() + 5 * 86400000).toISOString().split('T')[0],
    });
    setShowCreateModal(true);
  };

  const handleStatusChange = async (orderId: number, newStatus: string) => {
    try {
      await api.updateOrder(orderId, { status: newStatus as any });
      loadData();
    } catch (err: any) {
      alert(err.message || 'Failed to update order status');
    }
  };

  const handleRescheduleSubmit = async () => {
    if (!selectedOrder || !rescheduleDate) return;
    try {
      await api.rescheduleOrder(selectedOrder.id, new Date(rescheduleDate).toISOString());
      setShowRescheduleModal(false);
      loadData();
    } catch (err: any) {
      alert(err.message || 'Failed to reschedule');
    }
  };

  const handleCancelSubmit = async () => {
    if (!selectedOrder) return;
    try {
      await api.cancelOrder(selectedOrder.id, cancelReason, cancelRefund);
      setShowCancelModal(false);
      loadData();
    } catch (err: any) {
      alert(err.message || 'Failed to cancel order');
    }
  };

  const statusColors: Record<string, string> = {
    pending: 'bg-warning-subtle text-warning border-warning/30',
    in_progress: 'bg-accent-subtle text-accent border-accent/30',
    completed: 'bg-success-subtle text-success border-success/30',
    delivered: 'bg-surfaceMuted text-textSecondary border-borderSubtle',
    cancelled: 'bg-error-subtle text-error border-error/30',
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6 pb-24">
      {/* Top Controls Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-textPrimary tracking-tight">{t('Your orders', 'आपके काम', 'Aapke kaam')}</h1>
          <p className="text-sm text-textSecondary">
            {t('See what is ready, what is due and what money is still to collect.', 'तैयार काम, डिलीवरी और बाकी पैसे देखिए।', 'Taiyar kaam, delivery aur baaki paise dekhiye.')}
          </p>
        </div>

        <button
          onClick={() => setShowCreateModal(true)}
          className="flex items-center space-x-2 bg-accent hover:bg-accent-pressed text-onAccent px-5 py-3 rounded-control text-sm font-semibold shadow-subtle transition-colors active:scale-[0.98]"
        >
          <Plus className="w-4 h-4" />
          <span>{t('New order', 'नया काम', 'Naya kaam')}</span>
        </button>
      </div>

      {/* Filter and Search Bar */}
      <div className="bg-surface rounded-card p-4 border border-borderSubtle shadow-subtle flex flex-col md:flex-row items-center justify-between gap-4">
        {/* Status Filter Tabs */}
        <div className="flex items-center space-x-1 overflow-x-auto w-full md:w-auto pb-2 md:pb-0">
          {[
            { id: 'all', label: 'All Orders' },
            { id: 'pending', label: 'Pending' },
            { id: 'in_progress', label: 'In Progress' },
            { id: 'completed', label: 'Completed' },
            { id: 'delivered', label: 'Delivered' },
            { id: 'cancelled', label: 'Cancelled' },
          ].map((tab) => (
            <button
              key={tab.id}
              onClick={() => setStatusFilter(tab.id)}
              className={`px-3 py-1.5 rounded-chip text-xs font-semibold whitespace-nowrap transition-colors ${
                statusFilter === tab.id
                  ? 'bg-accent text-onAccent'
                  : 'bg-surface text-textSecondary hover:bg-surfaceMuted'
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>

        {/* Search Input */}
        <div className="relative w-full md:w-72">
          <Search className="w-4 h-4 text-textSecondary absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search customer, order #, or dress..."
            className="w-full pl-9 pr-4 py-2 bg-background border border-controlBorder rounded-control text-xs text-textPrimary focus:outline-none focus:ring-1 focus:ring-accent"
          />
        </div>
      </div>

      {/* Orders List / Table */}
      {loading ? (
        <div className="text-center py-12 text-textSecondary text-sm">Loading orders...</div>
      ) : orders.length === 0 ? (
        <div className="bg-surface rounded-card p-12 text-center border border-borderSubtle">
          <Scissors className="w-12 h-12 text-textDisabled mx-auto mb-3" />
          <h3 className="text-base font-semibold text-textPrimary">No orders found</h3>
          <p className="text-xs text-textSecondary mt-1">Try changing your filters or speak to create a new order.</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {orders.map((order) => {
            const isOverdue =
              new Date(order.delivery_date) < new Date() &&
              (order.status === 'pending' || order.status === 'in_progress');

            return (
              <div
                key={order.id}
                className={`bg-surface rounded-card p-5 border shadow-subtle flex flex-col justify-between transition-colors hover:border-accent/40 ${
                  isOverdue ? 'border-error/50 bg-error-subtle/10' : 'border-borderSubtle'
                }`}
              >
                <div>
                  {/* Top order meta */}
                  <div className="flex items-start justify-between mb-3">
                    <div>
                      <span className="text-[11px] font-mono text-textSecondary block">{order.order_number}</span>
                      <h3 className="font-bold text-textPrimary text-base mt-0.5">{order.customer_name}</h3>
                    </div>
                    <span
                      className={`text-[11px] font-semibold px-2.5 py-0.5 rounded-chip border uppercase tracking-wider ${
                        statusColors[order.status] || 'bg-surfaceMuted text-textSecondary'
                      }`}
                    >
                      {order.status.replace('_', ' ')}
                    </span>
                  </div>

                  {/* Garment details */}
                  <div className="text-xs text-textSecondary space-y-1 mb-4">
                    <div className="flex items-center space-x-1.5 text-textPrimary font-medium">
                      <Scissors className="w-3.5 h-3.5 text-accent" />
                      <span>{order.garment_type}</span>
                    </div>
                    {order.specifications && (
                      <p className="line-clamp-2 text-textSecondary italic">"{order.specifications}"</p>
                    )}
                  </div>

                  {/* Financial Breakdown */}
                  <div className="grid grid-cols-3 gap-2 bg-surfaceMuted p-2.5 rounded-control text-xs mb-4">
                    <div>
                      <span className="text-textSecondary text-[10px] block">Total</span>
                      <span className="font-bold text-textPrimary">₹{order.total_amount_rupees}</span>
                    </div>
                    <div>
                      <span className="text-textSecondary text-[10px] block">Advance</span>
                      <span className="font-semibold text-success">₹{order.advance_payment_rupees}</span>
                    </div>
                    <div>
                      <span className="text-textSecondary text-[10px] block">Dues</span>
                      <span className={`font-bold ${order.remaining_dues_rupees > 0 ? 'text-error' : 'text-textDisabled'}`}>
                        ₹{order.remaining_dues_rupees}
                      </span>
                    </div>
                  </div>

                  {/* Historical Measurements Snapshot badge if available */}
                  {order.historical_measurements && (
                    <div className="text-[11px] text-textSecondary bg-background p-2 rounded-control mb-4 border border-borderSubtle">
                      <span className="font-semibold text-accent block mb-0.5">Measurements Snapshot:</span>
                      <div className="flex flex-wrap gap-2 text-[10px]">
                        {Object.entries(order.historical_measurements)
                          .filter(([_, v]) => typeof v === 'number')
                          .slice(0, 4)
                          .map(([k, v]) => (
                            <span key={k} className="bg-surface px-1.5 py-0.5 rounded border border-borderSubtle">
                              {k}: {v}"
                            </span>
                          ))}
                      </div>
                    </div>
                  )}

                  {/* Delivery date & Overdue indicator */}
                  <div className="flex items-center justify-between text-xs mb-4">
                    <div className="flex items-center space-x-1.5 text-textSecondary">
                      <Calendar className="w-3.5 h-3.5 text-accent" />
                      <span>{new Date(order.delivery_date).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })}</span>
                    </div>
                    {isOverdue && (
                      <span className="text-[11px] font-bold text-error flex items-center space-x-1">
                        <AlertTriangle className="w-3 h-3" />
                        <span>Overdue!</span>
                      </span>
                    )}
                  </div>
                </div>

                {/* Bottom Actions */}
                <div className="pt-3 border-t border-borderSubtle flex items-center justify-between gap-2 text-xs">
                  {/* Status quick toggle */}
                  {order.status === 'pending' && (
                    <button
                      onClick={() => handleStatusChange(order.id, 'in_progress')}
                      className="px-2.5 py-1.5 bg-accent-subtle text-accent rounded-control font-semibold hover:bg-accent hover:text-onAccent transition-colors"
                    >
                      Start Work
                    </button>
                  )}
                  {order.status === 'in_progress' && (
                    <button
                      onClick={() => handleStatusChange(order.id, 'completed')}
                      className="px-2.5 py-1.5 bg-success-subtle text-success rounded-control font-semibold hover:bg-success hover:text-onAccent transition-colors"
                    >
                      Mark Complete
                    </button>
                  )}
                  {order.status === 'completed' && (
                    <button
                      onClick={() => handleStatusChange(order.id, 'delivered')}
                      className="px-2.5 py-1.5 bg-surfaceMuted text-textPrimary rounded-control font-semibold hover:bg-borderSubtle transition-colors"
                    >
                      Mark Delivered
                    </button>
                  )}

                  <div className="flex items-center space-x-1.5 ml-auto">
                    {/* Repeat Order Button */}
                    <button
                      onClick={() => handleRepeatOrder(order)}
                      title="Repeat this exact order for customer"
                      className="p-1.5 rounded-control text-textSecondary hover:text-accent hover:bg-accent-subtle transition-colors"
                    >
                      <RotateCcw className="w-4 h-4" />
                    </button>

                    {/* Reschedule Button */}
                    <button
                      onClick={() => {
                        setSelectedOrder(order);
                        setRescheduleDate(order.delivery_date.split('T')[0]);
                        setShowRescheduleModal(true);
                      }}
                      title="Reschedule delivery date"
                      className="p-1.5 rounded-control text-textSecondary hover:text-warning hover:bg-warning-subtle transition-colors"
                    >
                      <Calendar className="w-4 h-4" />
                    </button>

                    {/* Cancel Order Button */}
                    {order.status !== 'cancelled' && (
                      <button
                        onClick={() => {
                          setSelectedOrder(order);
                          setShowCancelModal(true);
                        }}
                        title="Cancel order"
                        className="p-1.5 rounded-control text-textSecondary hover:text-error hover:bg-error-subtle transition-colors"
                      >
                        <XCircle className="w-4 h-4" />
                      </button>
                    )}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Create / Repeat Order Modal */}
      {showCreateModal && (
        <div role="dialog" aria-modal="true" tabIndex={-1} className="fixed inset-0 z-50 bg-textPrimary/40 flex items-center justify-center p-4">
          <div className="bg-surface rounded-sheet max-w-xl w-full p-6 shadow-2xl border border-borderSubtle max-h-[90vh] overflow-y-auto">
            <h2 className="text-xl font-bold text-textPrimary mb-4">Book Tailoring Order</h2>
            <form onSubmit={handleCreateOrder} className="space-y-4 text-xs">
              <div>
                <label className="font-semibold text-textPrimary block mb-1">Customer</label>
                <select
                  value={formData.customer_id}
                  onChange={(e) => setFormData({ ...formData, customer_id: parseInt(e.target.value) })}
                  className="w-full min-h-[52px] bg-surface border border-controlBorder rounded-control px-3 text-sm text-textPrimary"
                  required
                >
                  {customers.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name} ({c.phone || 'No phone'})
                    </option>
                  ))}
                </select>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="font-semibold text-textPrimary block mb-1">Garment Type</label>
                  <select
                    value={formData.garment_type}
                    onChange={(e) => setFormData({ ...formData, garment_type: e.target.value })}
                    className="w-full min-h-[52px] bg-surface border border-controlBorder rounded-control px-3 text-sm text-textPrimary"
                  >
                    <option value="Suit">Suit</option>
                    <option value="Blouse">Blouse</option>
                    <option value="Lehenga">Lehenga</option>
                    <option value="Kurti">Kurti</option>
                    <option value="Anarkali">Anarkali</option>
                    <option value="Gown">Gown</option>
                  </select>
                </div>
                <div>
                  <label className="font-semibold text-textPrimary block mb-1">Delivery Date</label>
                  <input
                    type="date"
                    value={formData.delivery_date}
                    onChange={(e) => setFormData({ ...formData, delivery_date: e.target.value })}
                    className="w-full min-h-[52px] bg-surface border border-controlBorder rounded-control px-3 text-sm text-textPrimary"
                    required
                  />
                </div>
              </div>

              <div>
                <label className="font-semibold text-textPrimary block mb-1">Specifications &amp; Design</label>
                <input
                  type="text"
                  value={formData.specifications}
                  onChange={(e) => setFormData({ ...formData, specifications: e.target.value })}
                  placeholder="e.g. Full sleeves, deep round gala, cotton lining"
                  className="w-full min-h-[52px] bg-surface border border-controlBorder rounded-control px-3 text-sm text-textPrimary"
                />
              </div>

              <div className="grid grid-cols-3 gap-3">
                <div>
                  <label className="font-semibold text-textPrimary block mb-1">Total Agreed (₹)</label>
                  <input
                    type="number"
                    value={formData.total_amount_rupees}
                    onChange={(e) => setFormData({ ...formData, total_amount_rupees: parseFloat(e.target.value) || 0 })}
                    className="w-full min-h-[52px] bg-surface border border-controlBorder rounded-control px-3 text-sm text-textPrimary font-bold"
                    required
                  />
                </div>
                <div>
                  <label className="font-semibold text-textPrimary block mb-1">Advance (₹)</label>
                  <input
                    type="number"
                    value={formData.advance_payment_rupees}
                    onChange={(e) => setFormData({ ...formData, advance_payment_rupees: parseFloat(e.target.value) || 0 })}
                    className="w-full min-h-[52px] bg-surface border border-controlBorder rounded-control px-3 text-sm text-textPrimary font-semibold text-success"
                  />
                </div>
                <div>
                  <label className="font-semibold text-textPrimary block mb-1">Material Cost (₹)</label>
                  <input
                    type="number"
                    value={formData.material_expense_rupees}
                    onChange={(e) => setFormData({ ...formData, material_expense_rupees: parseFloat(e.target.value) || 0 })}
                    className="w-full min-h-[52px] bg-surface border border-controlBorder rounded-control px-3 text-sm text-textPrimary"
                  />
                </div>
              </div>

              <div className="flex items-center justify-end space-x-3 pt-4 border-t border-borderSubtle">
                <button
                  type="button"
                  onClick={() => setShowCreateModal(false)}
                  className="px-5 py-2.5 rounded-control border border-borderSubtle font-medium text-textSecondary"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-6 py-2.5 rounded-control bg-accent text-onAccent font-semibold shadow-subtle hover:bg-accent-pressed"
                >
                  {t('Save order', 'काम सेव करें', 'Kaam save karein')}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Reschedule Modal */}
      {showRescheduleModal && selectedOrder && (
        <div role="dialog" aria-modal="true" tabIndex={-1} className="fixed inset-0 z-50 bg-textPrimary/40 flex items-center justify-center p-4">
          <div className="bg-surface rounded-card max-w-sm w-full p-5 shadow-2xl border border-borderSubtle">
            <h3 className="text-base font-bold text-textPrimary mb-2">Reschedule Delivery</h3>
            <p className="text-xs text-textSecondary mb-4">
              Order {selectedOrder.order_number} for {selectedOrder.customer_name}.
            </p>
            <input
              type="date"
              value={rescheduleDate}
              onChange={(e) => setRescheduleDate(e.target.value)}
              className="w-full min-h-[52px] bg-surface border border-controlBorder rounded-control px-3 text-sm text-textPrimary mb-4"
            />
            <div className="flex justify-end space-x-2">
              <button
                onClick={() => setShowRescheduleModal(false)}
                className="px-4 py-2 rounded-control border border-borderSubtle text-xs"
              >
                Close
              </button>
              <button
                onClick={handleRescheduleSubmit}
                className="px-4 py-2 rounded-control bg-accent text-onAccent text-xs font-semibold"
              >
                Confirm Reschedule
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Cancel Modal */}
      {showCancelModal && selectedOrder && (
        <div role="dialog" aria-modal="true" tabIndex={-1} className="fixed inset-0 z-50 bg-textPrimary/40 flex items-center justify-center p-4">
          <div className="bg-surface rounded-card max-w-sm w-full p-5 shadow-2xl border border-borderSubtle">
            <h3 className="text-base font-bold text-error mb-2">Cancel Order</h3>
            <p className="text-xs text-textSecondary mb-3">
              Are you sure you want to cancel order {selectedOrder.order_number}?
            </p>
            <div className="space-y-3 mb-4 text-xs">
              <div>
                <label className="font-semibold text-textPrimary block mb-1">Reason</label>
                <input
                  type="text"
                  value={cancelReason}
                  onChange={(e) => setCancelReason(e.target.value)}
                  className="w-full p-2 border border-controlBorder rounded-control"
                />
              </div>
              <div>
                <label className="font-semibold text-textPrimary block mb-1">Refund Amount (₹)</label>
                <input
                  type="number"
                  value={cancelRefund}
                  onChange={(e) => setCancelRefund(parseFloat(e.target.value) || 0)}
                  className="w-full p-2 border border-controlBorder rounded-control"
                />
              </div>
            </div>
            <div className="flex justify-end space-x-2">
              <button
                onClick={() => setShowCancelModal(false)}
                className="px-4 py-2 rounded-control border border-borderSubtle text-xs"
              >
                Dismiss
              </button>
              <button
                onClick={handleCancelSubmit}
                className="px-4 py-2 rounded-control bg-error text-onAccent text-xs font-semibold"
              >
                Confirm Cancellation
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
