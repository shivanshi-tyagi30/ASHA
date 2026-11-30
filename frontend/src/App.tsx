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

const validTabs = ['dashboard', 'voice', 'orders', 'customers', 'finance', 'analytics', 'reminders', 'settings'];
const readTab = () => {
  const tab = window.location.hash.slice(1);
  return validTabs.includes(tab) ? tab : 'dashboard';
};

export const App: React.FC = () => {
  const [currentTab, setCurrentTab] = useState<string>(readTab);
  const [activeOrdersCount, setActiveOrdersCount] = useState(0);
  const [pendingRemindersCount, setPendingRemindersCount] = useState(0);

  useEffect(() => {
    // Quick polling or initial fetch for navigation badges
    const fetchBadges = async () => {
      try {
        const stats = await api.getDashboard();
        setActiveOrdersCount(stats.active_orders_count);
        setPendingRemindersCount(stats.today_deliveries_count + stats.overdue_orders_count);
      } catch (e) {
        // quiet error
      }
    };
    fetchBadges();
  }, [currentTab]);

  const navigate = (tab: string) => {
    window.location.hash = tab;
    setCurrentTab(tab);
  };
  useEffect(() => {
    const onHashChange = () => {
      setCurrentTab(readTab());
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
        onQuickVoiceClick={() => navigate('voice')}
        activeOrdersCount={activeOrdersCount}
        pendingRemindersCount={pendingRemindersCount}
      />

      {/* Main Page Content */}
      <main className="flex-1">
        {currentTab === 'dashboard' && (
          <HomePage
            onNavigate={(tab) => navigate(tab)}
            onOpenVoice={() => navigate('voice')}
          />
        )}
        {currentTab === 'voice' && <VoiceAssistantPage />}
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
            <strong>Asha</strong> — Their hands run the business. Their voice grows it.
          </p>
          <p className="text-textDisabled text-[11px]">
            Wispr Hackathon Prototype • India Micro-Enterprise Intelligence
          </p>
        </div>
      </footer>
    </div>
  );
};

export default App;
