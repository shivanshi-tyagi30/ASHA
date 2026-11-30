import React, { useState, useEffect } from 'react';
import {
  Users,
  Search,
  Plus,
  Phone,
  MapPin,
  Clock,
  IndianRupee,
  Scissors,
  CheckCircle2,
  Calendar,
  ChevronRight,
  Edit,
  Sparkles,
} from 'lucide-react';
import { api } from '../services/api';
import { useLanguage, words } from '../services/preferences';
import { useDialog } from '../components/useDialog';
import { Customer, CustomerDetail } from '../types';

export const CustomersPage: React.FC = () => {
  const [language] = useLanguage();
  const t = (en: string, hi: string, hinglish: string) => words(language, en, hi, hinglish);
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [selectedCustomerId, setSelectedCustomerId] = useState<number | null>(null);
  const [customerDetail, setCustomerDetail] = useState<CustomerDetail | null>(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [loading, setLoading] = useState(true);
  const [loadingDetail, setLoadingDetail] = useState(false);

  // Create customer modal
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [newCustomer, setNewCustomer] = useState({
    name: '',
    phone: '',
    address: '',
    notes: '',
    bust: null as number | null,
    waist: null as number | null,
    hips: null as number | null,
    length: null as number | null,
    sleeves: null as number | null,
  });

  // Edit measurements mode
  const [isEditingMeas, setIsEditingMeas] = useState(false);
  const [measForm, setMeasForm] = useState<Record<string, any>>({});

  useDialog(showCreateModal, () => { setShowCreateModal(false); });

  useEffect(() => {
    loadCustomers();
  }, [searchQuery]);

  const loadCustomers = async () => {
    try {
      setLoading(true);
      const data = await api.getCustomers(searchQuery);
      setCustomers(data);
      if (data.length > 0 && selectedCustomerId === null) {
        loadDetail(data[0].id);
      }
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const loadDetail = async (id: number) => {
    setSelectedCustomerId(id);
    try {
      setLoadingDetail(true);
      const detail = await api.getCustomerById(id);
      setCustomerDetail(detail);
      setMeasForm(detail.measurements || {});
      setIsEditingMeas(false);
    } catch (err) {
      console.error(err);
    } finally {
      setLoadingDetail(false);
    }
  };

  const handleCreateCustomer = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const created = await api.createCustomer({
        name: newCustomer.name,
        phone: newCustomer.phone,
        address: newCustomer.address,
        notes: newCustomer.notes,
        measurements: {
          bust: newCustomer.bust,
          waist: newCustomer.waist,
          hips: newCustomer.hips,
          length: newCustomer.length,
          sleeves: newCustomer.sleeves,
        },
      });
      setNewCustomer({ name: '', phone: '', address: '', notes: '', bust: null, waist: null, hips: null, length: null, sleeves: null });
      setShowCreateModal(false);
      setSearchQuery('');
      loadCustomers();
      loadDetail(created.id);
    } catch (err: any) {
      alert(err.message || 'Failed to create customer');
    }
  };

  const handleSaveMeasurements = async () => {
    if (!selectedCustomerId) return;
    try {
      const updated = await api.updateCustomerMeasurements(selectedCustomerId, measForm);
      setCustomerDetail(updated);
      setIsEditingMeas(false);
      alert('Current measurements updated! Past order snapshots remain safely preserved.');
    } catch (err: any) {
      alert(err.message || 'Failed to update measurements');
    }
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6 pb-24">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-textPrimary tracking-tight">{t('Customers and measurements', 'ग्राहक और नाप', 'Grahak aur naap')}</h1>
          <p className="text-sm text-textSecondary">
            {t('Find a customer, their measurements and past work.', 'ग्राहक, उनके नाप और पिछला काम देखिए।', 'Grahak, unke naap aur pichhla kaam dekhiye.')}
          </p>
        </div>

        <button
          onClick={() => setShowCreateModal(true)}
          className="flex items-center space-x-2 bg-accent hover:bg-accent-pressed text-onAccent px-5 py-3 rounded-control text-sm font-semibold shadow-subtle transition-colors active:scale-[0.98]"
        >
          <Plus className="w-4 h-4" />
          <span>{t('New customer', 'नया ग्राहक', 'Naya grahak')}</span>
        </button>
      </div>

      {/* Main Split Grid: Customers List on Left, Detail Drawer on Right */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left Column: Customer Cards */}
        <div className="lg:col-span-5 space-y-4">
          {/* Search bar */}
          <div className="relative">
            <Search className="w-4 h-4 text-textSecondary absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search by name, phone, or area..."
              className="w-full pl-9 pr-4 py-2.5 bg-surface border border-controlBorder rounded-control text-xs text-textPrimary focus:outline-none focus:ring-1 focus:ring-accent"
            />
          </div>

          {loading ? (
            <div className="text-center py-8 text-xs text-textSecondary">Loading customers...</div>
          ) : customers.length === 0 ? (
            <div className="bg-surface rounded-card p-8 text-center text-xs text-textSecondary border border-borderSubtle">
              No customers found.
            </div>
          ) : (
            <div className="space-y-2.5 max-h-[650px] overflow-y-auto pr-1">
              {customers.map((c) => {
                const isSelected = selectedCustomerId === c.id;
                return (
                  <div
                    key={c.id}
                    role="button" tabIndex={0}
                    onKeyDown={event => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); loadDetail(c.id); } }}
                    onClick={() => loadDetail(c.id)}
                    className={`p-4 rounded-control border cursor-pointer transition-colors ${
                      isSelected
                        ? 'bg-accent-subtle/50 border-accent shadow-subtle'
                        : 'bg-surface border-borderSubtle hover:border-accent/40'
                    }`}
                  >
                    <div className="flex items-start justify-between">
                      <div>
                        <div className="flex items-center space-x-2">
                          <h3 className="font-bold text-textPrimary text-sm">{c.name}</h3>
                          {c.is_repeat && (
                            <span className="text-[10px] font-semibold px-2 py-0.2 rounded-chip bg-accent-subtle text-accent border border-accent/20">
                              Repeat Client
                            </span>
                          )}
                        </div>
                        <span className="text-xs text-textSecondary mt-0.5 block">{c.phone || 'No phone'}</span>
                      </div>
                      <ChevronRight className={`w-4 h-4 ${isSelected ? 'text-accent' : 'text-textDisabled'}`} />
                    </div>

                    <div className="mt-3 pt-2 border-t border-borderSubtle/60 flex items-center justify-between text-xs text-textSecondary">
                      <span>{c.total_orders_count} orders</span>
                      <span className="font-semibold text-textPrimary">₹{c.total_spent_rupees} spent</span>
                      {c.outstanding_dues_rupees > 0 && (
                        <span className="text-error font-bold">₹{c.outstanding_dues_rupees} due</span>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {/* Right Column: Customer Details, Measurements & Order History */}
        <div className="lg:col-span-7">
          {loadingDetail ? (
            <div className="bg-surface rounded-card p-12 text-center text-xs text-textSecondary border border-borderSubtle">
              Loading customer dossier...
            </div>
          ) : !customerDetail ? (
            <div className="bg-surface rounded-card p-12 text-center text-xs text-textSecondary border border-borderSubtle">
              Select a customer to view measurements and order history.
            </div>
          ) : (
            <div className="bg-surface rounded-card p-6 border border-borderSubtle shadow-subtle space-y-6">
              {/* Profile Card Header */}
              <div className="flex flex-col sm:flex-row sm:items-center justify-between pb-4 border-b border-borderSubtle gap-3">
                <div>
                  <div className="flex items-center space-x-2">
                    <h2 className="text-xl font-bold text-textPrimary">{customerDetail.name}</h2>
                    {customerDetail.is_repeat && (
                      <span className="text-xs font-semibold px-2.5 py-0.5 rounded-chip bg-accent text-onAccent">
                        Repeat Customer
                      </span>
                    )}
                  </div>
                  <div className="flex flex-wrap gap-3 mt-1 text-xs text-textSecondary">
                    <span className="flex items-center space-x-1">
                      <Phone className="w-3.5 h-3.5 text-accent" />
                      <span>{customerDetail.phone || 'No phone added'}</span>
                    </span>
                    <span className="flex items-center space-x-1">
                      <MapPin className="w-3.5 h-3.5 text-accent" />
                      <span>{customerDetail.address || 'Address not recorded'}</span>
                    </span>
                  </div>
                </div>

                <div className="text-right sm:border-l sm:pl-4 border-borderSubtle">
                  <span className="text-[11px] text-textSecondary uppercase block">Total Spent</span>
                  <span className="text-lg font-bold text-textPrimary">₹{customerDetail.total_spent_rupees}</span>
                  {customerDetail.outstanding_dues_rupees > 0 && (
                    <span className="text-xs font-bold text-error block">
                      ₹{customerDetail.outstanding_dues_rupees} pending
                    </span>
                  )}
                </div>
              </div>

              {/* Current Measurements Section */}
              <div>
                <div className="flex items-center justify-between mb-3">
                  <div>
                    <h3 className="text-sm font-bold text-textPrimary flex items-center space-x-1.5">
                      <Scissors className="w-4 h-4 text-accent" />
                      <span>Current Measurements (Inches)</span>
                    </h3>
                    <p className="text-[11px] text-textSecondary">
                      Note: Updating here does NOT overwrite past order measurement snapshots.
                    </p>
                  </div>

                  <button
                    onClick={() => {
                      if (isEditingMeas) {
                        handleSaveMeasurements();
                      } else {
                        setIsEditingMeas(true);
                      }
                    }}
                    className="text-xs font-semibold px-3 py-1.5 rounded-control bg-accent-subtle text-accent hover:bg-accent hover:text-onAccent transition-colors flex items-center space-x-1"
                  >
                    <Edit className="w-3.5 h-3.5" />
                    <span>{isEditingMeas ? 'Save Measurements' : 'Update Measurements'}</span>
                  </button>
                </div>

                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs bg-background p-4 rounded-control border border-borderSubtle">
                  {[
                    { label: 'Bust', key: 'bust' },
                    { label: 'Waist', key: 'waist' },
                    { label: 'Hips', key: 'hips' },
                    { label: 'Length', key: 'length' },
                    { label: 'Shoulder', key: 'shoulder' },
                    { label: 'Sleeves', key: 'sleeves' },
                    { label: 'Front Neck', key: 'neck_front' },
                    { label: 'Armhole', key: 'armhole' },
                  ].map((field) => (
                    <div key={field.key} className="bg-surface p-2.5 rounded border border-borderSubtle">
                      <span className="text-textSecondary text-[10px] uppercase font-semibold block">
                        {field.label}
                      </span>
                      {isEditingMeas ? (
                        <input
                          type="number"
                          step="any"
                          aria-label={field.label}
                          min="0.01"
                          value={measForm[field.key] ?? ''}
                          onChange={(e) =>
                            setMeasForm({ ...measForm, [field.key]: e.target.value === '' ? null : Number(e.target.value) })
                          }
                          className="w-full border border-controlBorder rounded p-1 text-sm font-bold mt-1"
                        />
                      ) : (
                        <span className="text-sm font-bold text-textPrimary mt-0.5 block">
                          {measForm[field.key] != null ? `${measForm[field.key]}"` : t('Not recorded', 'दर्ज नहीं है', 'Darj nahi hai')}
                        </span>
                      )}
                    </div>
                  ))}
                </div>
              </div>

              {/* Preferences & Design Notes */}
              {customerDetail.notes && (
                <div className="bg-surfaceMuted p-3.5 rounded-control text-xs">
                  <span className="font-semibold text-textPrimary block mb-1">Tailor's Personal Notes</span>
                  <p className="text-textSecondary leading-relaxed">{customerDetail.notes}</p>
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      {/* New Customer Modal */}
      {showCreateModal && (
        <div role="dialog" aria-modal="true" tabIndex={-1} className="fixed inset-0 z-50 bg-textPrimary/40 flex items-center justify-center p-4">
          <div className="bg-surface rounded-sheet max-w-md w-full p-6 shadow-2xl border border-borderSubtle">
            <h2 className="text-xl font-bold text-textPrimary mb-4">{t('Add a customer', 'नया ग्राहक जोड़िए', 'Naya grahak jodiye')}</h2>
            <form onSubmit={handleCreateCustomer} className="space-y-3 text-xs">
              <div>
                <label className="font-semibold text-textPrimary block mb-1">{t('Full name', 'पूरा नाम', 'Poora naam')}</label>
                <input
                  type="text"
                  value={newCustomer.name}
                  onChange={(e) => setNewCustomer({ ...newCustomer, name: e.target.value })}
                  placeholder="e.g. Rekha Sharma"
                  className="w-full min-h-[52px] bg-surface border border-controlBorder rounded-control px-3 text-sm text-textPrimary"
                  required
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="font-semibold text-textPrimary block mb-1">Phone Number</label>
                  <input
                    type="text"
                    value={newCustomer.phone}
                    onChange={(e) => setNewCustomer({ ...newCustomer, phone: e.target.value })}
                    placeholder="+91 98765..."
                    className="w-full min-h-[52px] bg-surface border border-controlBorder rounded-control px-3 text-sm text-textPrimary"
                  />
                </div>
                <div>
                  <label className="font-semibold text-textPrimary block mb-1">{t('Address or area', 'पता या इलाका', 'Pata ya ilaaka')}</label>
                  <input
                    type="text"
                    value={newCustomer.address}
                    onChange={(e) => setNewCustomer({ ...newCustomer, address: e.target.value })}
                    placeholder="Rohini, Sector 15"
                    className="w-full min-h-[52px] bg-surface border border-controlBorder rounded-control px-3 text-sm text-textPrimary"
                  />
                </div>
              </div>

              <div>
                <label className="font-semibold text-textPrimary block mb-1">Key Measurements (Bust, Waist, Length)</label>
                <div className="grid grid-cols-3 gap-2">
                  <input
                    type="number"
                    min="0.01" step="any"
                    value={newCustomer.bust ?? ''}
                    onChange={(e) => setNewCustomer({ ...newCustomer, bust: e.target.value === '' ? null : Number(e.target.value) })}
                    placeholder="Bust"
                    className="p-2 border border-controlBorder rounded text-center font-bold"
                  />
                  <input
                    type="number"
                    min="0.01" step="any"
                    value={newCustomer.waist ?? ''}
                    onChange={(e) => setNewCustomer({ ...newCustomer, waist: e.target.value === '' ? null : Number(e.target.value) })}
                    placeholder="Waist"
                    className="p-2 border border-controlBorder rounded text-center font-bold"
                  />
                  <input
                    type="number"
                    min="0.01" step="any"
                    value={newCustomer.length ?? ''}
                    onChange={(e) => setNewCustomer({ ...newCustomer, length: e.target.value === '' ? null : Number(e.target.value) })}
                    placeholder="Length"
                    className="p-2 border border-controlBorder rounded text-center font-bold"
                  />
                </div>
              </div>

              <div className="flex justify-end space-x-2 pt-4 border-t border-borderSubtle">
                <button
                  type="button"
                  onClick={() => setShowCreateModal(false)}
                  className="px-4 py-2 border border-borderSubtle rounded-control font-medium"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-5 py-2 bg-accent text-onAccent font-semibold rounded-control"
                >
                  Save Profile
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
