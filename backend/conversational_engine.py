import os
import re
import uuid
import json
import datetime
from zoneinfo import ZoneInfo
from typing import Dict, Any, Optional, Tuple, List
from sqlalchemy.orm import Session

from models import (
    Customer,
    CustomerMeasurement,
    Order,
    OrderItem,
    HistoricalMeasurementSnapshot,
    Payment,
    Expense,
    LabourRecord,
    PersonalisedVocabulary,
    Reminder,
    ConversationSession,
    ConfirmedAction,
)
from schemas import (
    paise_to_rupees,
    rupees_to_paise,
    VoiceTurnResponse,
)
from analytics_engine import (
    calculate_category_profitability,
    get_customer_retention_metrics,
    check_workload_capacity,
    get_current_kolkata_time,
)

KOLKATA_TZ = ZoneInfo("Asia/Kolkata")


def resolve_relative_date(date_expr: str, base_time: Optional[datetime.datetime] = None) -> datetime.datetime:
    """Resolves relative dates like Saturday, kal, parso into exact datetime in Asia/Kolkata."""
    if base_time is None:
        base_time = get_current_kolkata_time()

    date_lower = date_expr.lower().strip()
    weekday_map = {
        "monday": 0, "somwar": 0,
        "tuesday": 1, "mangalwar": 1,
        "wednesday": 2, "budhwar": 2,
        "thursday": 3, "guruwar": 3, "brihaspatiwar": 3,
        "friday": 4, "shukrawar": 4,
        "saturday": 5, "shaniwar": 5,
        "sunday": 6, "raviwar": 6, "itwar": 6,
    }

    if "kal" in date_lower or "tomorrow" in date_lower:
        target = base_time + datetime.timedelta(days=1)
        return target.replace(hour=18, minute=0, second=0, microsecond=0).replace(tzinfo=None)

    if "parso" in date_lower or "day after tomorrow" in date_lower:
        target = base_time + datetime.timedelta(days=2)
        return target.replace(hour=18, minute=0, second=0, microsecond=0).replace(tzinfo=None)

    for day_name, day_num in weekday_map.items():
        if day_name in date_lower:
            days_ahead = (day_num - base_time.weekday()) % 7
            if days_ahead == 0:
                days_ahead = 7  # Next week's day
            target = base_time + datetime.timedelta(days=days_ahead)
            return target.replace(hour=18, minute=0, second=0, microsecond=0).replace(tzinfo=None)

    # Default to 4 days from now if not recognized
    return (base_time + datetime.timedelta(days=4)).replace(hour=18, minute=0, second=0, microsecond=0).replace(tzinfo=None)


def check_explicit_date(transcript: str, base_time: Optional[datetime.datetime] = None) -> Tuple[datetime.datetime, bool, str]:
    """Returns (delivery_date, was_explicitly_mentioned, day_display_str)."""
    t_low = transcript.lower()
    date_words = [
        "kal", "parso", "tarso", "sunday", "monday", "tuesday", "wednesday",
        "thursday", "friday", "saturday", "somwar", "mangalwar", "budhwar",
        "guruwar", "shukrawar", "shaniwar", "itwar", "raviwar", "hafte",
        "din baad", "urgent", "today", "tomorrow"
    ]
    has_date = any(w in t_low for w in date_words)
    target_date = resolve_relative_date(transcript, base_time)
    day_str = target_date.strftime("%A (%d %b)")
    return target_date, has_date, day_str


# ---------------- DEVANAGARI ALGORITHMIC TRANSLITERATION ----------------

DEVANAGARI_DIGITS = {
    '०': '0', '१': '1', '२': '2', '३': '3', '४': '4',
    '५': '5', '६': '6', '७': '7', '८': '8', '९': '9'
}

DEVANAGARI_VOWELS = {
    'अ': 'a', 'आ': 'aa', 'इ': 'i', 'ई': 'ee', 'उ': 'u', 'ऊ': 'oo', 'ऋ': 'ri',
    'ए': 'e', 'ऐ': 'ai', 'ओ': 'o', 'औ': 'au', 'अं': 'an', 'अः': 'ah'
}

DEVANAGARI_MATRAS = {
    'ा': 'a', 'ि': 'i', 'ी': 'ee', 'ु': 'u', 'ू': 'oo', 'ृ': 'ri',
    'े': 'e', 'ै': 'ai', 'ो': 'o', 'ौ': 'au', 'ं': 'n', 'ँ': 'n'
}

DEVANAGARI_CONSONANTS = {
    'क': 'k', 'ख': 'kh', 'ग': 'g', 'घ': 'gh', 'ङ': 'ng',
    'च': 'ch', 'छ': 'chh', 'ज': 'j', 'झ': 'jh', 'ञ': 'ny',
    'ट': 't', 'ठ': 'th', 'ड': 'd', 'ढ': 'dh', 'ण': 'n',
    'त': 't', 'थ': 'th', 'द': 'd', 'ध': 'dh', 'न': 'n',
    'प': 'p', 'फ': 'f', 'ब': 'b', 'भ': 'bh', 'म': 'm',
    'य': 'y', 'र': 'r', 'ल': 'l', 'व': 'v', 'श': 'sh', 'ष': 'sh', 'स': 's', 'ह': 'h',
    'क़': 'q', 'ख़': 'kh', 'ग़': 'gh', 'ज़': 'z', 'ड़': 'r', 'ढ़': 'rh', 'फ़': 'f'
}

def transliterate_devanagari(text: str) -> str:
    """Algorithmically transliterates any Devanagari text into phonetic English."""
    if not text:
        return ""
    out = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if i + 1 < n and text[i+1] == '\u093C':
            combined = ch + '\u093C'
            if combined in DEVANAGARI_CONSONANTS:
                ch = combined
                i += 1
        
        if ch in DEVANAGARI_VOWELS:
            out.append(DEVANAGARI_VOWELS[ch])
        elif ch in DEVANAGARI_CONSONANTS:
            base = DEVANAGARI_CONSONANTS[ch]
            if i + 1 < n:
                nxt = text[i+1]
                if nxt == '\u094D': # halant
                    out.append(base)
                    i += 1
                elif nxt in DEVANAGARI_MATRAS:
                    out.append(base + DEVANAGARI_MATRAS[nxt])
                    i += 1
                else:
                    out.append(base + ('a' if i + 1 < n and (text[i+1] in DEVANAGARI_CONSONANTS or text[i+1] in DEVANAGARI_VOWELS) else ''))
            else:
                out.append(base)
        elif ch in DEVANAGARI_MATRAS:
            out.append(DEVANAGARI_MATRAS[ch])
        else:
            out.append(ch)
        i += 1
    return ''.join(out)


HINDI_NUMBER_WORDS = [
    (r"साढ़े\s*चार\s*सौ|साढ़े\s*चार\s*सौ|चार\s*सौ\s*पचास", "450"),
    (r"साढ़े\s*आठ\s*सौ|साढ़े\s*आठ\s*सौ|आठ\s*सौ\s*पचास", "850"),
    (r"साढ़े\s*सात\s*सौ|साढ़े\s*सात\s*सौ|सात\s*सौ\s*पचास", "750"),
    (r"साढ़े\s*छह\s*सौ|साढ़े\s*छह\s*सौ|छह\s*सौ\s*पचास", "650"),
    (r"साढ़े\s*पांच\s*सौ|साढ़े\s*पांच\s*सौ|पांच\s*सौ\s*पचास", "550"),
    (r"साढ़े\s*तीन\s*सौ|साढ़े\s*तीन\s*सौ|तीन\s*सौ\s*पचास", "350"),
    (r"साढ़े\s*दो\s*सौ|साढ़े\s*दो\s*सौ|ढाई\s*सौ", "250"),
    (r"डेढ़\s*सौ|डेढ़\s*सौ|एक\s*सौ\s*पचास", "150"),
    (r"नौ\s*सौ", "900"),
    (r"आठ\s*सौ", "800"),
    (r"सात\s*सौ", "700"),
    (r"छह\s*सौ|छः\s*सौ", "600"),
    (r"पांच\s*सौ|पाँच\s*सौ", "500"),
    (r"चार\s*सौ", "400"),
    (r"तीन\s*सौ", "300"),
    (r"दो\s*सौ", "200"),
    (r"एक\s*सौ", "100"),
    (r"हज़ार|हजार", "1000"),
]

