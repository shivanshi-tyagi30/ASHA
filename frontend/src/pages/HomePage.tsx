import React, { useEffect, useState } from 'react';
import { Mic, Scissors, IndianRupee, ArrowRight } from 'lucide-react';
import { api } from '../services/api';
import { DashboardStats } from '../types';
import { useLanguage, words } from '../services/preferences';

interface HomePageProps {
  onNavigate: (tab: string) => void;
  onOpenVoice: () => void;
}

export const HomePage: React.FC<HomePageProps> = ({ onNavigate, onOpenVoice }) => {
  const [language] = useLanguage();
  const t = (en: string, hi: string, hinglish: string) => words(language, en, hi, hinglish);
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [failed, setFailed] = useState(false);
  const garmentNames: Record<string, string> = { Suit: 'सूट', Blouse: 'ब्लाउज़', Kurti: 'कुर्ती', Lehenga: 'लहंगा', Shirt: 'कमीज़', Pant: 'पैंट', 'Salwar Suit': 'सलवार सूट', Alteration: 'फिटिंग', 'Fall Piko': 'फ़ॉल पीको' };
  useEffect(() => {
    let active = true;
    const load = () => api.getDashboard().then(data => {
      if (active) { setStats(data); setFailed(false); }
    }).catch(() => { if (active) setFailed(true); });
    void load();
    window.addEventListener('focus', load);
    window.addEventListener('asha-records-changed', load);
    return () => { active = false; window.removeEventListener('focus', load); window.removeEventListener('asha-records-changed', load); };
  }, []);

  return (
    <div className="max-w-3xl mx-auto px-5 sm:px-8 py-8 sm:py-12 pb-28 space-y-7">
      <section className="text-center bg-surface border border-borderSubtle rounded-card px-5 py-9 sm:py-12 shadow-subtle">
        <p className="text-accent font-medium mb-3">{t('Your work. Your Asha.', 'आपका काम। आपकी आशा।', 'Aapka kaam. Aapki Asha.')}</p>
        <h1 className="font-serif text-3xl sm:text-4xl text-textPrimary leading-tight">
          {t('Tell me, I’m here to help.', 'बताइए, मैं हूँ ना।', 'Batayein, main hoon na.')}
        </h1>
        <p className="text-base text-textSecondary mt-3 max-w-md mx-auto leading-relaxed">
          {t('Note new work or ask about your business. Just speak.', 'नया काम लिखवाना हो या अपना हिसाब पूछना हो। बस बोलिए।', 'Naya kaam likhwana ho ya apna hisaab poochna ho. Bas boliye.')}
        </p>
        <button onClick={onOpenVoice} aria-label={t('Speak to Asha', 'आशा से बोलिए', 'Asha se boliye')}
          className="w-36 h-36 sm:w-40 sm:h-40 rounded-full bg-accent text-onAccent inline-flex flex-col items-center justify-center gap-2 my-7 shadow-lg ring-8 ring-accent-subtle hover:bg-accent-pressed focus-visible:outline-4 focus-visible:outline-offset-8 focus-visible:outline-accent transition-transform motion-safe:hover:scale-105 active:scale-95">
          <Mic className="w-12 h-12" strokeWidth={1.6} aria-hidden="true" />
          <span className="text-lg font-semibold">{t('Speak', 'बोलिए', 'Boliye')}</span>
        </button>
        <p className="text-sm text-textSecondary leading-relaxed max-w-sm mx-auto">
          {t('“Make a blouse for Sunita, ₹1,000, by Friday.”', '“सुनीता का ब्लाउज़ बनाना है, हज़ार रुपये, शुक्रवार तक।”', '“Sunita ka blouse banana hai, hazaar rupaye, Friday tak.”')}
        </p>
        <p className="text-xs text-textSecondary mt-3">{t('I’ll read it back. Say yes to save.', 'मैं सुनाकर पूछूँगी। सही हो तो हाँ कहिए।', 'Main sunakar poochoongi. Sahi ho toh haan kahiye.')}</p>
      </section>

      {failed && <p role="status" className="text-sm text-error text-center">{t('Your records could not load. You can still open Speak and retry.', 'हिसाब नहीं खुल पाया। बोलिए दबाकर फिर कोशिश कीजिए।', 'Hisaab nahi khul paya. Boliye dabakar phir koshish karein.')}</p>}
      {stats && <>
        <div className="grid grid-cols-2 gap-4">
          <button onClick={() => onNavigate('orders')} className="text-left bg-surface border border-borderSubtle rounded-card p-5 hover:border-accent/40">
            <Scissors className="w-6 h-6 text-accent mb-3" aria-hidden="true" />
            <span className="block text-3xl font-semibold">{stats.active_orders_count}</span>
            <span className="block text-sm text-textSecondary mt-1">{t('Work left', 'बाकी काम', 'Baaki kaam')}</span>
          </button>
          <button onClick={() => onNavigate('finance')} className="text-left bg-surface border border-borderSubtle rounded-card p-5 hover:border-accent/40">
            <IndianRupee className="w-6 h-6 text-accent mb-3" aria-hidden="true" />
            <span className="block text-2xl sm:text-3xl font-semibold">₹{stats.pending_payments_rupees.toLocaleString('en-IN')}</span>
            <span className="block text-sm text-textSecondary mt-1">{t('Money to collect', 'लेने वाले पैसे', 'Lene wale paise')}</span>
          </button>
        </div>
        <section className="bg-surface border border-borderSubtle rounded-card p-5 sm:p-6">
          <h2 className="text-lg font-semibold mb-4">{t('First, this work', 'पहले ये काम', 'Pehle yeh kaam')}</h2>
          {stats.priority_tasks?.length ? <div className="space-y-3">{stats.priority_tasks.slice(0, 3).map(task => (
            <button key={task.id} onClick={() => onNavigate('orders')} className="w-full text-left flex items-center justify-between gap-3 rounded-control bg-background p-4">
              <span className="text-sm font-medium">{task.customer_name
                ? t(task.title, `${task.customer_name} का ${garmentNames[task.garment_type || ''] || task.garment_type || 'काम'} पूरा कीजिए`, `${task.customer_name} ka ${task.garment_type || 'kaam'} poora karein`)
                : task.title}<span className="block text-xs text-textSecondary mt-1">{task.delivery_date
                  ? new Intl.DateTimeFormat(language === 'Hindi' ? 'hi-IN' : 'en-IN', { day: 'numeric', month: 'short', timeZone: 'Asia/Kolkata' }).format(new Date(task.delivery_date + (/Z$|[+-]\d\d:\d\d$/.test(task.delivery_date) ? '' : '+05:30')))
                  : task.due_date}</span></span>
              <ArrowRight className="w-5 h-5 text-accent shrink-0" aria-hidden="true" />
            </button>
          ))}</div> : <p className="text-sm text-textSecondary">{t('No urgent work in your records. Tell me when new work comes in.', 'अभी कोई ज़रूरी काम बाकी नहीं। नया काम आए तो मुझे बताइए।', 'Abhi koi zaroori kaam baaki nahi. Naya kaam aaye toh mujhe batayein.')}</p>}
        </section>
      </>}
    </div>
  );
};
