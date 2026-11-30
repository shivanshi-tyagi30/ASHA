"""Browser regression for the voice UI. Uses fictional data and simulated ASR/audio only."""
import os
from playwright.sync_api import sync_playwright, expect

base = os.getenv('ASHA_URL', 'http://127.0.0.1:5173')
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH', '/usr/bin/chromium'), headless=True, args=['--no-sandbox'])
    context = browser.new_context(viewport={'width': 390, 'height': 844}, reduced_motion='reduce')
    context.add_init_script("""
        localStorage.setItem('asha.language', 'Hindi');
        window.__spoken = [];
        speechSynthesis.getVoices = () => [];
        speechSynthesis.speak = utterance => {
            window.__spoken.push({text: utterance.text, language: utterance.lang});
            setTimeout(() => utterance.onend?.(), 10);
        };
        window.SpeechRecognition = class {
            start() {
                if (window.__micDenied) {
                    this.onerror({error: 'not-allowed'});
                    this.onend();
                    return;
                }
                const result = [{transcript: window.__nextSpeech || 'नया काम'}];
                result.isFinal = true;
                this.onresult({results: [result]});
                this.onend();
            }
            stop() { this.onend?.(); }
            abort() {}
        };
    """)
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.goto(base + '/#voice')
    expect(page.get_by_role('heading', name='आशा से बात कीजिए')).to_be_visible()
    expect(page.get_by_role('button', name='बोलने के लिए माइक दबाइए', exact=True)).to_be_in_viewport()
    print('PASS: the existing microphone is brought into view on phone entry')
    page.get_by_role('button', name='तरीका सुनिए').click()
    page.wait_for_function('window.__spoken.length > 0')
    assert page.evaluate('window.__spoken.at(-1).language') == 'hi-IN'
    print('PASS: Hindi UI and spoken instructions')

    def send(text):
        page.locator('#voiceInput').fill(text)
        page.get_by_role('button', name='बात भेजिए', exact=True).click()

    send('Naya order')
    expect(page.locator('main')).to_contain_text('यह काम किस ग्राहक का है?')
    send('Neha Sharma')
    expect(page.locator('main')).to_contain_text('क्या बनाना है?')
    send('Suit')
    expect(page.locator('main')).to_contain_text('कुल कितने रुपये तय हुए हैं?')
    send('850')
    expect(page.locator('main')).to_contain_text('किस दिन?')
    send('kal')
    expect(page.get_by_text('क्या यह सही है?', exact=True)).to_be_visible()
    page.reload()
    expect(page.get_by_text('क्या यह सही है?', exact=True)).to_be_visible()
    page.close()
    page = context.new_page()
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.goto(base + '/#voice')
    expect(page.get_by_text('क्या यह सही है?', exact=True)).to_be_visible()
    print('PASS: unfinished draft survives closing the browser tab')
    page.get_by_role('button', name='हाँ, सेव कर दो', exact=True).click()
    expect(page.get_by_text('क्या यह सही है?', exact=True)).to_have_count(0)
    print('PASS: guided Hindi order, reload, explicit confirmation')

    send('Neha ke paise kal yaad dila dena')
    expect(page.locator('main')).to_contain_text('कितने बजे?')
    send('subah nau baje')
    expect(page.get_by_text('क्या यह सही है?', exact=True)).to_be_visible()
    page.get_by_role('button', name='हाँ, सेव कर दो', exact=True).click()
    expect(page.locator('main')).to_contain_text('ग्राहक को कोई संदेश नहीं भेजा')
    print('PASS: reminder time clarification and no automatic customer message')

    requests = []
    page.on('request', lambda r: requests.append(r.url) if '/voice/turn' in r.url else None)
    page.evaluate('window.__micDenied = true')
    page.get_by_role('button', name='बोलने के लिए माइक दबाइए', exact=True).click()
    expect(page.get_by_role('alert')).to_contain_text('माइक्रोफ़ोन')
    assert not requests
    print('PASS: microphone denial causes no submission and typing remains available')

    page.evaluate('window.__micDenied = false; window.__nextSpeech = "Mere kitne paise baaki hain?"')
    page.get_by_text('बोलने की पसंद', exact=True).click()
    expect(page.get_by_role('checkbox')).to_be_checked()
    page.get_by_role('button', name='बोलने के लिए माइक दबाइए', exact=True).click()
    page.wait_for_function('window.__spoken.some(s => s.text.includes("अभी मिले नहीं"))')
    assert len(requests) == 1
    assert page.locator('#voiceInput').input_value() == ''
    print('PASS: default automatic send submits one final transcript and speaks grounded dues')

    # Simulate cloud TTS being configured but failing; browser speech must still finish.
    page.route('**/api/voice/capabilities', lambda route: route.fulfill(json={'cloud_speech_configured': True}))
    page.route('**/api/voice/speak', lambda route: route.fulfill(status=503, json={'detail': 'temporarily unavailable'}))
    page.reload()
    page.get_by_role('button', name='तरीका सुनिए').click()
    page.wait_for_function('window.__spoken.length > 0')
    print('PASS: cloud speech failure falls back to browser speech')

    page.locator('#replyLanguage').select_option('English')
    expect(page.get_by_role('heading', name='Talk to Asha')).to_be_visible()
    page.goto(base + '/#customers')
    page.get_by_role('button', name='New customer', exact=False).click()
    dialog = page.get_by_role('dialog')
    expect(dialog).to_be_visible()
    expect(dialog.get_by_placeholder('Bust', exact=True)).to_have_value('')
    expect(dialog.get_by_placeholder('Waist', exact=True)).to_have_value('')
    print('PASS: new customer measurements are blank, not made up')
    assert dialog.evaluate('element => element.contains(document.activeElement)')
    page.keyboard.press('Escape')
    expect(dialog).to_have_count(0)
    print('PASS: modal keyboard focus and Escape dismissal')
    assert not errors, errors
    page.goto(base + '/#voice')
    page.locator('#replyLanguage').select_option('Hindi')
    page.screenshot(path=os.getenv('ASHA_VOICE_SCREENSHOT', '/tmp/asha-voice-hindi.png'), full_page=True)
    browser.close()
