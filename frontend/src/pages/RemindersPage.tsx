import React, { useState, useEffect, useRef } from 'react';
import {
  Bell,
  Calendar,
  AlertTriangle,
  IndianRupee,
  CheckCircle2,
  Clock,
  Plus,
  MessageSquare,
  Copy,
  Check,
  Send,
  Volume2,
  VolumeX,
} from 'lucide-react';
import { api } from '../services/api';
import { useLanguage, words } from '../services/preferences';
import { useDialog } from '../components/useDialog';
import { speechService } from '../services/speech';
import { getLanguage } from '../services/preferences';
import { Reminder, DailyBriefing } from '../types';

export const RemindersPage: React.FC = () => {
  const [language] = useLanguage();
  const t = (en: string, hi: string, hinglish: string) => words(language, en, hi, hinglish);
  const [reminders, setReminders] = useState<Reminder[]>([]);
  const [briefing, setBriefing] = useState<DailyBriefing | null>(null);
  const [loading, setLoading] = useState(true);
  const [copiedId, setCopiedId] = useState<number | null>(null);
  const [isPlayingBriefing, setIsPlayingBriefing] = useState(false);

  // New Reminder Modal
  const [showModal, setShowModal] = useState(false);
  const [newTitle, setNewTitle] = useState('');
  const [newMessage, setNewMessage] = useState('');
  const [newDate, setNewDate] = useState(new Date().toISOString().split('T')[0]);
  const [newType, setNewType] = useState('custom');

  useDialog(showModal, () => { setShowModal(false); });

  useEffect(() => {
    loadReminders();
  }, []);

  const loadReminders = async () => {
    try {
      setLoading(true);
      const [remsData, briefData] = await Promise.all([
        api.getReminders(),
        api.getDailyBriefing(),
      ]);
      setReminders(remsData);
      setBriefing(briefData);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const handleUpdateStatus = async (id: number, status: string) => {
    try {
      await api.updateReminderStatus(id, status);
      loadReminders();
    } catch (err: any) {
      alert(err.message || 'Failed to update reminder');
    }
  };

  const handleCopyText = (text: string, id: number) => {
    navigator.clipboard.writeText(text);
    setCopiedId(id);
    setTimeout(() => setCopiedId(null), 2500);
  };

  useEffect(() => () => speechService.stopSpeaking(), []);

  const briefingGeneration = useRef(0);
  useEffect(() => () => { briefingGeneration.current++; }, []);

  const handlePlayBriefing = async () => {
    if (!briefing?.speech_text) return;
    if (isPlayingBriefing) {
      briefingGeneration.current++;
      speechService.stopSpeaking();
      setIsPlayingBriefing(false);
      return;
    }
    setIsPlayingBriefing(true);
    const generation = ++briefingGeneration.current;
    try {
      const reply = await api.getSpokenBriefing(getLanguage());
      if (generation !== briefingGeneration.current) return;
      speechService.speak(reply.speech_text, 1.0, () => setIsPlayingBriefing(false), getLanguage());
    } catch { setIsPlayingBriefing(false); }
  };

  const handleCreateReminder = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.createReminder({
        title: newTitle,
        message: newMessage,
        due_date: new Date(newDate).toISOString(),
        reminder_type: newType,
      });
      setShowModal(false);
      setNewTitle('');
      setNewMessage('');
      loadReminders();
    } catch (err: any) {
      alert(err.message || 'Failed to create reminder');
    }
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-8 pb-24">
      {/* Top Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-textPrimary tracking-tight">{t('Things to remember', 'याद रखने वाले काम', 'Yaad rakhne wale kaam')}</h1>
          <p className="text-sm text-textSecondary">
            Review delivery milestones and drafted customer payment follow-ups
          </p>
        </div>

        <button
          onClick={() => setShowModal(true)}
          className="flex items-center space-x-2 bg-accent hover:bg-accent-pressed text-onAccent px-5 py-3 rounded-control text-sm font-semibold shadow-subtle transition-colors active:scale-[0.98]"
        >
          <Plus className="w-4 h-4" />
          <span>Add Custom Reminder</span>
        </button>
      </div>

      {/* Spoken Daily Briefing Card */}
      {briefing && (
        <div className="bg-surface rounded-card p-5 border border-borderSubtle shadow-subtle flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <span className="text-xs font-semibold text-accent uppercase tracking-wider block mb-1">
              Daily Briefing Audio Player
            </span>
            <p className="text-sm font-bold text-textPrimary">{briefing.greeting}</p>
            <p className="text-xs text-textSecondary mt-0.5 line-clamp-2">{briefing.display_text}</p>
          </div>

          <button
            onClick={handlePlayBriefing}
            className="flex items-center space-x-2 px-4 py-2.5 rounded-control bg-accent hover:bg-accent-pressed text-onAccent text-xs font-semibold shadow-subtle flex-shrink-0"
          >
            {isPlayingBriefing ? <VolumeX className="w-4 h-4" /> : <Volume2 className="w-4 h-4" />}
            <span>{isPlayingBriefing ? 'Stop Audio' : 'Listen Spoken Briefing'}</span>
          </button>
        </div>
      )}

      {/* Safety Policy Banner */}
      <div className="bg-surfaceMuted p-4 rounded-card border border-borderSubtle text-xs text-textSecondary flex items-start space-x-3">
        <MessageSquare className="w-5 h-5 text-accent flex-shrink-0 mt-0.5" />
        <div>
          <span className="font-semibold text-textPrimary">Customer Privacy &amp; Trust Assurance:</span>
          <p className="mt-0.5 leading-relaxed">
            Asha <strong>never sends automatic background messages</strong> to customers. Payment reminders are prepared as drafts
            for your review. You have full control to approve, edit, or copy the WhatsApp text when appropriate.
          </p>
        </div>
      </div>

      {/* Reminders List */}
      <div className="space-y-4">
        {loading ? (
          <div className="text-center py-12 text-sm text-textSecondary">Loading reminders...</div>
        ) : reminders.length === 0 ? (
          <div className="bg-surface rounded-card p-12 text-center border border-borderSubtle">
            <Bell className="w-12 h-12 text-textDisabled mx-auto mb-3" />
            <h3 className="text-base font-semibold text-textPrimary">No active reminders</h3>
            <p className="text-xs text-textSecondary mt-1">All orders and delivery schedules are currently on track.</p>
          </div>
        ) : (
          reminders.map((rem) => {
            const isPayment = rem.reminder_type === 'payment';
            const isDelivery = rem.reminder_type === 'delivery';

            return (
              <div
                key={rem.id}
                className={`bg-surface rounded-card p-5 border shadow-subtle flex flex-col md:flex-row md:items-center justify-between gap-4 transition-colors ${
                  rem.status === 'completed' ? 'opacity-60 bg-surfaceMuted/50' : 'hover:border-accent/40'
                }`}
              >
                <div className="space-y-1.5 flex-1">
                  <div className="flex items-center space-x-2">
                    <span
                      className={`text-[10px] font-bold px-2 py-0.5 rounded-chip uppercase tracking-wider ${
                        isPayment
                          ? 'bg-warning-subtle text-warning'
                          : isDelivery
                          ? 'bg-accent-subtle text-accent'
                          : 'bg-surfaceMuted text-textSecondary'
                      }`}
                    >
                      {rem.reminder_type.replace('_', ' ')}
                    </span>
                    <h3 className="font-bold text-textPrimary text-sm">{rem.title}</h3>
                  </div>

                  <p className="text-xs text-textSecondary leading-relaxed">{rem.message}</p>

                  <div className="flex items-center space-x-4 text-[11px] text-textSecondary pt-1">
                    <span className="flex items-center space-x-1">
                      <Calendar className="w-3.5 h-3.5 text-accent" />
                      <span>Due: {new Date(rem.due_date).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })}</span>
                    </span>
                    <span className="uppercase font-semibold text-[10px] text-textDisabled">
                      Status: {rem.status}
                    </span>
                  </div>

                  {/* Draft WhatsApp message container for approval */}
                  {rem.draft_whatsapp_text && (
                    <div className="mt-2.5 p-3 rounded-control bg-background border border-borderSubtle text-xs text-textPrimary">
                      <span className="text-[10px] font-semibold text-accent block uppercase mb-1">
                        Draft WhatsApp Message (Ready for Review)
                      </span>
                      <p className="italic text-textSecondary leading-relaxed">"{rem.draft_whatsapp_text}"</p>
                    </div>
                  )}
                </div>

                {/* Action buttons */}
                <div className="flex items-center space-x-2 flex-shrink-0">
                  {rem.draft_whatsapp_text && (
                    <button
                      onClick={() => handleCopyText(rem.draft_whatsapp_text!, rem.id)}
                      className="flex items-center space-x-1.5 px-3 py-2 rounded-control bg-surface border border-controlBorder text-textPrimary hover:bg-surfaceMuted text-xs font-semibold transition-colors"
                    >
                      {copiedId === rem.id ? (
                        <>
                          <Check className="w-3.5 h-3.5 text-success" />
                          <span className="text-success">Copied!</span>
                        </>
                      ) : (
                        <>
                          <Copy className="w-3.5 h-3.5" />
                          <span>Copy WhatsApp Text</span>
                        </>
                      )}
                    </button>
                  )}

                  {rem.status !== 'completed' ? (
                    <button
                      onClick={() => handleUpdateStatus(rem.id, 'completed')}
                      className="flex items-center space-x-1 px-3 py-2 rounded-control bg-accent hover:bg-accent-pressed text-onAccent text-xs font-semibold shadow-subtle transition-colors"
                    >
                      <CheckCircle2 className="w-3.5 h-3.5" />
                      <span>Mark Done</span>
                    </button>
                  ) : (
                    <span className="text-xs font-semibold text-success flex items-center space-x-1 px-3 py-2">
                      <CheckCircle2 className="w-4 h-4" />
                      <span>Completed</span>
                    </span>
                  )}
                </div>
              </div>
            );
          })
        )}
      </div>

      {/* Add Custom Reminder Modal */}
      {showModal && (
        <div role="dialog" aria-modal="true" tabIndex={-1} className="fixed inset-0 z-50 bg-textPrimary/40 flex items-center justify-center p-4">
          <div className="bg-surface rounded-sheet max-w-sm w-full p-6 shadow-2xl border border-borderSubtle">
            <h3 className="text-base font-bold text-textPrimary mb-3">Add Reminder</h3>
            <form onSubmit={handleCreateReminder} className="space-y-3 text-xs">
              <div>
                <label className="font-semibold text-textPrimary block mb-1">Title</label>
                <input
                  type="text"
                  value={newTitle}
                  onChange={(e) => setNewTitle(e.target.value)}
                  placeholder="e.g. Call fabric supplier for lining"
                  className="w-full min-h-[52px] bg-surface border border-controlBorder rounded-control px-3 text-sm text-textPrimary"
                  required
                />
              </div>

              <div>
                <label className="font-semibold text-textPrimary block mb-1">Details</label>
                <input
                  type="text"
                  value={newMessage}
                  onChange={(e) => setNewMessage(e.target.value)}
                  placeholder="e.g. Order 10 meters cotton lining before Thursday"
                  className="w-full min-h-[52px] bg-surface border border-controlBorder rounded-control px-3 text-sm text-textPrimary"
                  required
                />
              </div>

              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="font-semibold text-textPrimary block mb-1">Type</label>
                  <select
                    value={newType}
                    onChange={(e) => setNewType(e.target.value)}
                    className="w-full min-h-[52px] bg-surface border border-controlBorder rounded-control px-2 text-sm text-textPrimary"
                  >
                    <option value="custom">General Task</option>
                    <option value="delivery">Delivery</option>
                    <option value="payment">Payment Followup</option>
                  </select>
                </div>
                <div>
                  <label className="font-semibold text-textPrimary block mb-1">Due Date</label>
                  <input
                    type="date"
                    value={newDate}
                    onChange={(e) => setNewDate(e.target.value)}
                    className="w-full min-h-[52px] bg-surface border border-controlBorder rounded-control px-2 text-sm text-textPrimary"
                    required
                  />
                </div>
              </div>

              <div className="flex justify-end space-x-2 pt-3 border-t border-borderSubtle">
                <button
                  type="button"
                  onClick={() => setShowModal(false)}
                  className="px-4 py-2 rounded-control border border-borderSubtle text-xs"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-5 py-2 rounded-control bg-accent text-onAccent text-xs font-semibold shadow-subtle"
                >
                  Save Reminder
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
