import type { Lang } from "./api";

// Static UI labels only. Anything the assistant says comes from the backend's fixed templates.
const L: Record<string, { hinglish: string; hi: string; en: string }> = {
  step1: { hinglish: "Kya chahiye", hi: "क्या चाहिए", en: "What you need" },
  step2: { hinglish: "Pata", hi: "पता", en: "Address" },
  step3: { hinglish: "Chunav", hi: "चुनाव", en: "Choose" },
  step4: { hinglish: "Jaanch aur order", hi: "जाँच और ऑर्डर", en: "Review and order" },
  stepWord: { hinglish: "Kadam", hi: "कदम", en: "Step" },
  platform: { hinglish: "Platform", hi: "प्लैटफ़ॉर्म", en: "Platform" },
  both: { hinglish: "Dono", hi: "दोनों", en: "Best of both" },
  appName: { hinglish: "KahoKart", hi: "कहोकार्ट", en: "KahoKart" },
  chooseLang: { hinglish: "Aap kaunsi bhasha mein baat karenge?", hi: "आप किस भाषा में बात करेंगे?", en: "Which language will you speak?" },
  chooseHint: { hinglish: "Pehla chuna hua jawab ki bhasha hogi. Ek se zyada chun sakte hain.", hi: "पहली चुनी भाषा में जवाब मिलेगा। एक से ज़्यादा चुन सकते हैं।", en: "The first one you tap is the reply language. You can pick more than one." },
  hindi: { hinglish: "हिन्दी", hi: "हिन्दी", en: "हिन्दी" },
  english: { hinglish: "English", hi: "English", en: "English" },
  hinglish: { hinglish: "Hinglish", hi: "Hinglish", en: "Hinglish" },
  start: { hinglish: "Shuru karein", hi: "शुरू करें", en: "Start" },
  language: { hinglish: "Bhasha", hi: "भाषा", en: "Language" },
  cart: { hinglish: "Cart", hi: "कार्ट", en: "Cart" },
  orders: { hinglish: "Pichhle order", hi: "पिछले ऑर्डर", en: "Previous orders" },
  ordersEmpty: { hinglish: "Abhi tak koi order nahi hai.", hi: "अभी तक कोई ऑर्डर नहीं है।", en: "No orders yet." },
  orderAgain: { hinglish: "Dobara order karein", hi: "दोबारा ऑर्डर करें", en: "Order again" },
  itemsWord: { hinglish: "saman", hi: "सामान", en: "items" },
  idle: { hinglish: "Sun raha hoon", hi: "सुन रहा हूँ", en: "Listening" },
  listening: { hinglish: "Sun raha hoon", hi: "सुन रहा हूँ", en: "Listening" },
  thinking: { hinglish: "Soch raha hoon", hi: "सोच रहा हूँ", en: "Thinking" },
  speaking: { hinglish: "Bol raha hoon", hi: "बोल रहा हूँ", en: "Speaking" },
  paused: { hinglish: "Ruka hua", hi: "रुका हुआ", en: "Paused" },
  micActive: { hinglish: "Microphone chalu hai", hi: "माइक्रोफ़ोन चालू है", en: "Microphone is ON" },
  wisprTitle: { hinglish: "Boliye ya likhiye", hi: "बोलिए या लिखिए", en: "Speak or type" },
  wisprHint: {
    hinglish: "Wispr Flow ka hotkey dabakar boliye. Chahein to khud bhi neeche box mein likh sakte hain.",
    hi: "Wispr Flow का हॉटकी दबाकर बोलिए। चाहें तो खुद भी नीचे बॉक्स में लिख सकते हैं।",
    en: "Hold your Wispr Flow hotkey and talk. You can also type in the box below.",
  },
  wisprReady: { hinglish: "Wispr taiyaar", hi: "Wispr तैयार", en: "Wispr ready" },
  micBtn: { hinglish: "Mic", hi: "माइक", en: "Mic" },
  micBackup: { hinglish: "(browser mic)", hi: "(ब्राउज़र माइक)", en: "(browser mic)" },
  stop: { hinglish: "Roko", hi: "रोकें", en: "Stop" },
  deliveryIn: { hinglish: "15 minute mein delivery", hi: "15 मिनट में डिलीवरी", en: "Delivery in 15 minutes" },
  selectLocation: { hinglish: "Location chunein", hi: "लोकेशन चुनें", en: "Select location" },
  location: { hinglish: "Meri location", hi: "मेरी लोकेशन", en: "My location" },
  yes: { hinglish: "Haan", hi: "हाँ", en: "Yes" },
  no: { hinglish: "Nahi", hi: "नहीं", en: "No" },
  atta: { hinglish: "Atta", hi: "आटा", en: "Atta" },
  tel: { hinglish: "Tel", hi: "तेल", en: "Oil" },
  place: { hinglish: "Order Place Karein", hi: "ऑर्डर प्लेस करें", en: "Place Order" },
  demo: { hinglish: "Voice off", hi: "आवाज़ बंद", en: "Voice off" },
  demoWhy: { hinglish: "Aawaaz ya service abhi nahi chal rahi. Likh kar ya bade buttons se kaam karein.", hi: "आवाज़ या सेवा अभी नहीं चल रही। लिखकर या बड़े बटन से काम करें।", en: "Voice or a service is unavailable. Type or use the big buttons." },
  total: { hinglish: "Kul", hi: "कुल", en: "Total" },
  delivery: { hinglish: "Delivery", hi: "डिलीवरी", en: "Delivery" },
  min: { hinglish: "minute", hi: "मिनट", en: "min" },
  back: { hinglish: "Wapas", hi: "वापस", en: "Back" },
  newOrder: { hinglish: "Naya order", hi: "नया ऑर्डर", en: "New order" },
  cartTitle: { hinglish: "Aapka cart", hi: "आपका कार्ट", en: "Your cart" },
  cartEmpty: { hinglish: "Cart khaali hai", hi: "कार्ट खाली है", en: "Your cart is empty" },
  checkoutTitle: { hinglish: "Checkout", hi: "चेकआउट", en: "Checkout" },
  you: { hinglish: "Aap", hi: "आप", en: "You" },
  retry: { hinglish: "Dobara koshish karein", hi: "दोबारा कोशिश करें", en: "Retry" },
  cartSafe: { hinglish: "Network mein dikkat hai. Aapka cart surakshit hai.", hi: "नेटवर्क में दिक्कत है। आपका कार्ट सुरक्षित है।", en: "There is a network problem. Your cart is safe." },
  typeHere: { hinglish: "Yahan likhiye ya boliye…", hi: "यहाँ लिखिए या बोलिए…", en: "Type or speak here…" },
  address: { hinglish: "Pata", hi: "पता", en: "Address" },
  packs: { hinglish: "pack", hi: "पैक", en: "pack" },
};

export function makeT(lang: Lang) {
  const form = lang === "en" ? "en" : lang === "hi" ? "hi" : "hinglish";
  const t = (key: string) => L[key]?.[form] ?? key;
  /** Devanagari for hi/hinglish speech, English for en. */
  const say = (key: string) => (lang === "en" ? L[key].en : L[key].hi);
  return { t, say };
}
