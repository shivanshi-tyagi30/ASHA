"""End-to-end voice-only entry with simulated ASR/TTS, plus real API persistence checks."""
import os
from playwright.sync_api import sync_playwright, expect

base = os.getenv('ASHA_URL', 'http://127.0.0.1:5175')
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH', '/usr/bin/chromium'), headless=True, args=['--no-sandbox'])
    context = browser.new_context(viewport={'width': 390, 'height': 844}, reduced_motion='reduce')
    context.add_init_script('''
        localStorage.setItem('asha.language', localStorage.getItem('asha.language') || 'English');
        window.__speechQueue = [];
        window.__micStarts = 0;
        window.__spoken = [];
        speechSynthesis.getVoices = () => [];
        speechSynthesis.speak = utterance => {
            window.__spoken.push(utterance.text);
            setTimeout(() => utterance.onend?.(), 20);
        };
        window.SpeechRecognition = class {
            start() {
                window.__micStarts++;
                this.cancelled = false;
                if (window.__denyMic) {
                    this.onerror?.({error: 'not-allowed'});
                    this.onend?.();
                    return;
                }
                const text = window.__speechQueue.shift();
                if (!text) return;
                setTimeout(() => {
                    if (this.cancelled) return;
                    const result = [{transcript: text}];
                    result.isFinal = true;
                    this.onresult?.({results: [result]});
                    this.onend?.();
                }, 40);
            }
            stop() { this.onend?.(); }
            abort() { this.cancelled = true; }
        };
    ''')
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.goto(base)
    expect(page.get_by_role('heading', name='Tell me, I’m here to help.')).to_be_visible()
    mic = page.get_by_role('button', name='Speak to Asha', exact=True)
    box = mic.bounding_box()
    assert box and box['width'] >= 144 and abs(box['width'] - box['height']) < 1
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    expect(page.get_by_text('Work left', exact=True)).to_be_visible()
    page.screenshot(path='/tmp/asha-simple-home-phone.png', full_page=True)
    for width in (768, 1440):
        page.set_viewport_size({'width': width, 'height': 1000})
        expect(mic).to_be_visible()
        if width == 1440:
            page.screenshot(path='/tmp/asha-simple-home-desktop.png', full_page=True)
    page.set_viewport_size({'width': 390, 'height': 844})
    # One tap, then only speech: Asha asks, hears full details, reads back, hears yes.
    page.evaluate('''window.__speechQueue = [
        'Naya order',
        'Rani Browser ka blouse 1000 rupaye, Friday, 200 advance, chest 36 inches, waist 30 inches, address 12 Gandhi Road, phone 9876543210',
        'haan'
    ]''')
    mic.click()
    expect(page.get_by_role('log')).to_contain_text('Saved Rani Browser’s Blouse.', timeout=20000)
    assert page.evaluate('window.__micStarts') == 3
    assert page.evaluate('window.__speechQueue.length') == 0
    assert any('waist: 30 inch' in text for text in page.evaluate('window.__spoken'))
    page.screenshot(path='/tmp/asha-spoken-order-phone.png', full_page=True)
    customers = page.request.get(base + '/api/customers').json()
    customer = next(c for c in customers if c['name'] == 'Rani Browser')
    detail = page.request.get(base + f"/api/customers/{customer['id']}").json()
    assert detail['address'] == '12 Gandhi Road'
    assert detail['measurements']['waist'] == 30
    pending = page.request.get(base + '/api/orders?status=pending').json()
    order = next(o for o in pending if o['customer_id'] == customer['id'])
    assert order['remaining_dues_rupees'] == 800
    page.goto(base + '/#customers')
    expect(page.get_by_role('heading', name='Rani Browser', exact=True)).to_be_visible()
    page.goto(base + '/#orders')
    expect(page.get_by_text(order['order_number'], exact=True)).to_be_visible()
    print('PASS one-tap voice-only order, customer, address, measurements, payment and both pages')
    # A user can ask a business question through the same entry point.
    page.goto(base)
    page.evaluate("window.__speechQueue = ['Mere kitne paise baaki hain?']")
    page.get_by_role('button', name='Speak to Asha', exact=True).click()
    page.wait_for_function('window.__spoken.some(text => text.includes("money to collect, not cash received"))')
    starts = page.evaluate('window.__micStarts')
    page.wait_for_timeout(900)
    assert page.evaluate('window.__micStarts') == starts
    print('PASS same microphone answers a business question and stops after the answer')
    # Pause after the question is read, before the scheduled listening resumes.
    page.goto(base)
    page.evaluate("window.__speechQueue = ['Naya order']")
    page.get_by_role('button', name='Speak to Asha', exact=True).click()
    page.wait_for_function('window.__spoken.some(text => text.includes("Who is this order for?"))')
    page.get_by_role('button', name='Pause', exact=True).click()
    page.wait_for_timeout(1000)
    assert page.evaluate('window.__micStarts') == 1
    print('PASS Pause prevents the next microphone turn')
    # Permission errors must stop, without any automatic repeated permission requests.
    page.goto(base)
    page.evaluate("window.__speechQueue = ['Naya order']; window.__denyMic = true")
    page.get_by_role('button', name='Speak to Asha', exact=True).click()
    expect(page.get_by_text('I could not hear you.', exact=False)).to_be_visible()
    starts = page.evaluate('window.__micStarts')
    page.wait_for_timeout(900)
    assert page.evaluate('window.__micStarts') == starts
    print('PASS microphone permission failure stops the conversation instead of retrying forever')
    page.goto(base)
    page.evaluate("localStorage.setItem('asha.language', 'Hindi')")
    page.reload()
    expect(page.get_by_text('बाकी काम', exact=True)).to_be_visible()
    page.screenshot(path='/tmp/asha-simple-home-hindi-phone.png', full_page=False)
    assert not errors, errors
    browser.close()
