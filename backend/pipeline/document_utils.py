from typing import Any, Dict, List, Tuple


DOCUMENT_FOLLOWUP_TEXT: Dict[str, Dict[str, str]] = {
    "en": {
        "heading": "Documents listed for {scheme_name}",
        "no_list": "No document list is available in the supplied scheme information.",
        "status_note": "SevaAI has not separately verified whether each listed item is required.",
        "invalid_entries": "Some document entries could not be displayed. Check the official source for complete information.",
        "source": "Official source: {url}",
        "followup": "Would you like application guidance or eligibility details?",
    },
    "kn": {
        "heading": "{scheme_name} ಯೋಜನೆಯಲ್ಲಿ ಪಟ್ಟಿ ಮಾಡಲಾದ ದಾಖಲೆಗಳು",
        "no_list": "ಒದಗಿಸಿದ ಯೋಜನಾ ಮಾಹಿತಿಯಲ್ಲಿ ದಾಖಲೆಗಳ ಪಟ್ಟಿ ಲಭ್ಯವಿಲ್ಲ.",
        "status_note": "ಪಟ್ಟಿಯಲ್ಲಿರುವ ಪ್ರತಿಯೊಂದು ದಾಖಲೆ ಅಗತ್ಯವೇ ಎಂಬುದನ್ನು SevaAI ಪ್ರತ್ಯೇಕವಾಗಿ ಪರಿಶೀಲಿಸಿಲ್ಲ.",
        "invalid_entries": "ಕೆಲವು ದಾಖಲೆ ಮಾಹಿತಿಯನ್ನು ಪ್ರದರ್ಶಿಸಲಾಗಲಿಲ್ಲ. ಸಂಪೂರ್ಣ ಮಾಹಿತಿಗಾಗಿ ಅಧಿಕೃತ ಮೂಲವನ್ನು ಪರಿಶೀಲಿಸಿ.",
        "source": "ಅಧಿಕೃತ ಮೂಲ: {url}",
        "followup": "ಅರ್ಜಿ ಪ್ರಕ್ರಿಯೆ ಅಥವಾ ಅರ್ಹತೆ ಕುರಿತು ಮಾರ್ಗದರ್ಶನ ಬೇಕೇ?",
    },
    "hi": {
        "heading": "{scheme_name} के लिए सूचीबद्ध दस्तावेज़",
        "no_list": "दी गई योजना जानकारी में कोई दस्तावेज़ सूची उपलब्ध नहीं है।",
        "status_note": "SevaAI ने अलग-अलग यह सत्यापित नहीं किया है कि सूचीबद्ध प्रत्येक दस्तावेज़ आवश्यक है या नहीं।",
        "invalid_entries": "कुछ दस्तावेज़ प्रविष्टियां दिखाई नहीं जा सकीं। पूरी जानकारी के लिए आधिकारिक स्रोत देखें।",
        "source": "आधिकारिक स्रोत: {url}",
        "followup": "क्या आप आवेदन प्रक्रिया या पात्रता के बारे में मार्गदर्शन चाहते हैं?",
    },
    "ta": {
        "heading": "{scheme_name} திட்டத்திற்காக பட்டியலிடப்பட்ட ஆவணங்கள்",
        "no_list": "வழங்கப்பட்ட திட்டத் தகவலில் ஆவணப் பட்டியல் இல்லை.",
        "status_note": "பட்டியலிடப்பட்ட ஒவ்வொரு ஆவணமும் தேவையா என்பதை SevaAI தனித்தனியாகச் சரிபார்க்கவில்லை.",
        "invalid_entries": "சில ஆவண விவரங்களைக் காட்ட முடியவில்லை. முழு தகவலுக்கு அதிகாரப்பூர்வ ஆதாரத்தைப் பார்க்கவும்.",
        "source": "அதிகாரப்பூர்வ ஆதாரம்: {url}",
        "followup": "விண்ணப்ப நடைமுறை அல்லது தகுதி குறித்த வழிகாட்டுதல் வேண்டுமா?",
    },
}


def normalize_document_names(value: Any) -> Tuple[List[str], bool]:
    if isinstance(value, str):
        return ([value.strip()] if value.strip() else []), False
    if isinstance(value, list):
        names = [item.strip() for item in value if isinstance(item, str) and item.strip()]
        has_invalid_entries = any(not isinstance(item, str) for item in value)
        return names, has_invalid_entries
    return [], value is not None