COMMON_TAILORING_TOKENS = {
    # Garments
    'सूट': 'suit', 'ब्लाउज': 'blouse', 'ब्लाउज़': 'blouse', 'लहंगा': 'lehenga', 'लहँगा': 'lehenga',
    'कुर्ती': 'kurti', 'सलवार': 'salwar', 'प्लाजो': 'plazo', 'प्लाज़ो': 'plazo', 'अनारकली': 'anarkali',
    'पैंट': 'pant', 'पेंट': 'pant', 'शर्ट': 'shirt', 'फ्रॉक': 'frock', 'गाउन': 'gown',
    'फॉल पीको': 'fall piko', 'फाल पीको': 'fall piko', 'पीको': 'piko', 'अल्टर': 'alteration',
    
    # Specs
    'गला': 'gala', 'गले': 'gala', 'नेक': 'neck', 'आस्तीन': 'astin', 'बाजू': 'sleeves',
    'डिजाइन': 'design', 'पैटर्न': 'pattern', 'फुल स्लीव्स': 'full sleeves', 'हाफ स्लीव्स': 'half sleeves',
    
    # Connectors & Particles
    'का': 'ka', 'की': 'ka', 'के': 'ka', 'गा': 'ka', 'दा': 'ka', 'को': 'ka', 'ने': 'ne', 'से': 'se',
    
    # Financials
    'रुपये': 'rupaye', 'रुपए': 'rupaye', 'रुपया': 'rupaye', 'रु': 'rs',
    'एडवांस': 'advance', 'एडवान्स': 'advance', 'जमा': 'advance', 'पेशगी': 'advance',
    'बाकी': 'baaki', 'बाक़ी': 'baaki',
    
    # Verbs & Confirmations
    'बनाना': 'banana', 'बनाओ': 'banana', 'बना देना': 'banana', 'बना दो': 'banana',
    'हो गया': 'ho gaya', 'पूरा हो गया': 'ho gaya', 'सिल गया': 'sil gaya', 'बन गया': 'ban gaya',
    'हाँ': 'haan', 'हां': 'haan', 'हाँजी': 'haan', 'हांजी': 'haan', 'सेव': 'save', 'कर दो': 'kar do',
    'नहीं': 'nahi', 'ना': 'nahi', 'मत': 'mat', 'कैंसिल': 'cancel',
    
    # Dates
    'कल': 'kal', 'परसों': 'parso', 'परसो': 'parso',
    'शनिवार': 'saturday', 'शुक्रवार': 'friday', 'सोमवार': 'monday',
    'मंगलवार': 'tuesday', 'बुधवार': 'wednesday', 'गुरुवार': 'thursday', 'रविवार': 'sunday',
}

def normalize_multilingual_transcript(text: str) -> str:
    """Normalizes Devanagari numerals, written Hindi words, and dialect particles into standardized romanized text."""
    if not text:
        return ""

    res = text.strip()

    # 1. Convert Devanagari numerals
    for dev_d, eng_d in DEVANAGARI_DIGITS.items():
        res = res.replace(dev_d, eng_d)

    # 2. Convert Hindi spoken number words (e.g. साढ़े चार सौ -> 450)
    for pattern, num_str in HINDI_NUMBER_WORDS:
        res = re.sub(pattern, num_str, res, flags=re.IGNORECASE)

    # 3. Convert known Hindi tailoring tokens
    for hi_w, en_w in COMMON_TAILORING_TOKENS.items():
        res = re.sub(re.escape(hi_w), en_w, res, flags=re.IGNORECASE)

    # 4. Transliterate any remaining Devanagari words algorithmically
    if re.search(r"[\u0900-\u097F]", res):
        res = transliterate_devanagari(res)

    # 5. Standardize dialect particles ("sunita ga gala" -> "sunita ka gala")
    res = re.sub(r"\b([A-Za-z]+)\s+(?:ga|da|ko)\b", r"\1 ka", res, flags=re.IGNORECASE)

    return res


def extract_money_amounts(text: str) -> List[int]:
    """Extracts rupee amounts from text (e.g. ₹850, 850 rs, 300 advance)."""
    norm = normalize_multilingual_transcript(text)
    matches = re.findall(r"(?:₹|\bRs\.?|\bINR)?\s*(\d+)\b", norm, flags=re.IGNORECASE)
    results = []
    for m in matches:
        try:
            val = int(m)
            if 10 <= val <= 100000:
                results.append(val)
        except ValueError:
            pass
    return results


# ---------------- UNIVERSAL VOCABULARY & PATTERNS ----------------

STOPWORDS_NOT_NAMES = {
    # Tailoring garments & terms
    'suit', 'blouse', 'blauj', 'lehenga', 'lahnga', 'kurti', 'salwar', 'plazo', 'anarkali',
    'pant', 'paint', 'shirt', 'shart', 'frock', 'gown', 'fall', 'piko', 'pico', 'alteration',
    'alter', 'chain', 'zipper', 'gala', 'neck', 'astin', 'sleeves', 'lining', 'astar',
    'latkan', 'dori', 'interlock', 'piping', 'border', 'turpai', 'hemming', 'choli',
    'dupatta', 'chunni', 'saree', 'dress', 'top', 'skirt', 'petticoat', 'kaftan', 'sherwani',
    'jacket', 'koti', 'uniform', 'silai', 'stitching', 'fitting', 'cutting',

    # Particles & connectors
    'ka', 'ki', 'ke', 'ga', 'da', 'ko', 'ne', 'se', 'aur', 'and', 'mein', 'par', 'ji',
    'wala', 'wali', 'wale', 'waisa', 'waisi',

    # Actions & Verbs
    'banana', 'bananaa', 'bana', 'banao', 'do', 'dena', 'dijiye', 'karna', 'karo', 'karni',
    'karenge', 'ho', 'gaya', 'gayi', 'gaye', 'sil', 'ban', 'taiypaar', 'taiyyar', 'complete',
    'pura', 'de', 'diye', 'diya', 'mili', 'mila', 'mile', 'jama', 'liye', 'bheje', 'chuka',

    # Amounts & Financial
    'advance', 'adv', 'total', 'kul', 'rate', 'rupaye', 'rupay', 'rupee', 'rupees', 'rs', 'inr',
    'paise', 'baaki', 'baki', 'cash', 'online', 'upi', 'kharcha', 'kharch', 'saman',

    # Dates & Time
    'kal', 'parso', 'tarso', 'aaj', 'today', 'tomorrow', 'sunday', 'monday', 'tuesday',
    'wednesday', 'thursday', 'friday', 'saturday', 'itwar', 'raviwar', 'somwar', 'mangalwar',
    'budhwar', 'guruwar', 'shukrawar', 'shaniwar', 'delivery', 'hafte', 'din', 'baad', 'tak',
    'urgent', 'jaldi', 'tarikh', 'tareekh', 'ghante', 'ghanta', 'hours', 'hour',

    # Common conversation words
    'naya', 'nayi', 'naye', 'order', 'phir', 'se', 'repeat', 'dubara', 'ek', 'do', 'teen',
    'chaar', 'paanch', 'haan', 'nahi', 'mat', 'save', 'cancel', 'ok', 'yes', 'no', 'theek',
    'thik', 'hai', 'hain', 'hoon', 'tha', 'thi', 'the', 'hoga', 'hogi', 'hoge', 'kya', 'kitna',
    'kitne', 'kab', 'kaunse', 'kiske', 'kaise', 'mere', 'mera', 'meri', 'kiska', 'iski', 'uska',
}

GARMENT_PATTERNS = [
    ('Pant Shirt', [r'\bpant\s*shirt\b', r'\bshirt\s*pant\b']),
    ('Salwar Suit', [r'\bsalwar\s*suit\b', r'\bsuit\s*salwar\b']),
    ('Lehenga Choli', [r'\blehenga\s*choli\b', r'\bcholi\s*lehenga\b']),
    ('Lehenga', [r'\blehenga\b', r'\blahnga\b']),
    ('Suit', [r'\bsuit\b', r'\bsoot\b']),
    ('Blouse', [r'\bblouse\b', r'\bblauj\b', r'\bblause\b']),
    ('Kurti', [r'\bkurti\b', r'\bkurta\b']),
    ('Anarkali', [r'\banarkali\b']),
    ('Gown', [r'\bgown\b']),
    ('Frock', [r'\bfrock\b']),
    ('Pant', [r'\bpant\b', r'\bpaint\b']),
    ('Shirt', [r'\bshirt\b', r'\bshart\b']),
    ('Palazzo', [r'\bplazo\b', r'\bpalazzo\b']),
    ('Salwar', [r'\bsalwar\b']),
    ('Sharara', [r'\bsharara\b']),
    ('Gharara', [r'\bgharara\b']),
    ('Churidar', [r'\bchuridar\b']),
    ('Pajami', [r'\bpajami\b']),
    ('Kaftan', [r'\bkaftan\b']),
    ('Petticoat', [r'\bpetticoat\b']),
    ('Dupatta', [r'\bdupatta\b', r'\bchunni\b']),
    ('Dress', [r'\bdress\b']),
    ('Top', [r'\btop\b']),
    ('Skirt', [r'\bskirt\b']),
]

SERVICE_PATTERNS = [
    ('Fall Piko', [r'\bfall\s*piko\b', r'\bfall\s*pico\b', r'\bpiko\b', r'\bpico\b']),
    ('Alteration', [r'\balteration\b', r'\balter\b', r'\bfitting\b']),
    ('Chain / Zipper fitting', [r'\bchain\b', r'\bzipper\b']),
    ('Custom gala design', [r'\bgala\b', r'\bneck\b', r'\bgale\b']),
]


# ---------------- CONVERSATIONAL ENGINE CLASS ----------------

