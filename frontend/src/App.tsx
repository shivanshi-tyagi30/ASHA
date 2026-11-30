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

export const App: React.FC = () => {
  const [currentTab, setCurrentTab] = useState<string>('dashboard');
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

  return (
    <div className="min-h-screen bg-background text-textPrimary flex flex-col font-sans selection:bg-accent-subtle selection:text-accent">
      {/* Navigation Bar adhering strictly to theme contract */}
      <Navigation
        currentTab={currentTab}
        onTabChange={(tab) => setCurrentTab(tab)}
        onQuickVoiceClick={() => setCurrentTab('voice')}
        activeOrdersCount={activeOrdersCount}
        pendingRemindersCount={pendingRemindersCount}
      />

      {/* Main Page Content */}
      <main className="flex-1">
        {currentTab === 'dashboard' && (
          <HomePage
            onNavigate={(tab) => setCurrentTab(tab)}
            onOpenVoice={() => setCurrentTab('voice')}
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
