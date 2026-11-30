import React, { useEffect, useState, useRef } from 'react';
import {
  Calendar,
  Clock,
  AlertCircle,
  IndianRupee,
  TrendingUp,
  Volume2,
  VolumeX,
  CheckCircle,
  Scissors,
  ArrowRight,
  Sparkles,
  Mic,
  ShieldAlert,
  CreditCard,
  DollarSign,
  UserCheck,
} from 'lucide-react';
import { api } from '../services/api';
import { speechService } from '../services/speech';
import { DashboardStats } from '../types';
import { useLanguage, words } from '../services/preferences';

interface HomePageProps {
  onNavigate: (tab: string) => void;
  onOpenVoice: () => void;
}

export const HomePage: React.FC<HomePageProps> = ({ onNavigate, onOpenVoice }) => {
  const [language] = useLanguage();
  const t = (en: string, hi: string, hinglish: string) => words(language, en, hi, hinglish);
  useEffect(() => () => speechService.stopSpeaking(), []);
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [isPlayingBriefing, setIsPlayingBriefing] = useState(false);

  useEffect(() => {
    loadDashboard();
  }, []);

  const loadDashboard = async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await api.getDashboard();
      setStats(data);
    } catch (err: any) {
      setError(err.message || 'Failed to load dashboard metrics');
    } finally {
      setLoading(false);
    }
  };

  const briefingGeneration = useRef(0);
  useEffect(() => () => { briefingGeneration.current++; }, []);

  const handlePlayBriefing = async () => {
    if (!stats?.daily_briefing?.speech_text) return;
    if (isPlayingBriefing) {
      briefingGeneration.current++;
      speechService.stopSpeaking();
      setIsPlayingBriefing(false);
      return;
    }
    setIsPlayingBriefing(true);
    const generation = ++briefingGeneration.current;
    try {
      const briefing = await api.getSpokenBriefing(language);
      if (generation !== briefingGeneration.current) return;
      speechService.speak(briefing.speech_text, 1.0, () => setIsPlayingBriefing(false), language);
    } catch {
      setIsPlayingBriefing(false);
      setError(t('Could not load your briefing. Please try again.', 'हिसाब सुनाने में परेशानी हुई। फिर कोशिश कीजिए।', 'Hisaab sunane mein pareshani hui. Phir koshish karein.'));
    }
  };

  if (loading) {
    return (
      <div className="max-w-7xl mx-auto px-4 py-12 text-center text-textSecondary">
        <div className="w-8 h-8 border-2 border-accent border-t-transparent rounded-full animate-spin mx-auto mb-3" />
        <p className="text-sm font-medium">{t('Loading your work…', 'आपका काम देख रही हूँ…', 'Aapka kaam dekh rahi hoon…')}</p>
      </div>
    );
  }

  if (error || !stats) {
    return (
      <div className="max-w-7xl mx-auto px-4 py-8">
        <div className="bg-error-subtle text-error p-4 rounded-card border border-error/20 flex items-center justify-between">
          <span>{error || 'Unable to load dashboard.'}</span>
          <button
            onClick={loadDashboard}
            className="px-4 py-2 bg-error text-onAccent rounded-control text-xs font-semibold"
          >
            Retry
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-8 pb-24">
      {/* Editorial Hero Welcome Section per theme contract */}
      <div className="bg-surface rounded-card p-6 border border-borderSubtle shadow-subtle flex flex-col md:flex-row md:items-center justify-between gap-6">
        <div>
          <h1 className="font-serif text-3xl sm:text-4xl text-textPrimary font-normal tracking-tight">
            {stats.daily_briefing.greeting}
          </h1>
          <p className="text-sm text-textSecondary mt-1">
            {stats.daily_briefing.date_str} • {stats.business_name || 'Asha'}
          </p>
        </div>

        {/* Quick Voice Assistant Banner Button */}
        <button
          onClick={onOpenVoice}
          className="flex items-center space-x-3 bg-accent hover:bg-accent-pressed text-onAccent px-6 py-3.5 rounded-control shadow-subtle transition-colors active:scale-[0.98] flex-shrink-0"
        >
          <div className="w-8 h-8 rounded-full bg-onAccent/20 flex items-center justify-center">
            <Mic className="w-5 h-5 text-onAccent" />
          </div>
          <div className="text-left">
            <span className="text-xs uppercase tracking-wider block font-semibold opacity-90">Voice Command</span>
            <span className="text-sm font-bold">Boliye (Tap to Speak)</span>
          </div>
        </button>
      </div>

      {/* Daily Business Briefing Card with Spoken Voice Playback */}
      <div className="bg-accent-subtle rounded-card p-5 border border-accent/20 shadow-subtle">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-4">
          <div className="flex items-center space-x-2 text-accent font-semibold text-sm">
            <Sparkles className="w-4 h-4 flex-shrink-0" />
            <span>{t('Listen to today’s work', 'आज का काम सुनिए', 'Aaj ka kaam suniye')}</span>
          </div>
          <button
            onClick={handlePlayBriefing}
            className="flex items-center space-x-2 px-3.5 py-1.5 rounded-chip bg-accent text-onAccent text-xs font-semibold shadow-subtle hover:bg-accent-pressed transition-colors w-fit"
          >
            {isPlayingBriefing ? (
              <>
                <VolumeX className="w-3.5 h-3.5" />
                <span>Stop Listening</span>
              </>
            ) : (
              <>
                <Volume2 className="w-3.5 h-3.5 animate-pulse" />
                <span>Listen Spoken Briefing</span>
              </>
            )}
          </button>
        </div>

        {/* Structured 4-Metric Briefing Pills */}
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-3">
          <div className="bg-surface/80 rounded-control p-3 border border-accent/15">
            <span className="text-[11px] font-semibold text-textSecondary uppercase tracking-wider block">
              Aaj Deliveries
            </span>
            <span className="text-base font-bold text-textPrimary">
              {stats.daily_briefing.urgent_deliveries_count} orders
            </span>
          </div>
          <div className="bg-surface/80 rounded-control p-3 border border-accent/15">
            <span className="text-[11px] font-semibold text-textSecondary uppercase tracking-wider block">
              Overdue Orders
            </span>
            <span
              className={`text-base font-bold ${
                stats.daily_briefing.overdue_deliveries_count > 0 ? 'text-error' : 'text-textPrimary'
              }`}
            >
              {stats.daily_briefing.overdue_deliveries_count} orders
            </span>
          </div>
          <div className="bg-surface/80 rounded-control p-3 border border-accent/15">
            <span className="text-[11px] font-semibold text-textSecondary uppercase tracking-wider block">
              Kul Baaki
            </span>
            <span className="text-base font-bold text-accent">
              ₹{Math.round(stats.daily_briefing.pending_payments_total_rupees).toLocaleString('en-IN')}
            </span>
          </div>
          <div className="bg-surface/80 rounded-control p-3 border border-accent/15">
            <span className="text-[11px] font-semibold text-textSecondary uppercase tracking-wider block">
              Top Category
            </span>
            <span className="text-base font-bold text-success truncate block">
              {stats.daily_briefing.top_profitable_category}
            </span>
          </div>
        </div>

        <p className="text-xs text-textSecondary mt-2">
          Aapka business track par hai. Naya order ya kharcha bolkar save karein.
        </p>
      </div>

      {/* Primary KPI Metrics Grid */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {/* Today's Deliveries */}
        <div
          onClick={() => onNavigate('orders')}
          className="bg-surface rounded-card p-5 border border-borderSubtle shadow-subtle hover:border-accent/40 cursor-pointer transition-colors"
        >
          <div className="flex items-center justify-between text-textSecondary text-xs font-medium mb-2">
            <span>{t('Deliveries today', 'आज की डिलीवरी', 'Aaj ki delivery')}</span>
            <Calendar className="w-4 h-4 text-accent" />
          </div>
          <div className="text-2xl font-bold text-textPrimary">{stats.today_deliveries_count}</div>
          <div className="text-xs text-textSecondary mt-1">
            {stats.active_orders_count} total active orders
          </div>
        </div>

        {/* Overdue Orders */}
        <div
          onClick={() => onNavigate('orders')}
          className={`bg-surface rounded-card p-5 border shadow-subtle cursor-pointer transition-colors ${
            stats.overdue_orders_count > 0
              ? 'border-error/40 bg-error-subtle/30'
              : 'border-borderSubtle'
          }`}
        >
          <div className="flex items-center justify-between text-textSecondary text-xs font-medium mb-2">
            <span>{t('Late work', 'देर वाले काम', 'Der wale kaam')}</span>
            <AlertCircle className={`w-4 h-4 ${stats.overdue_orders_count > 0 ? 'text-error' : 'text-textDisabled'}`} />
          </div>
          <div className={`text-2xl font-bold ${stats.overdue_orders_count > 0 ? 'text-error' : 'text-textPrimary'}`}>
            {stats.overdue_orders_count}
          </div>
          <div className="text-xs text-textSecondary mt-1">Requiring immediate attention</div>
        </div>

        {/* Pending Payments */}
        <div
          onClick={() => onNavigate('finance')}
          className="bg-surface rounded-card p-5 border border-borderSubtle shadow-subtle hover:border-accent/40 cursor-pointer transition-colors"
        >
          <div className="flex items-center justify-between text-textSecondary text-xs font-medium mb-2">
            <span>{t('Money to collect', 'लेने वाले पैसे', 'Lene wale paise')}</span>
            <IndianRupee className="w-4 h-4 text-warning" />
          </div>
          <div className="text-2xl font-bold text-textPrimary">
            ₹{stats.pending_payments_rupees.toLocaleString('en-IN')}
          </div>
          <div className="text-xs text-textSecondary mt-1">Outstanding in market</div>
        </div>

        {/* Monthly Earnings After Costs */}
        <div
          onClick={() => onNavigate('finance')}
          className="bg-surface rounded-card p-5 border border-borderSubtle shadow-subtle hover:border-accent/40 cursor-pointer transition-colors"
        >
          <div className="flex items-center justify-between text-textSecondary text-xs font-medium mb-2">
            <span>{t('Left after recorded costs', 'दर्ज खर्च के बाद बचत', 'Darj kharch ke baad bachat')}</span>
            <TrendingUp className="w-4 h-4 text-success" />
          </div>
          <div className="text-2xl font-bold text-success">
            ₹{stats.monthly_earnings_after_recorded_costs_rupees.toLocaleString('en-IN')}
          </div>
          <div className="text-xs text-textSecondary mt-1">
            ₹{stats.monthly_earnings_per_hour_rupees}/hr ({stats.monthly_labour_hours}h logged)
          </div>
        </div>
      </div>

      {/* Secondary Detailed Financial Metrics Banner */}
      <div className="bg-surface rounded-card p-5 border border-borderSubtle shadow-subtle">
        <h2 className="text-sm font-semibold text-textPrimary uppercase tracking-wider mb-4 flex items-center justify-between">
          <span>Monthly Cash &amp; Expense Realization</span>
          <button
            onClick={() => onNavigate('finance')}
            className="text-xs font-semibold text-accent hover:underline flex items-center space-x-1 lowercase"
          >
            <span>view ledger</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </button>
        </h2>

        <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 text-xs">
          <div className="p-3 bg-surfaceMuted rounded-control">
            <span className="text-textSecondary block">Agreed Booked Value</span>
            <span className="text-base font-bold text-textPrimary mt-0.5 block">
              ₹{stats.monthly_agreed_revenue_rupees.toLocaleString('en-IN')}
            </span>
          </div>

          <div className="p-3 bg-surfaceMuted rounded-control">
            <span className="text-textSecondary block">Actual Cash Received</span>
            <span className="text-base font-bold text-success mt-0.5 block">
              ₹{stats.monthly_cash_received_rupees.toLocaleString('en-IN')}
            </span>
          </div>

          <div className="p-3 bg-surfaceMuted rounded-control">
            <span className="text-textSecondary block">Recorded Material Costs</span>
            <span className="text-base font-bold text-error mt-0.5 block">
              ₹{stats.monthly_material_expenses_rupees.toLocaleString('en-IN')}
            </span>
          </div>

          <div className="p-3 bg-surfaceMuted rounded-control">
            <span className="text-textSecondary block">General Overheads</span>
            <span className="text-base font-bold text-textPrimary mt-0.5 block">
              ₹{stats.monthly_other_expenses_rupees.toLocaleString('en-IN')}
            </span>
          </div>
        </div>
      </div>

      {/* Two Column Section: Priority Tasks & Recent Activity */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Priority Tasks Checklist */}
        <div className="bg-surface rounded-card p-5 border border-borderSubtle shadow-subtle">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-base font-semibold text-textPrimary">{t('Do these first', 'पहले ये काम कीजिए', 'Pehle yeh kaam karein')}</h2>
            <button
              onClick={() => onNavigate('reminders')}
              className="text-xs font-medium text-accent hover:underline"
            >
              All Reminders
            </button>
          </div>

          <div className="space-y-3">
            {stats.priority_tasks && stats.priority_tasks.length > 0 ? (
              stats.priority_tasks.map((task) => (
                <div
                  key={task.id}
                  className="flex items-center justify-between p-3 rounded-control bg-background border border-borderSubtle hover:border-accent/30 transition-colors text-xs"
                >
                  <div className="flex items-center space-x-3">
                    <div className="w-6 h-6 rounded-full bg-accent-subtle text-accent flex items-center justify-center font-bold">
                      <Scissors className="w-3.5 h-3.5" />
                    </div>
                    <div>
                      <span className="font-semibold text-textPrimary block">{task.title}</span>
                      <span className="text-textSecondary text-[11px]">Due: {task.due_date}</span>
                    </div>
                  </div>
                  <div className="text-right">
                    {task.dues > 0 && (
                      <span className="text-xs font-bold text-warning block">₹{task.dues} due</span>
                    )}
                    <span className="text-[10px] text-textSecondary uppercase font-medium">{task.status}</span>
                  </div>
                </div>
              ))
            ) : (
              <p className="text-xs text-textSecondary">No priority tasks right now. You are up to date!</p>
            )}
          </div>
        </div>

        {/* Growth Recommendations & Insights */}
        <div className="bg-surface rounded-card p-5 border border-borderSubtle shadow-subtle">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-base font-semibold text-textPrimary">{t('Ideas to earn better', 'कमाई बढ़ाने के सुझाव', 'Kamai badhane ke sujhaav')}</h2>
            <button
              onClick={() => onNavigate('analytics')}
              className="text-xs font-medium text-accent hover:underline"
            >
              View BI Deep-Dive
            </button>
          </div>

          <div className="space-y-3">
            {stats.growth_recommendations && stats.growth_recommendations.length > 0 ? (
              stats.growth_recommendations.map((rec, idx) => (
                <div
                  key={idx}
                  className="p-3.5 rounded-control bg-accent-subtle/40 border border-accent/20 text-xs"
                >
                  <div className="flex items-center justify-between mb-1">
                    <span className="font-semibold text-textPrimary text-sm">{rec.title}</span>
                    <span className="text-xs font-bold text-accent px-2 py-0.5 rounded-chip bg-accent-subtle">
                      {rec.impact}
                    </span>
                  </div>
                  <p className="text-textSecondary leading-relaxed mt-1">{rec.description}</p>
                </div>
              ))
            ) : (
              <p className="text-xs text-textSecondary">Analyzing order patterns to generate growth tips...</p>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
