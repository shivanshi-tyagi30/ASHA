"""Short, grounded replies in English, Hindi and Hinglish. No AI-generated financial facts."""
import datetime as dt
from schemas import VoiceTurnResponse


def language_name(value):
    return {'hi-IN': 'Hindi', 'en-IN': 'English', 'Hindi': 'Hindi', 'English': 'English', 'Hinglish': 'Hinglish'}.get(value, 'Hinglish')


def money(value):
    return f'{float(value or 0):,.2f}'.rstrip('0').rstrip('.')


def friendly_date(value, language, include_time=False):
    try:
        date = dt.datetime.fromisoformat(value)
        months = ['जनवरी', 'फ़रवरी', 'मार्च', 'अप्रैल', 'मई', 'जून', 'जुलाई', 'अगस्त', 'सितंबर', 'अक्टूबर', 'नवंबर', 'दिसंबर']
        days = ['सोमवार', 'मंगलवार', 'बुधवार', 'गुरुवार', 'शुक्रवार', 'शनिवार', 'रविवार']
        if language == 'Hindi':
            label = f'{days[date.weekday()]}, {date.day} {months[date.month - 1]}'
            if include_time:
                period = 'सुबह' if date.hour < 12 else 'दोपहर' if date.hour < 17 else 'शाम'
                label += f', {period} {date.hour % 12 or 12}' + (f':{date.minute:02d}' if date.minute else '') + ' बजे'
            return label
        return date.strftime('%A, %d %B') + (date.strftime(', %I:%M %p') if include_time else '')
    except (ValueError, TypeError):
        return str(value)


