import React from 'react';
import { useLanguage, words } from '../services/preferences';
import {
  LayoutDashboard,
  Mic,
  Scissors,
  Users,
  Wallet,
  TrendingUp,
  Bell,
  Settings,
} from 'lucide-react';

interface NavigationProps {
  currentTab: string;
  onTabChange: (tab: string) => void;
  onQuickVoiceClick: () => void;
  activeOrdersCount?: number;
  pendingRemindersCount?: number;
}

export const Navigation: React.FC<NavigationProps> = ({
  currentTab,
  onTabChange,
  onQuickVoiceClick,
  activeOrdersCount = 0,
  pendingRemindersCount = 0,
}) => {
  const [language] = useLanguage();
  const t = (en: string, hi: string, hinglish: string) => words(language, en, hi, hinglish);
  const tabs = [
    { id: 'dashboard', label: t('Today', 'आज', 'Aaj'), icon: LayoutDashboard },
    { id: 'voice', label: t('Speak', 'बोलिए', 'Boliye'), icon: Mic, highlight: true },
    { id: 'orders', label: t('Orders', 'काम', 'Kaam'), icon: Scissors, badge: activeOrdersCount },
    { id: 'customers', label: t('Customers', 'ग्राहक', 'Grahak'), icon: Users },
    { id: 'finance', label: t('Money', 'हिसाब', 'Hisaab'), icon: Wallet },
    { id: 'analytics', label: t('Earnings', 'कमाई', 'Kamai'), icon: TrendingUp },
    { id: 'reminders', label: t('Reminders', 'याद', 'Yaad'), icon: Bell, badge: pendingRemindersCount },
    { id: 'settings', label: t('Settings', 'पसंद', 'Pasand'), icon: Settings },
  ];

  return (
    <header className="sticky top-0 z-40 bg-surface border-b border-borderSubtle transition-colors">
      <div className="max-w-7xl mx-auto px-3 sm:px-4 lg:px-6">
        <div className="flex items-center justify-between h-16">
          {/* Brand Logo */}
          <div
            role="button" tabIndex={0} aria-label="Asha home"
            onKeyDown={event => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); onTabChange('dashboard'); } }}
            className="flex items-center space-x-2.5 cursor-pointer flex-shrink-0 mr-2"
            onClick={() => onTabChange('dashboard')}
          >
            <div className="w-9 h-9 rounded-control bg-accent flex items-center justify-center text-onAccent font-bold text-lg shadow-subtle flex-shrink-0">
              <span>आ</span>
            </div>
            <div className="flex items-center space-x-1.5">
              <span className="font-bold text-lg text-textPrimary tracking-tight">
                Asha
              </span>
              <span className="text-[10px] font-semibold px-1.5 py-0.5 rounded-chip bg-accent-subtle text-accent whitespace-nowrap">
                Voice AI
              </span>
            </div>
          </div>

          {/* Center Navigation Bar (Desktop) - Clean Single Line Without Scrollbar */}
          <nav
            className="hidden md:flex items-center space-x-0.5 lg:space-x-1 flex-1 justify-center px-1 overflow-visible"
            aria-label="Main Navigation"
          >
            {tabs.map((tab) => {
              const Icon = tab.icon;
              const isActive = currentTab === tab.id;
              return (
                <button
                  key={tab.id}
                  onClick={() => onTabChange(tab.id)}
                  className={`relative flex items-center space-x-1.5 px-2.5 lg:px-3 py-1.5 rounded-control text-xs lg:text-sm font-medium transition-colors whitespace-nowrap ${
                    isActive
                      ? 'bg-accent-subtle text-accent font-semibold'
                      : 'text-textSecondary hover:text-textPrimary hover:bg-surfaceMuted'
                  }`}
                  aria-current={isActive ? 'page' : undefined}
                >
                  <Icon className={`w-3.5 h-3.5 flex-shrink-0 ${isActive ? 'text-accent' : 'text-textSecondary'}`} />
                  <span>{tab.label}</span>
                  {Boolean(tab.badge && tab.badge > 0) && (
                    <span className="ml-1 px-1.5 py-0.2 text-[10px] font-bold rounded-chip bg-accent text-onAccent">
                      {tab.badge}
                    </span>
                  )}
                </button>
              );
            })}
          </nav>

          {/* Quick Voice Launch Button */}
          <div className="flex items-center space-x-2 flex-shrink-0 ml-2">
            <button
              onClick={onQuickVoiceClick}
              className="flex items-center space-x-1.5 bg-accent hover:bg-accent-pressed text-onAccent px-3.5 py-2 rounded-control text-xs sm:text-sm font-semibold shadow-subtle transition-colors active:scale-[0.98] whitespace-nowrap"
              title="Speak or open Asha Voice Assistant"
            >
              <Mic className="w-4 h-4 flex-shrink-0" />
              <span className="hidden sm:inline">{t('Speak', 'बोलिए', 'Boliye')}</span>
            </button>
          </div>
        </div>
      </div>

      {/* Mobile Bottom Tab Bar */}
      <div className="md:hidden fixed bottom-0 left-0 right-0 z-40 bg-surface border-t border-borderSubtle px-2 py-1 shadow-lg">
        <div className="grid grid-cols-5 gap-1 items-center">
          {[
            { id: 'dashboard', label: t('Home', 'घर', 'Ghar'), icon: LayoutDashboard },
            { id: 'orders', label: t('Orders', 'काम', 'Kaam'), icon: Scissors, badge: activeOrdersCount },
            { id: 'voice', label: 'Speak', icon: Mic, isCenter: true },
            { id: 'finance', label: t('Money', 'हिसाब', 'Hisaab'), icon: Wallet },
            { id: 'analytics', label: t('Earnings', 'कमाई', 'Kamai'), icon: TrendingUp },
          ].map((item) => {
            const Icon = item.icon;
            const isActive = currentTab === item.id;
            if (item.isCenter) {
              return (
                <button
                  key={item.id}
                  onClick={() => onTabChange('voice')}
                  className="flex flex-col items-center -mt-5"
                >
                  <div className="w-14 h-14 rounded-full bg-accent text-onAccent flex items-center justify-center shadow-lg active:scale-[0.98] transition-transform">
                    <Mic className="w-6 h-6" />
                  </div>
                  <span className="text-[10px] font-semibold text-accent mt-1">{t('Speak', 'बोलिए', 'Boliye')}</span>
                </button>
              );
            }
            return (
              <button
                key={item.id}
                onClick={() => onTabChange(item.id)}
                className={`flex flex-col items-center py-1 transition-colors ${
                  isActive ? 'text-accent' : 'text-textSecondary'
                }`}
              >
                <div className="relative">
                  <Icon className="w-5 h-5" />
                  {Boolean(item.badge && item.badge > 0) && (
                    <span className="absolute -top-1 -right-2 px-1 text-[10px] font-bold rounded-chip bg-accent text-onAccent">
                      {item.badge}
                    </span>
                  )}
                </div>
                <span className="text-[11px] font-medium mt-0.5">{item.label}</span>
              </button>
            );
          })}
        </div>
      </div>
    </header>
  );
};
