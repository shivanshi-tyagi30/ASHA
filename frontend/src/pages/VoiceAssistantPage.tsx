import React, { useState, useEffect, useRef } from 'react';
import {
  Mic,
  MicOff,
  Send,
  Volume2,
  VolumeX,
  CheckCircle2,
  XCircle,
  HelpCircle,
  Sparkles,
  Info,
  Edit3,
  Calendar,
  IndianRupee,
  Scissors,
  User,
  ShieldCheck,
} from 'lucide-react';
import { api } from '../services/api';
import { speechService, BrowserAudioRecorder } from '../services/speech';
import { VoiceTurnResponse } from '../types';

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

export const VoiceAssistantPage: React.FC = () => {
  const [messages, setMessages] = useState<Message[]>([
    {
      id: 'welcome',
      sender: 'asha',
      text: 'Namaste! Main **Asha** hoon. Aapki tailoring aur business partner.\n\nAap bol kar naya order book kar sakti hain, payments ya kharche note kar sakti hain, ya business ka hisaab pooch sakti hain.',
      speechText: 'Namaste! Main Asha hoon. Aap bol kar naya order book kar sakti hain, ya business ka hisaab pooch sakti hain.',
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    },
  ]);

  const [inputTranscript, setInputTranscript] = useState('');
  const [isListening, setIsListening] = useState(false);
  const [isProcessing, setIsProcessing] = useState(false);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [sessionId, setSessionId] = useState<string | undefined>(undefined);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [voiceLanguage, setVoiceLanguage] = useState<'en-IN' | 'hi-IN'>('en-IN');
  const [audioVolume, setAudioVolume] = useState<number>(0);
  const [activePreview, setActivePreview] = useState<Record<string, any> | null>(null);
  const [isEditingPreview, setIsEditingPreview] = useState(false);
  const [editFields, setEditFields] = useState<Record<string, any>>({});

  const recognizerRef = useRef<any>(null);
  const audioRecorderRef = useRef<BrowserAudioRecorder | null>(null);
  const silenceTimerRef = useRef<any>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  // Auto scroll to bottom of chat
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isProcessing, activePreview]);

  // Suggested quick prompt chips
  const suggestedCommands = [
    {
      category: 'Direct Voice Test: Sunita Order',
      prompt: 'sunita ka gala 450',
    },
    {
      category: 'Workflow 1: Repeat Order',
      prompt: 'Neha ka Diwali wala suit phir se banana hai, full sleeves, ₹850, Saturday delivery, ₹300 advance mila hai.',
    },
    {
      category: 'Workflow 2: Complete & Cost',
      prompt: 'Neha ka suit ho gaya, teen ghante lage aur ₹150 material mein kharch hue.',
    },
    {
      category: 'Workflow 3: Payment Record',
      prompt: 'Neha ne ₹200 aur de diye.',
    },
    {
      category: 'Workflow 4: Personalized Design',
      prompt: 'Neha wala gala rakhna.',
    },
    {
      category: 'Retrieval: Due Payments',
      prompt: 'Mere kitne paise baaki hain?',
    },
    {
      category: 'Retrieval: Upcoming Deliveries',
      prompt: 'Kal kya deliver karna hai?',
    },
    {
      category: 'Capacity: 5 Suits Check',
      prompt: '5 suits ka naya order hai, Saturday tak ho jayega?',
    },
    {
      category: 'What-If: Rate Hike',
      prompt: 'Agar main silai ka rate ₹500 se ₹600 kar doon, toh meri kamai kitni badhegi?',
    },
  ];

  // Send turn to backend
  const handleSend = async (textToSend?: string) => {
    const text = (textToSend || inputTranscript).trim();
    if (!text || isProcessing) return;

    setErrorMessage(null);
    setInputTranscript('');

    // Append user message
    const userMsg: Message = {
      id: Math.random().toString(),
      sender: 'user',
      text,
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    };
    setMessages((prev) => [...prev, userMsg]);
    setIsProcessing(true);

    try {
      const response: VoiceTurnResponse = await api.voiceTurn(text, sessionId);
      setSessionId(response.session_id);

      const ashaMsg: Message = {
        id: Math.random().toString(),
        sender: 'asha',
        text: response.display_text,
        speechText: response.speech_text,
        structuredPreview: response.structured_preview,
        clarificationOptions: response.clarification_options,
        suggestedQuickReplies: response.suggested_quick_replies,
        state: response.state,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      };

      setMessages((prev) => [...prev, ashaMsg]);

      if (response.structured_preview && response.state === 'awaiting_confirmation') {
        setActivePreview(response.structured_preview);
        setEditFields(response.structured_preview);
      } else {
        setActivePreview(null);
      }

      // Read out spoken response automatically
      if (response.speech_text) {
        setIsSpeaking(true);
        speechService.speak(response.speech_text, 1.0, () => setIsSpeaking(false));
      }
    } catch (err: any) {
      setErrorMessage(err.message || 'Server se connect karne mein samasya aayi.');
    } finally {
      setIsProcessing(false);
    }
  };

  const latestTranscriptRef = useRef<string>('');

  // Toggle in-app speech recognition
  const toggleListening = () => {
    if (isListening) {
      recognizerRef.current?.stop();
      setIsListening(false);
      const spokenText = (latestTranscriptRef.current || inputTranscript).trim();
      if (spokenText) {
        handleSend(spokenText);
      }
      return;
    }

    setErrorMessage(null);
    setInputTranscript('');
    latestTranscriptRef.current = '';

    const recognizer = speechService.createRecognizer(
      {
        onInterim: (transcript) => {
          latestTranscriptRef.current = transcript;
          setInputTranscript(transcript);
        },
        onFinal: (finalTranscript) => {
          latestTranscriptRef.current = finalTranscript;
          setInputTranscript(finalTranscript);
          // Automatically send as soon as speech ends!
          handleSend(finalTranscript);
        },
        onError: (error) => {
          setErrorMessage(error);
          setIsListening(false);
        },
        onEnd: () => {
          setIsListening(false);
        },
      },
      voiceLanguage
    );

    if (!recognizer) {
      setErrorMessage(
        'Browser speech recognition is not supported in this browser. Kripya Google Chrome ya Edge use karein, ya Wispr Flow se dictate karein.'
      );
      return;
    }

    recognizerRef.current = recognizer;
    try {
      recognizer.start();
      setIsListening(true);
    } catch (e: any) {
      setErrorMessage(`Microphone start error: ${e.message}`);
      setIsListening(false);
    }
  };

  // Confirm pending action
  const handleConfirmAction = async (confirmed: boolean) => {
    if (!sessionId) return;
    setIsProcessing(true);
    setErrorMessage(null);

    try {
      const overrides = isEditingPreview ? editFields : undefined;
      const res = await api.voiceConfirm(sessionId, confirmed, overrides);
      setActivePreview(null);
      setIsEditingPreview(false);

      const ashaMsg: Message = {
        id: Math.random().toString(),
        sender: 'asha',
        text: res.display_text,
        speechText: res.speech_text,
        state: res.state,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      };
      setMessages((prev) => [...prev, ashaMsg]);

      if (res.speech_text) {
        setIsSpeaking(true);
        speechService.speak(res.speech_text, 1.0, () => setIsSpeaking(false));
      }
    } catch (err: any) {
      setErrorMessage(err.message || 'Action confirm karne mein samasya aayi.');
    } finally {
      setIsProcessing(false);
    }
  };

  const handleSpeakMessage = (speechText: string) => {
    setIsSpeaking(true);
    speechService.speak(speechText, 1.0, () => setIsSpeaking(false));
  };

  const stopSpeaking = () => {
    speechService.stopSpeaking();
    setIsSpeaking(false);
  };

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
              <h1 className="text-xl font-bold text-textPrimary tracking-tight">Asha Voice Assistant</h1>
              <p className="text-sm text-textSecondary">
                Multilingual Voice Intelligence for Your Tailoring Business
              </p>
            </div>
          </div>

          {/* Wispr Flow Integration Badge & Hint */}
          <div className="flex items-center space-x-2 text-xs bg-accent-subtle text-accent px-3 py-2 rounded-control border border-accent/20">
            <Info className="w-4 h-4 flex-shrink-0" />
            <span>
              <strong>Wispr Flow Ready:</strong> Focus input below &amp; press shortcut (e.g. <code>Fn</code> or <code>Ctrl+Space</code>).
            </span>
          </div>
        </div>
      </div>

      {/* Wispr Flow Detailed Helper Banner */}
      <div className="bg-surfaceMuted rounded-control p-4 border border-borderSubtle text-xs text-textSecondary flex items-start space-x-3 mb-6">
        <ShieldCheck className="w-5 h-5 text-accent flex-shrink-0 mt-0.5" />
        <div>
          <span className="font-semibold text-textPrimary">How Spoken Dictation Works in Asha:</span>
          <p className="mt-0.5">
            1. <strong>Wispr Flow:</strong> Focus the conversational text box and speak freely using Wispr Flow dictation on desktop or mobile.
          </p>
          <p className="mt-0.5">
            2. <strong>Browser Mic Fallback:</strong> Alternatively, click the purple microphone button below to activate instant in-browser Speech Recognition.
          </p>
        </div>
      </div>

      {/* Main Conversation History Stream */}
      <div className="bg-surface rounded-card border border-borderSubtle shadow-subtle p-5 min-h-[380px] max-h-[550px] overflow-y-auto mb-6 space-y-4">
        {messages.map((msg) => {
          const isUser = msg.sender === 'user';
          return (
            <div
              key={msg.id}
              className={`flex flex-col ${isUser ? 'items-end' : 'items-start'}`}
            >
              <div
                className={`max-w-[85%] sm:max-w-[75%] rounded-control p-4 text-sm leading-relaxed transition-all ${
                  isUser
                    ? 'bg-accent text-onAccent rounded-tr-none'
                    : 'bg-background text-textPrimary border border-borderSubtle rounded-tl-none'
                }`}
              >
                {/* Render Markdown text cleanly */}
                <div className="whitespace-pre-wrap">{msg.text}</div>

                {/* Clarification Options pills if ambiguous */}
                {msg.clarificationOptions && msg.clarificationOptions.length > 0 && (
                  <div className="mt-3 pt-3 border-t border-borderSubtle flex flex-wrap gap-2">
                    <span className="text-xs font-semibold text-textSecondary block w-full">Choose:</span>
                    {msg.clarificationOptions.map((opt) => (
                      <button
                        key={opt}
                        onClick={() => handleSend(opt)}
                        className="text-xs font-semibold px-3 py-1.5 rounded-chip bg-accent text-onAccent hover:bg-accent-pressed transition-colors"
                      >
                        {opt}
                      </button>
                    ))}
                  </div>
                )}

                {/* Suggested Quick Replies */}
                {msg.suggestedQuickReplies && msg.suggestedQuickReplies.length > 0 && !activePreview && (
                  <div className="mt-3 pt-3 border-t border-borderSubtle flex flex-wrap gap-2">
                    {msg.suggestedQuickReplies.map((reply) => (
                      <button
                        key={reply}
                        onClick={() => handleSend(reply)}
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
                      <span>Replay</span>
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
            <div className="w-2 h-2 rounded-full bg-accent animate-ping" />
            <span>Asha soch rahi hai (Processing your voice)...</span>
          </div>
        )}

        {/* Error message */}
        {errorMessage && (
          <div className="bg-error-subtle text-error border border-error/20 p-3 rounded-control text-xs flex items-center space-x-2">
            <XCircle className="w-4 h-4 flex-shrink-0" />
            <span>{errorMessage}</span>
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      {/* Structured Confirmation Card (When awaiting user confirmation) */}
      {activePreview && (
        <div className="bg-accent-subtle/50 border-2 border-accent rounded-card p-5 shadow-subtle mb-6 transition-all">
          <div className="flex items-center justify-between mb-3">
            <div className="flex items-center space-x-2 text-accent font-semibold text-sm">
              <CheckCircle2 className="w-5 h-5" />
              <span>Review Before Saving to Database</span>
            </div>
            <button
              onClick={() => setIsEditingPreview(!isEditingPreview)}
              className="text-xs flex items-center space-x-1 text-accent hover:underline font-medium"
            >
              <Edit3 className="w-3.5 h-3.5" />
              <span>{isEditingPreview ? 'Done Editing' : 'Edit Details'}</span>
            </button>
          </div>

          {/* Editable Preview Fields */}
          <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-3 mb-4 text-xs">
            {activePreview.customer_name && (
              <div className="bg-surface p-3 rounded-control border border-borderSubtle">
                <span className="text-textSecondary block">Customer</span>
                <span className="font-semibold text-textPrimary text-sm">{activePreview.customer_name}</span>
              </div>
            )}
            {activePreview.garment_type && (
              <div className="bg-surface p-3 rounded-control border border-borderSubtle">
                <span className="text-textSecondary block">Garment &amp; Specs</span>
                <span className="font-semibold text-textPrimary text-sm">
                  {activePreview.garment_type} ({activePreview.specifications || 'Standard'})
                </span>
              </div>
            )}
            {activePreview.total_amount_rupees !== undefined && (
              <div className="bg-surface p-3 rounded-control border border-borderSubtle">
                <span className="text-textSecondary block">Total Amount</span>
                {isEditingPreview ? (
                  <input
                    type="number"
                    value={editFields.total_amount_rupees || ''}
                    onChange={(e) =>
                      setEditFields({
                        ...editFields,
                        total_amount_rupees: parseFloat(e.target.value) || 0,
                        remaining_dues_rupees:
                          (parseFloat(e.target.value) || 0) - (editFields.advance_payment_rupees || 0),
                      })
                    }
                    className="w-full border border-controlBorder rounded p-1 text-sm font-semibold mt-1"
                  />
                ) : (
                  <span className="font-bold text-accent text-base">₹{activePreview.total_amount_rupees}</span>
                )}
              </div>
            )}
            {activePreview.advance_payment_rupees !== undefined && (
              <div className="bg-surface p-3 rounded-control border border-borderSubtle">
                <span className="text-textSecondary block">Advance Received</span>
                {isEditingPreview ? (
                  <input
                    type="number"
                    value={editFields.advance_payment_rupees || ''}
                    onChange={(e) =>
                      setEditFields({
                        ...editFields,
                        advance_payment_rupees: parseFloat(e.target.value) || 0,
                        remaining_dues_rupees:
                          (editFields.total_amount_rupees || 0) - (parseFloat(e.target.value) || 0),
                      })
                    }
                    className="w-full border border-controlBorder rounded p-1 text-sm font-semibold mt-1"
                  />
                ) : (
                  <span className="font-bold text-success text-base">₹{activePreview.advance_payment_rupees}</span>
                )}
              </div>
            )}
            {activePreview.remaining_dues_rupees !== undefined && (
              <div className="bg-surface p-3 rounded-control border border-borderSubtle">
                <span className="text-textSecondary block">Remaining Dues</span>
                <span className="font-bold text-error text-base">₹{activePreview.remaining_dues_rupees}</span>
              </div>
            )}
            {activePreview.delivery_day_display && (
              <div className="bg-surface p-3 rounded-control border border-borderSubtle">
                <span className="text-textSecondary block">Delivery Scheduled</span>
                <span className="font-semibold text-textPrimary text-sm">{activePreview.delivery_day_display}</span>
              </div>
            )}
            {activePreview.labour_hours !== undefined && (
              <div className="bg-surface p-3 rounded-control border border-borderSubtle">
                <span className="text-textSecondary block">Labour Logged</span>
                <span className="font-semibold text-textPrimary text-sm">{activePreview.labour_hours} Hours</span>
              </div>
            )}
            {activePreview.material_expense_rupees !== undefined && (
              <div className="bg-surface p-3 rounded-control border border-borderSubtle">
                <span className="text-textSecondary block">Material Expense</span>
                <span className="font-semibold text-textPrimary text-sm">₹{activePreview.material_expense_rupees}</span>
              </div>
            )}
          </div>

          {/* Action Buttons: Confirm, Correct, Cancel */}
          <div className="flex flex-wrap items-center gap-3">
            <button
              onClick={() => handleConfirmAction(true)}
              disabled={isProcessing}
              className="flex-1 min-h-[52px] bg-accent hover:bg-accent-pressed text-onAccent font-semibold px-6 py-3 rounded-control shadow-subtle flex items-center justify-center space-x-2 transition-all active:scale-95"
            >
              <CheckCircle2 className="w-5 h-5" />
              <span>Haan, Save Kar Do (Confirm)</span>
            </button>
            <button
              onClick={() => handleConfirmAction(false)}
              disabled={isProcessing}
              className="min-h-[52px] bg-surface text-error border border-error/30 hover:bg-error-subtle font-semibold px-6 py-3 rounded-control flex items-center justify-center space-x-2 transition-all"
            >
              <XCircle className="w-5 h-5" />
              <span>Mat Save Karo (Cancel)</span>
            </button>
          </div>
        </div>
      )}

      {/* Spoken Audio Controls & Status Bar */}
      {isSpeaking && (
        <div className="flex items-center justify-between bg-surface p-3 rounded-control border border-borderSubtle shadow-subtle mb-4">
          <div className="flex items-center space-x-2 text-accent text-sm font-medium">
            <Volume2 className="w-4 h-4 animate-bounce" />
            <span>Asha is speaking...</span>
          </div>
          <button
            onClick={stopSpeaking}
            className="text-xs text-textSecondary hover:text-textPrimary flex items-center space-x-1"
          >
            <VolumeX className="w-4 h-4" />
            <span>Stop Audio</span>
          </button>
        </div>
      )}

      {/* Live Voice Listening Pulse & Status Banner */}
      {isListening && (
        <div className="bg-accent/10 border-2 border-accent rounded-card p-4 shadow-subtle mb-4 transition-all">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div className="flex items-center space-x-3">
              {/* Dynamic 6-Bar Audio Waveform Visualizer */}
              <div className="flex items-end space-x-1 h-7 px-1.5 py-1 bg-surface rounded-control border border-accent/30">
                {[0.6, 1.2, 0.9, 1.4, 0.8, 1.1].map((mult, idx) => {
                  const h = Math.max(4, Math.min(22, Math.round((Math.max(audioVolume, 8) * mult) / 3.5)));
                  return (
                    <div
                      key={idx}
                      className="w-1.5 bg-accent rounded-full transition-all duration-75"
                      style={{ height: `${h}px` }}
                    />
                  );
                })}
              </div>

              <div>
                <div className="flex items-center space-x-2">
                  <span className="text-xs font-bold text-accent uppercase tracking-wider">
                    Listening... Aapki awaaz sun rahe hain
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
                      Boliye (jaise: "sunita ka gala 450"). Bolte hi auto-send hoga.
                    </span>
                  )}
                </p>
              </div>
            </div>

            <button
              onClick={() => {
                recognizerRef.current?.stop();
                setIsListening(false);
                const spokenText = (latestTranscriptRef.current || inputTranscript).trim();
                if (spokenText) {
                  handleSend(spokenText);
                }
              }}
              className="text-xs font-semibold px-4 py-2.5 rounded-control bg-accent text-onAccent hover:bg-accent-pressed transition-colors shadow-subtle flex items-center justify-center space-x-1.5"
            >
              <Send className="w-3.5 h-3.5" />
              <span>Done (Bhejo)</span>
            </button>
          </div>
        </div>
      )}

      {/* Voice Language Selector */}
      <div className="flex items-center justify-between mb-2 px-1">
        <span className="text-xs text-textSecondary font-medium">Mic Dialect / Language:</span>
        <div className="flex items-center space-x-2">
          <button
            type="button"
            onClick={() => setVoiceLanguage('en-IN')}
            className={`text-xs px-3 py-1 rounded-chip font-medium transition-colors ${
              voiceLanguage === 'en-IN'
                ? 'bg-accent text-onAccent font-semibold'
                : 'bg-surface text-textSecondary border border-controlBorder hover:bg-surfaceMuted'
            }`}
          >
            Hinglish / Roman (en-IN)
          </button>
          <button
            type="button"
            onClick={() => setVoiceLanguage('hi-IN')}
            className={`text-xs px-3 py-1 rounded-chip font-medium transition-colors ${
              voiceLanguage === 'hi-IN'
                ? 'bg-accent text-onAccent font-semibold'
                : 'bg-surface text-textSecondary border border-controlBorder hover:bg-surfaceMuted'
            }`}
          >
            हिन्दी (hi-IN)
          </button>
        </div>
      </div>

      {/* Input Section: Large 64-Unit Microphone + Wispr-focused text input */}
      <div className="bg-surface rounded-card p-4 border border-borderSubtle shadow-subtle flex flex-col sm:flex-row items-center gap-4">
        {/* Prominent 64-unit Mic button per theme contract */}
        <button
          onClick={toggleListening}
          className={`w-16 h-16 rounded-full flex items-center justify-center text-onAccent transition-all shadow-subtle flex-shrink-0 ${
            isListening
              ? 'bg-error voice-listening-pulse'
              : 'bg-accent hover:bg-accent-pressed active:scale-95'
          }`}
          title={isListening ? 'Stop listening' : 'Start browser voice recording'}
          aria-label={isListening ? 'Stop listening' : 'Start browser voice recording'}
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
                  ? 'Listening... Bolte rahiye...'
                  : 'Boliye ya Wispr Flow se dictate karein (e.g. Neha ka Diwali wala suit...)'
              }
              className="w-full min-h-[52px] bg-surface border border-controlBorder rounded-control px-4 text-sm text-textPrimary placeholder:text-textDisabled focus:outline-none focus:ring-2 focus:ring-accent transition-all"
            />
          </div>

          <button
            onClick={() => handleSend()}
            disabled={!inputTranscript.trim() || isProcessing}
            className="min-h-[52px] px-5 rounded-control bg-accent hover:bg-accent-pressed disabled:bg-surfaceMuted disabled:text-textDisabled text-onAccent font-semibold shadow-subtle transition-all flex items-center justify-center space-x-1"
            aria-label="Send message"
          >
            <Send className="w-5 h-5" />
            <span className="hidden sm:inline">Bhejo</span>
          </button>
        </div>
      </div>

      {/* Suggested Voice Scenarios Chips */}
      <div className="mt-8">
        <h2 className="text-xs font-semibold text-textSecondary uppercase tracking-wider mb-3">
          Suggested Voice Workflows &amp; Queries (Click to Test)
        </h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
          {suggestedCommands.map((cmd) => (
            <button
              key={cmd.prompt}
              onClick={() => handleSend(cmd.prompt)}
              className="text-left p-3 rounded-control bg-surface hover:bg-accent-subtle border border-borderSubtle transition-all group"
            >
              <div className="flex items-center justify-between mb-1">
                <span className="text-[11px] font-semibold text-accent">{cmd.category}</span>
                <Mic className="w-3 h-3 text-textDisabled group-hover:text-accent" />
              </div>
              <p className="text-xs text-textPrimary leading-snug line-clamp-2">
                "{cmd.prompt}"
              </p>
            </button>
          ))}
        </div>
      </div>
    </div>
  );
};
