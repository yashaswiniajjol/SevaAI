import re
import json
import time
import urllib.parse
import urllib.request
import urllib.error
import logging
from dataclasses import dataclass
from typing import Dict, Any, List, Tuple, Optional
from deep_translator import GoogleTranslator, MyMemoryTranslator

logger = logging.getLogger("SevaAI.Translator")


@dataclass(frozen=True)
class TranslationOutcome:
    text: str
    complete: bool


class MultilingualTranslator:
    """
    Handles translation between English (retrieval language) and supported Indian languages.
    Features robust multi-engine translation (GTX direct API, GoogleTranslator, MyMemoryTranslator)
    plus comprehensive transliteration dictionary and domain civic term dictionary mapping.
    Preserves numbers, URLs, currency amounts, and scheme names.
    Handles service failures gracefully with clear language notices.
    """

    SUPPORTED_LANGUAGES = {
        "en": "English",
        "kn": "Kannada",
        "hi": "Hindi",
        "ta": "Tamil",
        "te": "Telugu",
        "ml": "Malayalam",
        "mr": "Marathi",
        "pa": "Punjabi"
    }

    # Language code mapping for MyMemory API
    MYMEMORY_LANG_MAP = {
        "en": "en-US",
        "kn": "kn-IN",
        "hi": "hi-IN",
        "ta": "ta-IN",
        "te": "te-IN",
        "ml": "ml-IN",
        "mr": "mr-IN",
        "pa": "pa-IN"
    }

    TRANSLATION_WARNING_NOTICES = {
        "kn": "[ಗಮನಿಸಿ: ಅನುವಾದ ಸೇವೆಯು ತಾತ್ಕಾಲಿಕವಾಗಿ ಲಭ್ಯವಿಲ್ಲದ ಕಾರಣ ಈ ಕೆಳಗಿನ ಮಾಹಿತಿಯನ್ನು ಮೂಲ ಭಾಷೆಯಲ್ಲಿ ನೀಡಲಾಗಿದೆ]\n\n",
        "hi": "[सूचना: अनुवाद सेवा अस्थायी रूप से अनुपलब्ध होने के कारण निम्नलिखित जानकारी मूल भाषा में प्रदान की गई है]\n\n",
        "ta": "[குறிப்பு: மொழிபெயர்ப்பு சேவை தற்காலிகமாக கிடைக்காததால் பின்வரும் தகவல் அசல் மொழியில் வழங்கப்பட்டுள்ளது]\n\n",
        "en": "[Notice: Translation service temporarily unavailable. Information provided in original language]\n\n",
        "te": "[గమనిక: అనువాద సేవ తాత్కాలికంగా అందుబాటులో లేదు. సమాచారం అసలు భాషలో ఇవ్వబడింది]\n\n",
        "ml": "[കുറിപ്പ്: വിവർത്തന സേവനം താൽക്കാലികമായി ലഭ്യമല്ല. വിവരം യഥാർത്ഥ ഭാഷയിൽ നൽകിയിരിക്കുന്നു]\n\n",
        "mr": "[सूचना: भाषांतर सेवा तात्पुरती अनुपलब्ध आहे. माहिती मूळ भाषेत दिली आहे]\n\n",
        "pa": "[ਨੋਟ: ਅਨੁਵਾਦ ਸੇਵਾ ਅਸਥਾਈ ਤੌਰ 'ਤੇ ਉਪਲਬਧ ਨਹੀਂ ਹੈ। ਜਾਣਕਾਰੀ ਮੂਲ ਭਾਸ਼ਾ ਵਿੱਚ ਦਿੱਤੀ ਗਈ ਹੈ]\n\n"
    }

    TRANSLATION_WARNING_MESSAGES = {
        "en": "Some information could not be translated and is shown in its original language.",
        "kn": "ಕೆಲವು ಮಾಹಿತಿಯನ್ನು ಅನುವಾದಿಸಲು ಸಾಧ್ಯವಾಗಲಿಲ್ಲ; ಅದನ್ನು ಮೂಲ ಭಾಷೆಯಲ್ಲಿ ತೋರಿಸಲಾಗಿದೆ.",
        "hi": "कुछ जानकारी का अनुवाद नहीं हो सका; उसे मूल भाषा में दिखाया गया है।",
        "ta": "சில தகவல்களை மொழிபெயர்க்க முடியவில்லை; அவை அசல் மொழியில் காட்டப்பட்டுள்ளன.",
        "te": "కొంత సమాచారాన్ని అనువదించలేకపోయాం; అది మూల భాషలో చూపబడింది.",
        "ml": "ചില വിവരങ്ങൾ വിവർത്തനം ചെയ്യാനായില്ല; അവ യഥാർത്ഥ ഭാഷയിൽ കാണിച്ചിരിക്കുന്നു.",
        "mr": "काही माहितीचे भाषांतर करता आले नाही; ती मूळ भाषेत दाखवली आहे.",
        "pa": "ਕੁਝ ਜਾਣਕਾਰੀ ਦਾ ਅਨੁਵਾਦ ਨਹੀਂ ਹੋ ਸਕਿਆ; ਇਹ ਮੂਲ ਭਾਸ਼ਾ ਵਿੱਚ ਦਿਖਾਈ ਗਈ ਹੈ."
    }

    PROTECTED_TEXT_PATTERN = re.compile(
        r"https?://[^\s]+"
        r"|₹\s?[\d,]+(?:\.\d+)?"
        r"|\b\d{1,4}[-/]\d{1,2}[-/]\d{1,4}\b"
        r"|\b\d[\d,]*(?:\.\d+)?%?"
        r"|__UI_TEXT_\d{3}__"
        r"|\b(?:PM-KISAN|PMFBY|PM-JAY|SC/ST/OBC|BPL/APL|DBT|EWS|CSC)\b",
        re.IGNORECASE
    )

    # Transliteration dictionary for Latin script queries entered in non-English modes
    TRANSLITERATIONS = {
        "kn": {
            "raitha yojane": "farmer scheme",
            "raithara yojane": "farmers scheme",
            "raita yojane": "farmer scheme",
            "raitarige": "for farmers",
            "raitharige": "for farmers",
            "raithara": "farmers",
            "raitha": "farmer",
            "raita": "farmer",
            "yojane": "scheme",
            "yojanegalu": "schemes",
            "yojaneagalu": "schemes",
            "sarkari": "government",
            "sarkaari": "government",
            "arhate": "eligibility",
            "dakale": "documents",
            "dakaleugalu": "documents",
            "vidyarthi": "student",
            "mahila": "woman",
            "mahile": "woman",
            "aarogya": "health",
            "saala": "loan",
            "krishi": "agriculture",
            "bhoomi": "land",
            "bhumi": "land"
        },
        "hi": {
            "kisan yojana": "farmer scheme",
            "kisanon": "farmers",
            "kisan": "farmer",
            "yojana": "scheme",
            "yojanayein": "schemes",
            "sarkari": "government",
            "patrata": "eligibility",
            "dastavez": "documents",
            "chhatra": "student",
            "mahila": "woman",
            "swasthya": "health",
            "krishi": "agriculture"
        },
        "ta": {
            "vivasayi thittam": "farmer scheme",
            "vivasayigalukku": "for farmers",
            "vivasayigal": "farmers",
            "vivasayi": "farmer",
            "thittam": "scheme",
            "thittangal": "schemes",
            "arasu": "government",
            "thaguthi": "eligibility",
            "aavangangal": "documents",
            "maanavar": "student",
            "pen": "woman",
            "subatharam": "health"
        }
    }

    # Exact document names and civic terms dictionary
    COMMON_CIVIC_TERMS = {
        "kn": {
            "Aadhaar Card": "ಆಧಾರ್ ಕಾರ್ಡ್",
            "Land Holding Documents (Record of Rights / Khasra Khatauni)": "ಭೂಮಿ ಮಾಲೀಕತ್ವದ ದಾಖಲೆಗಳು (ಆರ್‌ಟಿಸಿ / ಖಾತೆ)",
            "Land Holding Documents": "ಭೂಮಿ ಮಾಲೀಕತ್ವದ ದಾಖಲೆಗಳು (RTC)",
            "Savings Bank Account Details linked with Aadhaar": "ಆಧಾರ್ ಲಿಂಕ್ ಮಾಡಲಾದ ಉಳಿತಾಯ ಬ್ಯಾಂಕ್ ಖಾತೆ ವಿವರಗಳು",
            "Valid Identity and Residence Proof": "ಮಾನ್ಯವಾದ ಗುರುತಿನ ಮತ್ತು ನಿವಾಸದ ಪುರಾವೆ",
            "Land Ownership Record / Land Possession Certificate / Sowing Certificate": "ಭೂ ಮಾಲೀಕತ್ವದ ದಾಖಲೆ / ಬಿತ್ತನೆ ಪ್ರಮಾಣಪತ್ರ",
            "Aadhaar Card of Female Head": "ಕುಟುಂಬದ ಮಹಿಳಾ ಮುಖ್ಯಸ್ಥರ ಆಧಾರ್ ಕಾರ್ಡ್",
            "Aadhaar Card of Husband": "ಪತಿಯ ಆಧಾರ್ ಕಾರ್ಡ್",
            "Karnataka Ration Card (BPL/APL/Antyodaya)": "ಕರ್ನಾಟಕ ಪಡಿತರ ಚೀಟಿ (BPL/APL/ಅಂತ್ಯೋದಯ)",
            "Bank Passbook details linked to Aadhaar for DBT": "ಡಿಬಿಟಿಗಾಗಿ ಆಧಾರ್ ಲಿಂಕ್ ಮಾಡಲಾದ ಬ್ಯಾಂಕ್ ಪಾಸ್‌ಬುಕ್ ವಿವರಗಳು",
            "Family Income Certificate (issued by competent authority)": "ಕುಟುಂಬದ ಆದಾಯ ಪ್ರಮಾಣಪತ್ರ",
            "Mark sheets of qualifying examination (10th/12th/Graduation)": "ಅರ್ಹತಾ ಪರೀಕ್ಷೆಯ ಅಂಕಪಟ್ಟಿ (10/12 ನೇ ತರಗತಿ)",
            "Proof of admission / Offer Letter from Institution": "ಪ್ರವೇಶಾತಿ ಪತ್ರ / ಕಾಲೇಜು ಸೇರ್ಪಡೆ ಪುರಾವೆ",
            "Schedule of course expenses / fee structure": "ಕೋರ್ಸ್ ಶುಲ್ಕದ ವಿವರಗಳು",
            "Bank Passbook copy": "ಬ್ಯಾಂಕ್ ಪಾಸ್‌ಬುಕ್ ಪ್ರತಿ",
            "Sowing Certificate issued by Revenue Officer / Panchayat": "ಕಂದಾಯ ಅಧಿಕಾರಿ / ಪಂಚಾಯತಿಯಿಂದ ಪಡೆದ ಬಿತ್ತನೆ ಪ್ರಮಾಣಪತ್ರ",
            "Aadhaar Card / Ration Card": "ಆಧಾರ್ ಕಾರ್ಡ್ / ಪಡಿತರ ಚೀಟಿ",
            "PM-JAY Card or Ayushman Card": "ಆಯುಷ್ಮಾನ್ ಭಾರತ್ ಕಾರ್ಡ್",
            "Mobile number linked to Aadhaar": "ಆಧಾರ್ ಲಿಂಕ್ ಮಾಡಲಾದ ಮೊಬೈಲ್ ಸಂಖ್ಯೆ",
            "Caste Certificate issued by competent government authority": "ಜಾತಿ ಪ್ರಮಾಣಪತ್ರ",
            "Current Year Income Certificate": "ಪ್ರಸಕ್ತ ಸಾಲಿನ ಆದಾಯ ಪ್ರಮಾಣಪತ್ರ",
            "Marksheet of previous qualifying examination": "ಹಿಂದಿನ ಪರೀಕ್ಷೆಯ ಅಂಕಪಟ್ಟಿ",
            "College Admission Fee Receipt": "ಕಾಲೇಜು ಪ್ರವೇಶ ಶುಲ್ಕ ರಸೀದಿ",
            "Aadhaar Card and Student Bank Passbook": "ವಿದ್ಯಾರ್ಥಿಯ ಆಧಾರ್ ಕಾರ್ಡ್ ಮತ್ತು ಬ್ಯಾಂಕ್ ಪಾಸ್‌ಬುಕ್",
            "Aadhaar Card and PAN Card of student and co-borrower": "ವಿದ್ಯಾರ್ಥಿ ಮತ್ತು ಸಹ-ಸಾಲಗಾರರ ಆಧಾರ್ ಕಾರ್ಡ್ ಹಾಗೂ ಪ್ಯಾನ್ ಕಾರ್ಡ್",
            "Bank Account details of student": "ವಿದ್ಯಾರ್ಥಿಯ ಬ್ಯಾಂಕ್ ಖಾತೆ ವಿವರಗಳು",
            "Agriculture": "ಕೃಷಿ",
            "Education": "ಶಿಕ್ಷಣ",
            "Women Welfare": "ಮಹಿಳಾ ಕಲ್ಯಾಣ",
            "Health": "ಆರೋಗ್ಯ",
            "Online & Offline": "ಆನ್‌ಲೈನ್ ಮತ್ತು ಆಫ್‌ಲೈನ್",
            "Online & CSC": "ಆನ್‌ಲೈನ್ ಮತ್ತು ಗ್ರಾಮ ಒನ್ / CSC",
            "Common Service Center (CSC)": "ಗ್ರಾಮ ಒನ್ / ನಾಗರಿಕ ಸೇವಾ ಕೇಂದ್ರ (CSC)",
            "Seva Sindhu Center": "ಸೇವಾ ಸಿಂಧು ಕೇಂದ್ರ",
            "Tehsildar Office": "ತಹಶೀಲ್ದಾರ್ ಕಚೇರಿ",
            "Bank Branch": "ಬ್ಯಾಂಕ್ ಶಾಖೆ",
            "Ministry of Agriculture and Farmers Welfare": "ಕೃಷಿ ಮತ್ತು ರೈತರ ಕಲ್ಯಾಣ ಸಚಿವಾಲಯ",
            "Department of Higher Education, Ministry of Education": "ಉನ್ನತ ಶಿಕ್ಷಣ ಇಲಾಖೆ, ಶಿಕ್ಷಣ ಸಚಿವಾಲಯ",
            "Department of Women and Child Development, Govt of Karnataka": "ಮಹಿಳಾ ಮತ್ತು ಮಕ್ಕಳ ಅಭಿವೃದ್ಧಿ ಇಲಾಖೆ, ಕರ್ನಾಟಕ ಸರ್ಕಾರ",
            "National Health Authority, Ministry of Health and Family Welfare": "ರಾಷ್ಟ್ರೀಯ ಆರೋಗ್ಯ ಪ್ರಾಧಿಕಾರ, ಆರೋಗ್ಯ ಸಚಿವಾಲಯ",
            "Ministry of Social Justice and Empowerment / State Welfare Departments": "ಸಾಮಾಜಿಕ ನ್ಯಾಯ ಮತ್ತು ಸಬಲೀಕರಣ ಸಚಿವಾಲಯ"
        },
        "hi": {
            "Aadhaar Card": "आधार कार्ड",
            "Land Holding Documents (Record of Rights / Khasra Khatauni)": "भूमि स्वामित्व दस्तावेज (खसरा/खतौनी)",
            "Land Holding Documents": "भूमि स्वामित्व दस्तावेज",
            "Savings Bank Account Details linked with Aadhaar": "आधार से जुड़ा बचत बैंक खाता विवरण",
            "Valid Identity and Residence Proof": "वैध पहचान और निवास प्रमाण",
            "Land Ownership Record / Land Possession Certificate / Sowing Certificate": "भूमि स्वामित्व रिकॉर्ड / बुवाई प्रमाणपत्र",
            "Aadhaar Card of Female Head": "महिला मुखिया का आधार कार्ड",
            "Aadhaar Card of Husband": "पति का आधार कार्ड",
            "Karnataka Ration Card (BPL/APL/Antyodaya)": "राशन कार्ड (बीपीएल/एपीएल)",
            "Bank Passbook details linked to Aadhaar for DBT": "डीबीटी के लिए आधार से जुड़ी बैंक पासबुक",
            "Family Income Certificate (issued by competent authority)": "परिवार आय प्रमाणपत्र",
            "Mark sheets of qualifying examination (10th/12th/Graduation)": "योग्यता परीक्षा की अंकसूची (10वीं/12वीं)",
            "Proof of admission / Offer Letter from Institution": "प्रवेश प्रमाण पत्र",
            "Schedule of course expenses / fee structure": "पाठ्यक्रम शुल्क संरचना",
            "Bank Passbook copy": "बैंक पासबुक की प्रति",
            "Sowing Certificate issued by Revenue Officer / Panchayat": "पटवारी/पंचायत द्वारा जारी बुवाई प्रमाणपत्र",
            "Aadhaar Card / Ration Card": "आधार कार्ड / राशन कार्ड",
            "PM-JAY Card or Ayushman Card": "आयुष्मान कार्ड",
            "Mobile number linked to Aadhaar": "आधार से जुड़ा मोबाइल नंबर",
            "Caste Certificate issued by competent government authority": "जाति प्रमाणपत्र",
            "Current Year Income Certificate": "चालू वर्ष का आय प्रमाणपत्र",
            "Marksheet of previous qualifying examination": "पिछली परीक्षा की अंकसूची",
            "College Admission Fee Receipt": "कॉलेज प्रवेश शुल्क रसीद",
            "Aadhaar Card and Student Bank Passbook": "छात्र का आधार कार्ड और बैंक पासबुक",
            "Aadhaar Card and PAN Card of student and co-borrower": "छात्र और सह-उधारकर्ता का आधार कार्ड और पैन कार्ड",
            "Bank Account details of student": "छात्र के बैंक खाते का विवरण",
            "Agriculture": "कृषि",
            "Education": "शिक्षा",
            "Women Welfare": "महिला कल्याण",
            "Health": "स्वास्थ्य",
            "Online & Offline": "ऑनलाइन और ऑफलाइन",
            "Online & CSC": "ऑनलाइन और सीएससी",
            "Common Service Center (CSC)": "नागरिक सेवा केंद्र (CSC)",
            "Seva Sindhu Center": "सेवा सिंधु केंद्र",
            "Tehsildar Office": "तहसीलदार कार्यालय",
            "Bank Branch": "बैंक शाखा",
            "Ministry of Agriculture and Farmers Welfare": "कृषि एवं किसान कल्याण मंत्रालय",
            "Department of Higher Education, Ministry of Education": "उच्च शिक्षा विभाग, शिक्षा मंत्रालय",
            "Department of Women and Child Development, Govt of Karnataka": "महिला एवं बाल विकास विभाग",
            "National Health Authority, Ministry of Health and Family Welfare": "राष्ट्रीय स्वास्थ्य प्राधिकरण",
            "Ministry of Social Justice and Empowerment / State Welfare Departments": "सामाजिक न्याय और अधिकारिता मंत्रालय"
        },
        "ta": {
            "Aadhaar Card": "ஆதார் அட்டை",
            "Land Holding Documents (Record of Rights / Khasra Khatauni)": "நில உரிமையியல் ஆவணங்கள்",
            "Land Holding Documents": "நில உரிமையியல் ஆவணங்கள்",
            "Savings Bank Account Details linked with Aadhaar": "ஆதாருடன் இணைக்கப்பட்ட வங்கி கணக்கு விவரங்கள்",
            "Valid Identity and Residence Proof": "முகவரி மற்றும் அடையாள சான்று",
            "Land Ownership Record / Land Possession Certificate / Sowing Certificate": "நில உரிமை சான்றிதழ்",
            "Aadhaar Card of Female Head": "குடும்ப தலைவியின் ஆதார் அட்டை",
            "Aadhaar Card of Husband": "கணவரின் ஆதார் அட்டை",
            "Karnataka Ration Card (BPL/APL/Antyodaya)": "ரேஷன் கார்டு",
            "Bank Passbook details linked to Aadhaar for DBT": "வங்கி கணக்கு புத்தக நகல்",
            "Family Income Certificate (issued by competent authority)": "குடும்ப வருமான சான்றிதழ்",
            "Mark sheets of qualifying examination (10th/12th/Graduation)": "மதிப்பெண் சான்றிதழ்",
            "Proof of admission / Offer Letter from Institution": "சேர்க்கை சான்றிதழ்",
            "Schedule of course expenses / fee structure": "கல்வி கட்டண விவரம்",
            "Bank Passbook copy": "வங்கி புத்தக நகல்",
            "Sowing Certificate issued by Revenue Officer / Panchayat": "விவசாய சான்றிதழ்",
            "Aadhaar Card / Ration Card": "ஆதார் அட்டை / குடும்ப அட்டை",
            "PM-JAY Card or Ayushman Card": "ஆயுஷ்மான் அட்டை",
            "Mobile number linked to Aadhaar": "ஆதாருடன் இணைக்கப்பட்ட தொலைபேசி எண்",
            "Caste Certificate issued by competent government authority": "சாதி சான்றிதழ்",
            "Current Year Income Certificate": "வருமான சான்றிதழ்",
            "Marksheet of previous qualifying examination": "முந்தைய தேர்வின் மதிப்பெண் சான்றிதழ்",
            "College Admission Fee Receipt": "கல்லூரி கட்டண ரசீது",
            "Aadhaar Card and Student Bank Passbook": "மாணவர் ஆதார் மற்றும் வங்கி புத்தகம்",
            "Aadhaar Card and PAN Card of student and co-borrower": "மாணவர் மற்றும் இணை-கடனாளரின் ஆதார் அட்டை மற்றும் பான் அட்டை",
            "Bank Account details of student": "மாணவரின் வங்கி கணக்கு விவரங்கள்",
            "Agriculture": "விவசாயம்",
            "Education": "கல்வி",
            "Women Welfare": "பெண்கள் நலன்",
            "Health": "சுகாதாரம்",
            "Online & Offline": "ஆன்லைன் & ஆஃப்லைன்",
            "Online & CSC": "ஆன்லைன் & இ-சேவை",
            "Common Service Center (CSC)": "இ-சேவை மையம் (CSC)",
            "Seva Sindhu Center": "சேவா சிந்து மையம்",
            "Tehsildar Office": "வட்டாட்சியர் அலுவலகம்",
            "Bank Branch": "வங்கி கிளை",
            "Ministry of Agriculture and Farmers Welfare": "விவசாய அமைச்சகம்",
            "Department of Higher Education, Ministry of Education": "உயர் கல்வித் துறை",
            "Department of Women and Child Development, Govt of Karnataka": "மகளிர் மற்றும் குழந்தைகள் நலத்துறை",
            "National Health Authority, Ministry of Health and Family Welfare": "தேசிய சுகாதார ஆணையம்",
            "Ministry of Social Justice and Empowerment / State Welfare Departments": "சமூக நீதி அமைச்சகம்"
        }
    }

    # Keyword mappings for civic terms as instant fallback
    CIVIC_KEYWORDS_TO_EN = {
        "kn": {
            "ರೈತ": "farmer",
            "ರೈತನಾಗಿ": "farmer",
            "ರೈತನಾಗಿದ್ದೇನೆ": "farmer",
            "ರೈತನಿಗೆ": "for farmer",
            "ರೈತರಿಗೆ": "for farmers",
            "ಕೃಷಿ": "agriculture",
            "ಕಿಸಾನ್": "kisan",
            "ಫಸಲ್": "fasal",
            "ಬಿಮಾ": "bima",
            "ಬೆಳೆ": "crop",
            "ವಿಮೆ": "insurance",
            "ಯೋಜನೆ": "scheme",
            "ಯೋಜನೆಯ": "scheme",
            "ಯೋಜನೆಗಳು": "schemes",
            "ಲಭ್ಯವಿದೆ": "available",
            "ಲಭ್ಯವಿವೆ": "available",
            "ಸರ್ಕಾರಿ": "government",
            "ಅರ್ಹತೆ": "eligibility",
            "ದಾಖಲೆಗಳು": "documents",
            "ವಿದ್ಯಾರ್ಥಿ": "student",
            "ವಿದ್ಯಾರ್ಥಿವೇತನ": "scholarship",
            "ಶಿಷ್ಯವೇತನ": "scholarship",
            "ವಿದ್ಯಾಲಕ್ಷ್ಮಿ": "vidya lakshmi",
            "ಮಹಿಳೆ": "woman",
            "ಗೃಹಲಕ್ಷ್ಮಿ": "gruha lakshmi",
            "ಆರೋಗ್ಯ": "health",
            "ಆಯುಷ್ಮಾನ್": "ayushman",
            "ಕರ್ನಾಟಕ": "karnataka"
        },
        "hi": {
            "किसान": "farmer",
            "किसानों": "farmers",
            "कृषि": "agriculture",
            "फसल": "crop",
            "बीमा": "insurance",
            "योजना": "scheme",
            "योजनाएं": "schemes",
            "उपलब्ध": "available",
            "सरकारी": "government",
            "पात्रता": "eligibility",
            "दस्तावेज": "documents",
            "छात्र": "student",
            "विद्यार्थी": "student",
            "छात्रवृत्ति": "scholarship",
            "महिला": "woman",
            "गृहलक्ष्मी": "gruha lakshmi",
            "स्वास्थ्य": "health",
            "आयुष्मान": "ayushman",
            "कर्नाटक": "karnataka"
        },
        "ta": {
            "விவசாயி": "farmer",
            "விவசாயிகளுக்கு": "for farmers",
            "பயிர்": "crop",
            "காப்பீடு": "insurance",
            "திட்டம்": "scheme",
            "திட்டங்கள்": "schemes",
            "உள்ளன": "available",
            "அரசு": "government",
            "தகுதி": "eligibility",
            "ஆவணங்கள்": "documents",
            "மாணவர்": "student",
            "மாணவன்": "student",
            "கல்வி": "education",
            "உதவித்தொகை": "scholarship",
            "பெண்": "woman",
            "சுகாதார": "health",
            "ஆயுஷ்மான்": "ayushman",
            "கர்நாடகா": "karnataka"
        }
    }

    # Pre-seeded translations for standard headings, prompts, and schemes
    STANDARD_HEADINGS = {
        "What is it?": {
            "kn": "ಯೋಜನೆಯ ವಿವರ:",
            "hi": "यह योजना क्या है?",
            "ta": "திட்டத்தின் விவரம்:"
        },
        "Who can apply?": {
            "kn": "ಯಾರು ಅರ್ಜಿ ಸಲ್ಲಿಸಬಹುದು?",
            "hi": "कौन आवेदन कर सकता है?",
            "ta": "யார் விண்ணப்பிக்கலாம்?"
        },
        "Documents:": {
            "kn": "ಅಗತ್ಯ ದಾಖಲೆಗಳು:",
            "hi": "आवश्यक दस्तावेज़:",
            "ta": "தேவையான ஆவணங்கள்:"
        },
        "How to apply:": {
            "kn": "ಅರ್ಜಿ ಸಲ್ಲಿಸುವ ವಿಧಾನ:",
            "hi": "आवेदन कैसे करें:",
            "ta": "விண்ணப்பிக்கும் முறை:"
        },
        "Official website:": {
            "kn": "ಅಧಿಕೃತ ಜಾಲತಾಣ:",
            "hi": "आधिकारिक वेबसाइट:",
            "ta": "அதிகாரப்பூர்வ இணையதளம்:"
        },
        "Would you like me to explain the eligibility requirements or application process in detail?": {
            "kn": "ನೀವು ಅರ್ಹತೆಯ ನಿಯಮಗಳು ಅಥವಾ ಅರ್ಜಿ ಸಲ್ಲಿಸುವ ಸಂಪೂರ್ಣ ವಿಧಾನವನ್ನು ವಿವರವಾಗಿ ತಿಳಿಯಲು ಬಯಸುವಿರಾ?",
            "hi": "क्या आप पात्रता आवश्यकताओं या आवेदन प्रक्रिया के बारे में विस्तार से जानना चाहते हैं?",
            "ta": "தகுதி வரம்புகள் அல்லது விண்ணப்பிக்கும் முறையை விரிவாக தெரிந்து கொள்ள விரும்புகிறீர்களா?"
        },
        "Would you like guidance on the application process or eligibility requirements?": {
            "kn": "ನೀವು ಅರ್ಜಿ ಸಲ್ಲಿಸುವ ವಿಧಾನ ಅಥವಾ ಅರ್ಹತೆಯ ನಿಯಮಗಳ ಬಗ್ಗೆ ಮಾರ್ಗದರ್ಶನ ಬಯಸುವಿರಾ?",
            "hi": "क्या आप आवेदन प्रक्रिया या पात्रता आवश्यकताओं पर मार्गदर्शन चाहते हैं?",
            "ta": "விண்ணப்பிக்கும் முறை அல்லது தகுதி வரம்புகள் குறித்த வழிகாட்டுதல் தேவையா?"
        },
        "Would you like me to check the required documents or eligibility criteria?": {
            "kn": "ನೀವು ಅಗತ್ಯ ದಾಖಲೆಗಳ ಪಟ್ಟಿ ಅಥವಾ ಅರ್ಹತಾ ಮಾನದಂಡಗಳನ್ನು ಪರಿಶೀಲಿಸಲು ಬಯಸುವಿರಾ?",
            "hi": "क्या आप आवश्यक दस्तावेज या पात्रता मानदंड जांचना चाहते हैं?",
            "ta": "தேவையான ஆவணங்கள் அல்லது தகுதி வரம்புகளை சரிபார்க்க விரும்புகிறீர்களா?"
        },
        "Would you like me to explain the required documents or application steps?": {
            "kn": "ನೀವು ಅಗತ್ಯ ದಾಖಲೆಗಳು ಅಥವಾ ಅರ್ಜಿ ಸಲ್ಲಿಕೆಯ ಹಂತಗಳನ್ನು ತಿಳಿಯಲು ಬಯಸುವಿರಾ?",
            "hi": "क्या आप आवश्यक दस्तावेज या आवेदन के चरणों को जानना चाहते हैं?",
            "ta": "தேவையான ஆவணங்கள் அல்லது விண்ணப்ப நடைமுறைகளை தெரிந்து கொள்ள விரும்புகிறீர்களா?"
        }
    }

    # Verified localized knowledge base records for all 6 official government schemes
    SCHEME_TRANSLATIONS = {
        "PM-KISAN": {
            "title": {
                "kn": "ಪ್ರಧಾನ ಮಂತ್ರಿ ಕಿಸಾನ್ ಸಮ್ಮಾನ್ ನಿಧಿ (PM-KISAN) – ಕೃಷಿ",
                "hi": "प्रधानमंत्री किसान सम्मान निधि (PM-KISAN) – कृषि",
                "ta": "பிரதான் மந்திரி கிசான் சம்மான் நிதி (PM-KISAN) – விவசாயம்"
            },
            "category": {
                "kn": "ಕೃಷಿ",
                "hi": "कृषि",
                "ta": "விவசாயம்"
            },
            "department": {
                "kn": "ಕೃಷಿ ಮತ್ತು ರೈತರ ಕಲ್ಯಾಣ ಸಚಿವಾಲಯ",
                "hi": "कृषि एवं किसान कल्याण मंत्रालय",
                "ta": "விவசாயம் மற்றும் உழவர் நலத்துறை அமைச்சகம்"
            },
            "what_is_it": {
                "kn": "ಈ ಯೋಜನೆಯು ಅರ್ಹ ಭೂಮಾಲೀಕ ರೈತ ಕುಟುಂಬಗಳಿಗೆ ವರ್ಷಕ್ಕೆ ₹6,000 ಆರ್ಥಿಕ ನೆರವನ್ನು ತಲಾ ₹2,000 ರ ಮೂರು ಕಂತುಗಳಲ್ಲಿ ಪ್ರತಿ 4 ತಿಂಗಳಿಗೊಮ್ಮೆ ನೇರವಾಗಿ ಅವರ ಬ್ಯಾಂಕ್ ಖಾತೆಗೆ ಜಮೆ ಮಾಡುತ್ತದೆ.",
                "hi": "यह योजना पात्र भूमिधारक किसान परिवारों को प्रति वर्ष ₹6,000 की वित्तीय सहायता ₹2,000 की तीन समान किस्तों में हर 4 महीने में सीधे बैंक खाते में प्रदान करती है।",
                "ta": "இந்தத் திட்டம் தகுதியுள்ள நில உரிமையாளர் விவசாயக் குடும்பங்களுக்கு ஆண்டுதோறும் ₹6,000 நிதியுதவியை 4 மாதங்களுக்கு ஒருமுறை ₹2,000 வீதம் 3 தவணைகளில் நேரடியாக வங்கி கணக்கில் வழங்குகிறது."
            },
            "benefits": {
                "kn": "ವರ್ಷಕ್ಕೆ ₹6,000 ಆರ್ಥಿಕ ನೆರವನ್ನು ತಲಾ ₹2,000 ರ 3 ಕಂತುಗಳಲ್ಲಿ ನೇರವಾಗಿ ಬ್ಯಾಂಕ್ ಖಾತೆಗೆ ಜಮೆ ಮಾಡಲಾಗುತ್ತದೆ.",
                "hi": "प्रति वर्ष ₹6,000 का वित्तीय लाभ ₹2,000 की 3 किस्तों में सीधे बैंक खाते में।",
                "ta": "ஆண்டுக்கு ₹6,000 நிதியுதவி ₹2,000 வீதம் 3 தவணைகளில் நேரடியாக வங்கி கணக்கில் செலுத்தப்படுகிறது."
            },
            "who_can_apply": {
                "kn": "ತಮ್ಮ ಹೆಸರಿನಲ್ಲಿ ಕೃಷಿ ಯೋಗ್ಯ ಸಾಗುವಳಿ ಜಮೀನು ಹೊಂದಿರುವ ಎಲ್ಲಾ ರೈತ ಕುಟುಂಬಗಳು. ಸಾಂಸ್ಥಿಕ ಭೂಮಾಲೀಕರು, ಆದಾಯ ತೆರಿಗೆ ಪಾವತಿದಾರರು ಮತ್ತು ₹10,000 ಕ್ಕಿಂತ ಹೆಚ್ಚು ಮಾಸಿಕ ಪಿಂಚಣಿ ಪಡೆಯುವ ಸರ್ಕಾರಿ ನೌಕರರನ್ನು ಹೊರತುಪಡಿಸಲಾಗಿದೆ.",
                "hi": "अपने नाम पर कृषि योग्य भूमि रखने वाले सभी किसान परिवार। संस्थागत भूमिधारक, आयकर दाता और ₹10,000 से अधिक मासिक पेंशन पाने वाले सरकारी कर्मचारी इसमें शामिल नहीं हैं।",
                "ta": "தங்கள் பெயரில் பயிரிடக்கூடிய நிலம் வைத்துள்ள அனைத்து விவசாய குடும்பங்கள். நிறுவன நில உரிமையாளர்கள், வருமான வரி செலுத்துவோர் மற்றும் ₹10,000+ ஓய்வூதியம் பெறுவோர் இதில் தகுதியற்றவர்கள்."
            },
            "how_to_apply": {
                "kn": "1. ಅಧಿಕೃತ ಪೋರ್ಟಲ್ pmkisan.gov.in ಗೆ ಭೇಟಿ ನೀಡಿ ಅಥವಾ ಹತ್ತಿರದ ಗ್ರಾಮ ಒನ್ / CSC ಕೇಂದ್ರಕ್ಕೆ ಭೇಟಿ ನೀಡಿ.\n2. 'Farmers Corner' -> 'New Farmer Registration' ಕ್ಲಿಕ್ ಮಾಡಿ ಆಧಾರ್ ಮತ್ತು ಜಮೀನಿನ ವಿವರಗಳನ್ನು ಭರ್ತಿ ಮಾಡಿ.",
                "hi": "1. आधिकारिक पोर्टल pmkisan.gov.in पर जाएं या नजदीकी जन सेवा केंद्र (CSC) पर जाएं।\n2. 'Farmers Corner' -> 'New Farmer Registration' पर क्लिक करें और आधार व भूमि विवरण भरें।",
                "ta": "1. அதிகாரப்பூர்வ போர்ட்டல் pmkisan.gov.in அல்லது அருகிலுள்ள இ-சேவை மையத்தை (CSC) அணுகவும்.\n2. 'Farmers Corner' -> 'New Farmer Registration' என்பதைக் கிளிக் செய்து நில விவரங்களை உள்ளிடவும்."
            }
        },
        "PMFBY": {
            "title": {
                "kn": "ಪ್ರಧಾನ ಮಂತ್ರಿ ಫಸಲ್ ಬಿಮಾ ಯೋಜನೆ (PMFBY) – ಕೃಷಿ",
                "hi": "प्रधानमंत्री फसल बीमा योजना (PMFBY) – कृषि",
                "ta": "பிரதான் மந்திரி பயிர் காப்பீட்டுத் திட்டம் (PMFBY) – விவசாயம்"
            },
            "category": {
                "kn": "ಕೃಷಿ",
                "hi": "कृषि",
                "ta": "விவசாயம்"
            },
            "department": {
                "kn": "ಕೃಷಿ ಮತ್ತು ರೈತರ ಕಲ್ಯಾಣ ಸಚಿವಾಲಯ",
                "hi": "कृषि एवं किसान कल्याण मंत्रालय",
                "ta": "விவசாயம் மற்றும் உழவர் நலத்துறை அமைச்சகம்"
            },
            "benefits": {
                "kn": "ರೈತರು ಪಾವತಿಸಬೇಕಾದ ಗರಿಷ್ಠ ಪ್ರೀಮಿಯಂ ಖಾರಿಫ್ ಬೆಳೆಗಳಿಗೆ ಶೇ.2, ರಬಿ ಬೆಳೆಗಳಿಗೆ ಶೇ.1.5, ಮತ್ತು ವಾಣಿಜ್ಯ/ತೋಟಗಾರಿಕಾ ಬೆಳೆಗಳಿಗೆ ಶೇ.5. ಉಳಿದ ಪ್ರೀಮಿಯಂ ಅನ್ನು ಸರ್ಕಾರ ಭರಿಸುತ್ತದೆ. ಬೆಳೆ ಹಾನಿಗೆ ಪೂರ್ಣ ವಿಮಾ ಪರಿಹಾರ.",
                "hi": "किसानों द्वारा देय अधिकतम प्रीमियम खरीफ के लिए 2%, रबी के लिए 1.5% और वाणिज्यिक/बागवानी फसलों के लिए 5% है। शेष प्रीमियम सरकार द्वारा देय है। पूर्ण दावा भुगतान।",
                "ta": "விவசாயிகள் செலுத்த வேண்டிய அதிகபட்ச காப்பீட்டுத் தொகை காரீஃப் பயிர்களுக்கு 2%, ரபிக்கு 1.5% மற்றும் வணிகப் பயிர்களுக்கு 5%. மீதமுள்ள தொகையை அரசே ஏற்கும்."
            },
            "what_is_it": {
                "kn": "ಬರಗಾಲ, ಪ್ರವಾಹ, ಕೀಟಬಾಧೆ ಮತ್ತು ಅಕಾಲಿಕ ಮಳೆಯಂತಹ ಅನಿವಾರ್ಯ ನೈಸರ್ಗಿಕ ವಿಕೋಪಗಳಿಂದ ಉಂಟಾಗುವ ಬೆಳೆ ನಷ್ಟಕ್ಕೆ ರೈತರಿಗೆ ಸಮಗ್ರ ಬೆಳೆ ವಿಮೆ ರಕ್ಷಣೆ ನೀಡುವ ಯೋಜನೆ.",
                "hi": "सूखा, बाढ़, कीट और बेमौसम बारिश जैसे प्राकृतिक जोखिमों से फसल के नुकसान के खिलाफ किसानों को व्यापक फसल बीमा सुरक्षा प्रदान करने वाली योजना।",
                "ta": "வறட்சி, வெள்ளம் மற்றும் பூச்சித் தாக்குதல் போன்ற இயற்கை இடர்பாடுகளால் ஏற்படும் பயிர் இழப்பிலிருந்து விவசாயிகளைப் பாதுகாக்கும் விரிவான பயிர்க் காப்பீட்டுத் திட்டம்."
            },
            "who_can_apply": {
                "kn": "ಖಾರಿಫ್ ಅಥವಾ ರಬಿ ಹಂಗಾಮಿನಲ್ಲಿ ಅಧಿಸೂಚಿತ ಪ್ರದೇಶಗಳಲ್ಲಿ ಅಧಿಸೂಚಿತ ಬೆಳೆಗಳನ್ನು ಬೆಳೆಯುವ ಗೇಣಿದಾರರು ಮತ್ತು ಪಾಲುದಾರರು ಸೇರಿದಂತೆ ಎಲ್ಲಾ ರೈತರು.",
                "hi": "खरीफ या रबी सीजन में अधिसूचित क्षेत्रों में अधिसूचित फसल उगाने वाले सभी किसान (बटाईदार और काश्तकार सहित)।",
                "ta": "அறிவிக்கப்பட்ட பகுதிகளில் அறிவிக்கப்பட்ட பயிர்களை பயிரிடும் குத்தகைதாரர்கள் உட்பட அனைத்து விவசாயிகளும்."
            },
            "how_to_apply": {
                "kn": "1. pmfby.gov.in ನಲ್ಲಿ ಆನ್‌ಲೈನ್‌ನಲ್ಲಿ ಅಥವಾ ಹತ್ತಿರದ ಬ್ಯಾಂಕ್ ಶಾಖೆ / CSC ಕೇಂದ್ರದಲ್ಲಿ ಅಧಿಸೂಚಿತ ಕಟ್-ಆಫ್ ದಿನಾಂಕದ ಮೊದಲು ಅರ್ಜಿ ಸಲ್ಲಿಸಿ.\n2. ಬೆಳೆ ವಿವರ, ಸರ್ವೇ ನಂಬರ್ ನಮೂದಿಸಿ ರಿಯಾಯಿತಿ ಪ್ರೀಮಿಯಂ ಪಾವತಿಸಿ.",
                "hi": "1. pmfby.gov.in पर ऑनलाइन या नजदीकी बैंक शाखा / सीएससी पर कट-ऑफ तिथि से पहले संपर्क करें।\n2. फसल विवरण और भूमि सर्वे नंबर भरकर रियायती प्रीमियम का भुगतान करें।",
                "ta": "1. pmfby.gov.in தளத்திலோ அல்லது வங்கி கிளை / இ-சேவை மையத்திலோ காலக்கெடுவுக்குள் விண்ணப்பிக்கவும்.\n2. பயிர் விவரங்களை உள்ளிட்டு மானிய காப்பீட்டு கட்டணத்தை செலுத்தவும்."
            }
        },
        "Vidya Lakshmi": {
            "title": {
                "kn": "ಪಿಎಂ ವಿದ್ಯಾಲಕ್ಷ್ಮಿ ಉನ್ನತ ಶಿಕ್ಷಣ ಸಾಲ ಯೋಜನೆ – ಶಿಕ್ಷಣ",
                "hi": "पीएम विद्यालक्ष्मी उच्च शिक्षा ऋण योजना – शिक्षा",
                "ta": "பிஎம் வித்யாலக்ஷ்மி உயர்கல்வி கடன் திட்டம் – கல்வி"
            },
            "category": {
                "kn": "ಶಿಕ್ಷಣ",
                "hi": "शिक्षा",
                "ta": "கல்வி"
            },
            "department": {
                "kn": "ಉನ್ನತ ಶಿಕ್ಷಣ ಇಲಾಖೆ, ಶಿಕ್ಷಣ ಸಚಿವಾಲಯ",
                "hi": "उच्च शिक्षा विभाग, शिक्षा मंत्रालय",
                "ta": "உயர் கல்வித் துறை, கல்வி அமைச்சகம்"
            },
            "benefits": {
                "kn": "40 ಕ್ಕೂ ಹೆಚ್ಚು ಬ್ಯಾಂಕ್‌ಗಳಿಂದ ಶೈಕ್ಷಣಿಕ ಸಾಲ ಯೋಜನೆಗಳು ಮತ್ತು ₹4.5 ಲಕ್ಷಕ್ಕಿಂತ ಕಡಿಮೆ ಆದಾಯವಿರುವ EWS ಕುಟುಂಬಗಳಿಗೆ ಅಧ್ಯಯನ ಅವಧಿಯಲ್ಲಿ ಶೇ.100 ರಷ್ಟು ಬಡ್ಡಿ ಸಬ್ಸಿಡಿ.",
                "hi": "40 से अधिक बैंकों से शिक्षा ऋण और ईडब्ल्यूएस परिवारों (वार्षिक आय ₹4.5 लाख से कम) के लिए अधिस्थगन अवधि के दौरान 100% तक ब्याज सब्सिडी।",
                "ta": "40-க்கும் மேற்பட்ட வங்கிகளிலிருந்து கல்விக் கடன் மற்றும் ₹4.5 லட்சத்திற்கு கீழ் வருமானம் உள்ள குடும்பங்களுக்கு படிப்பு காலத்தில் 100% முழு வட்டி மானியம்."
            },
            "what_is_it": {
                "kn": "ಮಾನ್ಯತೆ ಪಡೆದ ಕಾಲೇಜುಗಳಲ್ಲಿ ಉನ್ನತ ಶಿಕ್ಷಣ ಪಡೆಯುವ ವಿದ್ಯಾರ್ಥಿಗಳಿಗೆ 40 ಕ್ಕೂ ಹೆಚ್ಚು ಬ್ಯಾಂಕ್‌ಗಳಿಂದ ಶೈಕ್ಷಣಿಕ ಸಾಲ ಮತ್ತು ಬಡ್ಡಿ ಸಬ್ಸಿಡಿ ಒದಗಿಸುವ ಏಕಗವಾಕ್ಷಿ ಪೋರ್ಟಲ್.",
                "hi": "उच्च शिक्षा प्राप्त करने वाले छात्रों के लिए 40 से अधिक बैंकों से शिक्षा ऋण और सरकारी ब्याज सब्सिडी प्राप्त करने का एकल-खिड़की पोर्टल।",
                "ta": "உயர் கல்வி பயிலும் மாணவர்களுக்கு 40-க்கும் மேற்பட்ட வங்கிகளிலிருந்து கல்விக் கடன் மற்றும் முழு வட்டி மானியத்தை வழங்கும் ஒற்றைச் சாளர இணையதளம்."
            },
            "who_can_apply": {
                "kn": "ಮಾನ್ಯತೆ ಪಡೆದ ಕಾಲೇಜಿನಲ್ಲಿ ಉನ್ನತ ಶಿಕ್ಷಣಕ್ಕೆ ಪ್ರವೇಶ ಪಡೆದ 16 ರಿಂದ 35 ವರ್ಷ ವಯಸ್ಸಿನ ಭಾರತೀಯ ವಿದ್ಯಾರ್ಥಿಗಳು. ₹4.5 ಲಕ್ಷಕ್ಕಿಂತ ಕಡಿಮೆ ಆದಾಯವಿರುವ ಬಡ ಕುಟುಂಬದ (EWS) ವಿದ್ಯಾರ್ಥಿಗಳಿಗೆ ಶೇ.100 ರಷ್ಟು ಬಡ್ಡಿ ಸಬ್ಸಿಡಿ ದೊರೆಯುತ್ತದೆ.",
                "hi": "मान्यता प्राप्त कॉलेज/विश्वविद्यालय में उच्च शिक्षा पाठ्यक्रम में प्रवेश पाने वाले 16-35 वर्ष के भारतीय छात्र। ₹4.5 लाख से कम वार्षिक आय वाले ईडब्ल्यूएस परिवारों के लिए पूर्ण ब्याज सब्सिडी।",
                "ta": "அங்கீகரிக்கப்பட்ட கல்லூரிகளில் உயர்கல்வி சேர்க்கை பெற்ற 16-35 வயதுடைய இந்திய மாணவர்கள். ₹4.5 லட்சத்திற்கு கீழ் வருமானம் உள்ள குடும்பங்களுக்கு முழு வட்டி மானியம்."
            },
            "how_to_apply": {
                "kn": "1. vidyalakshmi.co.in ಪೋರ್ಟಲ್‌ನಲ್ಲಿ ನೋಂದಾಯಿಸಿ.\n2. ಸಾಮಾನ್ಯ ಶೈಕ್ಷಣಿಕ ಸಾಲದ ಅರ್ಜಿ ನಮೂನೆ (CELAF) ಭರ್ತಿ ಮಾಡಿ ಸೂಕ್ತ ಬ್ಯಾಂಕ್ ಯೋಜನೆಯನ್ನು ಆಯ್ಕೆ ಮಾಡಿ.",
                "hi": "1. vidyalakshmi.co.in पोर्टल पर पंजीकरण करें।\n2. सामान्य शिक्षा ऋण आवेदन पत्र (CELAF) भरें और उपयुक्त बैंक योजना चुनें।",
                "ta": "1. vidyalakshmi.co.in போர்ட்டலில் பதிவு செய்யவும்.\n2. பொது கல்விக் கடன் விண்ணப்ப படிவத்தை (CELAF) பூர்த்தி செய்து வங்கியைத் தேர்வு செய்யவும்."
            }
        },
        "Gruha Lakshmi": {
            "title": {
                "kn": "ಕರ್ನಾಟಕ ಗೃಹಲಕ್ಷ್ಮಿ ಯೋಜನೆ – ಮಹಿಳಾ ಕಲ್ಯಾಣ",
                "hi": "कर्नाटक गृहलक्ष्मी योजना – महिला कल्याण",
                "ta": "கர்நாடக கிருஹலக்ஷ்மி திட்டம் – பெண்கள் நலன்"
            },
            "category": {
                "kn": "ಮಹಿಳಾ ಕಲ್ಯಾಣ",
                "hi": "महिला कल्याण",
                "ta": "பெண்கள் நலன்"
            },
            "department": {
                "kn": "ಮಹಿಳಾ ಮತ್ತು ಮಕ್ಕಳ ಅಭಿವೃದ್ಧಿ ಇಲಾಖೆ, ಕರ್ನಾಟಕ ಸರ್ಕಾರ",
                "hi": "महिला एवं बाल विकास विभाग, कर्नाटक सरकार",
                "ta": "மகளிர் மற்றும் குழந்தைகள் நலத்துறை, கர்நாடக அரசு"
            },
            "benefits": {
                "kn": "ಅರ್ಹ ಕುಟುಂಬದ ಮಹಿಳಾ ಮುಖ್ಯಸ್ಥರ ಬ್ಯಾಂಕ್ ಖಾತೆಗೆ ಪ್ರತಿ ತಿಂಗಳು ₹2,000 ನೇರ ನಗದು ವರ್ಗಾವಣೆ (DBT).",
                "hi": "पात्र परिवार की महिला मुखिया के बैंक खाते में प्रति माह ₹2,000 का प्रत्यक्ष लाभ हस्तांतरण (DBT)।",
                "ta": "தகுதியுள்ள குடும்பத் தலைவியின் வங்கி கணக்கில் மாதம் ₹2,000 நேரடி பணப் பரிமாற்றம் (DBT)."
            },
            "what_is_it": {
                "kn": "ಕರ್ನಾಟಕದಲ್ಲಿ ಅರ್ಹ ಕುಟುಂಬಗಳ ಮಹಿಳಾ ಮುಖ್ಯಸ್ಥರಿಗೆ ಪ್ರತಿ ತಿಂಗಳು ₹2,000 ಆರ್ಥಿಕ ಸಹಾಯವನ್ನು ನೇರವಾಗಿ ಅವರ ಬ್ಯಾಂಕ್ ಖಾತೆಗೆ ಜಮೆ ಮಾಡುವ ರಾಜ್ಯ ಕಲ್ಯಾಣ ಯೋಜನೆ.",
                "hi": "कर्नाटक में पात्र परिवारों की महिला मुखिया को हर महीने ₹2,000 की वित्तीय सहायता सीधे बैंक खाते में प्रदान करने वाली राज्य कल्याणकारी योजना।",
                "ta": "கர்நாடகாவில் தகுதியுள்ள குடும்பத் தலைவிகளுக்கு மாதம் தோறும் ₹2,000 நிதியுதவியை நேரடியாக வங்கி கணக்கில் வழங்கும் மாநில நலத்திட்டம்."
            },
            "who_can_apply": {
                "kn": "ಕರ್ನಾಟಕದಲ್ಲಿ ಬಿಪಿಎಲ್, ಎಪಿಎಲ್ ಅಥವಾ ಅಂತ್ಯೋದಯ ಪಡಿತರ ಚೀಟಿಯಲ್ಲಿ ಕುಟುಂಬದ ಮುಖ್ಯಸ್ಥರಾಗಿ ಹೆಸರಿಸಲಾದ ಮಹಿಳೆಯರು. ಮಹಿಳೆ ಅಥವಾ ಅವರ ಪತಿ ಆದಾಯ ತೆರಿಗೆ ಅಥವಾ ಜಿಎಸ್‌ಟಿ ಪಾವತಿದಾರರಾಗಿರಬಾರದು.",
                "hi": "कर्नाटक में बीपीएल, एपीएल या अंत्योदय राशन कार्ड में परिवार की मुखिया के रूप में नामित महिलाएं। महिला या उसके पति आयकर दाता या जीएसटी रिटर्न दाखिल करने वाले नहीं होने चाहिए।",
                "ta": "கர்நாடகாவில் உள்ள பிபிஎல், ஏபிஎல் அல்லது அந்தியோதயா ரேஷன் கார்டில் குடும்பத் தலைவியாக உள்ள பெண்கள். அவரோ அல்லது அவரது கணவரோ வருமான வரி அல்லது ஜிஎஸ்டி செலுத்துபவராக இருக்கக்கூடாது."
            },
            "how_to_apply": {
                "kn": "1. ಸೇವಾ ಸಿಂಧು ಪೋರ್ಟಲ್ (sevasindhugs.karnataka.gov.in) ಅಥವಾ ಹತ್ತಿರದ ಗ್ರಾಮ ಒನ್ / ಕರ್ನಾಟಕ ಒನ್ / ಬೆಂಗಳೂರು ಒನ್ ಕೇಂದ್ರಕ್ಕೆ ಭೇಟಿ ನೀಡಿ.\n2. ಪಡಿತರ ಚೀಟಿ ಮತ್ತು ಆಧಾರ್ ವಿವರಗಳನ್ನು ಒದಗಿಸಿ ಇ-ಕೆವೈಸಿ ದೃಢೀಕರಣ ಪೂರ್ಣಗೊಳಿಸಿ.",
                "hi": "1. सेवा सिंधु पोर्टल (sevasindhugs.karnataka.gov.in) पर जाएं या नजदीकी ग्राम वन / कर्नाटक वन केंद्र पर जाएं।\n2. राशन कार्ड और आधार विवरण प्रदान कर ई-केवाईसी पूरा करें।",
                "ta": "1. சேவா சிந்து போர்ட்டல் (sevasindhugs.karnataka.gov.in) அல்லது அருகிலுள்ள கிராம ஒன் / கர்நாடகா ஒன் மையத்திற்கு செல்லவும்.\n2. ரேஷன் கார்டு மற்றும் ஆதார் விவரங்களை சமர்ப்பித்து பயோமெட்ரிக் சரிபார்ப்பை முடிக்கவும்."
            }
        },
        "Ayushman Bharat": {
            "title": {
                "kn": "ಆಯುಷ್ಮಾನ್ ಭಾರತ್ ಪ್ರಧಾನ ಮಂತ್ರಿ ಜನ ಆರೋಗ್ಯ ಯೋಜನೆ (PM-JAY) – ಆರೋಗ್ಯ",
                "hi": "आयुष्मान भारत प्रधानमंत्री जन आरोग्य योजना (PM-JAY) – स्वास्थ्य",
                "ta": "ஆயுஷ்மான் பாரத் பிரதான் மந்திரி ஜன் ஆரோக்கிய திட்டம் (PM-JAY) – சுகாதாரம்"
            },
            "category": {
                "kn": "ಆರೋಗ್ಯ",
                "hi": "स्वास्थ्य",
                "ta": "சுகாதாரம்"
            },
            "department": {
                "kn": "ರಾಷ್ಟ್ರೀಯ ಆರೋಗ್ಯ ಪ್ರಾಧಿಕಾರ, ಆರೋಗ್ಯ ಸಚಿವಾಲಯ",
                "hi": "राष्ट्रीय स्वास्थ्य प्राधिकरण, स्वास्थ्य मंत्रालय",
                "ta": "தேசிய சுகாதார ஆணையம், சுகாதார அமைச்சகம்"
            },
            "benefits": {
                "kn": "ದ್ವಿತೀಯ ಮತ್ತು ತೃತೀಯ ಹಂತದ ಆಸ್ಪತ್ರೆ ದಾಖಲಾತಿ ಚಿಕಿತ್ಸೆಗಾಗಿ ನೋಂದಾಯಿತ ಆಸ್ಪತ್ರೆಗಳಲ್ಲಿ ಪ್ರತಿ ಕುಟುಂಬಕ್ಕೆ ಪ್ರತಿ ವರ್ಷ ₹5,00,000 ವರೆಗೆ ನಗದುರಹಿತ ಚಿಕಿತ್ಸಾ ರಕ್ಷಣೆ.",
                "hi": "द्वितीयक और तृतीयक अस्पताल में भर्ती के लिए सूचीबद्ध अस्पतालों में प्रति परिवार प्रति वर्ष ₹5,00,000 तक का कैशलेस स्वास्थ्य बीमा कवर।",
                "ta": "அங்கீகரிக்கப்பட்ட மருத்துவமனைகளில் ஒரு குடும்பத்திற்கு ஆண்டுக்கு ₹5,00,000 வரை பணமில்லா மருத்துவ சிகிச்சை காப்பீடு."
            },
            "what_is_it": {
                "kn": "ದ್ವಿತೀಯ ಮತ್ತು ತೃತೀಯ ಹಂತದ ಆಸ್ಪತ್ರೆ ಚಿಕಿತ್ಸೆಗಾಗಿ ಪ್ರತಿ ಕುಟುಂಬಕ್ಕೆ ವರ್ಷಕ್ಕೆ ₹5,00,000 ವರೆಗೆ ನಗದುರಹಿತ ಆಸ್ಪತ್ರೆ ಚಿಕಿತ್ಸಾ ರಕ್ಷಣೆ ನೀಡುವ ವಿಶ್ವದ ಅತಿದೊಡ್ಡ ಸರ್ಕಾರಿ ಆರೋಗ್ಯ ಯೋಜನೆ.",
                "hi": "माध्यमिक और तृतीयक अस्पताल उपचार के लिए प्रति परिवार प्रति वर्ष ₹5,00,000 तक का कैशलेस अस्पताल उपचार कवर प्रदान करने वाली दुनिया की सबसे बड़ी सरकारी स्वास्थ्य योजना।",
                "ta": "மருத்துவ சிகிச்சைக்காக ஒரு குடும்பத்திற்கு ஆண்டிற்கு ₹5,00,000 வரை பணமில்லா மருத்துவமனை சிகிச்சையை வழங்கும் உலகின் மிகப்பெரிய அரசு சுகாதாரத் திட்டம்."
            },
            "who_can_apply": {
                "kn": "SECC 2011 ದತ್ತಾಂಶದ ಪ್ರಕಾರ ಗುರುತಿಸಲಾದ ಬಡ ಮತ್ತು ದುರ್ಬಲ ಕುಟುಂಬಗಳು ಅಥವಾ ಮಾನ್ಯವಾದ ರಾಜ್ಯ ಆರೋಗ್ಯ/ಪಡಿತರ ಚೀಟಿ ಹೊಂದಿರುವವರು. ಮೊದಲ ದಿನದಿಂದಲೇ ಹಳೆಯ ಕಾಯಿಲೆಗಳಿಗೂ ಚಿಕಿತ್ಸೆ ಲಭ್ಯವಿದೆ.",
                "hi": "एसईसीसी 2011 डेटा के अनुसार पहचाने गए गरीब और कमजोर परिवार या पात्र राज्य स्वास्थ्य कार्ड धारक। पहले दिन से ही पुरानी बीमारियों का उपचार शामिल है।",
                "ta": "SECC 2011 தரவுகளின்படி அடையாளம் காணப்பட்ட ஏழை குடும்பங்கள் அல்லது தகுதியான ரேஷன் கார்டு வைத்திருப்பவர்கள். ஆரம்பம் முதலே அனைத்து நோய்களுக்கும் சிகிச்சை கிடைக்கும்."
            },
            "how_to_apply": {
                "kn": "1. beneficiary.nha.gov.in ನಲ್ಲಿ ಅರ್ಹತೆ ಪರಿಶೀಲಿಸಿ.\n2. ನೋಂದಾಯಿತ ಆಸ್ಪತ್ರೆಗಳಲ್ಲಿರುವ ಆಯುಷ್ಮಾನ್ ಮಿತ್ರ ಡೆಸ್ಕ್ ಅಥವಾ ಹತ್ತಿರದ ಸಿಎಸ್‌ಸಿ / ಗ್ರಾಮ ಒನ್ ಕೇಂದ್ರಕ್ಕೆ ಭೇಟಿ ನೀಡಿ ಆಧಾರ್ ಪರಿಶೀಲಿಸಿ ಆಯುಷ್ಮಾನ್ ಕಾರ್ಡ್ ಡೌನ್‌ಲೋಡ್ ಮಾಡಿ.",
                "hi": "1. beneficiary.nha.gov.in पर पात्रता जांचें।\n2. किसी भी सूचीबद्ध अस्पताल में आयुष्मान मित्र डेस्क या नजदीकी सीएससी पर जाकर आधार ई-केवाईसी पूरी करें और आयुष्मान कार्ड प्राप्त करें।",
                "ta": "1. beneficiary.nha.gov.in தளத்தில் தகுதியை சரிபார்க்கவும்.\n2. இணைக்கப்பட்ட மருத்துவமனையின் ஆயுஷ்மான் மித்ரா மையத்தை அணுகி இ-கேஒய்சி செய்து ஆயுஷ்மான் அட்டையைப் பெறவும்."
            }
        },
        "Post-Matric Scholarship": {
            "title": {
                "kn": "ಮೆಟ್ರಿಕ್ ನಂತರದ ವಿದ್ಯಾರ್ಥಿವೇತನ ಯೋಜನೆ (SC/ST/OBC) – ಶಿಕ್ಷಣ",
                "hi": "पोस्ट-मैट्रिक छात्रवृत्ति योजना (SC/ST/OBC) – शिक्षा",
                "ta": "பத்தாம் வகுப்புக்கு பிந்தைய கல்வி உதவித்தொகை திட்டம் – கல்வி"
            },
            "category": {
                "kn": "ಶಿಕ್ಷಣ",
                "hi": "शिक्षा",
                "ta": "கல்வி"
            },
            "department": {
                "kn": "ಸಾಮಾಜಿಕ ನ್ಯಾಯ ಮತ್ತು ಸಬಲೀಕರಣ ಸಚಿವಾಲಯ",
                "hi": "सामाजिक न्याय और अधिकारिता मंत्रालय",
                "ta": "சமூக நீதி மற்றும் அதிகாரமளித்தல் அமைச்சகம்"
            },
            "benefits": {
                "kn": "ಕಡ್ಡಾಯ ಬೋಧನಾ ಶುಲ್ಕಗಳ ಸಂಪೂರ್ಣ ಮರುಪಾವತಿ ಮತ್ತು ಕೋರ್ಸ್ ವರ್ಗದ ಆಧಾರದ ಮೇಲೆ ಮಾಸಿಕ ನಿರ್ವಹಣಾ ಭತ್ಯೆ.",
                "hi": "अनिवार्य गैर-वापसी योग्य शिक्षण शुल्क की पूर्ण प्रतिपूर्ति और पाठ्यक्रम के अनुसार मासिक रखरखाव भत्ता।",
                "ta": "கட்டாய கல்விக் கட்டணத்தை முழுமையாக ஏற்பதுடன் மாதாந்திர பராமரிப்பு உதவித்தொகை."
            },
            "what_is_it": {
                "kn": "ಹತ್ತನೇ ತರಗತಿಯ ನಂತರ (ಪಿಯುಸಿ, ಐಟಿಐ, ಡಿಪ್ಲೋಮಾ, ಪದವಿ, ಸ್ನಾತಕೋತ್ತರ) ವ್ಯಾಸಂಗ ಮಾಡುತ್ತಿರುವ ವಿದ್ಯಾರ್ಥಿಗಳಿಗೆ ಪೂರ್ಣ ಕಾಲೇಜು ಶುಲ್ಕ ಮರುಪಾವತಿ ಮತ್ತು ಮಾಸಿಕ ನಿರ್ವಹಣಾ ಭತ್ಯೆ ಒದಗಿಸುವ ಸರ್ಕಾರಿ ವಿದ್ಯಾರ್ಥಿವೇತನ ಯೋಜನೆ.",
                "hi": "10वीं के बाद (डिप्लोमा, स्नातक, स्नातकोत्तर) उच्च शिक्षा प्राप्त कर रहे छात्रों के लिए कॉलेज फीस की प्रतिपूर्ति और मासिक रखरखाव भत्ता प्रदान करने वाली सरकारी छात्रवृत्ति योजना।",
                "ta": "10-ஆம் வகுப்பிற்குப் பிறகு (டிப்ளமோ, பட்டப்படிப்பு, முதுகலை) உயர்கல்வி பயிலும் மாணவர்களுக்கு கல்வி கட்டணத்தை முழுமையாக ஏற்பதுடன் மாதாந்திர பராமரிப்பு உதவித்தொகை வழங்கும் அரசுத் திட்டம்."
            },
            "who_can_apply": {
                "kn": "ಮಾನ್ಯತೆ ಪಡೆದ ಶಿಕ್ಷಣ ಸಂಸ್ಥೆಯಲ್ಲಿ ವ್ಯಾಸಂಗ ಮಾಡುತ್ತಿರುವ ಎಸ್ಸಿ, ಎಸ್ಟಿ ಮತ್ತು ಒಬಿಸಿ ವರ್ಗದ ವಿದ್ಯಾರ್ಥಿಗಳು. ವಾರ್ಷಿಕ ಕುಟುಂಬ ಆದಾಯವು ಎಸ್ಸಿ/ಎಸ್ಟಿಗೆ ₹2.5 ಲಕ್ಷ ಮತ್ತು ಒಬಿಸಿಗೆ ₹1.5 ಲಕ್ಷ ಮೀರಬಾರದು.",
                "hi": "मान्यता प्राप्त संस्थान में उच्च शिक्षा प्राप्त कर रहे एससी, एसटी और ओबीसी वर्ग के छात्र। परिवार की वार्षिक आय एससी/एसटी के लिए ₹2.5 लाख और ओबीसी के लिए ₹1.5 लाख से अधिक नहीं होनी चाहिए।",
                "ta": "அங்கீகரிக்கப்பட்ட கல்லூரியில் படிக்கும் எஸ்சி, எஸ்டி மற்றும் ஓபிசி பிரிவு மாணவர்கள். ஆண்டு குடும்ப வருமானம் எஸ்சி/எஸ்டிக்கு ₹2.5 லட்சத்திற்கும், ஓபிசிக்கு ₹1.5 லட்சத்திற்கும் மிகாமல் இருக்க வேண்டும்."
            },
            "how_to_apply": {
                "kn": "1. ರಾಷ್ಟ್ರೀಯ ವಿದ್ಯಾರ್ಥಿವೇತನ ಪೋರ್ಟಲ್ (scholarships.gov.in) ಅಥವಾ ಕರ್ನಾಟಕದ ರಾಜ್ಯ ವಿದ್ಯಾರ್ಥಿವೇತನ ಪೋರ್ಟಲ್ (SSP - ssp.postmatric.karnataka.gov.in) ಮೂಲಕ ಆನ್‌ಲೈನ್‌ನಲ್ಲಿ ಅರ್ಜಿ ಸಲ್ಲಿಸಿ.\n2. ಆಧಾರ್ ಮೂಲಕ ನೋಂದಾಯಿಸಿ, ಅಂಕಪಟ್ಟಿ, ಆದಾಯ ಮತ್ತು ಜಾತಿ ಪ್ರಮಾಣಪತ್ರಗಳನ್ನು ಅಪ್‌ಲೋಡ್ ಮಾಡಿ ಕಾಲೇಜಿನಲ್ಲಿ ದೃಢೀಕರಣ ಸಲ್ಲಿಸಿ.",
                "hi": "1. राष्ट्रीय छात्रवृत्ति पोर्टल (scholarships.gov.in) या राज्य पोर्टल (जैसे कर्नाटक SSP) के माध्यम से ऑनलाइन आवेदन करें।\n2. आधार से पंजीकरण करें, अंकसूची, आय और जाति प्रमाण पत्र अपलोड कर कॉलेज में सत्यापन कराएं।",
                "ta": "1. தேசிய கல்வி உதவித்தொகை போர்ட்டல் (scholarships.gov.in) அல்லது மாநில போர்ட்டல் வழியாக ஆன்லைனில் விண்ணப்பிக்கவும்.\n2. ஆதார் மூலம் பதிவு செய்து, சான்றிதழ்களைப் பதிவேற்றி கல்லூரியில் சரிபார்ப்பை முடிக்கவும்."
            }
        }
    }

    def __init__(self):
        self.translation_cache: Dict[Tuple[str, str], str] = {}
        self.translation_status_cache: Dict[Tuple[str, str], bool] = {}
        self._cooldown_until = 0.0
        self.last_api_call = 0.0
        self.protected_patterns = [
            re.compile(r'https?://[^\s]+'),
            re.compile(r'\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b', re.IGNORECASE),
            re.compile(r'\b(PM-KISAN|PMFBY|PM-JAY|Gruha Lakshmi|Vidya Lakshmi|Ayushman Bharat)\b')
        ]
        self._init_preseeded_translations()

    def _init_preseeded_translations(self):
        """Pre-seeds common query mappings to English for zero-latency, 100% reliable retrieval."""
        common_queries_to_en = {
            "kn": {
                "ನಾನು ರೈತ. ನನಗೆ ಯಾವ ಸರ್ಕಾರಿ ಯೋಜನೆಗಳು ಲಭ್ಯವಿವೆ?": "I am a farmer. What government schemes are available for me?",
                "ನಾನು ರೈತ": "I am a farmer",
                "ನಾನು ವಿದ್ಯಾರ್ಥಿ": "I am a student",
                "ವಿದ್ಯಾರ್ಥಿವೇತನ": "scholarship",
                "ಶಿಷ್ಯವೇತನ": "scholarship",
                "ಮಹಿಳಾ ಯೋಜನೆಗಳು": "women welfare schemes",
                "ಗೃಹಲಕ್ಷ್ಮಿ": "Gruha Lakshmi Scheme",
                "ಆರೋಗ್ಯ ಯೋಜನೆಗಳು": "health schemes",
                "ಆಯುಷ್ಮಾನ್ ಭಾರತ್": "Ayushman Bharat",
                "ದಾಖಲೆಗಳು ಯಾವುವು?": "What are the documents?",
                "ದಾಖಲೆಗಳು": "documents",
                "ಹೇಗೆ ಅರ್ಜಿ ಸಲ್ಲಿಸುವುದು?": "How to apply?",
                "ಅರ್ಜಿ ವಿಧಾನ": "How to apply",
                "ಅರ್ಹತೆ ಏನು?": "What is the eligibility?",
                "ಯಾರು ಅರ್ಹರು?": "Who can apply?",
                "ಕರ್ನಾಟಕ": "Karnataka"
            },
            "hi": {
                "मैं किसान हूँ": "I am a farmer",
                "मैं एक किसान हूँ": "I am a farmer",
                "मैं छात्र हूँ": "I am a student",
                "छात्रवृत्ति": "scholarship",
                "महिला योजनाएं": "women welfare schemes",
                "महिला कल्याण": "women welfare",
                "गृहलक्ष्मी": "Gruha Lakshmi Scheme",
                "स्वास्थ्य योजना": "health schemes",
                "आयुष्मान भारत": "Ayushman Bharat",
                "दस्तावेज़ क्या हैं?": "What are the documents?",
                "दस्तावेज": "documents",
                "आवेदन कैसे करें?": "How to apply?",
                "पात्रता क्या है?": "What is the eligibility?",
                "कर्नाटक": "Karnataka"
            },
            "ta": {
                "நான் விவசாயி": "I am a farmer",
                "நான் ஒரு விவசாயி": "I am a farmer",
                "நான் மாணவர்": "I am a student",
                "கல்வி உதவித்தொகை": "scholarship",
                "பெண்கள் நலத்திட்டம்": "women welfare schemes",
                "கிருஹலக்ஷ்மி": "Gruha Lakshmi Scheme",
                "சுகாதார திட்டம்": "health schemes",
                "ஆயுஷ்மான் பாரத்": "Ayushman Bharat",
                "ஆவணங்கள் என்ன?": "What are the documents?",
                "ஆவணங்கள்": "documents",
                "எப்படி விண்ணப்பிப்பது?": "How to apply?",
                "தகுதி என்ன?": "What is the eligibility?",
                "கர்நாடகா": "Karnataka"
            }
        }

        for lang, mapping in common_queries_to_en.items():
            for native_text, en_text in mapping.items():
                self.translation_cache[(native_text.strip(), f"to_en:{lang}")] = en_text

    def _is_rate_limited(self) -> bool:
        return time.time() < self._cooldown_until

    def _mark_rate_limited(self, seconds: int = 30) -> None:
        self._cooldown_until = time.time() + seconds
        logger.warning("Translation provider rate-limited. Cooling down for %ss.", seconds)

    def _looks_rate_limit(self, error: Exception) -> bool:
        text = str(error).lower()
        return any(token in text for token in ("429", "too many requests", "rate limit", "quota", "user-rate"))

    def _translate_gtx_api(self, text: str, source_lang: str, target_lang: str) -> str:
        """Primary fast Google Translate GTX endpoint execution with rate throttling."""
        # Enforce rate throttling (minimum 150ms between calls)
        elapsed = time.time() - self.last_api_call
        if elapsed < 0.15:
            time.sleep(0.15 - elapsed)
        self.last_api_call = time.time()

        try:
            url = "https://translate.googleapis.com/translate_a/single?" + urllib.parse.urlencode({
                "client": "gtx",
                "sl": source_lang,
                "tl": target_lang,
                "dt": "t",
                "q": text
            })
            req = urllib.request.Request(
                url,
                headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
            )
            with urllib.request.urlopen(req, timeout=5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                if data and data[0]:
                    translated = "".join([part[0] for part in data[0] if part and isinstance(part, list) and len(part) > 0 and part[0]])
                    if translated and translated.strip():
                        return translated
        except Exception as e:
            if self._looks_rate_limit(e) or (isinstance(e, urllib.error.HTTPError) and e.code == 429):
                self._mark_rate_limited(seconds=30)
            logger.warning(
                "GTX API translation failed (%s->%s, %s)",
                source_lang,
                target_lang,
                type(e).__name__,
            )
        return ""

    def _translate_google_lib(self, text: str, source_lang: str, target_lang: str) -> str:
        """Secondary deep_translator GoogleTranslator backend."""
        try:
            translator = GoogleTranslator(source=source_lang, target=target_lang)
            res = translator.translate(text)
            if res and res.strip():
                return res
        except Exception as e:
            logger.warning(
                "GoogleTranslator failed (%s->%s, %s)",
                source_lang,
                target_lang,
                type(e).__name__,
            )
        return ""

    def _translate_mymemory_lib(self, text: str, source_lang: str, target_lang: str) -> str:
        """Tertiary deep_translator MyMemoryTranslator backend."""
        try:
            src_mm = self.MYMEMORY_LANG_MAP.get(source_lang, source_lang)
            tgt_mm = self.MYMEMORY_LANG_MAP.get(target_lang, target_lang)
            mm_translator = MyMemoryTranslator(source=src_mm, target=tgt_mm)
            res = mm_translator.translate(text)
            if res and res.strip():
                return res
        except Exception as e:
            logger.warning(
                "MyMemoryTranslator failed (%s->%s, %s)",
                source_lang,
                target_lang,
                type(e).__name__,
            )
        return ""

    def _fallback_keyword_translate(self, text: str, source_lang: str) -> str:
        """Applies domain keyword substitution if all translation APIs fail."""
        if source_lang not in self.CIVIC_KEYWORDS_TO_EN:
            return text

        words = text.split()
        translated_words = []
        kw_map = self.CIVIC_KEYWORDS_TO_EN[source_lang]

        for w in words:
            clean_w = w.strip(".,!?")
            if clean_w in kw_map:
                translated_words.append(kw_map[clean_w])
            else:
                translated_words.append(w)

        return " ".join(translated_words)

    def translate_to_english(self, text: str, source_lang: str) -> str:
        """
        Translates user query from source language to English for RAG processing.
        Supports both native scripts and Latin transliterated inputs (e.g. "raitha", "kisan yojana").
        """
        if not text or not text.strip() or source_lang == "en" or source_lang not in self.SUPPORTED_LANGUAGES:
            return text

        cleaned_text = text.strip()

        # Step 1: Check Latin script transliteration dictionary replacement
        if re.search(r'[a-zA-Z]', cleaned_text) and source_lang in self.TRANSLITERATIONS:
            sub_text = cleaned_text.lower()
            # Sort by longest phrase first
            for trans_phrase, en_phrase in sorted(self.TRANSLITERATIONS[source_lang].items(), key=lambda x: -len(x[0])):
                pattern = re.compile(rf'\b{re.escape(trans_phrase)}\b', re.IGNORECASE)
                sub_text = pattern.sub(en_phrase, sub_text)

            if sub_text != cleaned_text.lower():
                logger.info("Transliteration dictionary mapping applied.")
                return sub_text

        cache_key = (cleaned_text, f"to_en:{source_lang}")
        if cache_key in self.translation_cache:
            return self.translation_cache[cache_key]

        # Primary fast GTX endpoint; if rate-limited, fall back to secondary provider (MyMemory)
        if not self._is_rate_limited():
            res = self._translate_gtx_api(cleaned_text, source_lang=source_lang, target_lang="en")
            if res:
                self.translation_cache[cache_key] = res
                return res
        else:
            logger.warning("GTX translation rate-limited; trying secondary translation provider.")
            mm_res = self._translate_mymemory_lib(cleaned_text, source_lang=source_lang, target_lang="en")
            if mm_res:
                self.translation_cache[cache_key] = mm_res
                return mm_res

        fallback = self._fallback_keyword_translate(cleaned_text, source_lang)
        self.translation_cache[cache_key] = fallback
        return fallback

    def _restore_placeholders(self, text: str, placeholder_map: Dict[str, str]) -> str:
        """Restores protected placeholders with tolerance for spaces or casing added by translators."""
        restored = text
        for placeholder, original_val in placeholder_map.items():
            # Extract placeholder index digit
            idx_match = re.search(r'\d+', placeholder)
            if idx_match:
                idx = idx_match.group(0)
                pattern = re.compile(rf'__\s*URL_PLACEHOLDER_\s*{idx}\s*__', re.IGNORECASE)
                restored = pattern.sub(original_val, restored)
            restored = restored.replace(placeholder, original_val)
        return restored

    def _translate_structured_content(self, text: str, target_lang: str) -> Optional[str]:
        """Translates structured scheme markdown content using verified local knowledge base."""
        if target_lang not in self.SUPPORTED_LANGUAGES or target_lang == "en":
            return text

        modified = text

        # 1. Translate scheme-specific follow-up titles
        doc_header_match = re.search(
            r'\*\*(?:Required Documents for|Documents listed for) (.+?)\*\*',
            modified,
        )
        if doc_header_match:
            s_name = doc_header_match.group(1)
            localized_doc_header = {
                "kn": f"**{s_name} ಯೋಜನೆಯಲ್ಲಿ ಪಟ್ಟಿ ಮಾಡಲಾದ ದಾಖಲೆಗಳು**",
                "hi": f"**{s_name} के लिए सूचीबद्ध दस्तावेज़**",
                "ta": f"**{s_name} திட்டத்திற்காக பட்டியலிடப்பட்ட ஆவணங்கள்**"
            }.get(target_lang, f"**Documents listed for {s_name}**")
            modified = modified.replace(doc_header_match.group(0), localized_doc_header)

        apply_header_match = re.search(r'\*\*How to Apply for (.+?)\*\*', modified)
        if apply_header_match:
            s_name = apply_header_match.group(1)
            localized_apply_header = {
                "kn": f"**{s_name} ಯೋಜನೆಗೆ ಅರ್ಜಿ ಸಲ್ಲಿಸುವ ವಿಧಾನ**",
                "hi": f"**{s_name} के लिए आवेदन कैसे करें**",
                "ta": f"**{s_name} திட்டத்திற்கு எவ்வாறு விண்ணப்பிப்பது**"
            }.get(target_lang, f"**How to Apply for {s_name}**")
            modified = modified.replace(apply_header_match.group(0), localized_apply_header)

        elig_header_match = re.search(r'\*\*Eligibility for (.+?)\*\*', modified)
        if elig_header_match:
            s_name = elig_header_match.group(1)
            localized_elig_header = {
                "kn": f"**{s_name} ಯೋಜನೆಗೆ ಅರ್ಹತೆಯ ಮಾನದಂಡಗಳು**",
                "hi": f"**{s_name} के लिए पात्रता मानदंड**",
                "ta": f"**{s_name} திட்டத்திற்கான தகுதி வரம்புகள்**"
            }.get(target_lang, f"**Eligibility for {s_name}**")
            modified = modified.replace(elig_header_match.group(0), localized_elig_header)

        # 2. Translate Standard Headings
        for en_heading, trans_dict in self.STANDARD_HEADINGS.items():
            if target_lang in trans_dict:
                localized = trans_dict[target_lang]
                # Replace with or without bold markdown
                modified = modified.replace(f"**{en_heading}**", f"**{localized}**")
                modified = modified.replace(f"{en_heading}", f"{localized}")

        # 3. Translate verified scheme sections
        for scheme_key, trans_data in self.SCHEME_TRANSLATIONS.items():
            if scheme_key.lower() in modified.lower():
                # Replace title if present
                for en_t in [
                    f"**Pradhan Mantri Kisan Samman Nidhi (PM-KISAN) – Agriculture**",
                    f"**PM-KISAN – Agriculture**",
                    f"**Pradhan Mantri Fasal Bima Yojana (PMFBY) – Agriculture**",
                    f"**PMFBY – Agriculture**",
                    f"**PM Vidya Lakshmi Higher Education Loan Scheme – Education**",
                    f"**Karnataka Gruha Lakshmi Scheme – Women Welfare**",
                    f"**Ayushman Bharat Pradhan Mantri Jan Arogya Yojana (PM-JAY) – Health**",
                    f"**Post-Matric Scholarship Scheme for SC/ST/OBC Students – Education**"
                ]:
                    if en_t in modified and "title" in trans_data and target_lang in trans_data["title"]:
                        modified = modified.replace(en_t, f"**{trans_data['title'][target_lang]}**")

                # Replace section bodies if present
                if "what_is_it" in trans_data and target_lang in trans_data["what_is_it"]:
                    for en_desc in [
                        "PM-KISAN is a Central Sector scheme to provide income support of ₹6,000 per year to all landholding farmer families across the country in three equal installments of ₹2,000 every 4 months.",
                        "PM-KISAN is a Central Sector scheme to provide income support of ₹6,00,0 per year to all landholding farmer families across the country in three equal installments of ₹2,000 every 4 months.",
                        "This scheme provides eligible farmer families with ₹6,000 per year in three instalments.",
                        "Comprehensive crop insurance scheme protecting farmers against crop loss due to non-preventable natural risks like drought, flood, pests, and severe rainfall.",
                        "Single-window portal for students seeking educational loans and government interest subsidies for higher education in India and abroad.",
                        "State scheme providing monthly financial assistance to female heads of households in Karnataka to support women empowerment and family livelihood.",
                        "World's largest government-funded health assurance scheme offering cashless hospitalisation coverage of up to ₹5,00,000 per family per year for secondary and tertiary healthcare.",
                        "Government financial assistance and fee waiver scheme for students belonging to SC, ST, and OBC categories pursuing post-matriculation, college, diploma, or university courses."
                    ]:
                        if en_desc in modified:
                            modified = modified.replace(en_desc, trans_data["what_is_it"][target_lang])

                if "who_can_apply" in trans_data and target_lang in trans_data["who_can_apply"]:
                    for en_elig in [
                        "All landholding farmer families who own cultivable land in their names. Excludes institutional landholders, high-income taxpayers, active or retired government employees, and pensioners receiving ₹10,000+ monthly.",
                        "All farmers growing notified crops in notified areas during Kharif or Rabi seasons. Covers loanee and non-loanee farmers.",
                        "Indian national student who has secured admission to higher education course in recognized college/university through entrance exam or merit.",
                        "Woman listed as head of family in BPL/APL ration card residing in Karnataka. Woman or her husband must not be income tax payers or GST return filers.",
                        "Families belonging to poor/vulnerable categories as per SECC 2011 or holding eligible state healthcare / ration cards. Covers pre-existing conditions from day one.",
                        "Student must belong to eligible category (SC/ST/OBC). Family annual income must not exceed ₹2.5 Lakh for SC/ST and ₹1.5 Lakh for OBC. Must be studying in recognized institution."
                    ]:
                        if en_elig in modified:
                            modified = modified.replace(en_elig, trans_data["who_can_apply"][target_lang])

                if "how_to_apply" in trans_data and target_lang in trans_data["how_to_apply"]:
                    for en_apply in [
                        "1. Visit official portal pmkisan.gov.in or nearest Common Service Center (CSC).\n2. Click on 'Farmers Corner' -> 'New Farmer Registration'.",
                        "1. Visit pmfby.gov.in or contact nearest bank branch / CSC / insurance agent before notified cutoff date.\n2. Fill crop details, land survey number, and crop category.",
                        "1. Register on vidyalakshmi.co.in portal.\n2. Fill Common Educational Loan Application Form (CELAF).",
                        "1. Visit Seva Sindhu portal (sevasindhugs.karnataka.gov.in) or nearest Grama One / Karnataka One / Bangalore One center.\n2. Provide Ration Card number and Aadhaar details.",
                        "1. Check eligibility at beneficiary.nha.gov.in using mobile number or Ration Card.\n2. Visit empaneled hospital Ayushman Mitra desk or nearest CSC / Grama One centre.",
                        "1. Apply via National Scholarship Portal (scholarships.gov.in) or State Portal (e.g. SSP Karnataka / SSP Post-Matric).\n2. Register student profile with Aadhaar."
                    ]:
                        if en_apply in modified:
                            modified = modified.replace(en_apply, trans_data["how_to_apply"][target_lang])

        # 4. Translate civic document and entity terms
        if target_lang in self.COMMON_CIVIC_TERMS:
            for en_term, lang_term in self.COMMON_CIVIC_TERMS[target_lang].items():
                if en_term in modified:
                    modified = modified.replace(en_term, lang_term)

        # Check if meaningful localization took place
        if modified != text:
            return modified
        return None

    def translate_from_english(self, text: str, target_lang: str, attach_notice: bool = True) -> str:
        """
        Translates grounded answer or government content from English back to citizen's selected language.
        Preserves URLs, numbers, scheme identifiers, and amounts.
        Returns a translated fallback or clear warning notice if external translation services fail.
        """
        if not text or not text.strip() or target_lang == "en" or target_lang not in self.SUPPORTED_LANGUAGES:
            return text

        # Strip any pre-existing notice to avoid stacking
        for notif in self.TRANSLATION_WARNING_NOTICES.values():
            if text.startswith(notif):
                text = text[len(notif):]

        clean_text_strip = text.strip()
        cache_key = (clean_text_strip, target_lang)

        if cache_key in self.translation_cache:
            cached = self.translation_cache[cache_key]
            complete = self.translation_status_cache.get(cache_key, cached != clean_text_strip)
            if not complete and attach_notice and target_lang in self.TRANSLATION_WARNING_NOTICES:
                notice = self.TRANSLATION_WARNING_NOTICES[target_lang]
                return cached if cached.startswith(notice) else notice + cached
            return cached

        # 1. Direct dictionary match for exact civic document names or categories
        if target_lang in self.COMMON_CIVIC_TERMS and clean_text_strip in self.COMMON_CIVIC_TERMS[target_lang]:
            translated = self.COMMON_CIVIC_TERMS[target_lang][clean_text_strip]
            self.translation_status_cache[cache_key] = True
            return translated

        # 2. Check structured scheme content translation (covers 95%+ of chatbot scheme answers)
        structured_res = self._translate_structured_content(text, target_lang)
        if structured_res and self._translation_chunk_is_complete(
            text,
            structured_res,
            target_lang,
        ):
            self.translation_cache[cache_key] = structured_res
            self.translation_status_cache[cache_key] = True
            return structured_res

        # Protect URLs, numeric values, dates, and official identifiers.
        placeholder_map = {}
        temp_text = text

        def protect_value(match):
            placeholder = f"__URL_PLACEHOLDER_{len(placeholder_map)}__"
            placeholder_map[placeholder] = match.group(0)
            return placeholder

        temp_text = self.PROTECTED_TEXT_PATTERN.sub(protect_value, temp_text)

        # Split into paragraph blocks to ensure chunk sizes remain reliable
        paragraphs = temp_text.split("\n\n")
        translated_paragraphs = []
        service_failed = False

        for para in paragraphs:
            if not para.strip():
                translated_paragraphs.append("")
                continue

            # Keep chunks below MyMemory's 500-character limit.
            chunks = []
            remaining = para.strip()
            while remaining:
                if len(remaining) <= 450:
                    chunks.append(remaining)
                    break
                split_at = remaining.rfind(" ", 0, 450)
                if split_at < 300:
                    split_at = 450
                chunks.append(remaining[:split_at])
                remaining = remaining[split_at:].lstrip()

            translated_chunks = []
            for chunk in chunks:
                if self._is_rate_limited():
                    translation_methods = (
                        self._translate_mymemory_lib,
                        self._translate_google_lib,
                    )
                else:
                    translation_methods = (self._translate_gtx_api,)
                    fallback_methods = (
                        (self._translate_mymemory_lib, self._translate_google_lib)
                        if self._is_rate_limited()
                        else (self._translate_google_lib, self._translate_mymemory_lib)
                    )
                    translation_methods += fallback_methods

                chunk_res = ""
                for translate_chunk in translation_methods:
                    candidate = translate_chunk(
                        chunk,
                        source_lang="en",
                        target_lang=target_lang,
                    )
                    if self._translation_chunk_is_complete(chunk, candidate, target_lang):
                        chunk_res = candidate
                        break

                if chunk_res:
                    translated_chunks.append(chunk_res)
                else:
                    service_failed = True
                    translated_chunks.append(chunk)
            translated_paragraphs.append(" ".join(translated_chunks))

        final_translated = "\n\n".join(translated_paragraphs)
        final_translated = self._restore_placeholders(final_translated, placeholder_map)

        # 3. Fallback dictionary term substitution for remaining English civic terms
        if target_lang in self.COMMON_CIVIC_TERMS:
            for en_term, lang_term in self.COMMON_CIVIC_TERMS[target_lang].items():
                if en_term in final_translated:
                    final_translated = final_translated.replace(en_term, lang_term)
        # Cache the text and its status separately so callers can choose a structured warning.
        self.translation_status_cache[cache_key] = not service_failed
        if len(self.translation_cache) >= 2000:
            self.translation_cache.clear()
            self.translation_status_cache.clear()
        self.translation_cache[cache_key] = final_translated

        # 4. Add a single legacy warning when translation fails.
        if service_failed and attach_notice and target_lang in self.TRANSLATION_WARNING_NOTICES:
            notice = self.TRANSLATION_WARNING_NOTICES[target_lang]
            logger.warning(
                "Translation engines failed for lang=%s.", target_lang
            )
            final_translated = notice + final_translated
        return final_translated

    @staticmethod
    def _target_script_char_count(text: str, target_lang: str) -> int:
        script_ranges = {
            "kn": r"[\u0C80-\u0CFF]",
            "hi": r"[\u0900-\u097F]",
            "ta": r"[\u0B80-\u0BFF]",
            "te": r"[\u0C00-\u0C7F]",
            "ml": r"[\u0D00-\u0D7F]",
            "mr": r"[\u0900-\u097F]",
            "pa": r"[\u0A00-\u0A7F]"
        }
        pattern = script_ranges.get(target_lang)
        return len(re.findall(pattern, text)) if pattern else 0

    @classmethod
    def _has_target_script(cls, text: str, target_lang: str) -> bool:
        return cls._target_script_char_count(text, target_lang) > 0

    def _translation_chunk_is_complete(self, source: str, translated: str, target_lang: str) -> bool:
        if not translated or not translated.strip():
            return False
        placeholder_ids = re.findall(r"__URL_PLACEHOLDER_(\d+)__", source, re.IGNORECASE)
        for placeholder_id in placeholder_ids:
            placeholder_pattern = re.compile(
                rf"__\s*URL_PLACEHOLDER_\s*{placeholder_id}\s*__",
                re.IGNORECASE,
            )
            if len(placeholder_pattern.findall(translated)) != 1:
                return False
        translatable_source = re.sub(r"__URL_PLACEHOLDER_\d+__", "", source)
        if not re.search(r"[A-Za-z]", translatable_source):
            return True
        if not (
            translated.strip() != source.strip()
            and self._has_target_script(translated, target_lang)
        ):
            return False

        source_words = set(re.findall(r"\b[A-Za-z]{3,}\b", translatable_source.lower()))
        translated_words = re.findall(r"\b[A-Za-z]{3,}\b", translated.lower())
        preserved_terms = {
            "aadhaar", "bharat", "csc", "dbt", "ews", "gst", "india", "jay",
            "karnataka", "kisan", "lakshmi", "placeholder", "pmfby", "pmjay",
            "secc", "url", "vidya", "ui", "text"
        }
        untranslated_words = [
            word
            for word in translated_words
            if word in source_words and word not in preserved_terms
        ]
        untranslated_latin_characters = sum(len(word) for word in untranslated_words)
        return self._target_script_char_count(translated, target_lang) >= untranslated_latin_characters

    def translation_appears_complete(self, source: str, translated: str, target_lang: str) -> bool:
        if target_lang == "en" or not source or not source.strip():
            return True
        if target_lang not in self.SUPPORTED_LANGUAGES:
            return False
        return self._translation_chunk_is_complete(source, translated, target_lang)

    def translate_from_english_with_status(self, text: str, target_lang: str) -> TranslationOutcome:
        if not text or not text.strip() or target_lang == "en":
            return TranslationOutcome(text, True)
        if target_lang not in self.SUPPORTED_LANGUAGES:
            return TranslationOutcome(text, False)

        translated = self.translate_from_english(text, target_lang, attach_notice=False)
        for notice in self.TRANSLATION_WARNING_NOTICES.values():
            if translated.startswith(notice):
                translated = translated[len(notice):]
                break

        cache_key = (text.strip(), target_lang)
        complete = self.translation_status_cache.get(
            cache_key,
            self._translation_chunk_is_complete(text, translated, target_lang)
        )
        return TranslationOutcome(translated, complete)

    def add_translation_warning(self, warnings: List[str], language: str) -> None:
        message = self.TRANSLATION_WARNING_MESSAGES.get(language)
        if message and message not in warnings:
            warnings.append(message)


translator = MultilingualTranslator()