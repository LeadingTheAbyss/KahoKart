"""Fixed reply templates. Every number/product/freshness fact is filled from catalog/tool results, never LLM text."""

from dataclasses import dataclass

from .catalog import L


@dataclass
class Reply:
    display: str
    speech: str


def T(h, hi, en):
    return L(h, hi, en)


TEMPLATES: dict[str, L] = {
    "greet": T(
        "Namaste! Aaj kya mangwana hai?", "नमस्ते! आज क्या मंगवाना है?", "Namaste! What would you like to order today?"
    ),
    "ask_qty": T("Kitna chahiye?", "कितना चाहिए?", "How much do you need?"),
    "ask_addr": T(
        "Aapka address kya hai? Boliye, ya location button dabaiye.",
        "आपका पता क्या है? बोलिए, या लोकेशन बटन दबाइए।",
        "What is your address? Please say it, or press the location button.",
    ),
    "confirm_addr": T(
        "Aapka address hai: {a}. Sahi hai?", "आपका पता है: {a}। सही है?", "Your address is: {a}. Is that right?"
    ),
    "ask_save": T("Yaad rakhun?", "याद रखूँ?", "Shall I remember it?"),
    "addr_saved": T(
        "Theek hai, address yaad rakh liya.", "ठीक है, पता याद रख लिया।", "Okay, I have saved your address."
    ),
    "addr_once": T("Theek hai, sirf is baar ke liye.", "ठीक है, सिर्फ़ इस बार के लिए।", "Okay, just for this order."),
    "loc_denied": T(
        "Location nahi mili. Address boliye, ya paas ka koi landmark bataiye.",
        "लोकेशन नहीं मिली। पता बोलिए, या पास का कोई लैंडमार्क बताइए।",
        "I could not get your location. Please say your address, or a landmark nearby.",
    ),
    "ask_landmark": T(
        "Main aapki jagah pakki nahi kar paaya{area}. Paas ki koi mashhoor jagah ya landmark bataiye, jaise mandir, dukaan ya school.",
        "मैं आपकी जगह पक्की नहीं कर पाया{area}। पास की कोई मशहूर जगह या लैंडमार्क बताइए, जैसे मंदिर, दुकान या स्कूल।",
        "I could not pinpoint where you are{area}. Please tell me a landmark nearby, like a temple, shop or school.",
    ),
    "many_options": T(
        "{n} option hain, neeche dikh rahe hain. Jaise {o1} {p1} rupaye, {o2} {p2} rupaye. Kaunsa chahiye?",
        "{n} विकल्प हैं, नीचे दिख रहे हैं। जैसे {o1} {p1} रुपये, {o2} {p2} रुपये। कौनसा चाहिए?",
        "There are {n} options, shown below. For example {o1} {p1} rupees, {o2} {p2} rupees. Which one?",
    ),
    "two_options": T(
        "Do option hain: {o1} {p1} rupaye, {o2} {p2} rupaye. Kaunsa?",
        "दो विकल्प हैं: {o1} {p1} रुपये, {o2} {p2} रुपये। कौनसा?",
        "There are two options: {o1} {p1} rupees, {o2} {p2} rupees. Which one?",
    ),
    "ask_either": T("{a} ya {b}?", "{a} या {b}?", "{a} or {b}?"),
    "confirm_add": T(
        "{pn}, {q}, {price} rupaye, {store} se, {eta} minute mein. Add kar doon?",
        "{pn}, {q}, {price} रुपये, {store} से, {eta} मिनट में। जोड़ दूँ?",
        "{pn}, {q}, {price} rupees, from {store}, in {eta} minutes. Shall I add it?",
    ),
    "provider_set": T("Theek hai, ab {provider}.", "ठीक है, अब {provider}।", "Okay, now using {provider}."),
    "provider_fallback": T(
        "Chune hue platform pe ye nahi hai, {provider} se mil jayega.",
        "चुने हुए प्लैटफ़ॉर्म पर यह नहीं है, {provider} से मिल जाएगा।",
        "It is not on your chosen platform; I can get it from {provider}.",
    ),
    "compare": T("{pn}: {lines}.", "{pn}: {lines}।", "{pn}: {lines}."),
    "compare_line": T(
        "{provider} {price} rupaye, {eta} minute",
        "{provider} {price} रुपये, {eta} मिनट",
        "{provider} {price} rupees, {eta} minutes",
    ),
    "compare_out": T("{provider} pe nahi hai", "{provider} पर नहीं है", "not on {provider}"),
    "chose_because": T(
        "Maine {pn} chuna, kyunki {reason}.", "मैंने {pn} चुना, क्योंकि {reason}।", "I picked {pn} because {reason}."
    ),
    "r_fresh": T("iska {info}", "इसकी {info}", "its {info}"),
    "r_fastest": T("ye sabse jaldi pahunchta hai", "यह सबसे जल्दी पहुँचता है", "it arrives fastest"),
    "price_range": T(
        "{n} option hain, {lo} se {hi} rupaye tak. Sabse sasta {pn} hai, {p} rupaye ka.",
        "{n} विकल्प हैं, {lo} से {hi} रुपये तक। सबसे सस्ता {pn} है, {p} रुपये का।",
        "There are {n} options, from {lo} to {hi} rupees. The cheapest is {pn} at {p} rupees.",
    ),
    "r_priciest": T("ye sabse mehnga hai", "यह सबसे महंगा है", "it is the most expensive"),
    "r_best": T("isaki rating sabse achhi hai", "इसकी रेटिंग सबसे अच्छी है", "it has the best rating"),
    "pick_help": T(
        "Samajh nahi aaya. Brand ka naam, pehla ya doosra, ya 'sabse sasta' ya 'sabse achha' boliye, ya neeche se chuniye.",
        "समझ नहीं आया। ब्रांड का नाम, पहला या दूसरा, या 'सबसे सस्ता' या 'सबसे अच्छा' बोलिए, या नीचे से चुनिए।",
        "I did not get that. Say a brand name, first or second, 'cheapest' or 'best', or pick from below.",
    ),
    "r_cheapest": T("ye sabse sasta hai", "यह सबसे सस्ता है", "it is the cheapest"),
    "note_nofresh": T(
        "Is product ki freshness jaankari nahi hai.",
        "इस प्रोडक्ट की ताज़गी की जानकारी नहीं है।",
        "I do not have freshness information for this product.",
    ),
    "pack_split": T("{size} ke {n} pack, sahi hai?", "{size} के {n} पैक, सही है?", "{n} packs of {size}, is that right?"),
    "nearest": T(
        "{asked} nahi hai; {have} ka hai. Chalega?",
        "{asked} नहीं है; {have} का है। चलेगा?",
        "{asked} is not available; there is {have}. Is that okay?",
    ),
    "added": T("Add ho gaya. Aur kuch chahiye?", "जुड़ गया। और कुछ चाहिए?", "Added. Anything else?"),
    "dropped": T(
        "Theek hai, chhod diya. Aur kuch chahiye?",
        "ठीक है, छोड़ दिया। और कुछ चाहिए?",
        "Okay, dropped that. Anything else?",
    ),
    "info_unknown": T("Ye jaankari nahi hai.", "यह जानकारी नहीं है।", "I do not have that information."),
    "fresh_answer": T("{pn}: {info}.", "{pn}: {info}।", "{pn}: {info}."),
    "price_answer": T(
        "{pn} {price} rupaye ka hai, {eta} minute mein aayega.",
        "{pn} {price} रुपये का है, {eta} मिनट में आएगा।",
        "{pn} costs {price} rupees and arrives in {eta} minutes.",
    ),
    "chg_confirm": T(
        "{pn} {size} ke {n} pack, kul {total} rupaye. Badal doon?",
        "{pn} {size} के {n} पैक, कुल {total} रुपये। बदल दूँ?",
        "{pn}: {n} packs of {size}, total {total} rupees. Shall I change it?",
    ),
    "chg_done": T("Badal diya. Aur kuch chahiye?", "बदल दिया। और कुछ चाहिए?", "Changed. Anything else?"),
    "rm_confirm": T("{pn} hata doon?", "{pn} हटा दूँ?", "Remove {pn}?"),
    "rm_done": T("Hata diya. Aur kuch chahiye?", "हटा दिया। और कुछ चाहिए?", "Removed. Anything else?"),
    "kept": T(
        "Theek hai, cart waisa hi hai. Aur kuch chahiye?",
        "ठीक है, कार्ट वैसा ही है। और कुछ चाहिए?",
        "Okay, the cart stays as it is. Anything else?",
    ),
    "ask_what": T("Kya chahiye?", "क्या चाहिए?", "What would you like?"),
    "review": T(
        "Aapke cart mein: {lines}. Kul {total} rupaye, {eta} minute mein. Order sahi hai?",
        "आपके कार्ट में: {lines}। कुल {total} रुपये, {eta} मिनट में। ऑर्डर सही है?",
        "In your cart: {lines}. Total {total} rupees, in {eta} minutes. Is the order correct?",
    ),
    "review_line": T(
        "{pn} ({store}), {q}, {price} rupaye", "{pn} ({store}), {q}, {price} रुपये", "{pn} ({store}), {q}, {price} rupees"
    ),
    "ask_change": T("Kya badalna hai?", "क्या बदलना है?", "What would you like to change?"),
    "checkout_ready": T(
        "Theek hai! Neeche 'Order Place Karein' button dabaiye.",
        "ठीक है! नीचे 'ऑर्डर प्लेस करें' बटन दबाइए।",
        "Great! Please press the 'Place Order' button below.",
    ),
    "demo_checkout": T(
        "Order ho gaya, koi paisa nahi kata.", "ऑर्डर हो गया, कोई पैसा नहीं कटा।", "Order placed, no money was charged."
    ),
    "empty_cart": T(
        "Cart khaali hai. Kya mangwana hai?",
        "कार्ट खाली है। क्या मंगवाना है?",
        "Your cart is empty. What would you like to order?",
    ),
    "miss": T(
        "Aawaaz saaf nahi aayi, dobara boliye.",
        "आवाज़ साफ़ नहीं आई, दोबारा बोलिए।",
        "I could not hear that clearly, please say it again.",
    ),
    "tiles": T("Neeche se chuniye.", "नीचे से चुनिए।", "Please choose from below."),
    "not_stocked": T(
        "Ye abhi nahi hai. Neeche se chuniye.",
        "यह अभी उपलब्ध नहीं है। नीचे से चुनिए।",
        "That is not available yet. Please choose from below.",
    ),
    "silence1": T("Main yahin hoon.", "मैं यहीं हूँ।", "I am right here."),
    "silence2": T("Neeche Haan ya Nahi dabaiye.", "नीचे हाँ या नहीं दबाइए।", "Please press Yes or No below."),
    "too_much": T(
        "Itna zyada nahi mil sakta. Kam batayiye.",
        "इतना ज़्यादा नहीं मिल सकता। कम बताइए।",
        "That is too much for one order. Please say a smaller amount.",
    ),
    "review_answer": T(
        "{pn}, {store} se: rating {rating} star, {count} reviews. {review}",
        "{pn}, {store} से: रेटिंग {rating} स्टार, {count} रिव्यू। {review}",
        "{pn} from {store}: rated {rating} stars, {count} reviews. {review}",
    ),
    "need_answer": T("Zara dobara boliye.", "ज़रा दोबारा बोलिए।", "Please say that again."),
}