QUESTIONS = {
    'learn_vocabulary': ('Please describe this design so I can remember it.', 'इस डिज़ाइन के बारे में बताइए, ताकि मैं याद रख सकूँ।', 'Is design ke baare mein batayein, taaki main yaad rakh sakoon.'),
    'ask_current_price': ('What is the current price?', 'अभी कितने रुपये लेती हैं?', 'Abhi kitne rupaye leti hain?'),
    'ask_new_price': ('What price are you considering?', 'कितने रुपये लेने का सोच रही हैं?', 'Kitne rupaye lene ka soch rahi hain?'),
    'whatif_missing_data': ('There is not enough similar work in your records to estimate a monthly change.', 'ऐसे पुराने काम की जानकारी कम है। महीने की कमाई का अंदाज़ा अभी नहीं बता सकती।', 'Aise purane kaam ki jaankari kam hai. Mahine ki kamai ka andaaza abhi nahi bata sakti.'),
    'ask_quantity': ('How many garments?', 'कितने कपड़ों का काम है?', 'Kitne kapdon ka kaam hai?'),
    'multiple_garments': ('Please book one garment at a time. I can check the time needed for a group of garments.', 'एक बार में एक कपड़े का काम दर्ज कीजिए। कई कपड़ों के काम में समय कितना लगेगा, वह पूछ सकती हैं।', 'Ek baar mein ek kapde ka kaam darj karein. Kai kapdon ke kaam mein samay kitna lagega, woh pooch sakti hain.'),
    'ask_working_hours': ('How many hours can you work each day, from zero to 24?', 'रोज़ कितने घंटे काम कर सकती हैं? शून्य से चौबीस तक बताइए।', 'Roz kitne ghante kaam kar sakti hain? Zero se 24 tak batayein.'),
    'ask_working_days': ('How many days do you work each week, from one to seven?', 'हफ़्ते में कितने दिन काम करती हैं? एक से सात तक बताइए।', 'Hafte mein kitne din kaam karti hain? Ek se saat tak batayein.'),
    'ask_customer': ('Who is this order for?', 'यह काम किस ग्राहक का है?', 'Yeh kaam kis customer ka hai?'),
    'ask_garment': ('What are you making? For example, a suit or blouse.', 'क्या बनाना है? जैसे सूट या ब्लाउज़।', 'Kya banana hai? Jaise suit ya blouse.'),
    'ask_amount': ('What is the agreed total price?', 'कुल कितने रुपये तय हुए हैं?', 'Kul kitne rupaye tay hue hain?'),
    'clarify_amount': ('Please say one agreed total price.', 'एक तय रकम बताइए। कुल कितने रुपये?', 'Ek tay rakam batayein. Kul kitne rupaye?'),
    'ask_day': ('Which day? You can say tomorrow or Friday.', 'किस दिन? जैसे कल या शुक्रवार।', 'Kis din? Jaise kal ya Friday.'),
    'ask_future_day': ('That time has passed. Please choose a future day.', 'वह समय बीत चुका है। आगे का दिन बताइए।', 'Woh samay beet chuka hai. Aage ka din batayein.'),
    'ask_time': ('What time? Please say morning or evening, for example 9 AM.', 'कितने बजे? सुबह या शाम भी बताइए। जैसे सुबह नौ बजे।', 'Kitne baje? Subah ya shaam bhi batayein, jaise subah 9 baje.'),
    'ask_refund': ('How much money have you actually returned? Say zero if none.', 'आपने कितने रुपये वापस दिए? नहीं दिए तो शून्य कहिए।', 'Kitne rupaye wapas diye? Nahi diye toh zero kahiye.'),
    'ask_material': ('How much will the materials cost? Say zero if none.', 'सामान पर कितने रुपये लगेंगे? नहीं लगेंगे तो शून्य कहिए।', 'Samaan par kitne rupaye lagenge? Nahi lagenge toh zero kahiye.'),
    'ask_hours': ('How many hours will the work take?', 'काम में कितने घंटे लगेंगे?', 'Kaam mein kitne ghante lagenge?'),
    'ask_rate': ('How much would you like to earn per working hour?', 'आप हर घंटे कितने रुपये कमाना चाहती हैं?', 'Har ghante kitne rupaye kamana chahti hain?'),
    'clarify_payment_amount': ('How much money did you receive?', 'कितने रुपये मिले?', 'Kitne rupaye mile?'),
    'clarify_expense_amount': ('How much did you spend?', 'कितने रुपये खर्च हुए?', 'Kitne rupaye kharch hue?'),
    'order_not_found': ('I could not find that open order. Please tell me the customer and order.', 'वह खुला काम नहीं मिला। ग्राहक और काम बताइए।', 'Woh khula kaam nahi mila. Customer aur kaam batayein.'),
    'invalid_payment': ('The amount must be more than zero and no more than what is due. Please correct it.', 'रकम शून्य से ज़्यादा और बकाया से कम या बराबर होनी चाहिए। सही रकम बताइए।', 'Rakam zero se zyada aur baaki rakam se kam ya barabar honi chahiye. Sahi rakam batayein.'),
    'cancel': ('Not saved. Your business records are unchanged.', 'सेव नहीं किया। आपके हिसाब में बदलाव नहीं हुआ।', 'Save nahi kiya. Aapke hisaab mein badlav nahi hua.'),
    'unknown': ('Tell me what you need: a new order, money received, an expense, or deliveries. I can ask one question at a time.', 'बताइए: नया काम, मिले हुए पैसे, खर्च, या डिलीवरी। मैं एक-एक सवाल पूछ लूँगी।', 'Batayein: naya kaam, mile hue paise, kharch, ya delivery. Main ek-ek sawaal pooch loongi.'),
    'error': ('I could not finish that. Your request is kept here. Please try again.', 'यह काम पूरा नहीं हो पाया। आपकी बात यहाँ रखी है। फिर कोशिश कीजिए।', 'Yeh kaam poora nahi hua. Aapki baat yahan rakhi hai. Phir koshish karein.'),
    'clarification_required': ('Please answer the question first. Nothing has been saved yet.', 'पहले सवाल का जवाब दीजिए। अभी कुछ सेव नहीं हुआ।', 'Pehle sawaal ka jawab dein. Abhi kuch save nahi hua.'),
}


