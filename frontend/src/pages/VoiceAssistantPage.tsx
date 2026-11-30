import React, { useState, useEffect, useRef } from 'react';
import {
  Mic,
  MicOff,
  Send,
  Volume2,
  VolumeX,
  CheckCircle2,
  XCircle,
  Sparkles,
  Edit3,
  AlertTriangle,
  Clock,
  TrendingUp,
} from 'lucide-react';
import { api } from '../services/api';
import { speechService } from '../services/speech';
import { VoiceTurnResponse } from '../types';
import { useDraftState } from '../services/draftStorage';
import { useLanguage, words, Language, getLanguage } from '../services/preferences';

type PendingRequest =
  | { kind: 'turn'; id: string; text: string; sessionId: string; language: string }
  | { kind: 'confirm'; id: string; sessionId: string; confirmed: boolean; language?: Language; overrides?: Record<string, number> };


interface Message {
  id: string;
  sender: 'user' | 'asha';
  text: string;
  speechText?: string;
  structuredPreview?: Record<string, any>;
  clarificationOptions?: string[];
  suggestedQuickReplies?: string[];
  state?: string;
  timestamp: string;
}

// Render only supported inline formatting. React continues to escape all user text.
function MessageText({ text }: { text: string }) {
  return <div className="whitespace-pre-wrap">{text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g).map((part, i) =>
    part.startsWith('**') ? <strong key={i}>{part.slice(2, -2)}</strong>
      : part.startsWith('`') ? <code key={i}>{part.slice(1, -1)}</code> : part
  )}</div>;
}