def render(key: str, form: str, speech_form: str, **kw) -> Reply:
    """Render a template for display form and speech form. Values may be L objects."""
    tpl = TEMPLATES[key]

    def fill(f: str) -> str:
        vals = {k: (v.get(f) if isinstance(v, L) else v) for k, v in kw.items()}
        return tpl.get(f).format(**vals)

    return Reply(display=fill(form), speech=fill(speech_form))


def join(*replies: "Reply") -> Reply:
    rs = [r for r in replies if r]
    return Reply(" ".join(r.display for r in rs), " ".join(r.speech for r in rs))


_LOAN = {"विकल्प": "ऑप्शन", "पता": "एड्रेस", "ताज़गी": "फ्रेशनेस", "उपलब्ध": "अवेलेबल"}


def hinglishize(speech: str) -> str:
    """Hinglish replies speak the same words as the Hinglish text: English loanwords stay English
    (spelled in Devanagari so the Hindi voice pronounces them), instead of formal Hindi ones."""
    for k, v in _LOAN.items():
        speech = speech.replace(k, v)
    return speech


def forms_for(lang: str) -> tuple[str, str]:
    """(display form, speech form) for a reply language."""
    if lang == "en":
        return "en", "en"
    if lang == "hi":
        return "hi", "hi"
    return "hinglish", "hi"
