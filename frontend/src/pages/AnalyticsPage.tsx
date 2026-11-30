import React, { useState, useEffect } from 'react';
import {
  TrendingUp,
  AlertTriangle,
  Clock,
  Sparkles,
  Calculator,
  Sliders,
  Users,
  CheckCircle2,
  Calendar,
  IndianRupee,
  ShieldAlert,
  ArrowRight,
  MessageCircle,
} from 'lucide-react';
import { api } from '../services/api';
import { useLanguage, words } from '../services/preferences';
import {
  CategoryProfitability,
  UnderpricingAlert,
  CapacityCheckResponse,
  PricingRecommendationResponse,
  WhatIfResponse,
  RetentionMetrics,
} from '../types';

export const AnalyticsPage: React.FC = () => {
  const [language] = useLanguage();
  const t = (en: string, hi: string, hinglish: string) => words(language, en, hi, hinglish);
  const [profitability, setProfitability] = useState<CategoryProfitability[]>([]);
  const [underpricingAlerts, setUnderpricingAlerts] = useState<UnderpricingAlert[]>([]);
  const [retention, setRetention] = useState<RetentionMetrics | null>(null);
  const [loading, setLoading] = useState(true);

  // Capacity Checker State
  const [capacityGarment, setCapacityGarment] = useState('Suit');
  const [capacityQuantity, setCapacityQuantity] = useState(5);
  const [capacityResult, setCapacityResult] = useState<CapacityCheckResponse | null>(null);
  const [loadingCapacity, setLoadingCapacity] = useState(false);

  // Pricing Recommendation State (Prompt example: ₹150 mat + 4 hrs * ₹200 desired = ₹950)
  const [priceGarment, setPriceGarment] = useState('Suit');
  const [priceMaterial, setPriceMaterial] = useState(150);
  const [priceHours, setPriceHours] = useState(4.0);
  const [priceDesiredRate, setPriceDesiredRate] = useState(200);
  const [pricingResult, setPricingResult] = useState<PricingRecommendationResponse | null>(null);

  // What-If Simulation State (Prompt example: ₹500 -> ₹600)
  const [whatIfCurrent, setWhatIfCurrent] = useState(500);
  const [whatIfNew, setWhatIfNew] = useState(600);
  const [whatIfGarment, setWhatIfGarment] = useState('Suit');
  const [whatIfResult, setWhatIfResult] = useState<WhatIfResponse | null>(null);

  useEffect(() => {
    loadAnalytics();
    handleCheckCapacity();
    handleCalculatePrice();
    handleRunWhatIf();
  }, []);

  const loadAnalytics = async () => {
    try {
      setLoading(true);
      const [profData, alertsData, retData] = await Promise.all([
        api.getProfitability(),
        api.getUnderpricingAlerts(),
        api.getRetentionMetrics(),
      ]);
      setProfitability(profData);
      setUnderpricingAlerts(alertsData);
      setRetention(retData);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const handleCheckCapacity = async () => {
    try {
      setLoadingCapacity(true);
      const res = await api.checkCapacity(undefined, capacityGarment, capacityQuantity);
      setCapacityResult(res);
    } catch (err) {
      console.error(err);
    } finally {
      setLoadingCapacity(false);
    }
  };

  const handleCalculatePrice = async () => {
    try {
      const res = await api.getPricingRecommendation(
        priceGarment,
        priceMaterial,
        priceHours,
        priceDesiredRate
      );
      setPricingResult(res);
    } catch (err) {
      console.error(err);
    }
  };

  const handleRunWhatIf = async () => {
    try {
      const res = await api.runWhatIf(whatIfGarment, whatIfCurrent, whatIfNew);
      setWhatIfResult(res);
    } catch (err) {
      console.error(err);
    }
  };

  if (loading) {
    return <div className="text-center py-12 text-sm text-textSecondary">Loading business intelligence models...</div>;
  }

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-8 pb-24">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold text-textPrimary tracking-tight">
          {t('Earn better', 'कमाई बढ़ाइए', 'Kamai badhayein')}
        </h1>
        <p className="text-sm text-textSecondary">
          Deterministic profit yields, capacity scheduling, dynamic pricing formulas, and retention insights
        </p>
      </div>

      {/* 1. Category Profitability & Yield Analysis (Earnings per Working Hour) */}
      <div className="bg-surface rounded-card p-6 border border-borderSubtle shadow-subtle space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <div>
            <h2 className="text-lg font-bold text-textPrimary flex items-center space-x-2">
              <TrendingUp className="w-5 h-5 text-accent" />
              <span>Category Profitability &amp; Yield (₹ / Working Hour)</span>
            </h2>
            <p className="text-xs text-textSecondary">
              Calculated as: (Agreed Order Revenue − Material Expenses) ÷ Recorded Labour Hours.
            </p>
          </div>
          <span className="text-xs font-semibold px-3 py-1 bg-accent-subtle text-accent rounded-chip w-fit">
            Target Rate: ₹200.00 / hour
          </span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr className="border-b border-borderSubtle text-textSecondary uppercase tracking-wider text-[11px]">
                <th className="py-3 px-3">Garment Category</th>
                <th className="py-3 px-3">Orders</th>
                <th className="py-3 px-3">Total Revenue</th>
                <th className="py-3 px-3">Material Costs</th>
                <th className="py-3 px-3">Earnings After Costs</th>
                <th className="py-3 px-3">Labour Hours</th>
                <th className="py-3 px-3 font-bold text-accent">Yield (₹ / Hour)</th>
                <th className="py-3 px-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-borderSubtle/60 text-textPrimary">
              {profitability.map((item) => (
                <tr key={item.category} className="hover:bg-surfaceMuted/40 transition-colors">
                  <td className="py-3 px-3 font-bold text-sm">{item.category}</td>
                  <td className="py-3 px-3">{item.total_orders}</td>
                  <td className="py-3 px-3">₹{item.total_revenue_rupees}</td>
                  <td className="py-3 px-3 text-error">₹{item.total_material_expense_rupees}</td>
                  <td className="py-3 px-3 font-semibold text-success">
                    ₹{item.earnings_after_material_costs_rupees}
                  </td>
                  <td className="py-3 px-3">{item.total_labour_hours} hrs</td>
                  <td className="py-3 px-3 font-bold text-accent text-sm">
                    ₹{item.earnings_per_hour_rupees} / hr
                  </td>
                  <td className="py-3 px-3">
                    {item.is_underpriced ? (
                      <span className="inline-flex items-center space-x-1 px-2.5 py-0.5 rounded-chip bg-error-subtle text-error text-[11px] font-semibold">
                        <AlertTriangle className="w-3 h-3" />
                        <span>Underpriced</span>
                      </span>
                    ) : (
                      <span className="inline-flex items-center space-x-1 px-2.5 py-0.5 rounded-chip bg-success-subtle text-success text-[11px] font-semibold">
                        <CheckCircle2 className="w-3 h-3" />
                        <span>Healthy</span>
                      </span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* 2. Underpricing Detection Alerts */}
      {underpricingAlerts.length > 0 && (
        <div className="bg-error-subtle/40 rounded-card p-5 border border-error/30 shadow-subtle space-y-3">
          <h2 className="text-sm font-bold text-error uppercase tracking-wider flex items-center space-x-2">
            <AlertTriangle className="w-4 h-4" />
            <span>Underpricing Alerts Detected</span>
          </h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {underpricingAlerts.map((alert) => (
              <div key={alert.garment_type} className="bg-surface p-4 rounded-control border border-error/20 text-xs">
                <div className="flex items-center justify-between mb-1">
                  <span className="font-bold text-textPrimary text-sm">{alert.garment_type}</span>
                  <span className="font-bold text-error">Shortfall: -₹{alert.shortfall_per_hour_rupees}/hr</span>
                </div>
                <p className="text-textSecondary leading-relaxed mt-1">{alert.explanation}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* 3. Workload & Capacity Planning (Voice Prompt: 5 suits by Saturday?) */}
      <div className="bg-surface rounded-card p-6 border border-borderSubtle shadow-subtle space-y-4">
        <div>
          <h2 className="text-lg font-bold text-textPrimary flex items-center space-x-2">
            <Clock className="w-5 h-5 text-accent" />
            <span>Workload &amp; Capacity Planning Simulator</span>
          </h2>
          <p className="text-xs text-textSecondary">
            Simulates whether new orders can be fulfilled without overbooking existing customer deadlines.
          </p>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 bg-background p-4 rounded-control border border-borderSubtle">
          <div>
            <label className="text-xs font-semibold text-textPrimary block mb-1">Garment Type</label>
            <select
              value={capacityGarment}
              onChange={(e) => setCapacityGarment(e.target.value)}
              className="w-full min-h-[52px] bg-surface border border-controlBorder rounded-control px-3 text-sm text-textPrimary"
            >
              <option value="Suit">Suit (Avg ~3.5h)</option>
              <option value="Blouse">Blouse (Avg ~3.0h)</option>
              <option value="Lehenga">Lehenga (Avg ~9.0h)</option>
              <option value="Kurti">Kurti (Avg ~2.0h)</option>
            </select>
          </div>

          <div>
            <label className="text-xs font-semibold text-textPrimary block mb-1">Quantity</label>
            <input
              type="number"
              min="1"
              max="20"
              value={capacityQuantity}
              onChange={(e) => setCapacityQuantity(parseInt(e.target.value) || 1)}
              className="w-full min-h-[52px] bg-surface border border-controlBorder rounded-control px-3 text-sm text-textPrimary font-bold"
            />
          </div>

          <div className="flex items-end">
            <button
              onClick={handleCheckCapacity}
              disabled={loadingCapacity}
              className="w-full min-h-[52px] bg-accent hover:bg-accent-pressed text-onAccent font-semibold rounded-control shadow-subtle transition-colors active:scale-[0.98] text-xs"
            >
              {loadingCapacity ? 'Checking...' : 'Check Capacity (Can I Deliver?)'}
            </button>
          </div>
        </div>

        {/* Capacity Simulation Result Card */}
        {capacityResult && (
          <div
            className={`p-4 rounded-control border text-xs leading-relaxed ${
              capacityResult.can_fulfill
                ? 'bg-success-subtle/50 border-success/30 text-textPrimary'
                : 'bg-warning-subtle/50 border-warning/40 text-textPrimary'
            }`}
          >
            <div className="flex items-center space-x-2 font-bold text-sm mb-2">
              {capacityResult.sufficient_data === false ? (
                <><AlertTriangle className="w-5 h-5 text-warning" /><span className="text-warning">Please add the missing work hours before estimating</span></>
              ) : capacityResult.can_fulfill ? (
                <>
                  <CheckCircle2 className="w-5 h-5 text-success" />
                  <span className="text-success">Looks possible based on recorded hours — an estimate</span>
                </>
              ) : (
                <>
                  <AlertTriangle className="w-5 h-5 text-warning" />
                  <span className="text-warning">Overbooking Risk: Insufficient Capacity</span>
                </>
              )}
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 bg-surface p-3 rounded border border-borderSubtle my-2 text-center">
              <div>
                <span className="text-textSecondary text-[10px] block">Available Hours</span>
                <span className="font-bold text-textPrimary text-sm">{capacityResult.sufficient_data === false ? '—' : `${capacityResult.available_hours_until_target}h`}</span>
              </div>
              <div>
                <span className="text-textSecondary text-[10px] block">Committed Backlog</span>
                <span className="font-bold text-textPrimary text-sm">{capacityResult.sufficient_data === false ? '—' : `${capacityResult.committed_pending_hours}h`}</span>
              </div>
              <div>
                <span className="text-textSecondary text-[10px] block">New Order Load</span>
                <span className="font-bold text-accent text-sm">{capacityResult.sufficient_data === false ? '—' : `${capacityResult.new_order_estimated_hours}h`}</span>
              </div>
              <div>
                <span className="text-textSecondary text-[10px] block">Net Hours Balance</span>
                <span
                  className={`font-bold text-sm ${
                    capacityResult.remaining_hours_surplus_or_deficit >= 0 ? 'text-success' : 'text-error'
                  }`}
                >
                  {capacityResult.sufficient_data === false ? '—' : `${capacityResult.remaining_hours_surplus_or_deficit > 0 ? '+' : ''}${capacityResult.remaining_hours_surplus_or_deficit}h`}
                </span>
              </div>
            </div>

            <p className="mt-2 text-textSecondary">{capacityResult.explanation} {capacityResult.assumptions?.join(' ')}</p>
          </div>
        )}
      </div>

      {/* 4. Intelligent Pricing Calculator (Implementing ₹950 formula) */}
      <div className="bg-surface rounded-card p-6 border border-borderSubtle shadow-subtle space-y-4">
        <div>
          <h2 className="text-lg font-bold text-textPrimary flex items-center space-x-2">
            <Calculator className="w-5 h-5 text-accent" />
            <span>Intelligent Dynamic Pricing Calculator</span>
          </h2>
          <p className="text-xs text-textSecondary">
            Formula: Material Expense + (Labour Hours × Desired Hourly Rate) + Overheads.
          </p>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-4 gap-3 bg-background p-4 rounded-control border border-borderSubtle text-xs">
          <div>
            <label className="font-semibold text-textPrimary block mb-1">Garment</label>
            <input
              type="text"
              value={priceGarment}
              onChange={(e) => setPriceGarment(e.target.value)}
              className="w-full min-h-[52px] bg-surface border border-controlBorder rounded-control px-3 font-semibold"
            />
          </div>

          <div>
            <label className="font-semibold text-textPrimary block mb-1">Material Expense (₹)</label>
            <input
              type="number"
              value={priceMaterial}
              onChange={(e) => setPriceMaterial(parseFloat(e.target.value) || 0)}
              className="w-full min-h-[52px] bg-surface border border-controlBorder rounded-control px-3 font-bold text-error"
            />
          </div>

          <div>
            <label className="font-semibold text-textPrimary block mb-1">Labour Required (Hrs)</label>
            <input
              type="number"
              step="0.5"
              value={priceHours}
              onChange={(e) => setPriceHours(parseFloat(e.target.value) || 0)}
              className="w-full min-h-[52px] bg-surface border border-controlBorder rounded-control px-3 font-bold"
            />
          </div>

          <div>
            <label className="font-semibold text-textPrimary block mb-1">Desired Rate (₹ / Hr)</label>
            <input
              type="number"
              value={priceDesiredRate}
              onChange={(e) => setPriceDesiredRate(parseFloat(e.target.value) || 0)}
              className="w-full min-h-[52px] bg-surface border border-controlBorder rounded-control px-3 font-bold text-accent"
            />
          </div>
        </div>

        <div className="flex justify-end">
          <button
            onClick={handleCalculatePrice}
            className="px-6 py-2.5 rounded-control bg-accent hover:bg-accent-pressed text-onAccent font-semibold text-xs shadow-subtle"
          >
            Compute Price Recommendation
          </button>
        </div>

        {/* Pricing Output */}
        {pricingResult && (
          <div className="bg-accent-subtle/50 p-4 rounded-control border border-accent/30 text-xs">
            <div className="flex items-baseline justify-between mb-2">
              <span className="text-textSecondary font-semibold">Recommended Fair Quote:</span>
              <span className="text-2xl font-bold text-accent">₹{pricingResult.recommended_price_rupees}</span>
            </div>
            <p className="text-textSecondary leading-relaxed">{pricingResult.formula_explanation}</p>
          </div>
        )}
      </div>

      {/* 5. What-If Simulation (Prompt example: ₹500 -> ₹600) */}
      <div className="bg-surface rounded-card p-6 border border-borderSubtle shadow-subtle space-y-4">
        <div>
          <h2 className="text-lg font-bold text-textPrimary flex items-center space-x-2">
            <Sliders className="w-5 h-5 text-accent" />
            <span>What-If Pricing &amp; Revenue Simulation</span>
          </h2>
          <p className="text-xs text-textSecondary">
            Simulates projected business revenue changes with price elasticity estimation.
          </p>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 bg-background p-4 rounded-control border border-borderSubtle text-xs">
          <div>
            <label className="font-semibold text-textPrimary block mb-1">Current Price (₹)</label>
            <input
              type="number"
              value={whatIfCurrent}
              onChange={(e) => setWhatIfCurrent(parseFloat(e.target.value) || 0)}
              className="w-full min-h-[52px] bg-surface border border-controlBorder rounded-control px-3 text-sm font-semibold"
            />
          </div>

          <div>
            <label className="font-semibold text-textPrimary block mb-1">Proposed New Price (₹)</label>
            <input
              type="number"
              value={whatIfNew}
              onChange={(e) => setWhatIfNew(parseFloat(e.target.value) || 0)}
              className="w-full min-h-[52px] bg-surface border border-controlBorder rounded-control px-3 text-sm font-bold text-accent"
            />
          </div>

          <div className="flex items-end">
            <button
              onClick={handleRunWhatIf}
              className="w-full min-h-[52px] bg-accent hover:bg-accent-pressed text-onAccent font-semibold rounded-control shadow-subtle text-xs"
            >
              Simulate Gain
            </button>
          </div>
        </div>

        {whatIfResult && (
          <div className="p-4 rounded-control bg-surface border border-borderSubtle text-xs space-y-3">
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 bg-surfaceMuted p-3 rounded">
              <div>
                <span className="text-textSecondary text-[10px] block">Price Hike</span>
                <span className="font-bold text-textPrimary text-sm">+{whatIfResult.price_change_pct}%</span>
              </div>
              <div>
                <span className="text-textSecondary text-[10px] block">Est. Monthly Gain</span>
                <span className="font-bold text-success text-sm">+₹{whatIfResult.projected_monthly_revenue_change_rupees}</span>
              </div>
              <div>
                <span className="text-textSecondary text-[10px] block">Quarterly Extra Cash</span>
                <span className="font-bold text-accent text-sm">+₹{whatIfResult.projected_quarterly_gain_rupees}</span>
              </div>
              <div>
                <span className="text-textSecondary text-[10px] block">Elasticity Sensitivity</span>
                <span className="font-semibold text-textSecondary text-sm">-{whatIfResult.conservative_volume_drop_pct}% vol</span>
              </div>
            </div>

            <p className="text-textSecondary leading-relaxed">{whatIfResult.explanation}</p>
            <div className="bg-background p-2.5 rounded border border-borderSubtle text-[11px] text-textSecondary italic">
              {whatIfResult.difference_between_revenue_and_profit_note}
            </div>
          </div>
        )}
      </div>

      {/* 6. Customer Retention & Inactive Customer Follow-ups */}
      {retention && (
        <div className="bg-surface rounded-card p-6 border border-borderSubtle shadow-subtle space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-lg font-bold text-textPrimary flex items-center space-x-2">
                <Users className="w-5 h-5 text-accent" />
                <span>Customer Retention &amp; Inactive Re-engagement</span>
              </h2>
              <p className="text-xs text-textSecondary">
                Identifying customers who have not visited in over 45 days for targeted reconnection.
              </p>
            </div>
            <div className="text-right">
              <span className="text-xs font-semibold text-accent block">Repeat Client Rate</span>
              <span className="text-lg font-bold text-textPrimary">{retention.repeat_rate_pct}%</span>
            </div>
          </div>

          <div className="space-y-2.5">
            {retention.inactive_customers_list.map((c) => (
              <div
                key={c.customer_id}
                className="flex flex-col sm:flex-row sm:items-center justify-between p-3.5 rounded-control bg-background border border-borderSubtle text-xs gap-3"
              >
                <div>
                  <div className="flex items-center space-x-2">
                    <span className="font-bold text-textPrimary text-sm">{c.name}</span>
                    <span className="px-2 py-0.5 rounded-chip bg-warning-subtle text-warning text-[10px] font-semibold">
                      Inactive for {c.days_since_last_order} days
                    </span>
                  </div>
                  <span className="text-textSecondary text-[11px] block mt-0.5">
                    Last Order: {c.last_order_date} • Lifetime Spent: ₹{c.total_spent_rupees} ({c.total_orders} orders)
                  </span>
                </div>

                <a
                  href={`https://wa.me/${c.phone?.replace(/[^0-9]/g, '')}?text=${encodeURIComponent(
                    `Namaste ${c.name} ji! Asha Tailors se. Kaafi samay se aapka aana nahi hua. Naye festive designs aaye hain, aapki suvidha se zaroor padhariye!`
                  )}`}
                  target="_blank"
                  rel="noreferrer"
                  className="flex items-center space-x-1.5 px-3 py-1.5 bg-success text-onAccent rounded-control font-semibold hover:bg-success/90 transition-colors w-fit"
                >
                  <MessageCircle className="w-3.5 h-3.5" />
                  <span>Send Reconnect WhatsApp</span>
                </a>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