export const VoiceAssistantPage: React.FC<{ startListeningRequest?: number }> = ({ startListeningRequest = 0 }) => {
  const [messages, setMessages] = useDraftState<Message[]>('messages', () => [
    {
      id: 'welcome',
      sender: 'asha',
      text: words(getLanguage(), 'Hello, I am Asha. Tell me about your work. I can note orders, money received and expenses. I will ask before saving.', 'नमस्ते, मैं आशा हूँ। अपना काम बताइए। मैं काम, मिले हुए पैसे और खर्च याद रखूँगी। सेव करने से पहले पूछूँगी।', 'Namaste, main Asha hoon. Apna kaam batayein. Main kaam, mile hue paise aur kharch yaad rakhoongi. Save karne se pehle poochoongi.'),
      speechText: words(getLanguage(), 'Hello, I am Asha. Press the microphone and tell me what you need.', 'नमस्ते, मैं आशा हूँ। माइक दबाकर बताइए, क्या करना है?', 'नमस्ते, मैं आशा हूँ। माइक दबाकर बताइए, क्या करना है?'),
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    },
  ]);

  const [inputTranscript, setInputTranscript] = useDraftState('input', '');
  const [isListening, setIsListening] = useState(false);
  const [isProcessing, setIsProcessing] = useState(false);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [sessionId, setSessionId] = useDraftState<string | undefined>('session', undefined);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [aiStatus, setAiStatus] = useState<string | null>(null);
  const refreshConnection = () => api.getVoiceCapabilities().then(info =>
    setAiStatus(info.ai_configured ? info.ai_connection.status : 'not_configured')).catch(() => {});
  useEffect(() => { void refreshConnection(); }, []);
  const [language, setLanguage] = useLanguage();
  const voiceLanguage = language === 'English' ? 'en-IN' : 'hi-IN';
  const t = (en: string, hi: string, hinglish: string) => words(language, en, hi, hinglish);
  const [handsFree, setHandsFree] = useDraftState('voiceConversation', true);
  const [activePreview, setActivePreview] = useDraftState<Record<string, any> | null>('preview', null);
  const [isEditingPreview, setIsEditingPreview] = useDraftState('editing', false);
  const [editFields, setEditFields] = useDraftState<Record<string, any>>('edits', {});

  const recognizerRef = useRef<any>(null);
  const conversationActive = useRef(false);
  const resumeTimer = useRef<number | undefined>(undefined);
  const startListeningRef = useRef<() => void>(() => {});
  const pauseConversation = () => {
    conversationActive.current = false;
    window.clearTimeout(resumeTimer.current);
    recognizerRef.current?.abort();
    setIsListening(false);
    speechService.stopSpeaking();
    setIsSpeaking(false);
  };

  const [pendingRequest, setPendingRequest] = useDraftState<PendingRequest | null>('request', null);
  const busyRef = useRef(false);
  const requestController = useRef<AbortController | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const microphoneRef = useRef<HTMLButtonElement>(null);

  // Auto scroll to bottom of chat
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth', block: 'nearest' });
  }, [messages, isProcessing, activePreview]);

  // Put the existing mic within reach on entry, without moving/resizing the layout
  // or opening a keyboard/permission prompt before the user chooses to speak.
  useEffect(() => {
    const reveal = () => {
      microphoneRef.current?.scrollIntoView({ block: window.innerWidth < 768 ? 'center' : 'nearest', behavior: 'instant' });
      microphoneRef.current?.focus({ preventScroll: true });
    };
    const frame = window.requestAnimationFrame(reveal);
    window.addEventListener('asha-focus-voice', reveal);
    return () => { window.cancelAnimationFrame(frame); window.removeEventListener('asha-focus-voice', reveal); };
  }, []);

  // Store the exact request before sending. A failed/reloaded request retains its ID.
  const performRequest = async (request: PendingRequest) => {
    if (busyRef.current) return;
    busyRef.current = true;
    setIsProcessing(true);
    setErrorMessage(null);
    recognizerRef.current?.abort();
    setIsListening(false);
    speechService.stopSpeaking();
    setIsSpeaking(false);
    setPendingRequest(request);
    const controller = new AbortController();
    requestController.current = controller;
    try {
      const response: VoiceTurnResponse = request.kind === 'turn'
        ? await api.voiceTurn(request.text, request.sessionId, request.language, request.id, controller.signal)
        : await api.voiceConfirm(request.sessionId, request.confirmed, request.overrides, request.id, request.language, controller.signal);
      if (controller.signal.aborted) return;
      if (response.state === 'error') throw new Error(response.display_text);
      void refreshConnection();
      if (['Hindi', 'English', 'Hinglish'].includes(response.language || '')) setLanguage(response.language as Language);
      setSessionId(response.session_id);
      if (response.state === 'success') window.dispatchEvent(new Event('asha-records-changed'));
      setMessages(previous => [...previous, {
        id: request.id, sender: 'asha', text: response.display_text,
        speechText: response.speech_text, structuredPreview: response.structured_preview,
        clarificationOptions: response.clarification_options,
        suggestedQuickReplies: response.suggested_quick_replies, state: response.state,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      }]);
      const preview = response.state === 'awaiting_confirmation' ? response.structured_preview || null : null;
      setActivePreview(preview);
      setEditFields(preview || {});
      setIsEditingPreview(false);
      setPendingRequest(null);
      if (request.kind === 'turn') setInputTranscript('');
      const needsAnswer = ['awaiting_clarification', 'awaiting_confirmation'].includes(response.state);
      const afterSpeech = () => {
        setIsSpeaking(false);
        if (handsFree && conversationActive.current && needsAnswer) {
          resumeTimer.current = window.setTimeout(() => {
            if (conversationActive.current && !busyRef.current) startListeningRef.current();
          }, 350);
        } else if (!needsAnswer) conversationActive.current = false;
      };
      if (response.speech_text) {
        setIsSpeaking(true);
        speechService.speak(response.speech_text, 1.0, afterSpeech, response.language || language);
      } else afterSpeech();
    } catch (err: any) {
      if (controller.signal.aborted) return;
      conversationActive.current = false;
      if (err.status >= 400 && err.status < 500 && err.status !== 408) {
        setPendingRequest(null);
        setErrorMessage(t('Please check the details, then try again. Nothing new was saved by this request.', 'जानकारी फिर देखिए और कोशिश कीजिए। इस बात से नया हिसाब सेव नहीं हुआ।', 'Jaankari phir dekhein aur koshish karein. Is baat se naya hisaab save nahi hua.'));
      } else {
        setErrorMessage(t('I could not connect. Your last request is kept here. Please press Retry; do not enter it again.', 'कनेक्शन नहीं हो पाया। आपकी पिछली बात यहाँ रखी है। फिर कोशिश करें दबाइए, बात दोबारा मत भरिए।', 'Connection nahi hua. Aapki pichhli baat yahan rakhi hai. Phir koshish karein dabayein, baat dobara mat bhariye.'));
      }
    } finally {
      if (requestController.current === controller) requestController.current = null;
      busyRef.current = false;
      setIsProcessing(false);
    }
  };

  const handleSend = async (textToSend?: string) => {
    const text = (textToSend || inputTranscript).trim();
    if (!text || busyRef.current || pendingRequest) return;
    const requestSession = sessionId || crypto.randomUUID();
    setSessionId(requestSession);
    const id = crypto.randomUUID();
    setMessages(previous => [...previous, {
      id: `user-${id}`, sender: 'user', text,
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    }]);
    await performRequest({ kind: 'turn', id, text, sessionId: requestSession,
      language });
  };

  const latestTranscriptRef = useRef<string>('');

  // Toggle in-app speech recognition
  const toggleListening = () => {
    window.clearTimeout(resumeTimer.current);
    if (isListening) {
      conversationActive.current = false;
      recognizerRef.current?.stop();
      setIsListening(false);
      return;
    }

    if (isProcessing || pendingRequest) return;
    conversationActive.current = true;
    speechService.stopSpeaking();
    setIsSpeaking(false);
    setErrorMessage(null);
    latestTranscriptRef.current = '';

    let submitted = false;
    const recognizer = speechService.createRecognizer(
      {
        onInterim: (transcript) => {
          latestTranscriptRef.current = transcript;
          setInputTranscript(transcript);
        },
        onFinal: (finalTranscript) => {
          latestTranscriptRef.current = finalTranscript;
          setInputTranscript(finalTranscript);
          if (handsFree && !submitted) {
            submitted = true;
            void handleSend(finalTranscript);
          }
        },
        onError: (error) => {
          conversationActive.current = false;
          setErrorMessage(language === 'Hinglish' ? error : t(
            'I could not hear you. Check microphone permission, try again, or type here.',
            'आवाज़ नहीं सुन पाई। माइक्रोफ़ोन की अनुमति देखिए, फिर बोलिए या यहाँ लिखिए।', error));
          setIsListening(false);
        },
        onEnd: () => {
          setIsListening(false);
        },
      },
      voiceLanguage
    );

    if (!recognizer) {
      conversationActive.current = false;
      setErrorMessage(
        t('This browser cannot listen. You can type or use your phone keyboard microphone or Wispr Flow.', 'यह ब्राउज़र आवाज़ नहीं सुन सकता। आप लिख सकती हैं, या फ़ोन के कीबोर्ड का माइक इस्तेमाल कर सकती हैं।', 'Yeh browser awaaz nahi sun sakta. Aap likh sakti hain, ya phone ke keyboard ka mic ya Wispr Flow use karein.')
      );
      return;
    }

    recognizerRef.current = recognizer;
    try {
      setIsListening(true);
      recognizer.start();
    } catch (e: any) {
      conversationActive.current = false;
      setErrorMessage(`Microphone start error: ${e.message}`);
      setIsListening(false);
    }
  };

  useEffect(() => { startListeningRef.current = toggleListening; });
  useEffect(() => {
    if (!startListeningRequest) return;
    const frame = window.requestAnimationFrame(() => startListeningRef.current());
    return () => window.cancelAnimationFrame(frame);
  }, [startListeningRequest]);

  // Dispose microphone and playback when leaving the voice screen.
  useEffect(() => () => {
    conversationActive.current = false;
    window.clearTimeout(resumeTimer.current);
    requestController.current?.abort();
    if (recognizerRef.current) {
      recognizerRef.current.onresult = null;
      recognizerRef.current.onend = null;
      recognizerRef.current.onerror = null;
      recognizerRef.current.abort();
    }
    speechService.stopSpeaking();
  }, []);

  const handleConfirmAction = async (confirmed: boolean) => {
    if (!sessionId || busyRef.current || pendingRequest) return;
    let overrides: Record<string, any> | undefined = undefined;
    if (confirmed && activePreview) {
      overrides = {};
      if (editFields.total_amount_rupees !== undefined) {
        overrides.total_amount_rupees = Number(editFields.total_amount_rupees);
      }
      if (editFields.advance_payment_rupees !== undefined) {
        overrides.advance_payment_rupees = Number(editFields.advance_payment_rupees);
      }
      if (editFields.customer_name && editFields.customer_name !== activePreview.customer_name) {
        overrides.customer_name = editFields.customer_name.trim();
      }
      if (editFields.garment_type && editFields.garment_type !== activePreview.garment_type) {
        overrides.garment_type = editFields.garment_type.trim();
      }
      if (editFields.specifications !== undefined && editFields.specifications !== activePreview.specifications) {
        overrides.specifications = editFields.specifications.trim();
      }
      if (editFields.delivery_day_display && editFields.delivery_day_display !== activePreview.delivery_day_display) {
        overrides.delivery_day_display = editFields.delivery_day_display.trim();
      }
      if (editFields.delivery_date !== undefined && editFields.delivery_date !== activePreview.delivery_date) {
        overrides.delivery_date = editFields.delivery_date;
      }
      if (editFields.phone_number !== undefined && editFields.phone_number !== activePreview.phone_number) {
        overrides.phone_number = editFields.phone_number.trim();
      }
      if (editFields.address !== undefined && editFields.address !== activePreview.address) {
        overrides.address = editFields.address.trim();
      }
      if (editFields.payment_amount_rupees !== undefined && editFields.payment_amount_rupees !== activePreview.payment_amount_rupees) {
        overrides.payment_amount_rupees = Number(editFields.payment_amount_rupees);
      }
      if (editFields.refund_amount_rupees !== undefined && editFields.refund_amount_rupees !== activePreview.refund_amount_rupees) {
        overrides.refund_amount_rupees = Number(editFields.refund_amount_rupees);
      }
      if (Object.keys(overrides).length === 0) {
        overrides = undefined;
      }
    }
    await performRequest({ kind: 'confirm', id: crypto.randomUUID(), sessionId, confirmed, overrides, language });
  };

  const handleSpeakMessage = (speechText: string) => {
    pauseConversation();
    setIsSpeaking(true);
    speechService.speak(speechText, 1.0, () => setIsSpeaking(false), language);
  };

  const stopSpeaking = pauseConversation;

  return (
    <div className="max-w-4xl mx-auto px-4 py-6 pb-24">
      {/* Top Header Card */}
      <div className="bg-surface rounded-card p-5 border border-borderSubtle shadow-subtle mb-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="flex items-center space-x-3">
            <div className="w-12 h-12 rounded-full bg-accent-subtle flex items-center justify-center text-accent">
              <Sparkles className="w-6 h-6" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-textPrimary tracking-tight">{t('Talk to Asha', 'आशा से बात कीजिए', 'Asha se baat karein')}</h1>
              <p className="text-sm text-textSecondary">
                {t('Tell me about your work. I will remember your records.', 'अपना काम बताइए। मैं आपका हिसाब याद रखूँगी।', 'Apna kaam batayein. Main aapka hisaab yaad rakhoongi.')}
              </p>
            </div>
          </div>

        </div>
      </div>
      <div className="mb-5 text-sm text-textSecondary flex items-center justify-between gap-3">
        <p>{t('Speak. I’ll ask if anything is missing. Say yes to save.', 'बोलिए। कुछ छूटेगा तो पूछ लूँगी। सेव करने के लिए हाँ कहिए।', 'Boliye. Kuch chhootega toh pooch loongi. Save karne ke liye haan kahiye.')}</p>
        <button type="button" onClick={pauseConversation} className="shrink-0 min-h-11 px-3 rounded-control border border-controlBorder">{t('Pause', 'रोकिए', 'Rokiye')}</button>
      </div>
      <details className="mb-5 text-sm text-textSecondary">
        <summary className="cursor-pointer">{t('Voice options', 'बोलने की पसंद', 'Bolne ki pasand')}</summary>
        <label className="block mt-3"><input type="checkbox" checked={handsFree} onChange={event => { setHandsFree(event.target.checked); if (!event.target.checked) pauseConversation(); }} disabled={isListening} className="mr-2 accent-accent" />{t('Send speech automatically and listen for my answer.', 'बात अपने आप भेजें और मेरा जवाब सुनें।', 'Baat apne aap bhejein aur mera jawab sunein.')}</label>
        {aiStatus && <p className="mt-3" role="status">{aiStatus === 'connected'
          ? t('GPT connected for understanding your words.', 'आपकी बात समझने के लिए GPT जुड़ा है।', 'Aapki baat samajhne ke liye GPT juda hai.')
          : aiStatus === 'not_checked'
            ? t('GPT is configured; the connection has not been checked yet.', 'GPT की सेटिंग है। कनेक्शन की जाँच अभी नहीं हुई।', 'GPT ki setting hai. Connection ki jaanch abhi nahi hui.')
            : t('Basic understanding is active. GPT is not connected, so I may need shorter requests.', 'अभी सीमित समझ चालू है। GPT नहीं जुड़ा है, इसलिए छोटी-छोटी बातें बताइए।', 'Abhi seemit samajh chalu hai. GPT nahi juda hai, isliye chhoti-chhoti baatein batayein.')}</p>}
      </details>

      {/* Main Conversation History Stream */}
      <div role="log" aria-live="polite" aria-relevant="additions" aria-label={t("Conversation", "बातचीत", "Baatcheet")} className="bg-surface rounded-card border border-borderSubtle shadow-subtle p-5 min-h-[380px] max-h-[550px] overflow-y-auto mb-6 space-y-4">
        {messages.map((msg) => {
          const isUser = msg.sender === 'user';
          return (
            <div
              key={msg.id}
              className={`flex flex-col ${isUser ? 'items-end' : 'items-start'}`}
            >
              <div
                className={`max-w-[85%] sm:max-w-[75%] rounded-control p-4 text-sm leading-relaxed transition-colors ${
                  isUser
                    ? 'bg-accent text-onAccent rounded-tr-none'
                    : 'bg-background text-textPrimary border border-borderSubtle rounded-tl-none'
                }`}
              >
                {/* Render Markdown text cleanly */}
                <MessageText text={msg.text} />

                {/* Clarification Options pills if ambiguous */}
                {msg.id === messages[messages.length - 1]?.id && msg.clarificationOptions && msg.clarificationOptions.length > 0 && (
                  <div className="mt-3 pt-3 border-t border-borderSubtle flex flex-wrap gap-2">
                    <span className="text-xs font-semibold text-textSecondary block w-full">{t('Choose a name or say its number:', 'नाम चुनिए या उसका नंबर बोलिए:', 'Naam chuniye ya uska number boliye:')}</span>
                    {msg.clarificationOptions.map((opt) => (
                      <button
                        key={opt}
                        onClick={() => handleSend(opt)}
                        disabled={isProcessing || Boolean(pendingRequest)}
                        className="text-xs font-semibold px-3 py-1.5 rounded-chip bg-accent text-onAccent hover:bg-accent-pressed transition-colors"
                      >
                        {opt}
                      </button>
                    ))}
                  </div>
                )}

                {/* Suggested Quick Replies */}
                {msg.id === messages[messages.length - 1]?.id && msg.suggestedQuickReplies && msg.suggestedQuickReplies.length > 0 && !activePreview && (
                  <div className="mt-3 pt-3 border-t border-borderSubtle flex flex-wrap gap-2">
                    {msg.suggestedQuickReplies.map((reply) => (
                      <button
                        key={reply}
                        onClick={() => handleSend(reply)}
                        disabled={isProcessing || Boolean(pendingRequest)}
                        className="text-xs px-2.5 py-1 rounded-chip bg-surface text-textPrimary border border-controlBorder hover:bg-surfaceMuted transition-colors"
                      >
                        {reply}
                      </button>
                    ))}
                  </div>
                )}

                {/* Footer time and audio playback */}
                <div
                  className={`mt-2 flex items-center justify-between text-[11px] ${
                    isUser ? 'text-onAccent/80' : 'text-textSecondary'
                  }`}
                >
                  <span>{msg.timestamp}</span>
                  {!isUser && msg.speechText && (
                    <button
                      onClick={() => handleSpeakMessage(msg.speechText!)}
                      className="ml-3 hover:text-accent flex items-center space-x-1"
                      title="Audio Replay"
                    >
                      <Volume2 className="w-3.5 h-3.5" />
                      <span>{t('Listen again', 'फिर सुनिए', 'Phir suniye')}</span>
                    </button>
                  )}
                </div>
              </div>
            </div>
          );
        })}

        {/* Processing Indicator */}
        {isProcessing && (
          <div className="flex items-center space-x-2 text-textSecondary text-xs py-2 px-3 bg-surfaceMuted rounded-control w-fit">
            <div className="w-2 h-2 rounded-full bg-accent animate-pulse" />
            <span>{t('One moment, I am checking your records…', 'एक पल, आपका हिसाब देख रही हूँ…', 'Ek pal, aapka hisaab dekh rahi hoon…')}</span>
          </div>
        )}

        {/* Error message */}
        {errorMessage && (
          <div role="alert" className="bg-error-subtle text-error border border-error/20 p-3 rounded-control text-xs flex items-center space-x-2">
            <XCircle className="w-4 h-4 flex-shrink-0" />
            <span>{errorMessage}</span>
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      {pendingRequest && !isProcessing && (
        <div role="status" className="bg-warning-subtle text-warning p-4 rounded-control mb-4">
          <p>{t('Your last request is kept here. Try it again first; you won’t need to repeat the details.', 'आपकी पिछली बात यहाँ रखी है। पहले फिर कोशिश कीजिए। दोबारा बताने की ज़रूरत नहीं।', 'Aapki pichhli baat yahan rakhi hai. Pehle phir koshish karein. Dobara batane ki zaroorat nahi.')}</p>
          <button onClick={() => performRequest(pendingRequest)} className="min-h-[48px] underline font-semibold">{t('Retry previous request', 'फिर कोशिश करें', 'Phir koshish karein')}</button>
        </div>
      )}

      {/* Structured Confirmation Card (When awaiting user confirmation) */}
      {activePreview && (
        <div className="bg-accent-subtle/50 border-2 border-accent rounded-card p-5 shadow-subtle mb-6 transition-colors">
          <div className="flex items-center justify-between mb-3">
            <div className="flex items-center space-x-2 text-accent font-semibold text-sm">
              <CheckCircle2 className="w-5 h-5" />
              <span>{t('Is this correct?', 'क्या यह सही है?', 'Kya yeh sahi hai?')}</span>
            </div>
            <button
              onClick={() => setIsEditingPreview(!isEditingPreview)}
              className="text-xs flex items-center space-x-1 text-accent hover:underline font-medium"
            >
              <Edit3 className="w-3.5 h-3.5" />
              <span>{isEditingPreview ? t('Done', 'हो गया', 'Ho gaya') : t('Change details', 'सुधारिए', 'Sudhariye')}</span>
            </button>
          </div>

          {/* Editable Preview Fields */}
          <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-3 mb-4 text-xs">
            {activePreview.due_date && (
              <div className="bg-surface p-3 rounded-control border border-borderSubtle">
                <span className="text-textSecondary block">{t('Day and time — India', 'दिन और समय — भारत', 'Din aur samay — Bharat')}</span>
                <span className="font-semibold text-textPrimary text-sm">{new Date(activePreview.due_date + (/[Z+]/.test(activePreview.due_date) ? '' : '+05:30')).toLocaleString(language === 'English' ? 'en-IN' : 'hi-IN', { timeZone: 'Asia/Kolkata', dateStyle: 'medium', timeStyle: 'short' })}</span>
              </div>
            )}
            {activePreview.payment_amount_rupees !== undefined && (
              <div className="bg-surface p-3 rounded-control border border-borderSubtle">
                <span className="text-textSecondary block">{t('Money received', 'मिले हुए पैसे', 'Mile hue paise')}</span>
                {isEditingPreview ? (
                  <input
                    type="number"
                    aria-label="Payment amount in rupees"
                    min="0" step="0.01"
                    value={editFields.payment_amount_rupees ?? ''}
                    onChange={(e) =>
                      setEditFields({
                        ...editFields,
                        payment_amount_rupees: parseFloat(e.target.value) || 0,
                      })
                    }
                    className="w-full border border-controlBorder rounded p-1 text-sm font-semibold mt-1 bg-surface text-textPrimary focus:outline-none focus:ring-1 focus:ring-accent"
                  />
                ) : (
                  <span className="font-semibold text-textPrimary text-sm">₹{editFields.payment_amount_rupees ?? activePreview.payment_amount_rupees}</span>
                )}
              </div>
            )}
            {activePreview.refund_amount_rupees !== undefined && (
              <div className="bg-surface p-3 rounded-control border border-borderSubtle">
                <span className="text-textSecondary block">{t('Money already returned', 'वापस दिए हुए पैसे', 'Wapas diye hue paise')}</span>
                {isEditingPreview ? (
                  <input
                    type="number"
                    aria-label="Refund amount in rupees"
                    min="0" step="0.01"
                    value={editFields.refund_amount_rupees ?? ''}
                    onChange={(e) =>
                      setEditFields({
                        ...editFields,
                        refund_amount_rupees: parseFloat(e.target.value) || 0,
                      })
                    }
                    className="w-full border border-controlBorder rounded p-1 text-sm font-semibold mt-1 bg-surface text-textPrimary focus:outline-none focus:ring-1 focus:ring-accent"
                  />
                ) : (
                  <span className="font-semibold text-textPrimary text-sm">₹{editFields.refund_amount_rupees ?? activePreview.refund_amount_rupees}</span>
                )}
              </div>
            )}
            {activePreview.customer_name && (
              <div className="bg-surface p-3 rounded-control border border-borderSubtle">
                <span className="text-textSecondary block">{t('Customer', 'ग्राहक', 'Grahak')}</span>
                {isEditingPreview ? (
                  <input
                    type="text"
                    aria-label="Customer Name"
                    value={editFields.customer_name ?? ''}
                    onChange={(e) =>
                      setEditFields({
                        ...editFields,
                        customer_name: e.target.value,
                      })
                    }
                    className="w-full border border-controlBorder rounded p-1 text-sm font-semibold mt-1 bg-surface text-textPrimary focus:outline-none focus:ring-1 focus:ring-accent"
                  />
                ) : (
                  <span className="font-semibold text-textPrimary text-sm">{editFields.customer_name ?? activePreview.customer_name}</span>
                )}
              </div>
            )}
            {activePreview.garment_type && (
              <div className="bg-surface p-3 rounded-control border border-borderSubtle">
                <span className="text-textSecondary block">{t('Work details', 'काम की जानकारी', 'Kaam ki jaankari')}</span>
                {isEditingPreview ? (
                  <div className="space-y-1.5 mt-1">
                    <input
                      type="text"
                      aria-label="Garment Type"
                      placeholder={t('Garment (e.g. Blouse)', 'कपड़े का प्रकार (जैसे ब्लाउज)', 'Kapde ka prakar (jaise Blouse)')}
                      value={editFields.garment_type ?? ''}
                      onChange={(e) =>
                        setEditFields({
                          ...editFields,
                          garment_type: e.target.value,
                        })
                      }
                      className="w-full border border-controlBorder rounded p-1 text-sm font-semibold bg-surface text-textPrimary focus:outline-none focus:ring-1 focus:ring-accent"
                    />
                    <input
                      type="text"
                      aria-label="Specifications"
                      placeholder={t('Specifications (e.g. Designer)', 'विवरण (जैसे डिजाइनर)', 'Vivran (jaise Designer)')}
                      value={editFields.specifications ?? ''}
                      onChange={(e) =>
                        setEditFields({
                          ...editFields,
                          specifications: e.target.value,
                        })
                      }
                      className="w-full border border-controlBorder rounded p-1 text-xs text-textSecondary bg-surface focus:outline-none focus:ring-1 focus:ring-accent"
                    />
                  </div>
                ) : (
                  <span className="font-semibold text-textPrimary text-sm">
                    {editFields.garment_type ?? activePreview.garment_type}
                    {(editFields.specifications ?? activePreview.specifications) ? ` (${editFields.specifications ?? activePreview.specifications})` : ''}
                  </span>
                )}
              </div>
            )}
            {activePreview.total_amount_rupees !== undefined && (
              <div className="bg-surface p-3 rounded-control border border-borderSubtle">
                <span className="text-textSecondary block">{t('Total price', 'कुल रकम', 'Kul rakam')}</span>
                {isEditingPreview ? (
                  <input
                    type="number"
                    aria-label="Total amount in rupees"
                    min="0" step="0.01"
                    value={editFields.total_amount_rupees ?? ''}
                    onChange={(e) => {
                      const val = e.target.value;
                      const tot = val === '' ? '' : parseFloat(val) || 0;
                      const adv = typeof editFields.advance_payment_rupees === 'number' ? editFields.advance_payment_rupees : (parseFloat(editFields.advance_payment_rupees) || 0);
                      setEditFields({
                        ...editFields,
                        total_amount_rupees: tot,
                        remaining_dues_rupees: typeof tot === 'number' ? Math.max(0, tot - adv) : 0,
                      });
                    }}
                    className="w-full border border-controlBorder rounded p-1 text-sm font-semibold mt-1 bg-surface text-textPrimary focus:outline-none focus:ring-1 focus:ring-accent"
                  />
                ) : (
                  <span className="font-bold text-accent text-base">₹{editFields.total_amount_rupees ?? activePreview.total_amount_rupees}</span>
                )}
              </div>
            )}
            {activePreview.advance_payment_rupees !== undefined && (
              <div className="bg-surface p-3 rounded-control border border-borderSubtle">
                <span className="text-textSecondary block">{t('Money received', 'मिले हुए पैसे', 'Mile hue paise')}</span>
                {isEditingPreview ? (
                  <input
                    type="number"
                    aria-label="Advance received in rupees"
                    min="0" step="0.01"
                    value={editFields.advance_payment_rupees ?? ''}
                    onChange={(e) => {
                      const val = e.target.value;
                      const adv = val === '' ? '' : parseFloat(val) || 0;
                      const tot = typeof editFields.total_amount_rupees === 'number' ? editFields.total_amount_rupees : (parseFloat(editFields.total_amount_rupees) || 0);
                      setEditFields({
                        ...editFields,
                        advance_payment_rupees: adv,
                        remaining_dues_rupees: typeof adv === 'number' ? Math.max(0, tot - adv) : tot,
                      });
                    }}
                    className="w-full border border-controlBorder rounded p-1 text-sm font-semibold mt-1 bg-surface text-textPrimary focus:outline-none focus:ring-1 focus:ring-accent"
                  />
                ) : (
                  <span className="font-bold text-success text-base">₹{editFields.advance_payment_rupees ?? activePreview.advance_payment_rupees}</span>
                )}
              </div>
            )}
            {(activePreview.remaining_dues_rupees !== undefined || activePreview.total_amount_rupees !== undefined) && (
              <div className="bg-surface p-3 rounded-control border border-borderSubtle">
                <span className="text-textSecondary block">{t('Still to collect', 'बाकी पैसे', 'Baaki paise')}</span>
                <span className="font-bold text-error text-base">
                  ₹{Math.max(0, (Number(editFields.total_amount_rupees) || 0) - (Number(editFields.advance_payment_rupees) || 0))}
                </span>
              </div>
            )}
            {(activePreview.delivery_day_display || activePreview.delivery_date) && (
              <div className="bg-surface p-3 rounded-control border border-borderSubtle">
                <span className="text-textSecondary block">{t('Delivery day', 'डिलीवरी का दिन', 'Delivery ka din')}</span>
                {isEditingPreview ? (
                  <input
                    type="text"
                    aria-label="Delivery Day"
                    placeholder={t('Delivery day (e.g. Friday)', 'डिलीवरी का दिन (जैसे शुक्रवार)', 'Delivery ka din (jaise Friday)')}
                    value={editFields.delivery_day_display ?? ''}
                    onChange={(e) =>
                      setEditFields({
                        ...editFields,
                        delivery_day_display: e.target.value,
                      })
                    }
                    className="w-full border border-controlBorder rounded p-1 text-sm font-semibold mt-1 bg-surface text-textPrimary focus:outline-none focus:ring-1 focus:ring-accent"
                  />
                ) : (
                  <span className="font-semibold text-textPrimary text-sm">{editFields.delivery_day_display ?? activePreview.delivery_day_display}</span>
                )}
              </div>
            )}
            {(activePreview.phone_number || (isEditingPreview && (activePreview.customer_name || activePreview.garment_type))) && (
              <div className="bg-surface p-3 rounded-control border border-borderSubtle">
                <span className="text-textSecondary block">{t('Phone number', 'फ़ोन नंबर', 'Phone number')}</span>
                {isEditingPreview ? (
                  <input
                    type="tel"
                    aria-label="Phone number"
                    placeholder={t('Phone number', 'फ़ोन नंबर', 'Phone number')}
                    value={editFields.phone_number ?? ''}
                    onChange={(e) =>
                      setEditFields({
                        ...editFields,
                        phone_number: e.target.value,
                      })
                    }
                    className="w-full border border-controlBorder rounded p-1 text-sm font-semibold mt-1 bg-surface text-textPrimary focus:outline-none focus:ring-1 focus:ring-accent"
                  />
                ) : (
                  <span className="font-semibold text-textPrimary text-sm">{editFields.phone_number || activePreview.phone_number}</span>
                )}
              </div>
            )}
            {activePreview.labour_hours !== undefined && activePreview.total_amount_rupees === undefined && (
              <div className="bg-surface p-3 rounded-control border border-borderSubtle">
                <span className="text-textSecondary block">{activePreview.total_amount_rupees !== undefined ? "Estimated labour" : "Labour logged"}</span>
                <span className="font-semibold text-textPrimary text-sm">{activePreview.labour_hours} Hours</span>
              </div>
            )}
            {activePreview.material_expense_rupees !== undefined && activePreview.total_amount_rupees === undefined && (
              <div className="bg-surface p-3 rounded-control border border-borderSubtle">
                <span className="text-textSecondary block">Material Expense</span>
                <span className="font-semibold text-textPrimary text-sm">₹{activePreview.material_expense_rupees}</span>
              </div>
            )}
          </div>

          {/* Smart Business Advisor Insights for Voice Order */}
          {(activePreview.pricing_advice || activePreview.capacity_advice) && (
            <div className="space-y-2 mt-2">
              {/* Pricing Advice Card */}
              {activePreview.pricing_advice && (
                activePreview.pricing_advice.is_underpriced ? (
                  <div className="p-3 bg-amber-500/10 border border-amber-500/30 rounded-control space-y-1.5 text-xs">
                    <div className="flex items-center justify-between">
                      <span className="font-bold text-amber-700 flex items-center gap-1.5">
                        <AlertTriangle className="w-4 h-4 shrink-0 text-amber-600" />
                        <span>{language === 'Hindi' ? activePreview.pricing_advice.title_hi : activePreview.pricing_advice.title}</span>
                      </span>
                      <span className="text-[11px] font-bold px-2 py-0.5 rounded-chip bg-amber-200/60 text-amber-800">
                        {t('Too Cheap / Loss', 'सस्ता / नुकसान', 'Sasti Deal')}
                      </span>
                    </div>
                    <p className="text-textPrimary leading-relaxed">
                      {language === 'Hindi' ? activePreview.pricing_advice.message_hi : activePreview.pricing_advice.message}
                    </p>
                    {activePreview.pricing_advice.recommended_price_rupees && (
                      <div className="flex items-center justify-between pt-1">
                        <span className="text-[11px] text-textSecondary">
                          {t('Recommended price:', 'अनुशंसित दाम:', 'Recommended price:')}{' '}
                          <strong className="text-textPrimary">₹{activePreview.pricing_advice.recommended_price_rupees}</strong>
                        </span>
                        <button
                          type="button"
                          onClick={() => {
                            const recPrice = activePreview.pricing_advice.recommended_price_rupees;
                            const adv = typeof editFields.advance_payment_rupees === 'number' ? editFields.advance_payment_rupees : (activePreview.advance_payment_rupees || 0);
                            setEditFields({
                              ...editFields,
                              total_amount_rupees: recPrice,
                              remaining_dues_rupees: Math.max(0, recPrice - adv),
                            });
                          }}
                          className="text-xs font-bold px-3 py-1 bg-amber-600 hover:bg-amber-700 text-white rounded-control shadow-subtle transition-colors"
                        >
                          {t('Change Price to ₹' + activePreview.pricing_advice.recommended_price_rupees, 'दाम ₹' + activePreview.pricing_advice.recommended_price_rupees + ' करें', 'Change Price to ₹' + activePreview.pricing_advice.recommended_price_rupees)}
                        </button>
                      </div>
                    )}
                  </div>
                ) : activePreview.pricing_advice.status === 'profitable' ? (
                  <div className="p-2.5 bg-emerald-500/10 border border-emerald-500/30 rounded-control text-xs">
                    <div className="flex items-center gap-1.5 font-bold text-emerald-800">
                      <TrendingUp className="w-4 h-4 shrink-0 text-emerald-600" />
                      <span>{language === 'Hindi' ? activePreview.pricing_advice.title_hi : activePreview.pricing_advice.title}</span>
                    </div>
                    <p className="text-textPrimary mt-1 text-[11px]">
                      {language === 'Hindi' ? activePreview.pricing_advice.message_hi : activePreview.pricing_advice.message}
                    </p>
                  </div>
                ) : null
              )}

              {/* Capacity Advice Card */}
              {activePreview.capacity_advice && (
                !activePreview.capacity_advice.can_fulfill ? (
                  <div className="p-3 bg-red-500/10 border border-red-500/30 rounded-control space-y-1.5 text-xs">
                    <div className="flex items-center justify-between">
                      <span className="font-bold text-red-700 flex items-center gap-1.5">
                        <Clock className="w-4 h-4 shrink-0 text-red-600" />
                        <span>{language === 'Hindi' ? activePreview.capacity_advice.title_hi : activePreview.capacity_advice.title}</span>
                      </span>
                      <span className="text-[11px] font-bold px-2 py-0.5 rounded-chip bg-red-200/60 text-red-800">
                        {t('Overload Warning', 'काम का भारी बोझ', 'Overload')}
                      </span>
                    </div>
                    <p className="text-textPrimary leading-relaxed">
                      {language === 'Hindi' ? activePreview.capacity_advice.message_hi : activePreview.capacity_advice.message}
                    </p>
                    {activePreview.capacity_advice.suggested_date && (
                      <div className="flex items-center justify-between pt-1">
                        <span className="text-[11px] text-textSecondary">
                          {t('Feasible date:', 'सही डिलीवरी तारीख:', 'Feasible date:')}{' '}
                          <strong className="text-textPrimary">
                            {activePreview.capacity_advice.suggested_date_display || activePreview.capacity_advice.suggested_date}
                          </strong>
                        </span>
                        <button
                          type="button"
                          onClick={() => {
                            setEditFields({
                              ...editFields,
                              delivery_day_display: activePreview.capacity_advice.suggested_date_display || activePreview.capacity_advice.suggested_date,
                              delivery_date: activePreview.capacity_advice.suggested_date,
                            });
                          }}
                          className="text-xs font-bold px-3 py-1 bg-red-600 hover:bg-red-700 text-white rounded-control shadow-subtle transition-colors"
                        >
                          {t('Shift Delivery Date', 'यह तारीख चुनें', 'Shift Delivery Date')}
                        </button>
                      </div>
                    )}
                  </div>
                ) : (
                  <div className="p-2 bg-emerald-500/10 border border-emerald-500/20 rounded-control flex items-center gap-1.5 text-emerald-800 text-[11px]">
                    <CheckCircle2 className="w-3.5 h-3.5 shrink-0 text-emerald-600" />
                    <span>{language === 'Hindi' ? activePreview.capacity_advice.message_hi : activePreview.capacity_advice.message}</span>
                  </div>
                )
              )}
            </div>
          )}

          {/* Action Buttons: Confirm, Correct, Cancel */}
          <div className="flex flex-wrap items-center gap-3">
            <button
              onClick={() => handleConfirmAction(true)}
              disabled={isProcessing || Boolean(pendingRequest)}
              className="flex-1 min-h-[52px] bg-accent hover:bg-accent-pressed text-onAccent font-semibold px-6 py-3 rounded-control shadow-subtle flex items-center justify-center space-x-2 transition-colors active:scale-[0.98]"
            >
              <CheckCircle2 className="w-5 h-5" />
              <span>{t('Yes, save', 'हाँ, सेव कर दो', 'Haan, save kar do')}</span>
            </button>
            <button
              onClick={() => handleConfirmAction(false)}
              disabled={isProcessing || Boolean(pendingRequest)}
              className="min-h-[52px] bg-surface text-error border border-error/30 hover:bg-error-subtle font-semibold px-6 py-3 rounded-control flex items-center justify-center space-x-2 transition-colors"
            >
              <XCircle className="w-5 h-5" />
              <span>{t('No, don’t save', 'मत सेव करो', 'Mat save karo')}</span>
            </button>
          </div>
        </div>
      )}

      {/* Spoken Audio Controls & Status Bar */}
      {isSpeaking && (
        <div className="flex items-center justify-between bg-surface p-3 rounded-control border border-borderSubtle shadow-subtle mb-4">
          <div className="flex items-center space-x-2 text-accent text-sm font-medium">
            <Volume2 className="w-4 h-4 " />
            <span>{t('Asha is speaking…', 'आशा बोल रही है…', 'Asha bol rahi hai…')}</span>
          </div>
          <button
            onClick={stopSpeaking}
            className="text-xs text-textSecondary hover:text-textPrimary flex items-center space-x-1"
          >
            <VolumeX className="w-4 h-4" />
            <span>{t('Stop audio', 'आवाज़ रोकिए', 'Awaaz rokiye')}</span>
          </button>
        </div>
      )}

      {/* Live Voice Listening Pulse & Status Banner */}
      {isListening && (
        <div className="bg-accent/10 border-2 border-accent rounded-card p-4 shadow-subtle mb-4 transition-colors">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div className="flex items-center space-x-3">
              <div aria-hidden="true" className="flex items-end space-x-1 h-7 px-1.5 py-1 bg-surface rounded-control border border-accent/30">
                {[0, 1, 2, 3, 4, 5].map(index => (
                  <div key={index} className="w-1.5 bg-accent rounded-full" style={{ height: '4px' }} />
                ))}
              </div>

              <div>
                <div className="flex items-center space-x-2">
                  <span className="text-xs font-bold text-accent uppercase tracking-wider">
                    {t('I am listening…', 'मैं सुन रही हूँ…', 'Main sun rahi hoon…')}
                  </span>
                  <span className="text-[10px] px-2 py-0.5 rounded-full bg-accent/20 text-accent font-semibold">
                    {voiceLanguage === 'hi-IN' ? 'हिन्दी' : 'Hinglish'}
                  </span>
                </div>
                <p className="text-sm font-medium text-textPrimary mt-0.5">
                  {inputTranscript ? (
                    <span className="text-accent font-semibold">"{inputTranscript}"</span>
                  ) : (
                    <span className="text-textSecondary italic">
                      {t('Tell me what you need. I will ask before saving.', 'बताइए क्या करना है। सेव करने से पहले मैं पूछूँगी।', 'Batayein kya karna hai. Save karne se pehle main poochoongi.')}
                    </span>
                  )}
                </p>
              </div>
            </div>

            <button
              onClick={() => {
                recognizerRef.current?.stop();
                setIsListening(false);

              }}
              className="text-xs font-semibold px-4 py-2.5 rounded-control bg-accent text-onAccent hover:bg-accent-pressed transition-colors shadow-subtle flex items-center justify-center space-x-1.5"
            >
              <Send className="w-3.5 h-3.5" />
              <span>{t('I have finished', 'बोलना हो गया', 'Bolna ho gaya')}</span>
            </button>
          </div>
        </div>
      )}

      {/* Reply and microphone language in the existing selector area. */}
      <div className="flex items-center justify-between mb-2 px-1">
        <label htmlFor="replyLanguage" className="text-xs text-textSecondary font-medium">{t('Your language', 'आपकी भाषा', 'Aapki bhasha')}</label>
        <div className="flex items-center space-x-2">
          <select id="replyLanguage" value={language} disabled={isListening || isProcessing || Boolean(pendingRequest)} onChange={event => setLanguage(event.target.value as Language)} className="text-xs px-3 py-1 rounded-chip font-medium bg-surface text-textPrimary border border-controlBorder">
            <option value="Hindi">हिन्दी</option>
            <option value="Hinglish">Hindi + English</option>
            <option value="English">English</option>
          </select>
          <button type="button" onClick={() => handleSpeakMessage(t('Press the microphone and tell me what you need. I will read it back. Say yes only if it is correct.', 'माइक दबाकर बताइए कि क्या करना है। मैं पढ़कर सुनाऊँगी। सही हो तभी हाँ कहिए।', 'माइक दबाकर बताइए कि क्या करना है। मैं पढ़कर सुनाऊँगी। सही हो तभी हाँ कहिए।'))} aria-label={t('Listen to instructions', 'तरीका सुनिए', 'Tareeka suniye')} className="text-xs px-3 py-1 rounded-chip bg-accent-subtle text-accent font-medium"><Volume2 className="w-4 h-4 inline mr-1" />{t('Help', 'सुनिए', 'Suniye')}</button>
        </div>
      </div>

      {/* Input Section: Large 64-Unit Microphone + Wispr-focused text input */}
      <div className="bg-surface rounded-card p-4 border border-borderSubtle shadow-subtle flex flex-col sm:flex-row items-center gap-4">
        {/* Prominent 64-unit Mic button per theme contract */}
        <button
          ref={microphoneRef}
          onClick={toggleListening}
          aria-pressed={isListening}
          disabled={!isListening && (isProcessing || Boolean(pendingRequest))}
          className={`w-16 h-16 rounded-full flex items-center justify-center text-onAccent transition-colors shadow-subtle flex-shrink-0 ${
            isListening
              ? 'bg-error voice-listening-pulse'
              : 'bg-accent hover:bg-accent-pressed active:scale-[0.98]'
          }`}
          title={isListening ? t('Stop listening', 'सुनना रोकिए', 'Sunna rokiye') : t('Start browser voice recording', 'बोलने के लिए माइक दबाइए', 'Bolne ke liye mic dabayein')}
          aria-label={isListening ? t('Stop listening', 'सुनना रोकिए', 'Sunna rokiye') : t('Start browser voice recording', 'बोलने के लिए माइक दबाइए', 'Bolne ke liye mic dabayein')}
        >
          {isListening ? <MicOff className="w-7 h-7" /> : <Mic className="w-7 h-7" />}
        </button>

        {/* Input box */}
        <div className="w-full flex items-center space-x-2">
          <div className="relative flex-1">
            <label htmlFor="voiceInput" className="sr-only">
              Type or dictate with Wispr Flow
            </label>
            <input
              id="voiceInput"
              ref={inputRef}
              type="text"
              value={inputTranscript}
              onChange={(e) => setInputTranscript(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && handleSend()}
              placeholder={
                isListening
                  ? t('Listening…', 'सुन रही हूँ…', 'Sun rahi hoon…')
                  : t('Type or dictate here…', 'यहाँ लिखिए या बोलिए…', 'Yahan likhiye ya boliye…')
              }
              className="w-full min-h-[52px] bg-surface border border-controlBorder rounded-control px-4 text-sm text-textPrimary placeholder:text-textDisabled focus:outline-none focus:ring-2 focus:ring-accent transition-colors"
            />
          </div>

          <button
            onClick={() => handleSend()}
            disabled={!inputTranscript.trim() || isProcessing || Boolean(pendingRequest)}
            className="min-h-[52px] px-5 rounded-control bg-accent hover:bg-accent-pressed disabled:bg-surfaceMuted disabled:text-textDisabled text-onAccent font-semibold shadow-subtle transition-colors flex items-center justify-center space-x-1"
            aria-label={t('Send message', 'बात भेजिए', 'Baat bhejiye')}
          >
            <Send className="w-5 h-5" />
            <span className="hidden sm:inline">{t('Send', 'भेजिए', 'Bhejiye')}</span>
          </button>
        </div>
      </div>

      <details className="mt-6 text-sm text-textSecondary">
        <summary className="cursor-pointer">{t('What can I say?', 'क्या बोल सकती हूँ?', 'Kya bol sakti hoon?')}</summary>
        <ul className="mt-3 space-y-3 list-disc pl-5">
          <li>{t('Sunita’s blouse, ₹1,000, Friday. Waist 30 inches, address 12 Gandhi Road.', 'सुनीता का ब्लाउज़, हज़ार रुपये, शुक्रवार। कमर तीस इंच, पता बारह गांधी रोड।', 'Sunita ka blouse, hazaar rupaye, Friday. Kamar tees inch, pata 12 Gandhi Road.')}</li>
          <li>{t('Sunita paid ₹200 more.', 'सुनीता ने दो सौ रुपये और दिए।', 'Sunita ne do sau rupaye aur diye.')}</li>
          <li>{t('How much money is still due?', 'मेरे कितने पैसे बाकी हैं?', 'Mere kitne paise baaki hain?')}</li>
        </ul>
      </details>
    </div>
  );
};
