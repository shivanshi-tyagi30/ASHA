import React, { useState, useEffect } from 'react';
import { Navigation } from './components/Navigation';
import { HomePage } from './pages/HomePage';
import { VoiceAssistantPage } from './pages/VoiceAssistantPage';
import { OrdersPage } from './pages/OrdersPage';
import { CustomersPage } from './pages/CustomersPage';
import { FinancePage } from './pages/FinancePage';
import { AnalyticsPage } from './pages/AnalyticsPage';
import { RemindersPage } from './pages/RemindersPage';
import { SettingsPage } from './pages/SettingsPage';
import { api } from './services/api';
import { hasLanguagePreference, setLanguage, setSpeechRate, Language } from './services/preferences';

const validTabs = ['dashboard', 'voice', 'orders', 'customers', 'finance', 'analytics', 'reminders', 'settings'];
const readTab = () => {
  const tab = window.location.hash.slice(1);
  return validTabs.includes(tab) ? tab : 'dashboard';
};

export const App: React.FC = () => {
  const [voiceLaunch, setVoiceLaunch] = useState(0);
  const [currentTab, setCurrentTab] = useState<string>(readTab);
  const [activeOrdersCount, setActiveOrdersCount] = useState(0);
  const [pendingRemindersCount, setPendingRemindersCount] = useState(0);

  useEffect(() => {
    // Quick polling or initial fetch for navigation badges
    const fetchBadges = async () => {
      try {
        const [stats, reminders] = await Promise.all([api.getDashboard(), api.getReminders()]);
        setActiveOrdersCount(stats.active_orders_count);
        setPendingRemindersCount(reminders.filter(reminder => reminder.status === 'pending' && new Date(reminder.due_date + (/Z$|[+-]\d\d:\d\d$/.test(reminder.due_date) ? '' : '+05:30')).getTime() <= Date.now()).length);
      } catch (e) {
        // quiet error
      }
    };
    fetchBadges();
    window.addEventListener('asha-records-changed', fetchBadges);
    const timer = window.setInterval(fetchBadges, 60000);
    return () => { window.clearInterval(timer); window.removeEventListener('asha-records-changed', fetchBadges); };
  }, [currentTab]);

  useEffect(() => {
    let active = true;
    void api.getProfile().then(profile => {
      if (!active) return;
      if (!hasLanguagePreference() && ['Hindi', 'English', 'Hinglish'].includes(profile.preferred_language)) setLanguage(profile.preferred_language as Language);
      setSpeechRate(profile.voice_playback_speed);
    }).catch(() => {});
    return () => { active = false; };
  }, []);

  useEffect(() => {
    if (currentTab !== 'voice') window.scrollTo({ top: 0, behavior: 'instant' });
  }, [currentTab]);

  const navigate = (tab: string) => {
    if (tab !== 'voice') setVoiceLaunch(0);
    if (tab === 'voice' && currentTab === 'voice') window.dispatchEvent(new Event('asha-focus-voice'));
    window.location.hash = tab;
    setCurrentTab(tab);
  };
  const openVoice = () => { navigate('voice'); setVoiceLaunch(value => value + 1); };
  useEffect(() => {
    const onHashChange = () => {
      const tab = readTab();
      if (tab !== 'voice') setVoiceLaunch(0);
      setCurrentTab(tab);
    };
    window.addEventListener('hashchange', onHashChange);
    return () => window.removeEventListener('hashchange', onHashChange);
  }, []);

  return (
    <div className="min-h-screen bg-background text-textPrimary flex flex-col font-sans selection:bg-accent-subtle selection:text-accent">
      {/* Navigation Bar adhering strictly to theme contract */}
      <Navigation
        currentTab={currentTab}
        onTabChange={(tab) => navigate(tab)}
        onQuickVoiceClick={openVoice}
        activeOrdersCount={activeOrdersCount}
        pendingRemindersCount={pendingRemindersCount}
      />

      {/* Main Page Content */}
      <main className="flex-1">
        {currentTab === 'dashboard' && (
          <HomePage
            onNavigate={(tab) => navigate(tab)}
            onOpenVoice={openVoice}
          />
        )}
        {currentTab === 'voice' && <VoiceAssistantPage startListeningRequest={voiceLaunch} />}
        {currentTab === 'orders' && <OrdersPage />}
        {currentTab === 'customers' && <CustomersPage />}
        {currentTab === 'finance' && <FinancePage />}
        {currentTab === 'analytics' && <AnalyticsPage />}
        {currentTab === 'reminders' && <RemindersPage />}
        {currentTab === 'settings' && <SettingsPage />}
      </main>

      {/* Subtle Accessible Footer */}
      <footer className="border-t border-borderSubtle bg-surface py-4 text-center text-xs text-textSecondary hidden sm:block">
        <div className="max-w-7xl mx-auto px-4 flex items-center justify-between">
          <p>
            <strong>Asha</strong> — Aapke kaam ki saathi.
          </p>
        </div>
      </footer>
    </div>
  );
};

export default App;
