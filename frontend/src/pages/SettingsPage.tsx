import React, { useState, useEffect } from 'react';
import {
  Settings,
  FileSpreadsheet,
  RotateCcw,
  Trash2,
  Save,
  CheckCircle2,
  AlertTriangle,
  Globe,
  Clock,
  IndianRupee,
  Volume2,
  Building,
  Phone,
  Shield,
  Download,
} from 'lucide-react';
import { api } from '../services/api';
import { useLanguage, words } from '../services/preferences';
import { setLanguage, setSpeechRate, Language } from '../services/preferences';
import { useDialog } from '../components/useDialog';
import { clearDraftStorage } from '../services/draftStorage';
import { BusinessProfile } from '../types';

export const SettingsPage: React.FC = () => {
  const [language] = useLanguage();
  const t = (en: string, hi: string, hinglish: string) => words(language, en, hi, hinglish);
  const [profile, setProfile] = useState<BusinessProfile | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  // Clear data confirmation modal
  const [showClearModal, setShowClearModal] = useState(false);
  const [clearInput, setClearInput] = useState('');

  useDialog(showClearModal, () => { setShowClearModal(false); });

  useEffect(() => {
    loadSettings();
  }, []);

  const loadSettings = async () => {
    try {
      setLoading(true);
      const data = await api.getProfile();
      setProfile(data);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!profile) return;
    try {
      setSaving(true);
      const updated = await api.updateProfile(profile);
      if (['Hindi', 'English', 'Hinglish'].includes(profile.preferred_language)) setLanguage(profile.preferred_language as Language);
      setSpeechRate(updated.voice_playback_speed);
      setProfile(updated);
      setSuccessMsg('Settings saved successfully!');
      setTimeout(() => setSuccessMsg(null), 3000);
    } catch (err: any) {
      alert(err.message || 'Failed to update settings');
    } finally {
      setSaving(false);
    }
  };

  const handleResetDemoData = async () => {
    if (!window.confirm('Reset database to clean 6-month demo dataset with Neha Sharma, Neha Verma, etc.?')) return;
    try {
      await api.resetDemoData();
      clearDraftStorage();
      alert('Demo data reset successfully!');
      loadSettings();
    } catch (err: any) {
      alert(err.message || 'Failed to reset demo data');
    }
  };

  const handleClearAllData = async () => {
    if (clearInput !== 'DELETE') {
      alert('Please type DELETE to confirm data erasure.');
      return;
    }
    try {
      await api.clearAllData();
      clearDraftStorage();
      setShowClearModal(false);
      setClearInput('');
      alert('All business data has been permanently cleared.');
      loadSettings();
    } catch (err: any) {
      alert(err.message || 'Failed to clear data');
    }
  };

  const handleDownloadExcel = () => {
    window.open('/api/export/excel', '_blank');
  };

  if (loading || !profile) {
    return <div className="text-center py-12 text-sm text-textSecondary">Loading configuration...</div>;
  }

  return (
    <div className="max-w-4xl mx-auto px-4 py-8 space-y-8 pb-24">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold text-textPrimary tracking-tight">{t('Your preferences', 'आपकी पसंद', 'Aapki pasand')}</h1>
        <p className="text-sm text-textSecondary">
          Control your business profile, target hourly yields, voice output preferences, and data exports
        </p>
      </div>

      {successMsg && (
        <div className="bg-success-subtle text-success p-4 rounded-control border border-success/30 text-xs font-semibold flex items-center space-x-2">
          <CheckCircle2 className="w-4 h-4" />
          <span>{successMsg}</span>
        </div>
      )}

      {/* Profile & Working Capacity Form */}
      <form onSubmit={handleSaveProfile} className="bg-surface rounded-card p-6 border border-borderSubtle shadow-subtle space-y-6">
        <h2 className="text-base font-bold text-textPrimary flex items-center space-x-2 border-b border-borderSubtle pb-3">
          <Building className="w-4 h-4 text-accent" />
          <span>Tailoring Business Profile</span>
        </h2>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
          <div>
            <label className="font-semibold text-textPrimary block mb-1">Studio / Business Name</label>
            <input
              type="text"
              value={profile.business_name}
              onChange={(e) => setProfile({ ...profile, business_name: e.target.value })}
              className="w-full min-h-[52px] bg-surface border border-controlBorder rounded-control px-3 text-sm text-textPrimary"
              required
            />
          </div>

          <div>
            <label className="font-semibold text-textPrimary block mb-1">Owner Name</label>
            <input
              type="text"
              value={profile.owner_name}
              onChange={(e) => setProfile({ ...profile, owner_name: e.target.value })}
              className="w-full min-h-[52px] bg-surface border border-controlBorder rounded-control px-3 text-sm text-textPrimary"
              required
            />
          </div>

          <div>
            <label className="font-semibold text-textPrimary block mb-1">Business Phone / WhatsApp</label>
            <input
              type="text"
              value={profile.phone}
              onChange={(e) => setProfile({ ...profile, phone: e.target.value })}
              className="w-full min-h-[52px] bg-surface border border-controlBorder rounded-control px-3 text-sm text-textPrimary"
            />
          </div>

          <div>
            <label className="font-semibold text-textPrimary block mb-1">Preferred Language for Voice</label>
            <select
              value={profile.preferred_language}
              onChange={(e) => setProfile({ ...profile, preferred_language: e.target.value })}
              className="w-full min-h-[52px] bg-surface border border-controlBorder rounded-control px-3 text-sm text-textPrimary"
            >
              <option value="Hinglish">Hinglish (Spoken Hindi &amp; English)</option>
              <option value="Hindi">Hindi (Shuddh Hindi)</option>
              <option value="English">English</option>
            </select>
          </div>
        </div>

        {/* Financial Yield & Availability Targets */}
        <h2 className="text-base font-bold text-textPrimary flex items-center space-x-2 border-b border-borderSubtle pb-3 pt-2">
          <Clock className="w-4 h-4 text-accent" />
          <span>Working Availability &amp; Hourly Yield Target</span>
        </h2>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-xs">
          <div>
            <label className="font-semibold text-textPrimary block mb-1">
              Desired Hourly Earnings (₹ / Hour)
            </label>
            <input
              type="number"
              value={profile.desired_hourly_earnings_rupees}
              onChange={(e) =>
                setProfile({ ...profile, desired_hourly_earnings_rupees: parseFloat(e.target.value) || 0 })
              }
              className="w-full min-h-[52px] bg-surface border border-controlBorder rounded-control px-3 text-sm font-bold text-accent"
              required
            />
            <span className="text-[11px] text-textSecondary mt-1 block">
              Used in underpricing alerts and dynamic pricing formulas
            </span>
          </div>

          <div>
            <label className="font-semibold text-textPrimary block mb-1">Daily Available Hours</label>
            <input
              type="number"
              step="0.5"
              value={profile.daily_availability_hours}
              onChange={(e) =>
                setProfile({ ...profile, daily_availability_hours: parseFloat(e.target.value) || 0 })
              }
              className="w-full min-h-[52px] bg-surface border border-controlBorder rounded-control px-3 text-sm font-bold"
              required
            />
            <span className="text-[11px] text-textSecondary mt-1 block">
              Maximum productive tailoring hours per day
            </span>
          </div>

          <div>
            <label className="font-semibold text-textPrimary block mb-1">Working Days / Week</label>
            <input
              type="number"
              min="1"
              max="7"
              value={profile.working_days_per_week}
              onChange={(e) =>
                setProfile({ ...profile, working_days_per_week: parseInt(e.target.value) || 6 })
              }
              className="w-full min-h-[52px] bg-surface border border-controlBorder rounded-control px-3 text-sm font-bold"
              required
            />
            <span className="text-[11px] text-textSecondary mt-1 block">Standard 6 days/week</span>
          </div>
        </div>

        <div className="flex justify-end pt-2">
          <button
            type="submit"
            disabled={saving}
            className="flex items-center space-x-2 px-6 py-3 rounded-control bg-accent hover:bg-accent-pressed text-onAccent font-semibold text-sm shadow-subtle transition-colors active:scale-[0.98]"
          >
            <Save className="w-4 h-4" />
            <span>{saving ? 'Saving...' : 'Save Configuration'}</span>
          </button>
        </div>
      </form>

      {/* Data Ownership & Excel Export Section */}
      <div className="bg-surface rounded-card p-6 border border-borderSubtle shadow-subtle space-y-4">
        <h2 className="text-base font-bold text-textPrimary flex items-center space-x-2">
          <FileSpreadsheet className="w-5 h-5 text-success" />
          <span>Data Ownership &amp; Excel Download</span>
        </h2>
        <p className="text-xs text-textSecondary leading-relaxed">
          Maintain full control over your business records. Download a comprehensive multi-sheet Excel workbook (.xlsx)
          containing customer records, order lifecycle history, payments ledger, pending dues, expenses, labour hours,
          monthly earnings, and category profitability.
        </p>

        <button
          onClick={handleDownloadExcel}
          className="flex items-center space-x-2 px-6 py-3.5 bg-success hover:bg-success/90 text-onAccent rounded-control text-sm font-semibold shadow-subtle transition-colors active:scale-[0.98]"
        >
          <Download className="w-4 h-4" />
          <span>Download Complete Business Excel Report (.xlsx)</span>
        </button>
      </div>

      {/* Demo Data Management & Reset Section */}
      <div className="bg-surface rounded-card p-6 border border-borderSubtle shadow-subtle space-y-4">
        <h2 className="text-base font-bold text-textPrimary flex items-center space-x-2">
          <RotateCcw className="w-5 h-5 text-accent" />
          <span>Demo Data Management</span>
        </h2>
        <p className="text-xs text-textSecondary leading-relaxed">
          Restore the clean 6-month demo dataset with Neha Sharma, Neha Verma, repeat customers, and varied garment categories.
        </p>

        <div className="flex flex-wrap gap-3">
          <button
            onClick={handleResetDemoData}
            className="flex items-center space-x-2 px-5 py-2.5 rounded-control border border-accent bg-accent-subtle text-accent text-xs font-semibold hover:bg-accent hover:text-onAccent transition-colors"
          >
            <RotateCcw className="w-4 h-4" />
            <span>Reset to Clean 6-Month Demo Data</span>
          </button>

          <button
            onClick={() => setShowClearModal(true)}
            className="flex items-center space-x-2 px-5 py-2.5 rounded-control border border-error/40 text-error hover:bg-error-subtle text-xs font-semibold transition-colors"
          >
            <Trash2 className="w-4 h-4" />
            <span>Clear All Records</span>
          </button>
        </div>
      </div>

      {/* Clear Data Modal */}
      {showClearModal && (
        <div role="dialog" aria-modal="true" tabIndex={-1} className="fixed inset-0 z-50 bg-textPrimary/40 flex items-center justify-center p-4">
          <div className="bg-surface rounded-sheet max-w-sm w-full p-6 shadow-2xl border border-borderSubtle">
            <h3 className="text-base font-bold text-error mb-2 flex items-center space-x-1.5">
              <AlertTriangle className="w-5 h-5 text-error" />
              <span>Confirm Data Deletion</span>
            </h3>
            <p className="text-xs text-textSecondary mb-4">
              This action will permanently erase all orders, payments, customers, and expenses.
              To confirm, type <strong>DELETE</strong> below:
            </p>
            <input
              type="text"
              value={clearInput}
              onChange={(e) => setClearInput(e.target.value)}
              placeholder="Type DELETE"
              className="w-full min-h-[52px] bg-surface border border-controlBorder rounded-control px-3 text-sm text-textPrimary mb-4 font-bold"
            />
            <div className="flex justify-end space-x-2">
              <button
                onClick={() => setShowClearModal(false)}
                className="px-4 py-2 rounded-control border border-borderSubtle text-xs"
              >
                Cancel
              </button>
              <button
                onClick={handleClearAllData}
                disabled={clearInput !== 'DELETE'}
                className="px-4 py-2 rounded-control bg-error disabled:opacity-40 text-onAccent text-xs font-semibold"
              >
                Permanently Clear
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