def present(response: VoiceTurnResponse, language: str) -> VoiceTurnResponse:
    language = language_name(language)
    index = {'English': 0, 'Hindi': 1, 'Hinglish': 2}[language]
    p = response.structured_preview or {}
    intent = response.detected_intent
    text = None
    yes = ('Shall I save?', 'सेव कर दूँ?', 'Save kar doon?')[index]
    name = p.get('customer_name', '')
    if response.state == 'awaiting_confirmation':
        if 'total_amount_rupees' in p:
            total, advance, dues = (money(p.get(k)) for k in ('total_amount_rupees', 'advance_payment_rupees', 'remaining_dues_rupees'))
            day = friendly_date(p['delivery_date'], language) if p.get('delivery_date') else p.get('delivery_day_display', '')
            if p.get('delivery_is_estimate'):
                day = ('suggested date: ', 'सुझाई हुई तारीख: ', 'sujhayi hui tareekh: ')[index] + day
            text = (f'{name}: {p.get("garment_type", "order")}. Total ₹{total}; received ₹{advance}; due ₹{dues}. Delivery: {day}. {yes}',
                f'{name}: {p.get("garment_type", "काम")}। कुल {total} रुपये। मिले {advance} रुपये। बाकी {dues} रुपये। डिलीवरी: {day}। {yes}',
                f'{name}: {p.get("garment_type", "kaam")}. Kul ₹{total}; mile ₹{advance}; baaki ₹{dues}. Delivery: {day}. {yes}')[index]
        elif 'payment_amount_rupees' in p:
            amount, due = money(p['payment_amount_rupees']), money(p.get('remaining_dues_rupees'))
            text = (f'{name}: ₹{amount} received. ₹{due} will remain due. {yes}', f'{name}: {amount} रुपये मिले। {due} रुपये बाकी रहेंगे। {yes}', f'{name}: ₹{amount} mile. ₹{due} baaki rahenge. {yes}')[index]
        elif 'material_expense_rupees' in p and 'labour_hours' in p:
            text = (f'{name}: work finished. {p["labour_hours"]} hours; materials ₹{money(p["material_expense_rupees"])}. {yes}', f'{name}: काम पूरा। {p["labour_hours"]} घंटे लगे। सामान का खर्च {money(p["material_expense_rupees"])} रुपये। {yes}', f'{name}: kaam poora. {p["labour_hours"]} ghante; samaan ₹{money(p["material_expense_rupees"])}. {yes}')[index]
        elif 'amount_rupees' in p:
            text = (f'Expense: ₹{money(p["amount_rupees"])}. {yes}', f'खर्च: {money(p["amount_rupees"])} रुपये। {yes}', f'Kharch: ₹{money(p["amount_rupees"])}. {yes}')[index]
        elif intent == 'wf_customer':
            text = (f'Customer: {name}. {yes}', f'ग्राहक: {name}। {yes}', f'Customer: {name}. {yes}')[index]
        elif intent == 'learn_vocabulary':
            text = (f'Remember “{p.get("term") }” as “{p.get("description")}”?', f'“{p.get("term")}” का मतलब “{p.get("description")}” याद रख लूँ?', f'“{p.get("term")}” ka matlab “{p.get("description")}” yaad rakh loon?')[index]
        elif intent in ('wf_reminder', 'wf_reschedule'):
            due = friendly_date(p['due_date'], language, include_time=True)
            subject = name or p.get('message', '')
            text = (f'{"Remind you" if intent == "wf_reminder" else "Move delivery"}: {subject}. {due}, India time. {yes}', f'{"याद दिलाना" if intent == "wf_reminder" else "डिलीवरी बदलना"}: {subject}। {due}, भारतीय समय। {yes}', f'{"Yaad dilana" if intent == "wf_reminder" else "Delivery badalna"}: {subject}. {due}, India time. {yes}')[index]
        elif intent == 'wf_profile':
            label = {'daily_availability_hours': ('Working hours per day', 'रोज़ काम के घंटे', 'Roz kaam ke ghante'), 'working_days_per_week': ('Working days per week', 'हफ़्ते में काम के दिन', 'Hafte mein kaam ke din'), 'desired_hourly_earnings_rupees': ('Target rupees per hour', 'हर घंटे की कमाई का लक्ष्य', 'Har ghante ki kamai ka lakshya')}[p['field']][index]
            text = f'{label}: {money(p["value"])}. {yes}'
        elif intent == 'wf_cancel_order':
            text = (f'Cancel {name}\'s order {p.get("order_number")}? Returned: ₹{money(p.get("refund_amount_rupees"))}. This does not send money.', f'{name} का काम {p.get("order_number")} रद्द कर दूँ? वापस दिए: {money(p.get("refund_amount_rupees"))} रुपये। इससे पैसे नहीं भेजे जाएँगे।', f'{name} ka kaam {p.get("order_number")} radd kar doon? Wapas diye: ₹{money(p.get("refund_amount_rupees"))}. Isse paise nahi bheje jayenge.')[index]
        if text and (p.get('customer_address') or p.get('customer_phone') or p.get('spoken_measurements')):
            details = []
            if p.get('customer_address'):
                details.append(('Address: ', 'पता: ', 'Pata: ')[index] + p['customer_address'])
            if p.get('customer_phone'):
                details.append(('Phone: ', 'फ़ोन: ', 'Phone: ')[index] + p['customer_phone'])
            labels = {'bust': 'छाती', 'waist': 'कमर', 'hips': 'कूल्हे', 'length': 'लंबाई', 'shoulder': 'कंधा', 'sleeves': 'आस्तीन', 'neck_front': 'आगे का गला', 'neck_back': 'पीछे का गला', 'armhole': 'मोरी', 'inseam': 'इनसीम'}
            for field, value in p.get('spoken_measurements', {}).items():
                label = labels.get(field, field) if language == 'Hindi' else field.replace('_', ' ')
                details.append(f'{label}: {money(value)} ' + ('इंच' if language == 'Hindi' else 'inch'))
            text = text.removesuffix(yes).strip() + ' ' + '; '.join(details) + '. ' + yes
        if text:
            response.suggested_quick_replies = [('Yes, save', 'हाँ, सेव कर दो', 'Haan, save kar do')[index], ('No, don’t save', 'मत सेव करो', 'Mat save karo')[index]]
    elif response.state == 'success':
        if intent == 'create_order_success':
            text = (f'Saved {name}’s {p.get("garment_type", "order")}. You can see it in Customers and Pending work.', f'{name} का {p.get("garment_type", "काम")} सेव हो गया। ग्राहक और बाकी काम में देख सकती हैं।', f'{name} ka {p.get("garment_type", "kaam")} save ho gaya. Grahak aur baaki kaam mein dekh sakti hain.')[index]
        elif intent == 'wf_customer_success':
            text = (f'{name}’s details are saved in Customers.', f'{name} की जानकारी ग्राहक में सेव हो गई।', f'{name} ki jaankari Grahak mein save ho gayi.')[index]
        elif intent.startswith('wf_'):
            text = {'wf_reminder_success': ('Reminder saved. It will appear inside Asha; no customer message has been sent.', 'याद दिलाने का समय सेव हुआ। यह आशा में दिखेगा। ग्राहक को कोई संदेश नहीं भेजा।', 'Yaad dilane ka samay save hua. Yeh Asha mein dikhega. Customer ko koi message nahi bheja.'),
                'wf_reschedule_success': ('Delivery date changed.', 'डिलीवरी की तारीख बदल दी।', 'Delivery ki tareekh badal di.'),
                'wf_cancel_order_success': ('Order cancelled. No money was sent.', 'काम रद्द कर दिया। कोई पैसा नहीं भेजा।', 'Kaam radd kar diya. Koi paisa nahi bheja.')}.get(intent, ('Saved.', 'सेव हो गया।', 'Save ho gaya.'))[index]
        elif 'payment_amount_rupees' in p:
            text = (f'Saved: ₹{money(p["payment_amount_rupees"])} received. ₹{money(p["remaining_dues_rupees"])} still due.', f'सेव हो गया। {money(p["payment_amount_rupees"])} रुपये मिले। {money(p["remaining_dues_rupees"])} रुपये बाकी हैं।', f'Save ho gaya. ₹{money(p["payment_amount_rupees"])} mile. ₹{money(p["remaining_dues_rupees"])} baaki hain.')[index]
        else:
            text = ('Saved. What would you like to do next?', 'सेव हो गया। अब क्या करना है?', 'Save ho gaya. Ab kya karna hai?')[index]
            # Preserve useful saved identifiers and balances in the visible message.
            if p.get('order_number'):
                text += ' ' + p['order_number']
    elif response.clarification_options:
        choices = ', '.join(f'{i + 1}. {name}' for i, name in enumerate(response.clarification_options))
        lead = QUESTIONS[intent][index] if intent in QUESTIONS else ('Which one? Say the name or number.', 'कौन सा? नाम या नंबर कहिए।', 'Kaunsa? Naam ya number kahiye.')[index]
        text = f'{lead} {choices}'
    elif intent in QUESTIONS:
        text = QUESTIONS[intent][index]
    elif intent == 'clarify_completion_details':
        text = QUESTIONS['ask_hours' if 'hours' in response.display_text.lower() else 'ask_material'][index]
    elif intent == 'capacity_missing_data':
        text = ('I need your working hours and completed-work history before estimating. Please add the missing information first.', 'अंदाज़ा लगाने के लिए आपके काम के घंटे और पूरे हुए काम की जानकारी चाहिए। पहले वह जानकारी जोड़िए।', 'Andaaza lagane ke liye kaam ke ghante aur poore hue kaam ki jaankari chahiye. Pehle woh jaankari jodiye.')[index]
    elif intent == 'check_capacity':
        available = p.get('available_hours_until_target')
        needed = round(p.get('committed_pending_hours', 0) + p.get('new_order_estimated_hours', 0), 1)
        text = (f'About {needed} hours of work and {available} hours available. ' + ('It appears possible, but this is an estimate.' if p.get('can_fulfill') else 'Please offer a later delivery date.'), f'लगभग {needed} घंटे का काम है और {available} घंटे मिलेंगे। ' + ('हो सकता है, लेकिन यह सिर्फ़ अंदाज़ा है।' if p.get('can_fulfill') else 'आगे की डिलीवरी तारीख देना बेहतर है।'), f'Lagbhag {needed} ghante ka kaam hai aur {available} ghante milenge. ' + ('Ho sakta hai, lekin yeh sirf andaaza hai.' if p.get('can_fulfill') else 'Aage ki delivery tareekh dena behtar hai.'))[index]
    elif intent == 'pricing_result':
        price, material, hours, rate = money(p.get('recommended_price_rupees')), money(p.get('material_expense_rupees')), p.get('estimated_labour_hours'), money(p.get('desired_hourly_rate_rupees'))
        text = (f'Charge at least ₹{price}: materials ₹{material} plus {hours} hours at ₹{rate} per hour. Add other costs separately.', f'कम से कम {price} रुपये लीजिए: सामान {material} रुपये और {hours} घंटे, हर घंटे {rate} रुपये। बाकी खर्च अलग जोड़िए।', f'Kam se kam ₹{price} lijiye: samaan ₹{material} aur {hours} ghante, har ghante ₹{rate}. Baaki kharch alag jodiye.')[index]
    elif intent == 'simulate_whatif':
        text = (f'If the number of orders stays the same, monthly sales could change by ₹{money(p["projected_monthly_revenue_change_rupees"])}. This is sales, not profit. Customers may order less when prices change.', f'उतने ही ऑर्डर मिलें तो महीने की बिक्री में {money(p["projected_monthly_revenue_change_rupees"])} रुपये का बदलाव हो सकता है। यह बिक्री है, मुनाफ़ा नहीं। दाम बदलने पर ग्राहक कम भी आ सकते हैं।', f'Utne hi order milein toh mahine ki bikri mein ₹{money(p["projected_monthly_revenue_change_rupees"])} ka badlav ho sakta hai. Yeh bikri hai, munafa nahi. Daam badalne par grahak kam bhi aa sakte hain.')[index]
    elif p.get('kind') == 'profitability':
        if p.get('category'):
            text = (f'{p["category"]} has the best recorded hourly earnings: ₹{money(p["rate"])} after materials, before other costs. These are past records, not a guarantee.', f'पुराने हिसाब में {p["category"]} में घंटे की कमाई सबसे अच्छी है: सामान निकालकर {money(p["rate"])} रुपये। दूसरे खर्च अलग हैं। आगे भी उतना ही मिलेगा, यह पक्का नहीं है।', f'Purane hisaab mein {p["category"]} mein ghante ki kamai sabse achchhi hai: samaan nikal kar ₹{money(p["rate"])}. Doosre kharch alag hain. Aage bhi utna hi milega, yeh pakka nahi hai.')[index]
        else:
            text = ('I need more completed work with recorded hours before comparing earnings.', 'कमाई की तुलना के लिए पूरे हुए काम और लगे घंटों की जानकारी चाहिए।', 'Kamai ki tulna ke liye poore hue kaam aur lage ghanton ki jaankari chahiye.')[index]
    elif p.get('kind') == 'inactive':
        names = ', '.join(p.get('names', []))
        text = (f'{p["count"]} customers have not returned for at least 45 days. {names}. No messages have been sent.', f'{p["count"]} ग्राहक कम से कम 45 दिन से वापस नहीं आए। {names}। किसी को संदेश नहीं भेजा है।', f'{p["count"]} grahak kam se kam 45 din se wapas nahi aaye. {names}. Kisi ko message nahi bheja hai.')[index]
    elif p.get('kind') == 'reminders':
        items = '; '.join(p['items'])
        text = (f'{len(p["items"])} reminders. {items}', f'{len(p["items"])} याद दिलाने वाले काम हैं। {items}', f'{len(p["items"])} yaad dilane wale kaam hain. {items}')[index]
    elif p.get('kind') == 'briefing':
        text = (f'Today: {p["deliveries"]} deliveries, {p["overdue"]} overdue. ₹{money(p["dues"])} to collect. Start with the overdue work.', f'आज {p["deliveries"]} डिलीवरी हैं। {p["overdue"]} काम देर से हैं। {money(p["dues"])} रुपये लेने बाकी हैं। पहले देर वाले काम देखिए।', f'Aaj {p["deliveries"]} delivery hain. {p["overdue"]} kaam der se hain. ₹{money(p["dues"])} lene baaki hain. Pehle der wale kaam dekhiye.')[index]
    elif p.get('kind') == 'dues':
        text = (f'{p.get("name", "All customers")}: ₹{money(p["amount"])} due. This is money to collect, not cash received.', f'{p.get("name", "सभी ग्राहक")}: {money(p["amount"])} रुपये बाकी हैं। यह लेने हैं, अभी मिले नहीं हैं।', f'{p.get("name", "Sab customers")}: ₹{money(p["amount"])} baaki hain. Yeh lene hain, abhi mile nahi hain.')[index]
    elif p.get('kind') == 'deliveries':
        names = ', '.join(p['names'])
        text = (f'{p["count"]} deliveries on {p["day"]}. {names}', f'{p["day"]} को {p["count"]} डिलीवरी हैं। {names}', f'{p["day"]} ko {p["count"]} delivery hain. {names}')[index]
    elif p.get('kind') == 'earnings':
        text = (f'Previous month, using delivery dates: ₹{money(p["earnings"])} after recorded materials. Other expenses are not deducted.', f'पिछले महीने की डिलीवरी के हिसाब से, दर्ज सामान का खर्च निकालकर {money(p["earnings"])} रुपये बचे। दूसरे खर्च नहीं निकाले हैं।', f'Pichle mahine ki delivery ke hisaab se, darj samaan ka kharch nikal kar ₹{money(p["earnings"])} bache. Doosre kharch nahi nikale hain.')[index]
    if text:
        response.display_text = text
        # Devanagari gives Hindi/Hinglish speech engines a reliable pronunciation guide.
        response.speech_text = text
        if language == 'Hinglish':
            hindi = present(response.model_copy(deep=True), 'Hindi')
            response.speech_text = hindi.speech_text
        elif p.get('customer_phone'):
            response.speech_text = response.speech_text.replace(p['customer_phone'], ', '.join(p['customer_phone']))
    response.language = language
    return response
