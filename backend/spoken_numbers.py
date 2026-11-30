"""Conservative English/Hinglish spoken-number normalization for slots and amounts."""
import re

ONES = {'zero': 0, 'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5, 'six': 6, 'seven': 7, 'eight': 8, 'nine': 9,
    'ten': 10, 'eleven': 11, 'twelve': 12, 'thirteen': 13, 'fourteen': 14, 'fifteen': 15, 'sixteen': 16, 'seventeen': 17, 'eighteen': 18, 'nineteen': 19,
    'twenty': 20, 'thirty': 30, 'forty': 40, 'fifty': 50, 'sixty': 60, 'seventy': 70, 'eighty': 80, 'ninety': 90,
    'shunya': 0, 'ek': 1, 'do': 2, 'teen': 3, 'chaar': 4, 'char': 4, 'paanch': 5, 'panch': 5, 'chhe': 6, 'che': 6, 'saat': 7, 'aath': 8, 'nau': 9,
    'das': 10, 'pandrah': 15, 'bees': 20, 'tees': 30, 'chaalis': 40, 'pachaas': 50, 'saath': 60, 'sattar': 70, 'assi': 80, 'nabbe': 90}
SCALE = {'hundred': 100, 'sau': 100, 'thousand': 1000, 'hazaar': 1000, 'hazar': 1000}
WORDS = '|'.join(sorted([*ONES, *SCALE], key=len, reverse=True))
PATTERN = re.compile(r'\b(?:' + WORDS + r')(?:[ -]+(?:and[ -]+)?(?:' + WORDS + r'))*\b', re.I)


def normalize_numbers(text):
    def replace(match):
        words = re.split(r'[ -]+', match[0].lower())
        words = [w for w in words if w != 'and']
        after = text[match.end():]
        time_prefix = re.search(r'(?:subah|shaam|sham|morning|evening|at)\s*$', text[:match.start()], re.I)
        if len(words) == 1 and match[0] != text.strip() and not time_prefix and not re.match(r'\s*(?:rupees?|rupaye|rs|advance|paid|hours?|ghante|baje|am\b|pm\b|suits?|blouses?|pieces?)', after, re.I):
            return match[0]
        total = current = 0
        for word in words:
            if word in ONES:
                current += ONES[word]
            elif SCALE[word] == 100:
                current = max(1, current) * 100
            else:
                total += max(1, current) * 1000
                current = 0
        return str(total + current)
    return PATTERN.sub(replace, text)

# ASR can return Hindi words rather than digits. Normalize before transliteration.
_HINDI_NAMES = '''शून्य एक दो तीन चार पांच छह सात आठ नौ दस ग्यारह बारह तेरह चौदह पंद्रह सोलह सत्रह अठारह उन्नीस बीस इक्कीस बाईस तेईस चौबीस पच्चीस छब्बीस सत्ताईस अट्ठाईस उनतीस तीस इकतीस बत्तीस तैंतीस चौंतीस पैंतीस छत्तीस सैंतीस अड़तीस उनतालीस चालीस इकतालीस बयालीस तैंतालीस चवालीस पैंतालीस छियालीस सैंतालीस अड़तालीस उनचास पचास इक्यावन बावन तिरपन चौवन पचपन छप्पन सत्तावन अट्ठावन उनसठ साठ इकसठ बासठ तिरसठ चौंसठ पैंसठ छियासठ सड़सठ अड़सठ उनहत्तर सत्तर इकहत्तर बहत्तर तिहत्तर चौहत्तर पचहत्तर छिहत्तर सतहत्तर अठहत्तर उनासी अस्सी इक्यासी बयासी तिरासी चौरासी पचासी छियासी सतासी अट्ठासी नवासी नब्बे इक्यानवे बानवे तिरानवे चौरानवे पंचानवे छियानवे सत्तानवे अट्ठानवे निन्यानवे'''.split()
HINDI_VALUES = dict(zip(_HINDI_NAMES, range(100)))
HINDI_VALUES.update({'पाँच': 5, 'छः': 6, 'पन्द्रह': 15, 'अठाईस': 28, 'चौदह': 14, 'डेढ़': 1.5, 'डेढ़': 1.5, 'ढाई': 2.5})
HINDI_SCALE = {'सौ': 100, 'हजार': 1000, 'हज़ार': 1000, 'लाख': 100000}
_HINDI_WORDS = '|'.join(sorted([*HINDI_VALUES, *HINDI_SCALE, 'साढ़े', 'साढ़े', 'पौने'], key=len, reverse=True))
HINDI_PATTERN = re.compile(r'(?<![\w\u0900-\u097f])(?:' + _HINDI_WORDS + r')(?:\s+(?:और\s+)?(?:' + _HINDI_WORDS + r'))*(?![\w\u0900-\u097f])')


def normalize_hindi_numbers(text):
    def replace(match):
        total = current = 0.0
        fraction = 0.0
        for word in match[0].split():
            if word == 'और':
                continue
            if word in ('साढ़े', 'साढ़े', 'पौने'):
                fraction = -0.25 if word == 'पौने' else 0.5
            elif word in HINDI_VALUES:
                current += HINDI_VALUES[word] + fraction
                fraction = 0.0
            elif HINDI_SCALE[word] == 100:
                current = max(1, current) * 100
            else:
                total += max(1, current) * HINDI_SCALE[word]
                current = 0
        if fraction:
            return match[0]
        value = total + current
        return str(int(value)) if value.is_integer() else str(value)
    return HINDI_PATTERN.sub(replace, text)