class ConversationalEngine:
    def __init__(self, db: Session):
        self.db = db

    def get_or_create_session(self, session_id: Optional[str]) -> ConversationSession:
        if session_id:
            session = self.db.query(ConversationSession).filter(ConversationSession.id == session_id).first()
            if session:
                return session

        new_id = session_id if session_id else str(uuid.uuid4())
        session = ConversationSession(
            id=new_id,
            pending_intent=None,
            extracted_fields_json="{}",
            missing_fields_json="[]",
            confirmation_status="idle",
            last_interaction=datetime.datetime.utcnow(),
        )
        self.db.add(session)
        self.db.commit()
        self.db.refresh(session)
        return session

    def _extract_customer(self, transcript: str) -> Tuple[Optional[Customer], Optional[str], List[Customer]]:
        """Dynamically extracts customer from DB or parses new customer name from transcript."""
        transcript_lower = transcript.lower()
        customers = self.db.query(Customer).all()

        # 1. Exact full name match in DB (e.g. "Neha Sharma", "Sunita Mehta")
        for c in customers:
            full_name = c.name.lower()
            if re.search(r"\b" + re.escape(full_name) + r"\b", transcript_lower):
                return c, None, []

        # 2. Extract name with connector particle: "<Name> [ka|ki|ke|ga|da|ko|ne|se]"
        # Check for 2-word name first ("Neha Aggrawal ka", "Sunita Gupta ki")
        match_p2 = re.search(r"\b([A-Za-z]{2,25}\s+[A-Za-z]{2,25})\s+(?:ka|ki|ke|ga|da|ko|ne|se)\b", transcript, flags=re.IGNORECASE)
        if match_p2:
            cand_full = match_p2.group(1).title()
            words = cand_full.split()
            if words[0].lower() not in STOPWORDS_NOT_NAMES and words[1].lower() not in STOPWORDS_NOT_NAMES:
                for c in customers:
                    if c.name.lower() == cand_full.lower():
                        return c, None, []
                # It is a distinct, explicit new 2-word customer name!
                return None, cand_full, []

        # Check for 1-word name ("Neha ka", "Sunita ka")
        match_p1 = re.search(r"\b([A-Za-z]{2,25})\s+(?:ka|ki|ke|ga|da|ko|ne|se)\b", transcript, flags=re.IGNORECASE)
        if match_p1:
            cand_first = match_p1.group(1).title()
            if cand_first.lower() not in STOPWORDS_NOT_NAMES:
                matched = [c for c in customers if c.name.split()[0].lower() == cand_first.lower()]
                if len(matched) > 1:
                    return None, None, matched
                elif len(matched) == 1:
                    return matched[0], None, []
                else:
                    return None, cand_first, []

        # 3. Check first name matches across DB if no connector was found
        matched_by_first = []
        for c in customers:
            first_name = c.name.split()[0].lower()
            if re.search(r"\b" + re.escape(first_name) + r"\b", transcript_lower):
                if c not in matched_by_first:
                    matched_by_first.append(c)

        if len(matched_by_first) > 1:
            return None, None, matched_by_first
        elif len(matched_by_first) == 1:
            return matched_by_first[0], None, []

        # 4. Fallback - Extract contiguous non-stopword tokens as a single or full name
        non_stop = []
        tokens = re.findall(r"\b[A-Za-z]{2,25}\b", transcript)
        for tok in tokens:
            if tok.lower() not in STOPWORDS_NOT_NAMES:
                non_stop.append(tok.title())
            elif non_stop:
                break

        if non_stop:
            return None, " ".join(non_stop[:2]), []

        return None, None, []

    def _extract_garment_and_specs(self, transcript: str, customer: Optional[Customer]) -> Tuple[str, str]:
        """Dynamically extracts garment type and design specifications."""
        t_low = transcript.lower()

        specs_list = []
        if "full sleeves" in t_low:
            specs_list.append("Full sleeves")
        elif "half sleeves" in t_low:
            specs_list.append("Half sleeves")
        elif "sleeveless" in t_low:
            specs_list.append("Sleeveless")

        # 1. Check services
        detected_service = None
        for s_name, pats in SERVICE_PATTERNS:
            for p in pats:
                if re.search(p, t_low):
                    detected_service = s_name
                    break
            if detected_service:
                break

        if detected_service:
            if detected_service == "Custom gala design":
                specs_list.append("Custom gala design")
            else:
                return detected_service, ", ".join(specs_list) if specs_list else "Standard service"

        # 2. Check garment patterns
        detected_garment = None
        for g_name, pats in GARMENT_PATTERNS:
            for p in pats:
                if re.search(p, t_low):
                    detected_garment = g_name
                    break
            if detected_garment:
                break

        if detected_garment:
            specs = ", ".join(specs_list) if specs_list else ("Standard sleeves" if detected_garment == "Suit" else "Standard tailoring")
            return detected_garment, specs

        # 3. If gala was specified but no garment
        if "Custom gala design" in specs_list:
            return "Custom Gala / Neckline Design", "Custom gala design"

        # 4. Check past orders for customer
        if customer and customer.orders:
            past_g = customer.orders[-1].garment_type
            specs = ", ".join(specs_list) if specs_list else "Repeat order"
            return past_g, specs

        # 5. Default generic tailoring work
        specs = ", ".join(specs_list) if specs_list else "Standard tailoring"
        return "Tailoring Work", specs

    def _extract_financials(self, transcript: str) -> Tuple[Optional[int], int, Optional[int]]:
        """Extracts total_amount, advance_payment, remaining_dues contextually. Returns None if no price was mentioned."""
        t_low = transcript.lower()
        amounts = extract_money_amounts(transcript)

        if not amounts:
            return None, 0, None

        total_amount = amounts[0]
        advance_amount = 0

        # Check explicit advance keywords
        # 1. First priority: number directly AFTER advance word (e.g. "advance 100", "jama 200")
        adv_after = re.search(r"\b(?:advance|adv|jama|peshgi|token)\s*(?:ke|diye|mila|mile|hai)?\s*(?:₹|\brs\.?|\binr)?\s*(\d+)\b", t_low)
        # 2. Second priority: number directly BEFORE advance word (e.g. "300 advance", "300 jama")
        adv_before = re.search(r"(\d+)\s*(?:rupaye|rs)?\s*(?:advance|adv|jama|peshgi|token|de diye|de diya|mila|mile)\b", t_low)

        has_explicit_advance = False
        if adv_after:
            advance_amount = int(adv_after.group(1))
            has_explicit_advance = True
        elif adv_before:
            advance_amount = int(adv_before.group(1))
            has_explicit_advance = True

        if has_explicit_advance:
            other_amounts = [a for a in amounts if a != advance_amount]
            if other_amounts:
                total_amount = max(other_amounts)
            else:
                total_amount = advance_amount
                advance_amount = 0
        else:
            # STRICT RULE: NEVER assume advance if no advance keyword was spoken!
            advance_amount = 0

            # Check if user mentioned alternative prices / range: e.g. "450 ya 500", "450 to 500"
            range_match = re.search(r"(\d+)\s*(?:ya|or|se|to)\s*(\d+)", t_low)
            if range_match:
                total_amount = int(range_match.group(1))
            elif len(amounts) >= 2:
                total_amount = max(amounts)
            else:
                total_amount = amounts[0]

        # In commerce, total order amount cannot be smaller than advance paid
        if advance_amount > total_amount:
            total_amount, advance_amount = advance_amount, total_amount

        remaining_dues = max(0, total_amount - advance_amount)
        return total_amount, advance_amount, remaining_dues

    def process_turn(self, raw_transcript: str, session_id: Optional[str] = None, language: str = "Hinglish") -> VoiceTurnResponse:
        session = self.get_or_create_session(session_id)
        transcript = normalize_multilingual_transcript(raw_transcript.strip())
        transcript_lower = transcript.lower()

        # 1. Verbal cancellation
        if re.search(r"\b(mat save karo|cancel|cancel karo|radd karo|nahi chahiye|drop it|chhod do)\b", transcript_lower):
            session.pending_intent = None
            session.extracted_fields_json = "{}"
            session.confirmation_status = "cancelled"
            self.db.commit()
            return VoiceTurnResponse(
                session_id=session.id,
                display_text="Action cancel kar diya gaya hai. Kuchh aur help chahiye?",
                speech_text="Action cancel kar diya gaya hai. Kuch aur help chahiye?",
                detected_intent="cancel",
                confidence=1.0,
                state="ready",
                suggested_quick_replies=["Naya order banayein", "Aaj ki deliveries dekhein", "Pichle mahine ki kamai"],
            )

        # 2. Awaiting clarification (disambiguating customer)
        if session.confirmation_status == "awaiting_clarification":
            return self._handle_clarification(session, transcript)

        # 3. Awaiting confirmation
        if session.confirmation_status == "awaiting_confirmation":
            return self._handle_confirmation_turn(session, transcript)

        amounts = extract_money_amounts(transcript)

        # 4. Order completion & labour/expense logging ("ho gaya", "complete", "sil gaya", "ban gaya")
        if re.search(r"\b(ho gaya|complete|pura ho gaya|taiypaar ho gaya|sil gaya|ban gaya)\b", transcript_lower):
            return self._handle_order_completion_intent(session, transcript)

        # 5. Payment recording ("aur de diye", "payment mili", "aur mile", "jama kiye", "cash diya")
        if re.search(r"\b(aur de diye|aur mile|payment mili|paise diye|jama kiye|cash diya|upi diya|transfer kiya|chuka diye)\b", transcript_lower):
            return self._handle_record_payment_intent(session, transcript)

        # 6. Standalone Expense recording ("dhaga 50 kharcha", "machine oil 100", "bijli bill 600")
        if any(w in transcript_lower for w in ["kharcha", "kharch", "khareeda", "dhaga", "sui", "machine servicing", "machine repair", "bijli", "electricity bill", "rent", "kiraya"]) and len(amounts) > 0 and not any(w in transcript_lower for w in ["suit", "blouse", "lehenga", "order", "delivery"]):
            return self._handle_record_expense_intent(session, transcript)

        # 7. Personalised Vocabulary check ("Neha wala gala rakhna")
        if re.search(r"\b(gala|neck|design|pattern)\b", transcript_lower) and ("rakhna" in transcript_lower or "banana" in transcript_lower or "wala" in transcript_lower):
            vocab_match = self._check_vocabulary_or_prompt(transcript, session)
            if vocab_match:
                return vocab_match

        # 8. Capacity check ("5 suits ka naya order hai, Saturday tak ho jayega?")
        if re.search(r"\b(ho jayega|kar lungi|ho payega|time milega|overbooking|capacity)\b", transcript_lower):
            return self._handle_capacity_query(session, transcript)

        # 9. What-if pricing simulation ("Agar main rate ₹500 se ₹600 kar doon...")
        if "rate" in transcript_lower and ("badha" in transcript_lower or "kar doon" in transcript_lower or "agar" in transcript_lower):
            return self._handle_whatif_query(session, transcript)

        # 10. Business retrieval queries ("kitna baaki hai", "kal kya deliver karna hai", etc.)
        if self._is_retrieval_query(transcript_lower):
            return self._handle_retrieval_query(session, transcript)

        # 11. Universal Order Creation / Quotes (Any customer, any garment, any service, any amount)
        # Handles "sunita ga gala 450", "sunita ka gala", "babita 600", "monika blouse 450", "anita lehenga", "fall piko", etc.
        has_garment = any(any(re.search(p, transcript_lower) for p in pats) for _, pats in GARMENT_PATTERNS)
        has_service = any(any(re.search(p, transcript_lower) for p in pats) for _, pats in SERVICE_PATTERNS)
        cust_match, new_c, _ = self._extract_customer(transcript)
        has_customer = bool(cust_match or new_c)

        if (
            len(amounts) > 0
            or has_garment
            or has_service
            or "banana" in transcript_lower
            or "order" in transcript_lower
            or (has_customer and any(w in transcript_lower for w in ["ka", "ki", "ke", "ko", "se", "wala", "wali", "wale"]))
        ):
            return self._handle_order_creation_or_repeat(session, transcript)

        # 12. Fallback / General help
        return VoiceTurnResponse(
            session_id=session.id,
            display_text=f"Maine suna: \"{transcript}\".\n\nAap naya order bol sakti hain (jaise *'Monika blouse 450'* ya *'Babita 600'*), payment note kar sakti hain, ya business ka hisaab pooch sakti hain.",
            speech_text=f"Maine suna: {transcript}. Aap naya order bol sakti hain, ya koi bhi hisaab pooch sakti hain.",
            detected_intent="unknown",
            confidence=0.5,
            state="ready",
            suggested_quick_replies=[
                "Neha ka Diwali wala suit phir se banana hai, ₹850, Saturday delivery, ₹300 advance",
                "Monika blouse ₹450",
                "Neha ne ₹200 aur de diye",
                "Mere kitne paise baaki hain?"
            ],
        )

    # ---------------- UNIVERSAL ORDER CREATION & QUOTES ----------------

    def _handle_order_creation_or_repeat(self, session: ConversationSession, transcript: str) -> VoiceTurnResponse:
        customer, new_cust_name, matched_customers = self._extract_customer(transcript)

        # Disambiguation check (e.g. Neha Sharma vs Neha Verma)
        if len(matched_customers) > 1:
            session.pending_intent = "create_order_pending_customer"
            session.extracted_fields_json = json.dumps({
                "raw_transcript": transcript,
                "candidate_ids": [c.id for c in matched_customers],
                "candidate_names": [c.name for c in matched_customers],
            })
            session.confirmation_status = "awaiting_clarification"
            self.db.commit()

            options = [c.name for c in matched_customers]
            disp = f"Aapke records mein {len(matched_customers)} customers hain: **{options[0]}** ya **{options[1]}**? Kripya naam batayein."
            speech = f"{options[0]} ya {options[1]}?"
            return VoiceTurnResponse(
                session_id=session.id,
                display_text=disp,
                speech_text=speech,
                detected_intent="disambiguate_customer",
                confidence=0.95,
                state="awaiting_clarification",
                clarification_options=options,
                suggested_quick_replies=options,
            )

        if not customer and new_cust_name:
            customer = self.db.query(Customer).filter(Customer.name.ilike(new_cust_name)).first()
            if not customer:
                customer = Customer(name=new_cust_name, is_repeat=False)
                self.db.add(customer)
                self.db.flush()

        cust_display_name = customer.name if customer else (new_cust_name or "Customer")
        garment, specs = self._extract_garment_and_specs(transcript, customer)
        total_amount, advance_amount, outstanding = self._extract_financials(transcript)

        # IF AMOUNT IS NOT MENTIONED: Prompt user for amount instead of assuming!
        if total_amount is None:
            session.pending_intent = "create_order_pending_amount"
            session.extracted_fields_json = json.dumps({
                "raw_transcript": transcript,
                "customer_id": customer.id if customer else None,
                "customer_name": cust_display_name,
                "garment_type": garment,
                "specifications": specs,
            })
            session.confirmation_status = "awaiting_clarification"
            self.db.commit()

            # Check if customer has past price for this item
            past_price = None
            if customer and customer.orders:
                for o in reversed(customer.orders):
                    if o.garment_type.lower() in garment.lower() or garment.lower() in o.garment_type.lower():
                        past_price = int(paise_to_rupees(o.total_amount_paise))
                        break

            if past_price:
                disp = f"**{cust_display_name}**: {garment} ({specs}) note kar liya hai.\n\nPichli baar ka rate **₹{past_price}** tha. Is baar ka kul amount (rate) kitna note karoon?"
                speech = f"{cust_display_name} ka {garment} note kar liya. Pichla rate {past_price} tha. Kul amount kitna note karoon?"
                replies = [f"₹{past_price}", "₹350", "₹450", "₹650"]
            else:
                disp = f"**{cust_display_name}**: {garment} ({specs}) note kar liya hai.\n\nKripya iska kul amount (rate) batayein:"
                speech = f"{cust_display_name} ka {garment} note kar liya. Kul amount kitna note karoon?"
                replies = ["₹250", "₹350", "₹450", "₹650"]

            return VoiceTurnResponse(
                session_id=session.id,
                display_text=disp,
                speech_text=speech,
                detected_intent="clarify_amount",
                confidence=0.9,
                state="awaiting_clarification",
                suggested_quick_replies=replies,
            )

        return self._build_order_draft(session, customer, transcript, customer_name_override=new_cust_name)

    def _handle_clarification(self, session: ConversationSession, transcript: str) -> VoiceTurnResponse:
        data = json.loads(session.extracted_fields_json or "{}")

        # 1. Handling amount clarification
        if session.pending_intent == "create_order_pending_amount":
            amounts = extract_money_amounts(transcript)
            if amounts:
                raw_transcript = data.get("raw_transcript", "")
                combined = f"{raw_transcript} {amounts[0]} rupaye"
                session.confirmation_status = "idle"
                session.pending_intent = None
                self.db.commit()
                cust = self.db.query(Customer).filter(Customer.id == data.get("customer_id")).first() if data.get("customer_id") else None
                return self._build_order_draft(session, cust, combined, customer_name_override=data.get("customer_name"))

        # 2. Handling customer disambiguation (e.g. Neha Sharma vs Neha Verma vs Neha Aggrawal)
        raw_transcript = data.get("raw_transcript", "")
        cand_ids = data.get("candidate_ids", [])
        t_clean = transcript.strip().lower()

        # Step 2a: Check if user picked one of the ambiguous candidates (by full name or candidate surname)
        chosen_customer = None
        for c in self.db.query(Customer).all():
            full_name = c.name.lower()
            surname = c.name.split()[-1].lower() if len(c.name.split()) > 1 else ""
            if re.search(r"\b" + re.escape(full_name) + r"\b", t_clean):
                chosen_customer = c
                break
            if surname and re.search(r"\b" + re.escape(surname) + r"\b", t_clean):
                chosen_customer = c
                break

        # Step 2b: If user did NOT pick an existing candidate, but gave a new name (e.g. "Neha Aggrawal", "Aggrawal", "Pooja")
        if not chosen_customer:
            clean_ans = re.sub(r"\b(nahi|nayi|naye|new|naam|wali|wala|wale|rakho|hogi|hoga|hai|hain|yeh|ye|woh|dusri|teesri)\b", "", t_clean, flags=re.IGNORECASE).strip()
            tokens = [tok for tok in clean_ans.split() if tok.lower() not in STOPWORDS_NOT_NAMES]
            if tokens:
                if len(tokens) == 1:
                    base_name = data.get("candidate_names", [""])[0].split()[0] if data.get("candidate_names") else ""
                    new_cust_name = f"{base_name} {tokens[0].title()}".strip() if base_name else tokens[0].title()
                else:
                    new_cust_name = " ".join(tokens).title()

                existing_cust = self.db.query(Customer).filter(Customer.name.ilike(new_cust_name)).first()
                if existing_cust:
                    chosen_customer = existing_cust
                else:
                    chosen_customer = Customer(name=new_cust_name, is_repeat=False)
                    self.db.add(chosen_customer)
                    self.db.flush()

        if not chosen_customer:
            return VoiceTurnResponse(
                session_id=session.id,
                display_text="Kripya customer ka naam batayein jaise: **Neha Sharma**, **Neha Verma**, ya naya naam.",
                speech_text="Kripya customer ka naam batayein, Neha Sharma, Neha Verma, ya naya naam?",
                detected_intent="disambiguate_customer",
                confidence=0.8,
                state="awaiting_clarification",
                suggested_quick_replies=data.get("candidate_names", ["Neha Sharma", "Neha Verma"]),
            )

        session.confirmation_status = "idle"
        session.pending_intent = None
        self.db.commit()

        # Build order draft using the chosen customer and the original order transcript
        return self._build_order_draft(session, chosen_customer, raw_transcript, customer_name_override=chosen_customer.name)

    def _build_order_draft(self, session: ConversationSession, customer: Optional[Customer], transcript: str, customer_name_override: Optional[str] = None) -> VoiceTurnResponse:
        garment, specs = self._extract_garment_and_specs(transcript, customer)
        total_amount, advance_amount, outstanding = self._extract_financials(transcript)

        historical_meas = {}
        if customer and customer.measurements:
            m = customer.measurements
            historical_meas = {
                "bust": m.bust,
                "waist": m.waist,
                "hips": m.hips,
                "length": m.length,
                "sleeves": m.sleeves,
            }

        target_delivery, has_date, day_str = check_explicit_date(transcript)
        cust_display_name = customer.name if customer else (customer_name_override or "Customer")

        hours_map = {
            "Alteration": 0.5,
            "Fall Piko": 0.5,
            "Custom Gala / Neckline Design": 1.0,
            "Blouse": 2.5,
            "Kurti": 2.0,
            "Suit": 3.0,
            "Salwar Suit": 3.0,
            "Pant": 2.0,
            "Shirt": 2.0,
            "Lehenga": 5.0,
            "Anarkali": 4.0,
            "Gown": 4.0,
        }
        labour_h = hours_map.get(garment, 2.5)

        payload = {
            "customer_id": customer.id if customer else None,
            "customer_name": cust_display_name,
            "garment_type": garment,
            "specifications": specs,
            "total_amount_rupees": total_amount or 0,
            "advance_payment_rupees": advance_amount,
            "remaining_dues_rupees": outstanding or 0,
            "delivery_date": target_delivery.isoformat(),
            "delivery_day_display": day_str,
            "material_expense_rupees": 0.0,
            "labour_hours": labour_h,
            "measurements": historical_meas,
        }

        session.pending_intent = "create_order"
        session.customer_id = customer.id if customer else None
        session.extracted_fields_json = json.dumps(payload)
        session.confirmation_status = "awaiting_confirmation"
        self.db.commit()

        delivery_display = f"{day_str} ({target_delivery.strftime('%d %B %Y')})" if has_date else f"Standard ({day_str}) — badal sakti hain"

        disp_text = (
            f"**Order Preview: {payload['customer_name']}**\n\n"
            f"- **Garment**: {garment} ({specs})\n"
            f"- **Kul Rakam (Total)**: ₹{total_amount}\n"
            f"- **Advance Mila**: ₹{advance_amount}\n"
            f"- **Baaki (Outstanding)**: ₹{outstanding}\n"
            f"- **Delivery**: {delivery_display}\n"
        )
        if historical_meas:
            disp_text += f"- **Naap (Measurements)**: Bust {historical_meas.get('bust', 36)}\", Waist {historical_meas.get('waist', 30)}\"\n"
        disp_text += f"\n**Save kar doon?** (Boliye: *'Haan'* ya *'Nahi, {total_amount} tha'* ya *'Mat save karo'*)"

        date_phrase = f"{day_str} delivery" if has_date else "Standard 4 din baad delivery"
        if advance_amount > 0:
            speech_text = (
                f"{payload['customer_name']} ka {specs} {garment}, "
                f"{total_amount} rupaye total, {advance_amount} advance, {outstanding} baaki. "
                f"{date_phrase}. Save kar doon?"
            )
        else:
            speech_text = (
                f"{payload['customer_name']} ka {specs} {garment}, "
                f"{total_amount} rupaye total, {outstanding} baaki. "
                f"{date_phrase}. Save kar doon?"
            )

        return VoiceTurnResponse(
            session_id=session.id,
            display_text=disp_text,
            speech_text=speech_text,
            detected_intent="create_repeat_order" if customer and customer.orders else "create_order",
            confidence=0.98,
            state="awaiting_confirmation",
            structured_preview=payload,
            suggested_quick_replies=["Haan, save kar do", f"Advance ₹{advance_amount or 200} tha", "Mat save karo"],
        )

    # ---------------- ORDER COMPLETION & EXPENSES ----------------

    def _handle_order_completion_intent(self, session: ConversationSession, transcript: str) -> VoiceTurnResponse:
        customer, new_name, _ = self._extract_customer(transcript)
        active_order = None

        if customer:
            active_order = (
                self.db.query(Order)
                .filter(Order.customer_id == customer.id, Order.status.in_(["pending", "in_progress"]))
                .order_by(Order.created_at.desc())
                .first()
            )
            if not active_order:
                active_order = (
                    self.db.query(Order)
                    .filter(Order.customer_id == customer.id)
                    .order_by(Order.created_at.desc())
                    .first()
                )

        if not active_order:
            active_order = (
                self.db.query(Order)
                .filter(Order.status.in_(["pending", "in_progress"]))
                .order_by(Order.created_at.desc())
                .first()
            )
            if active_order and not customer:
                customer = active_order.customer

        t_low = transcript.lower()
        hours = 3.0
        m_h = re.search(r"(\d+(?:\.\d+)?)\s*(?:ghante|ghanta|hours|hour|h)", t_low)
        if m_h:
            hours = float(m_h.group(1))
        elif "teen" in t_low or "three" in t_low:
            hours = 3.0
        elif "do" in t_low or "two" in t_low:
            hours = 2.0
        elif "chaar" in t_low or "four" in t_low:
            hours = 4.0

        material_expense = 150.0
        amounts = extract_money_amounts(transcript)
        if amounts:
            material_expense = float(amounts[0])

        cust_name = customer.name if customer else (active_order.customer.name if active_order else "Customer")

        payload = {
            "order_id": active_order.id if active_order else None,
            "order_number": active_order.order_number if active_order else "ORD-CURRENT",
            "customer_name": cust_name,
            "labour_hours": hours,
            "material_expense_rupees": material_expense,
            "new_status": "completed",
        }

        session.pending_intent = "complete_order_and_log_expenses"
        session.order_id = active_order.id if active_order else None
        session.extracted_fields_json = json.dumps(payload)
        session.confirmation_status = "awaiting_confirmation"
        self.db.commit()

        disp_text = (
            f"**Complete Order Confirmation: {payload['customer_name']}**\n\n"
            f"- **Order**: {payload['order_number']}\n"
            f"- **Status**: Completed (Tayyar hai)\n"
            f"- **Labour Hours**: {hours} ghante\n"
            f"- **Material Kharcha**: ₹{int(material_expense)}\n\n"
            f"**Save kar doon?**"
        )

        speech_text = (
            f"{payload['customer_name']} ka suit complete mark kar diya gaya hai. "
            f"{int(hours)} ghante labour aur {int(material_expense)} rupaye material kharcha save kar doon?"
        )

        return VoiceTurnResponse(
            session_id=session.id,
            display_text=disp_text,
            speech_text=speech_text,
            detected_intent="complete_order",
            confidence=0.96,
            state="awaiting_confirmation",
            structured_preview=payload,
            suggested_quick_replies=["Haan, save kar do", f"Kharcha ₹{int(material_expense + 50)} tha", "Mat save karo"],
        )

    # ---------------- RECORD PAYMENT ----------------

    def _handle_record_payment_intent(self, session: ConversationSession, transcript: str) -> VoiceTurnResponse:
        customer, new_name, _ = self._extract_customer(transcript)
        target_order = None

        if customer:
            target_order = (
                self.db.query(Order)
                .filter(Order.customer_id == customer.id, Order.remaining_dues_paise > 0)
                .order_by(Order.created_at.desc())
                .first()
            )

        if not target_order:
            target_order = (
                self.db.query(Order)
                .filter(Order.remaining_dues_paise > 0)
                .order_by(Order.created_at.desc())
                .first()
            )
            if target_order and not customer:
                customer = target_order.customer

        amounts = extract_money_amounts(transcript)
        payment_amount = float(amounts[0]) if amounts else 200.0

        current_dues = paise_to_rupees(target_order.remaining_dues_paise) if target_order else 550.0
        new_dues = max(0.0, current_dues - payment_amount)
        cust_name = customer.name if customer else "Customer"

        payload = {
            "order_id": target_order.id if target_order else None,
            "customer_id": customer.id if customer else None,
            "customer_name": cust_name,
            "payment_amount_rupees": payment_amount,
            "previous_dues_rupees": current_dues,
            "remaining_dues_rupees": new_dues,
            "payment_method": "Cash",
        }

        session.pending_intent = "record_payment"
        session.order_id = target_order.id if target_order else None
        session.extracted_fields_json = json.dumps(payload)
        session.confirmation_status = "awaiting_confirmation"
        self.db.commit()

        disp_text = (
            f"**Payment Record Preview: {payload['customer_name']}**\n\n"
            f"- **Rakam prapt hui**: ₹{int(payment_amount)}\n"
            f"- **Purani baaki rakam**: ₹{int(current_dues)}\n"
            f"- **Nayi baaki rakam**: ₹{int(new_dues)}\n\n"
            f"**Save kar doon?**"
        )

        speech_text = (
            f"{int(payment_amount)} rupaye aur mile, ab {int(new_dues)} baaki rahenge. Save kar doon?"
        )

        return VoiceTurnResponse(
            session_id=session.id,
            display_text=disp_text,
            speech_text=speech_text,
            detected_intent="record_payment",
            confidence=0.97,
            state="awaiting_confirmation",
            structured_preview=payload,
            suggested_quick_replies=["Haan, save kar do", f"Rakam ₹{int(payment_amount + 100)} thi", "Mat save karo"],
        )

    # ---------------- RECORD STANDALONE EXPENSE ----------------

    def _handle_record_expense_intent(self, session: ConversationSession, transcript: str) -> VoiceTurnResponse:
        t_low = transcript.lower()
        amounts = extract_money_amounts(transcript)
        amount = float(amounts[0]) if amounts else 80.0

        category = "Material"
        if "bijli" in t_low or "electricity" in t_low or "bill" in t_low:
            category = "Electricity"
        elif "machine" in t_low or "servicing" in t_low or "repair" in t_low or "oil" in t_low:
            category = "Maintenance"
        elif "rent" in t_low or "kiraya" in t_low:
            category = "Rent"
        else:
            category = "Material"

        desc = transcript.capitalize()

        payload = {
            "category": category,
            "description": desc,
            "amount_rupees": amount,
        }

        session.pending_intent = "record_expense"
        session.extracted_fields_json = json.dumps(payload)
        session.confirmation_status = "awaiting_confirmation"
        self.db.commit()

        disp = (
            f"**Kharcha Record Preview:**\n\n"
            f"- **Category**: {category}\n"
            f"- **Description**: {desc}\n"
            f"- **Kharcha**: ₹{int(amount)}\n\n"
            f"**Save kar doon?**"
        )
        speech = f"{category} mein {int(amount)} rupaye kharcha record kar doon?"

        return VoiceTurnResponse(
            session_id=session.id,
            display_text=disp,
            speech_text=speech,
            detected_intent="record_expense",
            confidence=0.98,
            state="awaiting_confirmation",
            structured_preview=payload,
            suggested_quick_replies=["Haan, save kar do", "Mat save karo"],
        )

    # ---------------- PERSONALISED VOCABULARY ----------------

    def _check_vocabulary_or_prompt(self, transcript: str, session: ConversationSession) -> Optional[VoiceTurnResponse]:
        match = re.search(r"([A-Za-z]+)\s+wala\s+gala", transcript, flags=re.IGNORECASE)
        term = match.group(0).strip().lower() if match else "neha wala gala"

        existing = self.db.query(PersonalisedVocabulary).filter(PersonalisedVocabulary.term.ilike(term)).first()
        if existing:
            return None

        session.pending_intent = "learn_vocabulary"
        session.extracted_fields_json = json.dumps({"term": term})
        session.confirmation_status = "awaiting_clarification"
        self.db.commit()

        return VoiceTurnResponse(
            session_id=session.id,
            display_text=f"Asha ke paas **\"{term.title()}\"** ka design pehle se saved nahi hai.\n\nKripya is design ke baare mein batayein (jaise: *'Deep round neck with golden lace border and latkan'*):",
            speech_text=f"{term} mere records mein nahi hai. Kaunsa gala hota hai yeh?",
            detected_intent="learn_vocabulary",
            confidence=0.9,
            state="awaiting_clarification",
            suggested_quick_replies=["Deep round neck with golden lace border and latkan", "Simple square neck with dori"],
        )

    # ---------------- BUSINESS RETRIEVAL QUERIES ----------------

    def _is_retrieval_query(self, transcript_lower: str) -> bool:
        strict_patterns = [
            r"\b(kitna|kitne)\s+(?:paise|rupaye|baki|baaki)\b",
            r"\b(kya|kaunse|kiske)\s+deliver\b",
            r"\b(delivery\s+list|aaj\s+ki\s+delivery|kal\s+ki\s+delivery)\b",
            r"\b(pichle|is)\s+mahine\s+(?:kitna|ki\s+kamai)\b",
            r"\b(fayda|faydemand|profit|profitable)\b",
            r"\b(mere\s+paise|mera\s+hisaab)\b",
            r"\b(customer|customers|grahak)\b.*(?:nahi\s+aaye|inactive|purane)",
            r"nahi\s+aaye",
        ]
        return any(re.search(p, transcript_lower) for p in strict_patterns)

    def _handle_retrieval_query(self, session: ConversationSession, transcript: str) -> VoiceTurnResponse:
        t_low = transcript.lower()

        # Inactive customers inquiry
        if "customer" in t_low or "aaye" in t_low or "inactive" in t_low:
            ret = get_customer_retention_metrics(self.db, inactive_threshold_days=45)
            names = [f"{c.get('name') if isinstance(c, dict) else c.name}" for c in ret.inactive_customers_list[:3]]
            disp = (
                f"**Inactive Customers ({ret.inactive_customers_count} log 45 din se nahi aaye):**\n\n" +
                "\n".join([f"- **{c.get('name') if isinstance(c, dict) else c.name}**: ({c.get('days_inactive') if isinstance(c, dict) else c.days_inactive} din pehle)" for c in ret.inactive_customers_list[:5]])
            )
            speech = f"Lagbhag {ret.inactive_customers_count} customers 45 din se nahi aaye, jismein {', '.join(names[:2])} shamil hain."
            return VoiceTurnResponse(
                session_id=session.id,
                display_text=disp,
                speech_text=speech,
                detected_intent="retrieve_inactive_customers",
                confidence=0.95,
                state="ready",
            )

        # 1. Deliveries inquiry
        if "deliver" in t_low or "kal" in t_low or "aaj" in t_low:
            tomorrow_start = datetime.datetime.utcnow().replace(hour=0, minute=0, second=0)
            tomorrow_end = tomorrow_start + datetime.timedelta(days=2)
            orders = (
                self.db.query(Order)
                .filter(Order.delivery_date >= tomorrow_start, Order.delivery_date <= tomorrow_end)
                .all()
            )
            if not orders:
                orders = (
                    self.db.query(Order)
                    .filter(Order.status.in_(["pending", "in_progress"]))
                    .order_by(Order.delivery_date.asc())
                    .limit(3)
                    .all()
                )

            names = [f"{o.customer.name} ({o.garment_type})" for o in orders]
            disp = (
                f"**Aane wali deliveries ({len(orders)} orders):**\n\n" +
                "\n".join([f"- **{o.customer.name}**: {o.garment_type} (Status: {o.status.title()})" for o in orders])
            )
            speech = f"Aane wali deliveries mein {', '.join(names[:2])} shamil hain."

            return VoiceTurnResponse(
                session_id=session.id,
                display_text=disp,
                speech_text=speech,
                detected_intent="retrieve_deliveries",
                confidence=0.95,
                state="ready",
            )

        # 2. Total dues inquiry
        if "mere" in t_low and ("paise" in t_low or "baaki" in t_low):
            unpaid = self.db.query(Order).filter(Order.remaining_dues_paise > 0, Order.status != "cancelled").all()
            total_dues = sum(paise_to_rupees(o.remaining_dues_paise) for o in unpaid)
            count = len(unpaid)
            top_dues = sorted(unpaid, key=lambda x: x.remaining_dues_paise, reverse=True)[:3]
            top_str = ", ".join([f"{o.customer.name} (₹{int(paise_to_rupees(o.remaining_dues_paise))})" for o in top_dues])

            disp = (
                f"**Kul Baaki Rakam (Outstanding Dues):**\n\n"
                f"- **Total Outstanding**: ₹{int(total_dues)}\n"
                f"- **Pending Orders**: {count} orders\n"
                f"- **Top Pending**: {top_str}"
            )
            speech = f"Market mein kul {int(total_dues)} rupaye baaki hain {count} orders par, jismein {top_str} shamil hain."

            return VoiceTurnResponse(
                session_id=session.id,
                display_text=disp,
                speech_text=speech,
                detected_intent="retrieve_total_dues",
                confidence=0.95,
                state="ready",
            )

        # 3. Customer specific dues
        cust, _, matched_custs = self._extract_customer(transcript)
        if not cust and matched_custs:
            cust = matched_custs[0]

        if cust and ("paise" in t_low or "baaki" in t_low):
            orders = [o for o in cust.orders if o.remaining_dues_paise > 0 and o.status != "cancelled"]
            cust_dues = sum(paise_to_rupees(o.remaining_dues_paise) for o in orders)
            disp = f"**{cust.name} ke Baaki Dues:** ₹{int(cust_dues)}"
            speech = f"{cust.name} ke kul {int(cust_dues)} rupaye baaki hain."
            return VoiceTurnResponse(
                session_id=session.id,
                display_text=disp,
                speech_text=speech,
                detected_intent="retrieve_customer_dues",
                confidence=0.95,
                state="ready",
            )

        # 4. Earnings inquiry
        if "pichle" in t_low or "kamaya" in t_low or "mahine" in t_low:
            completed_orders = self.db.query(Order).filter(Order.status.in_(["completed", "delivered"])).all()
            rev = sum(paise_to_rupees(o.total_amount_paise) for o in completed_orders)
            mat = sum(paise_to_rupees(o.material_expense_paise) for o in completed_orders)
            earnings = round(rev - mat, 2)

            disp = (
                f"**Pichle Mahine Ki Kamai:**\n\n"
                f"- **Completed Orders Revenue**: ₹{int(rev)}\n"
                f"- **Material Kharcha**: ₹{int(mat)}\n"
                f"- **Earnings After Recorded Costs**: ₹{int(earnings)}\n\n"
                f"*Dhyan dein: Yeh material expenses ke baad ki kamai hai.*"
            )
            speech = f"Pichle mahine completed orders par material kharche ke baad kul kamai lagbhag {int(earnings)} rupaye rahi."
            return VoiceTurnResponse(
                session_id=session.id,
                display_text=disp,
                speech_text=speech,
                detected_intent="retrieve_earnings",
                confidence=0.95,
                state="ready",
            )

        # 5. Profitability inquiry
        profitability = calculate_category_profitability(self.db)
        if profitability:
            top_cat = max(profitability, key=lambda x: x.earnings_per_hour_rupees)
            disp = (
                f"**Profitability Analysis by Garment Category:**\n\n"
                f"Aapke business mein sabse zyada faydemand category **{top_cat.category}** hai.\n"
                f"- **Earnings Yield**: ₹{top_cat.earnings_per_hour_rupees}/ghanta\n"
                f"- **Total Logged Hours**: {top_cat.total_labour_hours} ghante\n\n"
                f"*Salah: {top_cat.category} orders par focus karein kyunki yeh aapko prati ghanta sabse acchi kamai dete hain.*"
            )
            speech = f"Sabse zyada kamai {top_cat.category} mein ho rahi hai, lagbhag {int(top_cat.earnings_per_hour_rupees)} rupaye prati ghanta."
        else:
            disp = "Abhi tak paryapt completed orders ka data nahi hai."
            speech = "Abhi aur orders complete hone par yeh jaankari uplabdh hogi."

        return VoiceTurnResponse(
            session_id=session.id,
            display_text=disp,
            speech_text=speech,
            detected_intent="retrieve_profitability",
            confidence=0.95,
            state="ready",
        )

    # ---------------- CAPACITY & WHAT-IF ----------------

    def _handle_capacity_query(self, session: ConversationSession, transcript: str) -> VoiceTurnResponse:
        qty = 5
        m_qty = re.search(r"(\d+)\s*(?:suit|blouse|lehenga|piece)", transcript, flags=re.IGNORECASE)
        if m_qty:
            qty = int(m_qty.group(1))

        garment = "Suit"
        for g, _ in GARMENT_PATTERNS:
            if g.lower() in transcript.lower():
                garment = g
                break

        target_date = resolve_relative_date(transcript)
        result = check_workload_capacity(self.db, target_date=target_date, garment_type=garment, quantity=qty)

        disp = (
            f"**Workload & Capacity Analysis ({qty} {garment}s by {target_date.strftime('%A, %d %b')})**\n\n"
            f"- **Result**: {'Haan, ho jayega! Time uplabdh hai.' if result.can_fulfill else 'CUIDADO: Overbooking risk!'} \n"
            f"- **Available Hours**: {result.available_hours_until_target} ghante\n"
            f"- **Committed Pending Work**: {result.committed_pending_hours} ghante\n"
            f"- **New Order Work**: {result.new_order_estimated_hours} ghante\n"
            f"- **Net Balance**: {result.remaining_hours_surplus_or_deficit} ghante\n\n"
            f"{result.explanation}"
        )

        speech = (
            f"{'Haan, ho jayega! ' if result.can_fulfill else 'Yeh order lena risky hoga. '} "
            f"Aapke paas {result.available_hours_until_target} ghante bache hain jabki kaam ke liye lagbhag "
            f"{result.committed_pending_hours + result.new_order_estimated_hours} ghante chahiye."
        )

        return VoiceTurnResponse(
            session_id=session.id,
            display_text=disp,
            speech_text=speech,
            detected_intent="check_capacity",
            confidence=0.96,
            state="ready",
        )

    def _handle_whatif_query(self, session: ConversationSession, transcript: str) -> VoiceTurnResponse:
        amounts = extract_money_amounts(transcript)
        p1 = 500.0
        p2 = 600.0
        if len(amounts) >= 2:
            p1 = float(min(amounts))
            p2 = float(max(amounts))

        garment = "Suit"
        for g, _ in GARMENT_PATTERNS:
            if g.lower() in transcript.lower():
                garment = g
                break

        from analytics_engine import simulate_what_if_pricing
        sim = simulate_what_if_pricing(self.db, garment_type=garment, current_price_rupees=p1, new_price_rupees=p2)

        disp = (
            f"**What-If Simulation: {garment} (₹{int(p1)} -> ₹{int(p2)})**\n\n"
            f"{sim.explanation}\n\n"
            f"> [!NOTE]\n"
            f"> {sim.difference_between_revenue_and_profit_note}"
        )

        speech = (
            f"Agar aap rate {int(p1)} se {int(p2)} karti hain, toh lagbhag {int(sim.projected_monthly_revenue_change_rupees)} "
            f"rupaye prati mahina aur quarterly {int(sim.projected_quarterly_gain_rupees)} rupaye badhenge."
        )

        return VoiceTurnResponse(
            session_id=session.id,
            display_text=disp,
            speech_text=speech,
            detected_intent="simulate_whatif",
            confidence=0.96,
            state="ready",
        )

    # ---------------- CONFIRMATION & VERBAL CORRECTIONS ----------------

    def _handle_confirmation_turn(self, session: ConversationSession, transcript: str) -> VoiceTurnResponse:
        transcript_lower = transcript.lower()

        # Check for verbal correction
        if "nahi" in transcript_lower or "tha" in transcript_lower or "hoga" in transcript_lower:
            return self._handle_verbal_correction(session, transcript)

        # Check for confirmation: "Haan", "Yes", "Save", "Kar do", "Thik hai"
        if re.search(r"\b(haan|ha|yes|save|kar do|save kar do|theek hai|thik hai|ok|sure|proceed|sahi hai)\b", transcript_lower):
            return self.confirm_and_execute(session.id)

        # Check if user switched to another distinct order or inquiry
        amounts = extract_money_amounts(transcript)
        has_garment_term = any(k in transcript_lower for k in ["suit", "blouse", "kurti", "lehenga", "gala", "neck", "silai", "pant", "shirt"])
        has_customer_particle = bool(re.search(r"\b([a-zA-Z]+)\s+(?:ka|ki|ke|ga|da|ko)\b", transcript_lower))
        if (has_garment_term and len(amounts) > 0) or has_customer_particle or self._is_retrieval_query(transcript_lower):
            session.confirmation_status = "idle"
            session.pending_intent = None
            session.extracted_fields_json = "{}"
            self.db.commit()
            return self.process_turn(transcript, session_id=session.id)

        return VoiceTurnResponse(
            session_id=session.id,
            display_text="Kya aap is record ko save karna chahti hain? Boliye: **'Haan'** ya correction batayein jaise **'Nahi, 850 tha'** ya **'Mat save karo'**.",
            speech_text="Kya save kar doon? Haan boliye ya correction batayein.",
            detected_intent="awaiting_confirmation",
            confidence=0.9,
            state="awaiting_confirmation",
            suggested_quick_replies=["Haan, save kar do", "Nahi, 850 tha", "Mat save karo"],
        )

    def _handle_verbal_correction(self, session: ConversationSession, transcript: str) -> VoiceTurnResponse:
        payload = json.loads(session.extracted_fields_json or "{}")
        amounts = extract_money_amounts(transcript)

        if amounts:
            corrected_val = amounts[0]
            if "advance" in transcript.lower():
                payload["advance_payment_rupees"] = corrected_val
                payload["remaining_dues_rupees"] = max(0, payload.get("total_amount_rupees", 850) - corrected_val)
            else:
                payload["total_amount_rupees"] = corrected_val
                adv = payload.get("advance_payment_rupees", 300)
                payload["remaining_dues_rupees"] = max(0, corrected_val - adv)

        session.extracted_fields_json = json.dumps(payload)
        self.db.commit()

        c_name = payload.get("customer_name", "Customer")
        tot = payload.get("total_amount_rupees", 850)
        adv = payload.get("advance_payment_rupees", 300)
        rem = payload.get("remaining_dues_rupees", 550)

        disp = (
            f"**Correction updated:**\n\n"
            f"- **Customer**: {c_name}\n"
            f"- **Total**: ₹{tot}\n"
            f"- **Advance**: ₹{adv}\n"
            f"- **Baaki (Remaining)**: ₹{rem}\n\n"
            f"**Ab save kar doon?**"
        )
        speech = f"Correction note kar liya: Total {tot} rupaye, {adv} advance, {rem} baaki. Ab save kar doon?"

        return VoiceTurnResponse(
            session_id=session.id,
            display_text=disp,
            speech_text=speech,
            detected_intent="correct_field",
            confidence=0.98,
            state="awaiting_confirmation",
            structured_preview=payload,
            suggested_quick_replies=["Haan, ab save kar do", "Mat save karo"],
        )

    # ---------------- ATOMIC DATABASE EXECUTION ----------------

    def confirm_and_execute(self, session_id: str, overrides: Optional[Dict[str, Any]] = None) -> VoiceTurnResponse:
        session = self.db.query(ConversationSession).filter(ConversationSession.id == session_id).first()
        if not session or not session.pending_intent:
            return VoiceTurnResponse(
                session_id=session_id,
                display_text="Koi pending action nahi mila jise save karna ho.",
                speech_text="Koi pending action nahi mila.",
                detected_intent="none",
                confidence=1.0,
                state="ready",
            )

        payload = json.loads(session.extracted_fields_json or "{}")
        if overrides:
            payload.update(overrides)

        intent = session.pending_intent

        try:
            # 1. Execute order creation
            if intent in ["create_order", "create_repeat_order"]:
                customer_id = payload.get("customer_id")
                cust_name = payload.get("customer_name")
                if not customer_id:
                    cust = self.db.query(Customer).filter(Customer.name == cust_name).first()
                    if not cust:
                        cust = Customer(name=cust_name or "Walk-in Customer", is_repeat=False)
                        self.db.add(cust)
                        self.db.flush()
                    customer_id = cust.id

                today_tag = datetime.datetime.utcnow().strftime("%Y%m%d")
                order_count = self.db.query(Order).count() + 1
                order_num = f"ORD-{today_tag}-{order_count:03d}"

                tot_paise = rupees_to_paise(float(payload.get("total_amount_rupees", 850)))
                adv_paise = rupees_to_paise(float(payload.get("advance_payment_rupees", 300)))
                rem_paise = max(0, tot_paise - adv_paise)

                deliv_dt = datetime.datetime.fromisoformat(payload.get("delivery_date", datetime.datetime.utcnow().isoformat()))

                new_order = Order(
                    order_number=order_num,
                    customer_id=customer_id,
                    garment_type=payload.get("garment_type", "Suit"),
                    specifications=payload.get("specifications", "Standard"),
                    total_amount_paise=tot_paise,
                    advance_payment_paise=adv_paise,
                    remaining_dues_paise=rem_paise,
                    material_expense_paise=0,
                    labour_hours=0.0,
                    delivery_date=deliv_dt,
                    status="pending",
                    work_progress_pct=0,
                    idempotency_key=f"order-voice-{session.id}",
                )
                self.db.add(new_order)
                self.db.flush()

                if payload.get("measurements"):
                    self.db.add(
                        HistoricalMeasurementSnapshot(
                            order_id=new_order.id,
                            snapshot_json=json.dumps(payload["measurements"]),
                        )
                    )

                if adv_paise > 0:
                    self.db.add(
                        Payment(
                            order_id=new_order.id,
                            customer_id=customer_id,
                            amount_paise=adv_paise,
                            payment_method="Cash",
                            notes="Advance payment received during order booking",
                            idempotency_key=f"pay-voice-{session.id}",
                        )
                    )

                self.db.add(
                    Reminder(
                        customer_id=customer_id,
                        order_id=new_order.id,
                        reminder_type="delivery",
                        title=f"{payload.get('customer_name')} - {payload.get('garment_type')} Delivery",
                        message=f"Order {order_num} scheduled for delivery on {deliv_dt.strftime('%d %b')}. Baaki dues: ₹{paise_to_rupees(rem_paise)}.",
                        due_date=deliv_dt,
                        status="pending",
                    )
                )

                self.db.add(
                    ConfirmedAction(
                        session_id=session.id,
                        action_type="create_order",
                        payload_json=json.dumps(payload),
                    )
                )

                session.pending_intent = None
                session.extracted_fields_json = "{}"
                session.confirmation_status = "confirmed"
                self.db.commit()

                disp = (
                    f"Order successfully save ho gaya!\n\n"
                    f"- **Order No**: `{order_num}`\n"
                    f"- **Customer**: {payload.get('customer_name')}\n"
                    f"- **Advance Jama**: ₹{payload.get('advance_payment_rupees')}\n"
                    f"- **Baaki Dues**: ₹{payload.get('remaining_dues_rupees')}\n"
                    f"- **Delivery Reminder**: Created for {deliv_dt.strftime('%A, %d %B %Y')}"
                )
                speech = f"{payload.get('customer_name')} ka order successfully save ho gaya. Delivery reminder set hai."

                return VoiceTurnResponse(
                    session_id=session.id,
                    display_text=disp,
                    speech_text=speech,
                    detected_intent="create_order_success",
                    confidence=1.0,
                    state="success",
                    structured_preview={"order_number": order_num, "status": "saved"},
                )

            # 2. Execute order completion & expense logging
            elif intent == "complete_order_and_log_expenses":
                order_id = payload.get("order_id")
                order = self.db.query(Order).filter(Order.id == order_id).first() if order_id else None
                if not order:
                    order = self.db.query(Order).order_by(Order.created_at.desc()).first()

                hours = float(payload.get("labour_hours", 3.0))
                mat_paise = rupees_to_paise(float(payload.get("material_expense_rupees", 150.0)))

                if order:
                    order.status = "completed"
                    order.work_progress_pct = 100
                    order.labour_hours = hours
                    order.material_expense_paise = mat_paise

                    self.db.add(
                        LabourRecord(
                            order_id=order.id,
                            hours_spent=hours,
                            activity_description="Stitching and completion",
                        )
                    )

                    self.db.add(
                        Expense(
                            order_id=order.id,
                            category="Material",
                            description=f"Material expense for {order.customer.name}'s {order.garment_type}",
                            amount_paise=mat_paise,
                        )
                    )

                session.pending_intent = None
                session.extracted_fields_json = "{}"
                session.confirmation_status = "confirmed"
                self.db.commit()

                disp = (
                    f"Order completed mark ho gaya!\n\n"
                    f"- **Status**: Completed\n"
                    f"- **Labour Hours**: {hours} ghante logged\n"
                    f"- **Material Kharcha**: ₹{paise_to_rupees(mat_paise)} recorded"
                )
                speech = f"Order complete mark ho gaya. {hours} ghante aur {int(paise_to_rupees(mat_paise))} rupaye kharcha save ho gaya."

                return VoiceTurnResponse(
                    session_id=session.id,
                    display_text=disp,
                    speech_text=speech,
                    detected_intent="complete_order_success",
                    confidence=1.0,
                    state="success",
                )

            # 3. Execute payment recording
            elif intent == "record_payment":
                order_id = payload.get("order_id")
                cust_id = payload.get("customer_id")
                pay_paise = rupees_to_paise(float(payload.get("payment_amount_rupees", 200.0)))

                order = self.db.query(Order).filter(Order.id == order_id).first() if order_id else None
                if order:
                    order.remaining_dues_paise = max(0, order.remaining_dues_paise - pay_paise)
                    cust_id = order.customer_id

                self.db.add(
                    Payment(
                        order_id=order.id if order else None,
                        customer_id=cust_id,
                        amount_paise=pay_paise,
                        payment_method=payload.get("payment_method", "Cash"),
                        notes="Recorded via Voice Assistant",
                    )
                )

                session.pending_intent = None
                session.extracted_fields_json = "{}"
                session.confirmation_status = "confirmed"
                self.db.commit()

                rem = paise_to_rupees(order.remaining_dues_paise) if order else 0.0
                disp = (
                    f"Payment successfully save ho gayi!\n\n"
                    f"- **Rakam**: ₹{paise_to_rupees(pay_paise)}\n"
                    f"- **Remaining Dues**: ₹{rem}"
                )
                speech = f"{int(paise_to_rupees(pay_paise))} rupaye ki payment save ho gayi hai. Ab {int(rem)} rupaye baaki hain."

                return VoiceTurnResponse(
                    session_id=session.id,
                    display_text=disp,
                    speech_text=speech,
                    detected_intent="record_payment_success",
                    confidence=1.0,
                    state="success",
                )

            # 4. Execute standalone expense recording
            elif intent == "record_expense":
                category = payload.get("category", "Material")
                desc = payload.get("description", "Recorded via Voice")
                amount_paise = rupees_to_paise(float(payload.get("amount_rupees", 80.0)))

                self.db.add(
                    Expense(
                        order_id=None,
                        category=category,
                        description=desc,
                        amount_paise=amount_paise,
                    )
                )

                session.pending_intent = None
                session.extracted_fields_json = "{}"
                session.confirmation_status = "confirmed"
                self.db.commit()

                disp = (
                    f"Kharcha successfully save ho gaya!\n\n"
                    f"- **Category**: {category}\n"
                    f"- **Rakam**: ₹{paise_to_rupees(amount_paise)}\n"
                    f"- **Details**: {desc}"
                )
                speech = f"{int(paise_to_rupees(amount_paise))} rupaye ka {category} kharcha save ho gaya."

                return VoiceTurnResponse(
                    session_id=session.id,
                    display_text=disp,
                    speech_text=speech,
                    detected_intent="record_expense_success",
                    confidence=1.0,
                    state="success",
                )

            # 5. Execute vocabulary learning
            elif intent == "learn_vocabulary":
                term = payload.get("term", "neha wala gala")
                desc = payload.get("description", "Deep round neck with golden lace border and latkan")

                self.db.add(
                    PersonalisedVocabulary(
                        term=term,
                        definition_description=desc,
                    )
                )
                session.pending_intent = None
                session.extracted_fields_json = "{}"
                session.confirmation_status = "confirmed"
                self.db.commit()

                disp = f"Naya word save ho gaya: **\"{term.title()}\"** = *{desc}*.\nAage se jab aap yeh bolein gi, Asha ise pehchan legi!"
                speech = f"{term} design yaad rakh liya gaya hai."

                return VoiceTurnResponse(
                    session_id=session.id,
                    display_text=disp,
                    speech_text=speech,
                    detected_intent="learn_vocabulary_success",
                    confidence=1.0,
                    state="success",
                )

        except Exception as e:
            self.db.rollback()
            return VoiceTurnResponse(
                session_id=session.id,
                display_text=f"Save karte samay error aaya: {str(e)}. Data safe hai, kripya dubara try karein.",
                speech_text="Save karte samay error aaya. Kripya dubara try karein.",
                detected_intent="error",
                confidence=0.0,
                state="error",
            )
