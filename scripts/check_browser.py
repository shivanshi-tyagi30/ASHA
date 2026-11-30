"""Exercise the fictional single-user demo; run against a disposable database only.
Requires Python Playwright and Chromium. ASHA_URL and CHROMIUM_PATH override defaults.
"""
import json
import os
from playwright.sync_api import sync_playwright, expect

base = os.getenv('ASHA_URL', 'http://127.0.0.1:5173')
with sync_playwright() as playwright:
    browser = playwright.chromium.launch(
        executable_path=os.getenv('CHROMIUM_PATH', '/usr/bin/chromium'), headless=True,
        args=['--no-sandbox'],
    )
    context = browser.new_context(viewport={'width': 390, 'height': 844}, reduced_motion='reduce')
    context.add_init_script("localStorage.setItem('asha.language', 'English')")
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    for width in [390, 768, 1440]:
        page.set_viewport_size({'width': width, 'height': 900})
        for tab in ['dashboard', 'orders', 'customers', 'finance', 'analytics', 'reminders', 'settings', 'voice']:
            page.goto(f'{base}/#{tab}')
            page.wait_for_timeout(200)
            assert page.locator('main').inner_text().strip(), f'Empty page: {tab}'
            overflow = page.evaluate('document.documentElement.scrollWidth > innerWidth')
            print(json.dumps({'page': tab, 'width': width, 'horizontal_overflow': overflow}), flush=True)
            if width == 390:
                assert not overflow

    page.set_viewport_size({'width': 390, 'height': 844})
    page.goto(f'{base}/#voice')
    orders_before = context.request.get(f'{base}/api/orders').json()

    def send(text):
        page.locator('#voiceInput').fill(text)
        page.get_by_role('button', name='Send message', exact=True).click()

    def confirm():
        button = page.get_by_role('button', name='Yes, save', exact=True)
        expect(button).to_be_enabled()
        button.click()
        expect(page.get_by_text('Is this correct?', exact=True)).to_have_count(0)

    send('Neha ka Diwali wala suit phir se banana hai, full sleeves, ₹850, Saturday delivery, ₹300 advance mila hai.')
    page.get_by_role('button', name='Neha Sharma', exact=True).first.click()
    expect(page.get_by_text('Is this correct?', exact=True)).to_be_visible()
    page.reload()
    expect(page.get_by_text('Is this correct?', exact=True)).to_be_visible()
    print('PASS: draft and session survive reload', flush=True)

    page.get_by_role('button', name='Change details', exact=True).click()
    page.get_by_label('Total amount in rupees').fill('900')
    page.get_by_role('button', name='Done', exact=True).click()
    expect(page.get_by_text('₹900', exact=True)).to_be_visible()
    page.get_by_role('button', name='Change details', exact=True).click()
    page.get_by_label('Total amount in rupees').fill('850')
    page.get_by_role('button', name='Done', exact=True).click()
    print('PASS: Done Editing retains the edited fields', flush=True)

    # Simulate loss of the response AFTER the backend commits the confirmed order.
    def drop_confirmation_response(route):
        response = route.fetch()
        assert response.ok
        route.abort('failed')

    page.route('**/api/voice/confirm', drop_confirmation_response)
    page.get_by_role('button', name='Yes, save', exact=True).click()
    expect(page.get_by_role('button', name='Retry previous request', exact=True)).to_be_visible()
    page.unroute('**/api/voice/confirm')
    page.reload()
    page.get_by_role('button', name='Retry previous request', exact=True).click()
    expect(page.get_by_role('button', name='Retry previous request', exact=True)).to_have_count(0)
    orders_after = context.request.get(f'{base}/api/orders').json()
    assert len(orders_after) == len(orders_before) + 1
    created_ids = {o['id'] for o in orders_after} - {o['id'] for o in orders_before}
    order_id = created_ids.pop()
    print('PASS: lost confirmation response, reload and retry create exactly one order', flush=True)

    send('Neha ka suit ho gaya, teen ghante lage aur ₹150 material mein kharch hue.')
    confirm()
    send('Neha ne ₹250 aur de diye.')
    expect(page.get_by_text('Is this correct?', exact=True)).to_be_visible()
    send('Nahi, 200 tha')
    expect(page.get_by_text('₹200', exact=True).last).to_be_visible()
    confirm()
    order = context.request.get(f'{base}/api/orders/{order_id}').json()
    payments = context.request.get(f'{base}/api/finance/payments').json()
    assert order['total_amount_rupees'] == 850
    assert order['remaining_dues_rupees'] == 350
    assert order['material_expense_rupees'] == 150
    assert order['labour_hours'] == 3
    assert order['earnings_after_material_costs_rupees'] == 700
    assert sum(p['amount_rupees'] for p in payments if p['order_id'] == order_id) == 500
    print('PASS: full Neha order, completion, corrected payment and earnings scenario', flush=True)

    # Simulate a recognizer end event to test UI behavior without claiming real speech accuracy.
    page.add_init_script("""
        window.SpeechRecognition = class {
            start() {
                const result = [{transcript: 'Neha Sharma ka suit 850'}];
                result.isFinal = true;
                this.onresult({results: [result]});
                this.onend();
            }
            stop() { this.onend?.(); }
            abort() {}
        };
    """)
    page.evaluate("localStorage.setItem('asha.draft.v1.voiceConversation', 'false')")
    page.reload()
    voice_requests = []
    page.on('request', lambda request: voice_requests.append(request.url) if '/voice/turn' in request.url else None)
    page.get_by_role('button', name='Start browser voice recording', exact=True).click()
    expect(page.locator('#voiceInput')).to_have_value('Neha Sharma ka suit 850')
    assert not voice_requests
    print('PASS: simulated dictation end fills the input in optional manual-send mode', flush=True)

    assert page.locator('main > div').evaluate('e => getComputedStyle(e).animationName') == 'none'
    page.evaluate('window.scrollTo(0, 0)')
    page.screenshot(path=os.getenv('ASHA_SCREENSHOT', '/tmp/asha-verified-mobile.png'), full_page=True)
    assert not errors, errors
    print('PASS: reduced motion; no browser runtime errors', flush=True)
    browser.close()
