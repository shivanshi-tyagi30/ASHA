import React, { useState, useEffect, useRef } from 'react';
import {
  Scissors,
  Plus,
  Search,
  Calendar,
  IndianRupee,
  Clock,
  CheckCircle,
  CheckCircle2,
  AlertTriangle,
  RotateCcw,
  Edit,
  XCircle,
  Eye,
  User,
  MoreVertical,
  Truck,
  Phone,
  ArrowRight,
  Sparkles,
  TrendingUp,
} from 'lucide-react';
import { api } from '../services/api';
import { useLanguage, words } from '../services/preferences';
import { useDialog } from '../components/useDialog';
import { Order, Customer, OrderAdvisorResponse, UnderpricingAlert } from '../types';

export const OrdersPage: React.FC = () => {
  const [language] = useLanguage();
  const t = (en: string, hi: string, hinglish: string) => words(language, en, hi, hinglish);
  const [orders, setOrders] = useState<Order[]>([]);
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [loading, setLoading] = useState(true);
  const [statusFilter, setStatusFilter] = useState('all');
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedOrder, setSelectedOrder] = useState<Order | null>(null);
  const [activeMenuOrderId, setActiveMenuOrderId] = useState<number | null>(null);

  // Modal states
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [showEditModal, setShowEditModal] = useState(false);
  const [showRescheduleModal, setShowRescheduleModal] = useState(false);
  const [showCancelModal, setShowCancelModal] = useState(false);
  const [showPaymentModal, setShowPaymentModal] = useState(false);
  const [showDetailModal, setShowDetailModal] = useState(false);

  // Form states - Create / Repeat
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

  // Form states - Edit / Update
  const [editFormData, setEditFormData] = useState({
    garment_type: 'Suit',
    specifications: '',
    design_preferences: '',
    total_amount_rupees: 0,
    material_expense_rupees: 0,
    labour_hours: 0,
    delivery_date: '',
  });

  // Form states - Payment
  const [paymentAmount, setPaymentAmount] = useState<number>(0);
  const [paymentMethod, setPaymentMethod] = useState<string>('Cash');
  const [paymentNotes, setPaymentNotes] = useState<string>('');
  const [isSubmittingPayment, setIsSubmittingPayment] = useState(false);

  // Form states - Reschedule & Cancel
  const [rescheduleDate, setRescheduleDate] = useState('');
  const [cancelReason, setCancelReason] = useState('Customer request');
  const [cancelRefund, setCancelRefund] = useState(0);

  // Smart Business Advisor states
  const [orderAdvice, setOrderAdvice] = useState<OrderAdvisorResponse | null>(null);
  const [loadingAdvice, setLoadingAdvice] = useState(false);
  const [underpricingAlerts, setUnderpricingAlerts] = useState<UnderpricingAlert[]>([]);

  const menuRef = useRef<HTMLDivElement | null>(null);

  useDialog(
    showCreateModal || showEditModal || showRescheduleModal || showCancelModal || showPaymentModal || showDetailModal,
    () => {
      setShowCreateModal(false);
      setShowEditModal(false);
      setShowRescheduleModal(false);
      setShowCancelModal(false);
      setShowPaymentModal(false);
      setShowDetailModal(false);
    }
  );

  // Close card popup menus when clicking outside
  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(event.target as Node)) {
        setActiveMenuOrderId(null);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  useEffect(() => {
    loadData();
  }, [statusFilter, searchQuery]);

  // Real-time debounced Business Advisor for Create / Edit modals
  useEffect(() => {
    if (!showCreateModal && !showEditModal) {
      setOrderAdvice(null);
      return;
    }

    const currentGarment = showCreateModal ? formData.garment_type : editFormData.garment_type;
    const currentPrice = showCreateModal ? formData.total_amount_rupees : editFormData.total_amount_rupees;
    const currentMat = showCreateModal ? formData.material_expense_rupees : editFormData.material_expense_rupees;
    const currentDeliv = showCreateModal ? formData.delivery_date : editFormData.delivery_date;

    const timer = setTimeout(async () => {
      try {
        setLoadingAdvice(true);
        const advice = await api.getOrderAdvisor({
          garment_type: currentGarment,
          total_amount_rupees: Number(currentPrice) || 0,
          material_expense_rupees: Number(currentMat) || 0,
          delivery_date: currentDeliv ? new Date(currentDeliv).toISOString() : undefined,
        });
        setOrderAdvice(advice);
      } catch (e) {
        console.error('Advisor error:', e);
      } finally {
        setLoadingAdvice(false);
      }
    }, 250);

    return () => clearTimeout(timer);
  }, [
    showCreateModal,
    showEditModal,
    formData.garment_type,
    formData.total_amount_rupees,
    formData.material_expense_rupees,
    formData.delivery_date,
    editFormData.garment_type,
    editFormData.total_amount_rupees,
    editFormData.material_expense_rupees,
    editFormData.delivery_date,
  ]);

  const loadData = async () => {
    try {
      setLoading(true);
      const [ordersData, customersData, underpricingData] = await Promise.all([
        api.getOrders(statusFilter, undefined, searchQuery),
        api.getCustomers(),
        api.getUnderpricingAlerts().catch(() => [] as UnderpricingAlert[]),
      ]);
      setOrders(ordersData);
      setCustomers(customersData);
      setUnderpricingAlerts(underpricingData);
      if (customersData.length > 0 && formData.customer_id === 0) {
        setFormData((prev) => ({ ...prev, customer_id: customersData[0].id }));
      }
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const notifyChange = () => {
    window.dispatchEvent(new CustomEvent('asha-records-changed'));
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
      notifyChange();
    } catch (err: any) {
      alert(err.message || 'Failed to create order');
    }
  };

  const handleRepeatOrder = (order: Order) => {
    setActiveMenuOrderId(null);
    setFormData({
      customer_id: order.customer_id,
      garment_type: order.garment_type,
      specifications: `${order.specifications || ''} (${t('Repeat Order', 'दोबारा ऑर्डर', 'Repeat Order')})`.trim(),
      design_preferences: order.design_preferences || '',
      total_amount_rupees: order.total_amount_rupees,
      advance_payment_rupees: 0,
      material_expense_rupees: order.material_expense_rupees,
      labour_hours: order.labour_hours,
      delivery_date: new Date(Date.now() + 5 * 86400000).toISOString().split('T')[0],
    });
    setShowCreateModal(true);
  };

  const handleOpenEditModal = (order: Order) => {
    setActiveMenuOrderId(null);
    setSelectedOrder(order);
    setEditFormData({
      garment_type: order.garment_type,
      specifications: order.specifications || '',
      design_preferences: order.design_preferences || '',
      total_amount_rupees: order.total_amount_rupees,
      material_expense_rupees: order.material_expense_rupees,
      labour_hours: order.labour_hours,
      delivery_date: order.delivery_date.split('T')[0],
    });
    setShowEditModal(true);
  };

  const handleUpdateOrderSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedOrder) return;
    try {
      await api.updateOrder(selectedOrder.id, {
        garment_type: editFormData.garment_type,
        specifications: editFormData.specifications,
        design_preferences: editFormData.design_preferences,
        total_amount_rupees: editFormData.total_amount_rupees,
        material_expense_rupees: editFormData.material_expense_rupees,
        labour_hours: editFormData.labour_hours,
        delivery_date: new Date(editFormData.delivery_date).toISOString(),
      });
      setShowEditModal(false);
      loadData();
      notifyChange();
    } catch (err: any) {
      alert(err.message || 'Failed to update order');
    }
  };

  const handleStatusChange = async (orderId: number, newStatus: string) => {
    try {
      await api.updateOrder(orderId, { status: newStatus as any });
      loadData();
      notifyChange();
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
      notifyChange();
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
      notifyChange();
    } catch (err: any) {
      alert(err.message || 'Failed to cancel order');
    }
  };

  const handleOpenPaymentModal = (order: Order) => {
    setActiveMenuOrderId(null);
    setSelectedOrder(order);
    setPaymentAmount(order.remaining_dues_rupees);
    setPaymentMethod('Cash');
    setPaymentNotes('');
    setShowPaymentModal(true);
  };

  const handlePaymentSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedOrder || paymentAmount <= 0) return;
    try {
      setIsSubmittingPayment(true);
      await api.recordPayment({
        customer_id: selectedOrder.customer_id,
        order_id: selectedOrder.id,
        amount_rupees: paymentAmount,
        payment_method: paymentMethod,
        notes: paymentNotes || `Payment recorded for order ${selectedOrder.order_number}`,
      });
      setShowPaymentModal(false);
      loadData();
      notifyChange();
    } catch (err: any) {
      alert(err.message || 'Failed to record payment');
    } finally {
      setIsSubmittingPayment(false);
    }
  };

  const getStatusBadge = (status: string) => {
    switch (status) {
      case 'pending':
        return {
          label: t('Pending', 'शुरू करना है', 'Pending'),
          className: 'bg-warning-subtle text-warning border-warning/30',
          icon: Clock,
        };
      case 'in_progress':
        return {
          label: t('In Progress', 'काम जारी है', 'In Progress'),
          className: 'bg-accent-subtle text-accent border-accent/30',
          icon: Scissors,
        };
      case 'completed':
        return {
          label: t('Ready', 'तैयार है', 'Ready'),
          className: 'bg-success-subtle text-success border-success/30',
          icon: CheckCircle,
        };
      case 'delivered':
        return {
          label: t('Delivered', 'डिलीवर हुआ', 'Delivered'),
          className: 'bg-surfaceMuted text-textSecondary border-borderSubtle',
          icon: CheckCircle2,
        };
      case 'cancelled':
        return {
          label: t('Cancelled', 'रद्द किया', 'Cancelled'),
          className: 'bg-error-subtle text-error border-error/30',
          icon: XCircle,
        };
      default:
        return {
          label: status.replace('_', ' '),
          className: 'bg-surfaceMuted text-textSecondary border-borderSubtle',
          icon: Clock,
        };
    }
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 sm:py-8 space-y-5 pb-24">
      {/* Top Controls Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-bold text-textPrimary tracking-tight">
            {t('Your orders', 'आपके काम', 'Aapke kaam')}
          </h1>
          <p className="text-sm text-textSecondary mt-0.5">
            {t('See what is ready, what is due and what money is still to collect.', 'तैयार काम, डिलीवरी और बाकी पैसे देखिए।', 'Taiyar kaam, delivery aur baaki paise dekhiye.')}
          </p>
        </div>

        <button
          onClick={() => {
            setFormData({
              customer_id: customers.length > 0 ? customers[0].id : 0,
              garment_type: 'Suit',
              specifications: '',
              design_preferences: '',
              total_amount_rupees: 850,
              advance_payment_rupees: 0,
              material_expense_rupees: 0,
              labour_hours: 0,
              delivery_date: new Date(Date.now() + 4 * 86400000).toISOString().split('T')[0],
            });
            setShowCreateModal(true);
          }}
          className="flex items-center justify-center space-x-2 bg-accent hover:bg-accent-pressed text-onAccent px-5 py-3 rounded-control text-sm font-semibold shadow-subtle transition-colors active:scale-[0.98] min-h-[48px]"
        >
          <Plus className="w-5 h-5" />
          <span>{t('New order', 'नया काम', 'Naya kaam')}</span>
        </button>
      </div>

      {/* Asha Business Intelligence Bar */}
      {(() => {
        const activeCount = orders.filter((o) => o.status === 'pending' || o.status === 'in_progress').length;
        const topAlert = underpricingAlerts.length > 0 ? underpricingAlerts[0] : null;

        return (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {/* Workload Status Card */}
            <div className="bg-surface rounded-card p-4 border border-borderSubtle shadow-subtle flex items-start gap-3">
              <div className="p-2.5 rounded-control bg-accent/10 text-accent shrink-0">
                <Clock className="w-5 h-5" />
              </div>
              <div className="min-w-0 flex-1">
                <div className="flex items-center justify-between">
                  <h3 className="font-bold text-textPrimary text-sm">
                    {t('Workload & Capacity', 'काम का बोझ व समय', 'Workload & Capacity')}
                  </h3>
                  <span
                    className={`text-[11px] font-bold px-2 py-0.5 rounded-chip ${
                      activeCount >= 5
                        ? 'bg-amber-100 text-amber-800'
                        : 'bg-emerald-100 text-emerald-800'
                    }`}
                  >
                    {activeCount >= 5
                      ? t('Busy Schedule', 'काफी काम पेंडिंग', 'Busy Schedule')
                      : t('Manageable', 'समय उपलब्ध है', 'Manageable')}
                  </span>
                </div>
                <p className="text-xs text-textSecondary mt-1">
                  {t(
                    `You have ${activeCount} active orders in your queue. Asha checks delivery feasibilities whenever you take on new orders.`,
                    `आपकी कतार में ${activeCount} सक्रिय काम हैं। नया काम दर्ज करते समय आशा समय और तारीख की जाँच करेगी।`,
                    `Aapke paas ${activeCount} active orders hain. Naya kaam add karte waqt Asha capacity check karegi.`
                  )}
                </p>
              </div>
            </div>

            {/* Smart Pricing Intelligence Card */}
            <div className="bg-surface rounded-card p-4 border border-borderSubtle shadow-subtle flex items-start gap-3">
              <div className="p-2.5 rounded-control bg-amber-500/10 text-amber-600 shrink-0">
                <Sparkles className="w-5 h-5" />
              </div>
              <div className="min-w-0 flex-1">
                <div className="flex items-center justify-between">
                  <h3 className="font-bold text-textPrimary text-sm">
                    {t('Smart Pricing Advisor', 'मुनाफ़ा व दाम सलाहकार', 'Smart Pricing Advisor')}
                  </h3>
                  <span className="text-[11px] font-bold px-2 py-0.5 rounded-chip bg-amber-100 text-amber-800">
                    {t('Live Advice', 'लाइव सलाह', 'Live Advice')}
                  </span>
                </div>
                <p className="text-xs text-textSecondary mt-1">
                  {topAlert
                    ? t(
                        `Tip: ${topAlert.garment_type} orders are yielding ₹${topAlert.shortfall_per_hour_rupees}/hr below target. Consider increasing price by ₹${topAlert.recommended_price_increase_rupees}.`,
                        `सुझाव: ${topAlert.garment_type} के काम में ₹${topAlert.recommended_price_increase_rupees} दाम बढ़ाने से आपकी कमाई लक्ष्य के बराबर होगी।`,
                        `Salah: ${topAlert.garment_type} orders par ₹${topAlert.recommended_price_increase_rupees} badhane se hourly earnings target meet hoga.`
                      )
                    : t(
                        'Asha alerts you if an entered price is too cheap or if a requested delivery date will overload your pending schedule.',
                        'सस्ता दाम या काम के ज़्यादा बोझ पर आशा तुरंत चेतावनी देकर सही सुझाव देगी।',
                        'Sasta price ya date overload hone par Asha turant beneficial advice degi.'
                      )}
                </p>
              </div>
            </div>
          </div>
        );
      })()}

      {/* Filter and Search Bar */}
      <div className="bg-surface rounded-card p-3.5 sm:p-4 border border-borderSubtle shadow-subtle flex flex-col md:flex-row items-center justify-between gap-3">
        {/* Status Filter Tabs */}
        <div className="flex items-center space-x-1.5 overflow-x-auto w-full md:w-auto pb-1.5 md:pb-0">
          {[
            { id: 'all', label: t('All Orders', 'सभी काम', 'All Orders') },
            { id: 'pending', label: t('Pending', 'शुरू करना है', 'Pending') },
            { id: 'in_progress', label: t('In Progress', 'काम जारी है', 'In Progress') },
            { id: 'completed', label: t('Ready', 'तैयार है', 'Ready') },
            { id: 'delivered', label: t('Delivered', 'डिलीवर हुआ', 'Delivered') },
            { id: 'cancelled', label: t('Cancelled', 'रद्द', 'Cancelled') },
          ].map((tab) => (
            <button
              key={tab.id}
              onClick={() => setStatusFilter(tab.id)}
              className={`px-3 py-1.5 rounded-chip text-xs font-semibold whitespace-nowrap transition-colors min-h-[36px] ${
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
            placeholder={t('Search customer or dress...', 'ग्राहक या कपड़ा खोजें...', 'Search customer or dress...')}
            className="w-full pl-9 pr-4 py-2 min-h-[44px] bg-background border border-controlBorder rounded-control text-xs text-textPrimary focus:outline-none focus:ring-1 focus:ring-accent"
          />
        </div>
      </div>

      {/* Orders List / Grid */}
      {loading ? (
        <div className="text-center py-12 text-textSecondary text-sm font-medium">
          {t('Loading orders...', 'काम लोड हो रहा है...', 'Loading orders...')}
        </div>
      ) : orders.length === 0 ? (
        <div className="bg-surface rounded-card p-12 text-center border border-borderSubtle">
          <Scissors className="w-12 h-12 text-textDisabled mx-auto mb-3" />
          <h3 className="text-base font-semibold text-textPrimary">
            {t('No orders found', 'कोई काम नहीं मिला', 'No orders found')}
          </h3>
          <p className="text-xs text-textSecondary mt-1">
            {t('Try changing your filters or speak to create a new order.', 'फ़िल्टर बदलें या बोलकर नया काम दर्ज करें।', 'Filter badlein ya bolkar naya kaam likhein.')}
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 sm:gap-5">
          {orders.map((order) => {
            const isOverdue =
              order.status !== 'delivered' &&
              order.status !== 'cancelled' &&
              new Date(order.delivery_date) < new Date();

            const totalAmount = order.total_amount_rupees;
            const balanceDue = order.remaining_dues_rupees;
            const paidAmount = order.paid_amount_rupees ?? Math.max(0, totalAmount - balanceDue);
            const isFullyPaid = balanceDue <= 0;
            const badge = getStatusBadge(order.status);
            const StatusIcon = badge.icon;
            const isMenuOpen = activeMenuOrderId === order.id;

            return (
              <div
                key={order.id}
                className={`bg-surface rounded-card p-4 sm:p-5 border shadow-subtle flex flex-col justify-between transition-colors hover:border-accent/40 relative ${
                  isOverdue ? 'border-error/50 bg-error-subtle/10' : 'border-borderSubtle'
                }`}
              >
                <div>
                  {/* Top Order Meta: Customer Name (PRIMARY) & Status Badge */}
                  <div className="flex items-start justify-between gap-3 mb-2.5">
                    <div className="min-w-0 flex-1">
                      <h2
                        className="font-bold text-textPrimary text-base sm:text-lg leading-snug truncate"
                        title={order.customer_name}
                      >
                        {order.customer_name}
                      </h2>
                      <span className="text-[11px] font-mono text-textSecondary block mt-0.5">
                        {order.order_number}
                      </span>
                    </div>

                    <div className="flex items-center gap-1.5 shrink-0">
                      <span
                        className={`text-[11px] font-semibold px-2.5 py-1 rounded-chip border flex items-center gap-1.5 ${badge.className}`}
                      >
                        <StatusIcon className="w-3 h-3 shrink-0" />
                        <span>{badge.label}</span>
                      </span>

                      {/* Secondary Options Menu Trigger */}
                      <div className="relative">
                        <button
                          onClick={() => setActiveMenuOrderId(isMenuOpen ? null : order.id)}
                          aria-label={t('More actions', 'और विकल्प', 'More options')}
                          className="p-1.5 rounded-control text-textSecondary hover:text-textPrimary hover:bg-surfaceMuted transition-colors min-h-[36px] min-w-[36px] flex items-center justify-center"
                        >
                          <MoreVertical className="w-4 h-4" />
                        </button>

                        {/* Secondary Dropdown Menu */}
                        {isMenuOpen && (
                          <div
                            ref={menuRef}
                            className="absolute right-0 top-full mt-1 w-44 bg-surface rounded-control border border-borderSubtle shadow-xl py-1 z-30 text-xs"
                          >
                            <button
                              onClick={() => {
                                setActiveMenuOrderId(null);
                                setSelectedOrder(order);
                                setShowDetailModal(true);
                              }}
                              className="w-full text-left px-3 py-2 flex items-center space-x-2 text-textPrimary hover:bg-surfaceMuted"
                            >
                              <Eye className="w-3.5 h-3.5 text-accent" />
                              <span>{t('View Details', 'विवरण देखें', 'View Details')}</span>
                            </button>
                            {order.status !== 'cancelled' && (
                              <button
                                onClick={() => handleOpenEditModal(order)}
                                className="w-full text-left px-3 py-2 flex items-center space-x-2 text-textPrimary hover:bg-surfaceMuted"
                              >
                                <Edit className="w-3.5 h-3.5 text-accent" />
                                <span>{t('Update Order', 'बदलाव करें', 'Update Order')}</span>
                              </button>
                            )}
                            {order.status !== 'delivered' && order.status !== 'cancelled' && (
                              <button
                                onClick={() => {
                                  setActiveMenuOrderId(null);
                                  setSelectedOrder(order);
                                  setRescheduleDate(order.delivery_date.split('T')[0]);
                                  setShowRescheduleModal(true);
                                }}
                                className="w-full text-left px-3 py-2 flex items-center space-x-2 text-textPrimary hover:bg-surfaceMuted"
                              >
                                <Calendar className="w-3.5 h-3.5 text-warning" />
                                <span>{t('Reschedule', 'तारीख बदलें', 'Reschedule')}</span>
                              </button>
                            )}
                            <button
                              onClick={() => handleRepeatOrder(order)}
                              className="w-full text-left px-3 py-2 flex items-center space-x-2 text-textPrimary hover:bg-surfaceMuted"
                            >
                              <RotateCcw className="w-3.5 h-3.5 text-accent" />
                              <span>{t('Repeat Order', 'दोबारा बनाएं', 'Repeat Order')}</span>
                            </button>
                            {order.status !== 'cancelled' && (
                              <button
                                onClick={() => {
                                  setActiveMenuOrderId(null);
                                  setSelectedOrder(order);
                                  setCancelRefund(order.advance_payment_rupees || 0);
                                  setShowCancelModal(true);
                                }}
                                className="w-full text-left px-3 py-2 flex items-center space-x-2 text-error hover:bg-error-subtle border-t border-borderSubtle/60 mt-1"
                              >
                                <XCircle className="w-3.5 h-3.5" />
                                <span>{t('Cancel Order', 'ऑर्डर रद्द करें', 'Cancel Order')}</span>
                              </button>
                            )}
                          </div>
                        )}
                      </div>
                    </div>
                  </div>

                  {/* Garment Details & Specifications */}
                  <div className="text-xs text-textSecondary mb-3">
                    <div className="flex items-center space-x-1.5 text-textPrimary font-medium">
                      <Scissors className="w-3.5 h-3.5 text-accent shrink-0" />
                      <span className="font-semibold text-sm">{order.garment_type}</span>
                      {order.specifications && (
                        <span className="text-textSecondary font-normal truncate">
                          • {order.specifications}
                        </span>
                      )}
                    </div>
                  </div>

                  {/* Financial Breakdown: Total Amount, Paid, Balance Due */}
                  <div className="grid grid-cols-3 gap-2 bg-surfaceMuted p-2.5 rounded-control text-xs mb-3 border border-borderSubtle/60">
                    <div>
                      <span className="text-textSecondary text-[10px] block font-medium">
                        {t('Total Amount', 'कुल रकम', 'Total Amount')}
                      </span>
                      <span className="font-bold text-textPrimary text-sm block mt-0.5">
                        ₹{totalAmount}
                      </span>
                    </div>

                    <div>
                      <span className="text-textSecondary text-[10px] block font-medium">
                        {t('Paid', 'मिले हुए', 'Paid')}
                      </span>
                      <span className="font-bold text-success text-sm block mt-0.5">
                        ₹{paidAmount}
                      </span>
                    </div>

                    <div>
                      <span className="text-textSecondary text-[10px] block font-medium">
                        {t('Balance Due', 'बाकी पैसे', 'Balance Due')}
                      </span>
                      {isFullyPaid ? (
                        <span className="inline-flex items-center text-[11px] font-bold text-success mt-0.5">
                          <CheckCircle2 className="w-3.5 h-3.5 mr-1 shrink-0" />
                          <span>{t('Fully Paid', 'पूरा मिला', 'Fully Paid')}</span>
                        </span>
                      ) : (
                        <span className="font-bold text-error text-sm block mt-0.5">
                          ₹{balanceDue}
                        </span>
                      )}
                    </div>
                  </div>

                  {/* Outstanding Payment Alert for Completed/Delivered orders or Overdue */}
                  {balanceDue > 0 && order.status !== 'cancelled' && (
                    <div
                      className={`rounded-control px-2.5 py-1.5 text-xs font-semibold flex items-center justify-between mb-3 border ${
                        order.status === 'delivered' || isOverdue
                          ? 'bg-error-subtle/50 text-error border-error/30'
                          : 'bg-warning-subtle/40 text-warning border-warning/30'
                      }`}
                    >
                      <span className="flex items-center gap-1.5">
                        <AlertTriangle className="w-3.5 h-3.5 shrink-0" />
                        <span>
                          {order.status === 'delivered'
                            ? t('Payment pending on delivered work', 'डिलीवर काम के पैसे बाकी हैं', 'Payment pending')
                            : t('Payment to collect', 'पैसे लेने बाकी हैं', 'Payment to collect')}
                        </span>
                      </span>
                      <span className="font-bold">₹{balanceDue}</span>
                    </div>
                  )}

                  {/* Date Display (Delivery Due, Delivered On, or Order Date) */}
                  <div className="flex flex-wrap items-center justify-between gap-1.5 text-xs py-2 px-2.5 bg-background rounded-control mb-3 border border-borderSubtle">
                    <div className="flex items-center space-x-1.5 text-textSecondary">
                      <Calendar className="w-3.5 h-3.5 text-accent shrink-0" />
                      <span>
                        {order.status === 'delivered' ? (
                          <>
                            <span className="font-semibold text-textPrimary">
                              {t('Delivered On:', 'डिलीवर हुआ:', 'Delivered On:')}
                            </span>{' '}
                            {new Date(order.updated_at || order.delivery_date).toLocaleDateString(
                              language === 'Hindi' ? 'hi-IN' : 'en-IN',
                              { day: 'numeric', month: 'short', year: 'numeric' }
                            )}
                          </>
                        ) : (
                          <>
                            <span className="font-semibold text-textPrimary">
                              {t('Delivery Due:', 'डिलीवरी तारीख:', 'Delivery Due:')}
                            </span>{' '}
                            {new Date(order.delivery_date).toLocaleDateString(
                              language === 'Hindi' ? 'hi-IN' : 'en-IN',
                              { day: 'numeric', month: 'short', year: 'numeric' }
                            )}
                          </>
                        )}
                      </span>
                    </div>

                    {isOverdue && (
                      <span className="text-[11px] font-bold text-error bg-error-subtle px-2 py-0.5 rounded-chip flex items-center space-x-1 border border-error/30">
                        <AlertTriangle className="w-3 h-3 shrink-0" />
                        <span>{t('Overdue!', 'तारीख निकल गई!', 'Overdue!')}</span>
                      </span>
                    )}
                  </div>
                </div>

                {/* Bottom Dynamic Action Buttons */}
                <div className="pt-3 border-t border-borderSubtle space-y-2">
                  <div className="flex flex-wrap items-center gap-2">
                    {/* Pending orders: Start Work & Reschedule */}
                    {order.status === 'pending' && (
                      <>
                        <button
                          onClick={() => handleStatusChange(order.id, 'in_progress')}
                          className="flex-1 min-h-[44px] flex items-center justify-center space-x-1.5 px-3 py-2 bg-accent text-onAccent rounded-control font-semibold text-xs shadow-subtle hover:bg-accent-pressed active:scale-[0.98] transition-colors"
                        >
                          <Scissors className="w-4 h-4 shrink-0" />
                          <span>{t('Start Work', 'काम शुरू करें', 'Start Work')}</span>
                        </button>
                        <button
                          onClick={() => {
                            setSelectedOrder(order);
                            setRescheduleDate(order.delivery_date.split('T')[0]);
                            setShowRescheduleModal(true);
                          }}
                          className="flex items-center justify-center space-x-1.5 min-h-[44px] px-3 py-2 border border-borderSubtle bg-surface text-textPrimary hover:bg-surfaceMuted rounded-control font-semibold text-xs transition-colors"
                        >
                          <Calendar className="w-4 h-4 text-warning shrink-0" />
                          <span>{t('Reschedule', 'तारीख बदलें', 'Reschedule')}</span>
                        </button>
                      </>
                    )}

                    {/* In-progress orders: Mark Completed & Update Order */}
                    {order.status === 'in_progress' && (
                      <>
                        <button
                          onClick={() => handleStatusChange(order.id, 'completed')}
                          className="flex-1 min-h-[44px] flex items-center justify-center space-x-1.5 px-3 py-2 bg-success text-onAccent rounded-control font-semibold text-xs shadow-subtle hover:opacity-95 active:scale-[0.98] transition-colors"
                        >
                          <CheckCircle className="w-4 h-4 shrink-0" />
                          <span>{t('Mark Completed', 'तैयार मार्क करें', 'Mark Completed')}</span>
                        </button>
                        <button
                          onClick={() => handleOpenEditModal(order)}
                          className="flex items-center justify-center space-x-1.5 min-h-[44px] px-3 py-2 border border-borderSubtle bg-surface text-textPrimary hover:bg-surfaceMuted rounded-control font-semibold text-xs transition-colors"
                        >
                          <Edit className="w-4 h-4 text-accent shrink-0" />
                          <span>{t('Update Order', 'बदलाव करें', 'Update Order')}</span>
                        </button>
                      </>
                    )}

                    {/* Completed orders: Mark Delivered */}
                    {order.status === 'completed' && (
                      <button
                        onClick={() => handleStatusChange(order.id, 'delivered')}
                        className="flex-1 min-h-[44px] flex items-center justify-center space-x-1.5 px-4 py-2 bg-accent text-onAccent rounded-control font-semibold text-xs shadow-subtle hover:bg-accent-pressed active:scale-[0.98] transition-colors"
                      >
                        <Truck className="w-4 h-4 shrink-0" />
                        <span>{t('Mark Delivered', 'डिलीवर करें', 'Mark Delivered')}</span>
                      </button>
                    )}

                    {/* Delivered orders: View Details & Repeat Order prioritised */}
                    {order.status === 'delivered' && (
                      <>
                        <button
                          onClick={() => {
                            setSelectedOrder(order);
                            setShowDetailModal(true);
                          }}
                          className="flex-1 min-h-[44px] flex items-center justify-center space-x-1.5 px-3 py-2 border border-borderSubtle bg-surface text-textPrimary hover:bg-surfaceMuted rounded-control font-semibold text-xs transition-colors"
                        >
                          <Eye className="w-4 h-4 text-accent shrink-0" />
                          <span>{t('View Details', 'विवरण देखें', 'View Details')}</span>
                        </button>
                        <button
                          onClick={() => handleRepeatOrder(order)}
                          className="flex-1 min-h-[44px] flex items-center justify-center space-x-1.5 px-3 py-2 bg-accent-subtle text-accent hover:bg-accent hover:text-onAccent rounded-control font-semibold text-xs transition-colors"
                        >
                          <RotateCcw className="w-4 h-4 shrink-0" />
                          <span>{t('Repeat Order', 'दोबारा बनाएं', 'Repeat Order')}</span>
                        </button>
                      </>
                    )}

                    {/* Cancelled orders: View Details & Rebook Order */}
                    {order.status === 'cancelled' && (
                      <>
                        <button
                          onClick={() => {
                            setSelectedOrder(order);
                            setShowDetailModal(true);
                          }}
                          className="flex-1 min-h-[44px] flex items-center justify-center space-x-1.5 px-3 py-2 border border-borderSubtle bg-surface text-textPrimary hover:bg-surfaceMuted rounded-control font-semibold text-xs transition-colors"
                        >
                          <Eye className="w-4 h-4 text-accent shrink-0" />
                          <span>{t('View Details', 'विवरण देखें', 'View Details')}</span>
                        </button>
                        <button
                          onClick={() => handleRepeatOrder(order)}
                          className="flex-1 min-h-[44px] flex items-center justify-center space-x-1.5 px-3 py-2 bg-surfaceMuted text-textPrimary hover:bg-borderSubtle rounded-control font-semibold text-xs transition-colors"
                        >
                          <RotateCcw className="w-4 h-4 shrink-0" />
                          <span>{t('Rebook Order', 'नया बनाएं', 'Rebook Order')}</span>
                        </button>
                      </>
                    )}
                  </div>

                  {/* Show "Record Payment" button whenever money remains outstanding */}
                  {balanceDue > 0 && order.status !== 'cancelled' && (
                    <button
                      onClick={() => handleOpenPaymentModal(order)}
                      className="w-full min-h-[44px] flex items-center justify-center space-x-1.5 px-3 py-2 bg-success-subtle text-success border border-success/30 hover:bg-success hover:text-onAccent rounded-control font-semibold text-xs transition-colors active:scale-[0.99]"
                    >
                      <IndianRupee className="w-4 h-4 shrink-0" />
                      <span>
                        {t('Record Payment (₹', 'बाकी पैसे जमा करें (₹', 'Record Payment (₹')}
                        {balanceDue}
                        {')'}
                      </span>
                    </button>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* 1. Create / Repeat Order Modal */}
      {showCreateModal && (
        <div role="dialog" aria-modal="true" tabIndex={-1} className="fixed inset-0 z-50 bg-textPrimary/40 flex items-center justify-center p-4">
          <div className="bg-surface rounded-sheet max-w-xl w-full p-6 shadow-2xl border border-borderSubtle max-h-[90vh] overflow-y-auto">
            <h2 className="text-xl font-bold text-textPrimary mb-4">
              {t('Book Tailoring Order', 'सिलाई का काम लिखें', 'Book Tailoring Order')}
            </h2>
            <form onSubmit={handleCreateOrder} className="space-y-4 text-xs">
              <div>
                <label className="font-semibold text-textPrimary block mb-1">
                  {t('Customer', 'ग्राहक', 'Customer')}
                </label>
                <select
                  value={formData.customer_id}
                  onChange={(e) => setFormData({ ...formData, customer_id: parseInt(e.target.value) })}
                  className="w-full min-h-[48px] bg-surface border border-controlBorder rounded-control px-3 text-sm text-textPrimary"
                  required
                >
                  {customers.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name} {c.phone ? `(${c.phone})` : ''}
                    </option>
                  ))}
                </select>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="font-semibold text-textPrimary block mb-1">
                    {t('Garment Type', 'कपड़े का प्रकार', 'Garment Type')}
                  </label>
                  <select
                    value={formData.garment_type}
                    onChange={(e) => setFormData({ ...formData, garment_type: e.target.value })}
                    className="w-full min-h-[48px] bg-surface border border-controlBorder rounded-control px-3 text-sm text-textPrimary"
                  >
                    <option value="Suit">Suit</option>
                    <option value="Blouse">Blouse</option>
                    <option value="Lehenga">Lehenga</option>
                    <option value="Kurti">Kurti</option>
                    <option value="Anarkali">Anarkali</option>
                    <option value="Gown">Gown</option>
                    <option value="Shirt">Shirt</option>
                    <option value="Pant">Pant</option>
                    <option value="Alteration">Alteration</option>
                  </select>
                </div>
                <div>
                  <label className="font-semibold text-textPrimary block mb-1">
                    {t('Delivery Date', 'डिलीवरी की तारीख', 'Delivery Date')}
                  </label>
                  <input
                    type="date"
                    value={formData.delivery_date}
                    onChange={(e) => setFormData({ ...formData, delivery_date: e.target.value })}
                    className="w-full min-h-[48px] bg-surface border border-controlBorder rounded-control px-3 text-sm text-textPrimary"
                    required
                  />
                </div>
              </div>

              <div>
                <label className="font-semibold text-textPrimary block mb-1">
                  {t('Specifications & Design', 'सिलाई व डिज़ाइन विवरण', 'Specifications & Design')}
                </label>
                <input
                  type="text"
                  value={formData.specifications}
                  onChange={(e) => setFormData({ ...formData, specifications: e.target.value })}
                  placeholder={t('e.g. Full sleeves, deep round neck, cotton lining', 'जैसे: पूरी आस्तीन, गोल गला, कॉटन अस्तर', 'e.g. Full sleeves, round gala')}
                  className="w-full min-h-[48px] bg-surface border border-controlBorder rounded-control px-3 text-sm text-textPrimary"
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <div>
                  <label className="font-semibold text-textPrimary block mb-1">
                    {t('Total Agreed (₹)', 'कुल रकम (₹)', 'Total Agreed (₹)')}
                  </label>
                  <input
                    type="number"
                    min="0"
                    step="1"
                    value={formData.total_amount_rupees}
                    onChange={(e) => setFormData({ ...formData, total_amount_rupees: parseFloat(e.target.value) || 0 })}
                    className="w-full min-h-[48px] bg-surface border border-controlBorder rounded-control px-3 text-sm text-textPrimary font-bold"
                    required
                  />
                </div>
                <div>
                  <label className="font-semibold text-textPrimary block mb-1">
                    {t('Advance (₹)', 'अग्रिम पैसे (₹)', 'Advance (₹)')}
                  </label>
                  <input
                    type="number"
                    min="0"
                    step="1"
                    value={formData.advance_payment_rupees}
                    onChange={(e) => setFormData({ ...formData, advance_payment_rupees: parseFloat(e.target.value) || 0 })}
                    className="w-full min-h-[48px] bg-surface border border-controlBorder rounded-control px-3 text-sm text-textPrimary font-semibold text-success"
                  />
                </div>
                <div>
                  <label className="font-semibold text-textPrimary block mb-1">
                    {t('Material Cost (₹)', 'सामान का खर्च (₹)', 'Material Cost (₹)')}
                  </label>
                  <input
                    type="number"
                    min="0"
                    step="1"
                    value={formData.material_expense_rupees}
                    onChange={(e) => setFormData({ ...formData, material_expense_rupees: parseFloat(e.target.value) || 0 })}
                    className="w-full min-h-[48px] bg-surface border border-controlBorder rounded-control px-3 text-sm text-textPrimary"
                  />
                </div>
              </div>

              {/* Asha Smart Business Advisor Widget */}
              <div className="bg-background/80 border border-borderSubtle rounded-control p-3.5 space-y-2.5">
                <div className="flex items-center justify-between">
                  <span className="flex items-center gap-1.5 text-xs font-bold text-accent">
                    <Sparkles className="w-4 h-4 text-accent animate-pulse" />
                    <span>{t('Asha Smart Business Advisor', 'आशा स्मार्ट बिज़नेस सलाह', 'Asha Smart Business Advisor')}</span>
                  </span>
                  {loadingAdvice && (
                    <span className="text-[11px] text-textSecondary animate-pulse">
                      {t('Checking pricing & workload...', 'दाम व समय की जाँच...', 'Checking pricing & workload...')}
                    </span>
                  )}
                </div>

                {orderAdvice && (
                  <div className="space-y-2 text-xs">
                    {/* Pricing Advice */}
                    {orderAdvice.pricing.status === 'underpriced' ? (
                      <div className="p-3 bg-amber-500/10 border border-amber-500/30 rounded-control space-y-1.5">
                        <div className="flex items-center justify-between">
                          <span className="font-bold text-amber-700 flex items-center gap-1.5">
                            <AlertTriangle className="w-4 h-4 shrink-0 text-amber-600" />
                            <span>{language === 'Hindi' ? orderAdvice.pricing.title_hi : orderAdvice.pricing.title}</span>
                          </span>
                          <span className="text-[11px] font-bold px-2 py-0.5 rounded-chip bg-amber-200/60 text-amber-800">
                            {t('Too Cheap / Loss', 'सस्ता / नुकसान', 'Sasti Deal')}
                          </span>
                        </div>
                        <p className="text-textPrimary leading-relaxed">
                          {language === 'Hindi' ? orderAdvice.pricing.message_hi : orderAdvice.pricing.message}
                        </p>
                        <div className="flex items-center justify-between pt-1">
                          <span className="text-[11px] text-textSecondary">
                            {t('Recommended price:', 'उचित दाम:', 'Recommended price:')}{' '}
                            <strong className="text-textPrimary">₹{orderAdvice.pricing.recommended_price_rupees}</strong>
                          </span>
                          <button
                            type="button"
                            onClick={() => {
                              setFormData((prev) => ({
                                ...prev,
                                total_amount_rupees: orderAdvice.pricing.recommended_price_rupees,
                              }));
                            }}
                            className="text-xs font-bold px-3 py-1 bg-amber-600 hover:bg-amber-700 text-white rounded-control shadow-subtle transition-colors"
                          >
                            {t(
                              `Set to ₹${orderAdvice.pricing.recommended_price_rupees}`,
                              `₹${orderAdvice.pricing.recommended_price_rupees} तय करें`,
                              `Set to ₹${orderAdvice.pricing.recommended_price_rupees}`
                            )}
                          </button>
                        </div>
                      </div>
                    ) : orderAdvice.pricing.status === 'profitable' ? (
                      <div className="p-2.5 bg-emerald-500/10 border border-emerald-500/30 rounded-control">
                        <div className="flex items-center gap-1.5 font-bold text-emerald-800">
                          <TrendingUp className="w-4 h-4 shrink-0 text-emerald-600" />
                          <span>{language === 'Hindi' ? orderAdvice.pricing.title_hi : orderAdvice.pricing.title}</span>
                        </div>
                        <p className="text-textPrimary mt-1 text-[11px]">
                          {language === 'Hindi' ? orderAdvice.pricing.message_hi : orderAdvice.pricing.message}
                        </p>
                      </div>
                    ) : (
                      <div className="p-2.5 bg-surface border border-borderSubtle rounded-control">
                        <span className="font-semibold text-textSecondary text-[11px]">
                          {language === 'Hindi' ? orderAdvice.pricing.message_hi : orderAdvice.pricing.message}
                        </span>
                      </div>
                    )}

                    {/* Workload / Capacity Advice */}
                    {orderAdvice.capacity && (
                      orderAdvice.capacity.status === 'overbooked' ? (
                        <div className="p-3 bg-red-500/10 border border-red-500/30 rounded-control space-y-1.5">
                          <div className="flex items-center justify-between">
                            <span className="font-bold text-red-700 flex items-center gap-1.5">
                              <Clock className="w-4 h-4 shrink-0 text-red-600" />
                              <span>{language === 'Hindi' ? orderAdvice.capacity.title_hi : orderAdvice.capacity.title}</span>
                            </span>
                            <span className="text-[11px] font-bold px-2 py-0.5 rounded-chip bg-red-200/60 text-red-800">
                              {t('Overbooked', 'काम का भारी बोझ', 'Overload')}
                            </span>
                          </div>
                          <p className="text-textPrimary leading-relaxed">
                            {language === 'Hindi' ? orderAdvice.capacity.message_hi : orderAdvice.capacity.message}
                          </p>
                          {orderAdvice.capacity.suggested_date && (
                            <div className="flex items-center justify-between pt-1">
                              <span className="text-[11px] text-textSecondary">
                                {t('Realistic date:', 'सही डिलीवरी तारीख:', 'Realistic date:')}{' '}
                                <strong className="text-textPrimary">
                                  {orderAdvice.capacity.suggested_date_display || orderAdvice.capacity.suggested_date}
                                </strong>
                              </span>
                              <button
                                type="button"
                                onClick={() => {
                                  if (orderAdvice.capacity.suggested_date) {
                                    setFormData((prev) => ({
                                      ...prev,
                                      delivery_date: orderAdvice.capacity.suggested_date!,
                                    }));
                                  }
                                }}
                                className="text-xs font-bold px-3 py-1 bg-red-600 hover:bg-red-700 text-white rounded-control shadow-subtle transition-colors"
                              >
                                {t('Accept Feasible Date', 'यह तारीख चुनें', 'Accept Feasible Date')}
                              </button>
                            </div>
                          )}
                        </div>
                      ) : orderAdvice.capacity.status === 'tight' ? (
                        <div className="p-2.5 bg-warning-subtle/50 border border-warning/30 rounded-control">
                          <div className="flex items-center gap-1.5 font-bold text-warning">
                            <Clock className="w-4 h-4 shrink-0" />
                            <span>{language === 'Hindi' ? orderAdvice.capacity.title_hi : orderAdvice.capacity.title}</span>
                          </div>
                          <p className="text-textPrimary mt-1 text-[11px]">
                            {language === 'Hindi' ? orderAdvice.capacity.message_hi : orderAdvice.capacity.message}
                          </p>
                        </div>
                      ) : (
                        <div className="p-2 bg-emerald-500/10 border border-emerald-500/20 rounded-control flex items-center gap-1.5 text-emerald-800 text-[11px]">
                          <CheckCircle className="w-3.5 h-3.5 shrink-0 text-emerald-600" />
                          <span>{language === 'Hindi' ? orderAdvice.capacity.message_hi : orderAdvice.capacity.message}</span>
                        </div>
                      )
                    )}
                  </div>
                )}
              </div>

              <div className="flex items-center justify-end space-x-3 pt-4 border-t border-borderSubtle">
                <button
                  type="button"
                  onClick={() => setShowCreateModal(false)}
                  className="px-5 py-2.5 min-h-[44px] rounded-control border border-borderSubtle font-medium text-textSecondary hover:bg-surfaceMuted"
                >
                  {t('Cancel', 'रद्द करें', 'Cancel')}
                </button>
                <button
                  type="submit"
                  className="px-6 py-2.5 min-h-[44px] rounded-control bg-accent text-onAccent font-semibold shadow-subtle hover:bg-accent-pressed"
                >
                  {t('Save order', 'काम सेव करें', 'Kaam save karein')}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* 2. Update Order Modal */}
      {showEditModal && selectedOrder && (
        <div role="dialog" aria-modal="true" tabIndex={-1} className="fixed inset-0 z-50 bg-textPrimary/40 flex items-center justify-center p-4">
          <div className="bg-surface rounded-sheet max-w-lg w-full p-6 shadow-2xl border border-borderSubtle max-h-[90vh] overflow-y-auto">
            <h2 className="text-xl font-bold text-textPrimary mb-1">
              {t('Update Order Details', 'काम में बदलाव करें', 'Update Order Details')}
            </h2>
            <p className="text-xs text-textSecondary mb-4">
              {selectedOrder.customer_name} • {selectedOrder.order_number}
            </p>

            <form onSubmit={handleUpdateOrderSubmit} className="space-y-4 text-xs">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="font-semibold text-textPrimary block mb-1">
                    {t('Garment Type', 'कपड़े का प्रकार', 'Garment Type')}
                  </label>
                  <input
                    type="text"
                    value={editFormData.garment_type}
                    onChange={(e) => setEditFormData({ ...editFormData, garment_type: e.target.value })}
                    className="w-full min-h-[48px] bg-surface border border-controlBorder rounded-control px-3 text-sm text-textPrimary font-semibold"
                    required
                  />
                </div>
                <div>
                  <label className="font-semibold text-textPrimary block mb-1">
                    {t('Delivery Due Date', 'डिलीवरी तारीख', 'Delivery Due Date')}
                  </label>
                  <input
                    type="date"
                    value={editFormData.delivery_date}
                    onChange={(e) => setEditFormData({ ...editFormData, delivery_date: e.target.value })}
                    className="w-full min-h-[48px] bg-surface border border-controlBorder rounded-control px-3 text-sm text-textPrimary"
                    required
                  />
                </div>
              </div>

              <div>
                <label className="font-semibold text-textPrimary block mb-1">
                  {t('Specifications & Design', 'सिलाई व डिज़ाइन विवरण', 'Specifications & Design')}
                </label>
                <textarea
                  rows={2}
                  value={editFormData.specifications}
                  onChange={(e) => setEditFormData({ ...editFormData, specifications: e.target.value })}
                  className="w-full p-2.5 bg-surface border border-controlBorder rounded-control text-sm text-textPrimary"
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <div>
                  <label className="font-semibold text-textPrimary block mb-1">
                    {t('Total Price (₹)', 'कुल रकम (₹)', 'Total Price (₹)')}
                  </label>
                  <input
                    type="number"
                    min="0"
                    step="1"
                    value={editFormData.total_amount_rupees}
                    onChange={(e) => setEditFormData({ ...editFormData, total_amount_rupees: parseFloat(e.target.value) || 0 })}
                    className="w-full min-h-[48px] bg-surface border border-controlBorder rounded-control px-3 text-sm font-bold text-textPrimary"
                  />
                </div>
                <div>
                  <label className="font-semibold text-textPrimary block mb-1">
                    {t('Material Cost (₹)', 'सामान खर्च (₹)', 'Material Cost (₹)')}
                  </label>
                  <input
                    type="number"
                    min="0"
                    step="1"
                    value={editFormData.material_expense_rupees}
                    onChange={(e) => setEditFormData({ ...editFormData, material_expense_rupees: parseFloat(e.target.value) || 0 })}
                    className="w-full min-h-[48px] bg-surface border border-controlBorder rounded-control px-3 text-sm text-textPrimary"
                  />
                </div>
                <div>
                  <label className="font-semibold text-textPrimary block mb-1">
                    {t('Labour Hours', 'मेहनत के घंटे', 'Labour Hours')}
                  </label>
                  <input
                    type="number"
                    min="0"
                    step="0.5"
                    value={editFormData.labour_hours}
                    onChange={(e) => setEditFormData({ ...editFormData, labour_hours: parseFloat(e.target.value) || 0 })}
                    className="w-full min-h-[48px] bg-surface border border-controlBorder rounded-control px-3 text-sm text-textPrimary"
                  />
                </div>
              </div>

              {/* Asha Smart Business Advisor Widget */}
              <div className="bg-background/80 border border-borderSubtle rounded-control p-3.5 space-y-2.5">
                <div className="flex items-center justify-between">
                  <span className="flex items-center gap-1.5 text-xs font-bold text-accent">
                    <Sparkles className="w-4 h-4 text-accent animate-pulse" />
                    <span>{t('Asha Smart Business Advisor', 'आशा स्मार्ट बिज़नेस सलाह', 'Asha Smart Business Advisor')}</span>
                  </span>
                  {loadingAdvice && (
                    <span className="text-[11px] text-textSecondary animate-pulse">
                      {t('Checking pricing & workload...', 'दाम व समय की जाँच...', 'Checking pricing & workload...')}
                    </span>
                  )}
                </div>

                {orderAdvice && (
                  <div className="space-y-2 text-xs">
                    {/* Pricing Advice */}
                    {orderAdvice.pricing.status === 'underpriced' ? (
                      <div className="p-3 bg-amber-500/10 border border-amber-500/30 rounded-control space-y-1.5">
                        <div className="flex items-center justify-between">
                          <span className="font-bold text-amber-700 flex items-center gap-1.5">
                            <AlertTriangle className="w-4 h-4 shrink-0 text-amber-600" />
                            <span>{language === 'Hindi' ? orderAdvice.pricing.title_hi : orderAdvice.pricing.title}</span>
                          </span>
                          <span className="text-[11px] font-bold px-2 py-0.5 rounded-chip bg-amber-200/60 text-amber-800">
                            {t('Too Cheap / Loss', 'सस्ता / नुकसान', 'Sasti Deal')}
                          </span>
                        </div>
                        <p className="text-textPrimary leading-relaxed">
                          {language === 'Hindi' ? orderAdvice.pricing.message_hi : orderAdvice.pricing.message}
                        </p>
                        <div className="flex items-center justify-between pt-1">
                          <span className="text-[11px] text-textSecondary">
                            {t('Recommended price:', 'उचित दाम:', 'Recommended price:')}{' '}
                            <strong className="text-textPrimary">₹{orderAdvice.pricing.recommended_price_rupees}</strong>
                          </span>
                          <button
                            type="button"
                            onClick={() => {
                              setEditFormData((prev) => ({
                                ...prev,
                                total_amount_rupees: orderAdvice.pricing.recommended_price_rupees,
                              }));
                            }}
                            className="text-xs font-bold px-3 py-1 bg-amber-600 hover:bg-amber-700 text-white rounded-control shadow-subtle transition-colors"
                          >
                            {t(
                              `Set to ₹${orderAdvice.pricing.recommended_price_rupees}`,
                              `₹${orderAdvice.pricing.recommended_price_rupees} तय करें`,
                              `Set to ₹${orderAdvice.pricing.recommended_price_rupees}`
                            )}
                          </button>
                        </div>
                      </div>
                    ) : orderAdvice.pricing.status === 'profitable' ? (
                      <div className="p-2.5 bg-emerald-500/10 border border-emerald-500/30 rounded-control">
                        <div className="flex items-center gap-1.5 font-bold text-emerald-800">
                          <TrendingUp className="w-4 h-4 shrink-0 text-emerald-600" />
                          <span>{language === 'Hindi' ? orderAdvice.pricing.title_hi : orderAdvice.pricing.title}</span>
                        </div>
                        <p className="text-textPrimary mt-1 text-[11px]">
                          {language === 'Hindi' ? orderAdvice.pricing.message_hi : orderAdvice.pricing.message}
                        </p>
                      </div>
                    ) : (
                      <div className="p-2.5 bg-surface border border-borderSubtle rounded-control">
                        <span className="font-semibold text-textSecondary text-[11px]">
                          {language === 'Hindi' ? orderAdvice.pricing.message_hi : orderAdvice.pricing.message}
                        </span>
                      </div>
                    )}

                    {/* Workload / Capacity Advice */}
                    {orderAdvice.capacity && (
                      orderAdvice.capacity.status === 'overbooked' ? (
                        <div className="p-3 bg-red-500/10 border border-red-500/30 rounded-control space-y-1.5">
                          <div className="flex items-center justify-between">
                            <span className="font-bold text-red-700 flex items-center gap-1.5">
                              <Clock className="w-4 h-4 shrink-0 text-red-600" />
                              <span>{language === 'Hindi' ? orderAdvice.capacity.title_hi : orderAdvice.capacity.title}</span>
                            </span>
                            <span className="text-[11px] font-bold px-2 py-0.5 rounded-chip bg-red-200/60 text-red-800">
                              {t('Overbooked', 'काम का भारी बोझ', 'Overload')}
                            </span>
                          </div>
                          <p className="text-textPrimary leading-relaxed">
                            {language === 'Hindi' ? orderAdvice.capacity.message_hi : orderAdvice.capacity.message}
                          </p>
                          {orderAdvice.capacity.suggested_date && (
                            <div className="flex items-center justify-between pt-1">
                              <span className="text-[11px] text-textSecondary">
                                {t('Realistic date:', 'सही डिलीवरी तारीख:', 'Realistic date:')}{' '}
                                <strong className="text-textPrimary">
                                  {orderAdvice.capacity.suggested_date_display || orderAdvice.capacity.suggested_date}
                                </strong>
                              </span>
                              <button
                                type="button"
                                onClick={() => {
                                  if (orderAdvice.capacity.suggested_date) {
                                    setEditFormData((prev) => ({
                                      ...prev,
                                      delivery_date: orderAdvice.capacity.suggested_date!,
                                    }));
                                  }
                                }}
                                className="text-xs font-bold px-3 py-1 bg-red-600 hover:bg-red-700 text-white rounded-control shadow-subtle transition-colors"
                              >
                                {t('Accept Feasible Date', 'यह तारीख चुनें', 'Accept Feasible Date')}
                              </button>
                            </div>
                          )}
                        </div>
                      ) : orderAdvice.capacity.status === 'tight' ? (
                        <div className="p-2.5 bg-warning-subtle/50 border border-warning/30 rounded-control">
                          <div className="flex items-center gap-1.5 font-bold text-warning">
                            <Clock className="w-4 h-4 shrink-0" />
                            <span>{language === 'Hindi' ? orderAdvice.capacity.title_hi : orderAdvice.capacity.title}</span>
                          </div>
                          <p className="text-textPrimary mt-1 text-[11px]">
                            {language === 'Hindi' ? orderAdvice.capacity.message_hi : orderAdvice.capacity.message}
                          </p>
                        </div>
                      ) : (
                        <div className="p-2 bg-emerald-500/10 border border-emerald-500/20 rounded-control flex items-center gap-1.5 text-emerald-800 text-[11px]">
                          <CheckCircle className="w-3.5 h-3.5 shrink-0 text-emerald-600" />
                          <span>{language === 'Hindi' ? orderAdvice.capacity.message_hi : orderAdvice.capacity.message}</span>
                        </div>
                      )
                    )}
                  </div>
                )}
              </div>

              <div className="flex items-center justify-end space-x-3 pt-4 border-t border-borderSubtle">
                <button
                  type="button"
                  onClick={() => setShowEditModal(false)}
                  className="px-5 py-2.5 min-h-[44px] rounded-control border border-borderSubtle font-medium text-textSecondary hover:bg-surfaceMuted"
                >
                  {t('Cancel', 'रद्द करें', 'Cancel')}
                </button>
                <button
                  type="submit"
                  className="px-6 py-2.5 min-h-[44px] rounded-control bg-accent text-onAccent font-semibold shadow-subtle hover:bg-accent-pressed"
                >
                  {t('Update Order', 'बदलाव सेव करें', 'Update Order')}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* 3. Record Payment Modal */}
      {showPaymentModal && selectedOrder && (
        <div role="dialog" aria-modal="true" tabIndex={-1} className="fixed inset-0 z-50 bg-textPrimary/40 flex items-center justify-center p-4">
          <div className="bg-surface rounded-card max-w-sm w-full p-5 shadow-2xl border border-borderSubtle">
            <h3 className="text-lg font-bold text-textPrimary mb-1">
              {t('Record Payment', 'पैसे जमा करें', 'Record Payment')}
            </h3>
            <p className="text-xs text-textSecondary mb-3">
              {selectedOrder.customer_name} • {selectedOrder.order_number}
            </p>

            <form onSubmit={handlePaymentSubmit} className="space-y-3.5 text-xs">
              <div className="bg-surfaceMuted p-2.5 rounded-control flex justify-between items-center">
                <span className="text-textSecondary">{t('Outstanding Balance Due:', 'बाकी पैसे:', 'Balance Due:')}</span>
                <span className="font-bold text-error text-sm">₹{selectedOrder.remaining_dues_rupees}</span>
              </div>

              <div>
                <label className="font-semibold text-textPrimary block mb-1">
                  {t('Amount Received (₹)', 'मिले हुए पैसे (₹)', 'Amount Received (₹)')}
                </label>
                <input
                  type="number"
                  min="1"
                  max={selectedOrder.remaining_dues_rupees}
                  step="0.01"
                  value={paymentAmount || ''}
                  onChange={(e) => setPaymentAmount(parseFloat(e.target.value) || 0)}
                  className="w-full min-h-[48px] bg-surface border border-controlBorder rounded-control px-3 text-base font-bold text-success focus:outline-none focus:ring-1 focus:ring-accent"
                  required
                />
              </div>

              <div>
                <label className="font-semibold text-textPrimary block mb-1">
                  {t('Payment Mode', 'भुगतान का तरीका', 'Payment Mode')}
                </label>
                <select
                  value={paymentMethod}
                  onChange={(e) => setPaymentMethod(e.target.value)}
                  className="w-full min-h-[48px] bg-surface border border-controlBorder rounded-control px-3 text-sm text-textPrimary"
                >
                  <option value="Cash">{t('Cash', 'नकद', 'Cash')}</option>
                  <option value="UPI">{t('UPI / GPay / PhonePe', 'यूपीआई / ऑनलाइन', 'UPI')}</option>
                  <option value="Bank Transfer">{t('Bank Transfer', 'बैंक ट्रांसफर', 'Bank Transfer')}</option>
                </select>
              </div>

              <div>
                <label className="font-semibold text-textPrimary block mb-1">
                  {t('Note (Optional)', 'नोट (वैकल्पिक)', 'Note (Optional)')}
                </label>
                <input
                  type="text"
                  value={paymentNotes}
                  onChange={(e) => setPaymentNotes(e.target.value)}
                  placeholder={t('e.g. Final payment at delivery', 'जैसे: डिलीवरी पर पूरे पैसे मिले', 'e.g. Final settlement')}
                  className="w-full min-h-[44px] bg-surface border border-controlBorder rounded-control px-3 text-xs text-textPrimary"
                />
              </div>

              <div className="flex justify-end space-x-2 pt-2 border-t border-borderSubtle">
                <button
                  type="button"
                  onClick={() => setShowPaymentModal(false)}
                  className="px-4 py-2 min-h-[44px] rounded-control border border-borderSubtle text-xs font-medium text-textSecondary hover:bg-surfaceMuted"
                >
                  {t('Dismiss', 'रद्द करें', 'Dismiss')}
                </button>
                <button
                  type="submit"
                  disabled={isSubmittingPayment || paymentAmount <= 0}
                  className="px-5 py-2 min-h-[44px] rounded-control bg-success text-onAccent text-xs font-semibold hover:opacity-95 disabled:opacity-50"
                >
                  {isSubmittingPayment ? t('Saving...', 'सेव हो रहा है...', 'Saving...') : t('Save Payment', 'जमा करें', 'Save Payment')}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* 4. View Details Modal */}
      {showDetailModal && selectedOrder && (
        <div role="dialog" aria-modal="true" tabIndex={-1} className="fixed inset-0 z-50 bg-textPrimary/40 flex items-center justify-center p-4">
          <div className="bg-surface rounded-sheet max-w-lg w-full p-6 shadow-2xl border border-borderSubtle max-h-[90vh] overflow-y-auto space-y-4">
            <div className="flex items-start justify-between border-b border-borderSubtle pb-3">
              <div>
                <h2 className="text-xl font-bold text-textPrimary leading-snug">
                  {selectedOrder.customer_name}
                </h2>
                <span className="text-xs font-mono text-textSecondary">
                  {selectedOrder.order_number}
                </span>
              </div>
              <span
                className={`text-xs font-semibold px-2.5 py-1 rounded-chip border flex items-center gap-1.5 ${
                  getStatusBadge(selectedOrder.status).className
                }`}
              >
                {getStatusBadge(selectedOrder.status).label}
              </span>
            </div>

            {/* Garment and Design Details */}
            <div className="bg-background p-3.5 rounded-control border border-borderSubtle space-y-1.5 text-xs">
              <div className="flex items-center space-x-1.5 text-textPrimary font-semibold text-sm">
                <Scissors className="w-4 h-4 text-accent" />
                <span>{selectedOrder.garment_type}</span>
              </div>
              {selectedOrder.specifications && (
                <p className="text-textSecondary">
                  <span className="font-semibold text-textPrimary">{t('Specifications:', 'विवरण:', 'Specifications:')}</span>{' '}
                  {selectedOrder.specifications}
                </p>
              )}
              {selectedOrder.design_preferences && (
                <p className="text-textSecondary">
                  <span className="font-semibold text-textPrimary">{t('Preferences:', 'पसंद:', 'Preferences:')}</span>{' '}
                  {selectedOrder.design_preferences}
                </p>
              )}
            </div>

            {/* Financial Overview */}
            <div>
              <h3 className="text-xs font-bold text-textSecondary uppercase tracking-wider mb-2">
                {t('Financial Summary', 'पैसों का हिसाब', 'Financial Summary')}
              </h3>
              <div className="grid grid-cols-3 gap-2 bg-surfaceMuted p-3 rounded-control text-xs">
                <div>
                  <span className="text-textSecondary text-[10px] block font-medium">
                    {t('Total Amount', 'कुल रकम', 'Total Amount')}
                  </span>
                  <span className="font-bold text-textPrimary text-base block mt-0.5">
                    ₹{selectedOrder.total_amount_rupees}
                  </span>
                </div>
                <div>
                  <span className="text-textSecondary text-[10px] block font-medium">
                    {t('Paid', 'मिले हुए', 'Paid')}
                  </span>
                  <span className="font-bold text-success text-base block mt-0.5">
                    ₹{selectedOrder.paid_amount_rupees ?? Math.max(0, selectedOrder.total_amount_rupees - selectedOrder.remaining_dues_rupees)}
                  </span>
                </div>
                <div>
                  <span className="text-textSecondary text-[10px] block font-medium">
                    {t('Balance Due', 'बाकी पैसे', 'Balance Due')}
                  </span>
                  {selectedOrder.remaining_dues_rupees <= 0 ? (
                    <span className="inline-flex items-center text-xs font-bold text-success mt-1">
                      <CheckCircle2 className="w-4 h-4 mr-1 shrink-0" />
                      <span>{t('Fully Paid', 'पूरा मिला', 'Fully Paid')}</span>
                    </span>
                  ) : (
                    <span className="font-bold text-error text-base block mt-0.5">
                      ₹{selectedOrder.remaining_dues_rupees}
                    </span>
                  )}
                </div>
              </div>
            </div>

            {/* Measurement Snapshot (if saved) */}
            {selectedOrder.historical_measurements && Object.keys(selectedOrder.historical_measurements).length > 0 && (
              <div>
                <h3 className="text-xs font-bold text-accent uppercase tracking-wider mb-2">
                  {t('Measurements Used For This Order', 'नाप (इस काम के लिए)', 'Measurements for this order')}
                </h3>
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
                  {Object.entries(selectedOrder.historical_measurements)
                    .filter(([_, v]) => typeof v === 'number')
                    .map(([k, v]) => (
                      <div key={k} className="bg-background p-2 rounded border border-borderSubtle">
                        <span className="text-textSecondary text-[10px] uppercase block font-semibold">
                          {k}
                        </span>
                        <span className="font-bold text-textPrimary text-sm">{v}"</span>
                      </div>
                    ))}
                </div>
              </div>
            )}

            {/* Timeline & Dates */}
            <div className="text-xs space-y-1.5 pt-2 border-t border-borderSubtle text-textSecondary">
              <div className="flex justify-between">
                <span>{t('Order Date:', 'ऑर्डर की तारीख:', 'Order Date:')}</span>
                <span className="font-medium text-textPrimary">
                  {new Date(selectedOrder.created_at).toLocaleDateString(language === 'Hindi' ? 'hi-IN' : 'en-IN', {
                    day: 'numeric',
                    month: 'short',
                    year: 'numeric',
                  })}
                </span>
              </div>
              <div className="flex justify-between">
                <span>
                  {selectedOrder.status === 'delivered'
                    ? t('Delivered On:', 'डिलीवर हुआ:', 'Delivered On:')
                    : t('Delivery Due:', 'डिलीवरी तारीख:', 'Delivery Due:')}
                </span>
                <span className="font-medium text-textPrimary">
                  {new Date(selectedOrder.status === 'delivered' ? (selectedOrder.updated_at || selectedOrder.delivery_date) : selectedOrder.delivery_date).toLocaleDateString(
                    language === 'Hindi' ? 'hi-IN' : 'en-IN',
                    { day: 'numeric', month: 'short', year: 'numeric' }
                  )}
                </span>
              </div>
            </div>

            <div className="flex justify-end pt-3 border-t border-borderSubtle">
              <button
                onClick={() => setShowDetailModal(false)}
                className="px-5 py-2.5 min-h-[44px] rounded-control bg-accent text-onAccent text-xs font-semibold hover:bg-accent-pressed"
              >
                {t('Close', 'बंद करें', 'Close')}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* 5. Reschedule Modal */}
      {showRescheduleModal && selectedOrder && (
        <div role="dialog" aria-modal="true" tabIndex={-1} className="fixed inset-0 z-50 bg-textPrimary/40 flex items-center justify-center p-4">
          <div className="bg-surface rounded-card max-w-sm w-full p-5 shadow-2xl border border-borderSubtle">
            <h3 className="text-base font-bold text-textPrimary mb-1">
              {t('Reschedule Delivery', 'डिलीवरी तारीख बदलें', 'Reschedule Delivery')}
            </h3>
            <p className="text-xs text-textSecondary mb-4">
              {selectedOrder.customer_name} • {selectedOrder.order_number}
            </p>
            <label className="font-semibold text-textPrimary block mb-1 text-xs">
              {t('New Delivery Date', 'नई तारीख', 'New Delivery Date')}
            </label>
            <input
              type="date"
              value={rescheduleDate}
              onChange={(e) => setRescheduleDate(e.target.value)}
              className="w-full min-h-[48px] bg-surface border border-controlBorder rounded-control px-3 text-sm text-textPrimary mb-4"
              required
            />
            <div className="flex justify-end space-x-2">
              <button
                onClick={() => setShowRescheduleModal(false)}
                className="px-4 py-2 min-h-[44px] rounded-control border border-borderSubtle text-xs font-medium text-textSecondary hover:bg-surfaceMuted"
              >
                {t('Close', 'रद्द करें', 'Close')}
              </button>
              <button
                onClick={handleRescheduleSubmit}
                className="px-4 py-2 min-h-[44px] rounded-control bg-accent text-onAccent text-xs font-semibold hover:bg-accent-pressed"
              >
                {t('Confirm Reschedule', 'तारीख बदलें', 'Confirm Reschedule')}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* 6. Cancel Modal with explicit confirmation */}
      {showCancelModal && selectedOrder && (
        <div role="dialog" aria-modal="true" tabIndex={-1} className="fixed inset-0 z-50 bg-textPrimary/40 flex items-center justify-center p-4">
          <div className="bg-surface rounded-card max-w-sm w-full p-5 shadow-2xl border border-borderSubtle">
            <div className="flex items-center space-x-2 text-error mb-2">
              <AlertTriangle className="w-5 h-5 shrink-0" />
              <h3 className="text-base font-bold">
                {t('Cancel Order?', 'ऑर्डर रद्द करें?', 'Cancel Order?')}
              </h3>
            </div>
            <p className="text-xs text-textSecondary mb-3">
              {t(
                `Are you sure you want to cancel order ${selectedOrder.order_number} for ${selectedOrder.customer_name}?`,
                `क्या आप ${selectedOrder.customer_name} का ऑर्डर ${selectedOrder.order_number} रद्द करना चाहते हैं?`,
                `Kya aap order ${selectedOrder.order_number} cancel karna chahte hain?`
              )}
            </p>

            <div className="space-y-3 mb-4 text-xs">
              <div>
                <label className="font-semibold text-textPrimary block mb-1">
                  {t('Reason for Cancellation', 'रद्द करने का कारण', 'Reason')}
                </label>
                <input
                  type="text"
                  value={cancelReason}
                  onChange={(e) => setCancelReason(e.target.value)}
                  className="w-full p-2 border border-controlBorder rounded-control text-xs"
                />
              </div>
              <div>
                <label className="font-semibold text-textPrimary block mb-1">
                  {t('Refund to Return to Customer (₹)', 'वापस देने वाली रकम (₹)', 'Refund Amount (₹)')}
                </label>
                <input
                  type="number"
                  min="0"
                  max={selectedOrder.advance_payment_rupees}
                  value={cancelRefund}
                  onChange={(e) => setCancelRefund(parseFloat(e.target.value) || 0)}
                  className="w-full p-2 border border-controlBorder rounded-control text-xs font-semibold"
                />
                <span className="text-[10px] text-textSecondary mt-0.5 block">
                  {t('Advance paid so far:', 'मिला हुआ एडवांस:', 'Advance received:')} ₹{selectedOrder.advance_payment_rupees}
                </span>
              </div>
            </div>

            <div className="flex justify-end space-x-2">
              <button
                onClick={() => setShowCancelModal(false)}
                className="px-4 py-2 min-h-[44px] rounded-control border border-borderSubtle text-xs font-medium text-textSecondary hover:bg-surfaceMuted"
              >
                {t('Keep Order', 'मत रद्द करें', 'Keep Order')}
              </button>
              <button
                onClick={handleCancelSubmit}
                className="px-4 py-2 min-h-[44px] rounded-control bg-error text-onAccent text-xs font-semibold hover:opacity-90"
              >
                {t('Confirm Cancellation', 'हाँ, रद्द करें', 'Confirm Cancellation')}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
