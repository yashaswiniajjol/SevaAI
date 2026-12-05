import re
from typing import Dict, Any, Optional, Tuple, List

class IntentRecognizer:
    """
    Multilingual, rule-based Intent Recognizer for SevaAI civic assistant.
    Classifies common intents in English, Kannada, Hindi, and Tamil, and detects
    the native scripts of all supported languages for multilingual response routing.
    """

    # Greetings patterns categorized by language for native and transliterated inputs
    LANG_GREETING_PATTERNS = {
        "kn": [
            r'^(namaskara|namaskaram|namaskaragalu|hegiddira|hegiddiri|hegiddiya|shubhodaya|shubhadina|shubha\s*dina)(\s+(seva\s*ai|sevaai|sir|madam))?[\s!.,?]*$',
            r'^(ನಮಸ್ಕಾರ|ನಮಸ್ಕಾರಗಳು|ಹೇಗಿದ್ದೀರಾ|ಹೇಗಿದ್ದೀರಿ|ಶುಭೋದಯ|ಶುಭ\s*ದಿನ)(\s+(ಸೇವಾ\s*ಎಐ|ಸೇವಾAI))?[\s!.,?]*$'
        ],
        "hi": [
            r'^(namaste+|namasthe|namaste\s*ji|namaskar|namashkar|namaskaar|pranam|pranaam|kya\s*hal\s*hai|kya\s*haal\s*hai|kaise\s*ho|kaise\s*hain|ram\s*ram)(\s+(seva\s*ai|sevaai|ji|bhai))?[\s!.,?]*$',
            r'^(नमस्ते|नमस्कार|प्रणाम|जय\s*श्री\s*राम|कैसे\s*हो|कैसे\s*हैं)(\s+(जी|सेवा\s*एआई))?[\s!.,?]*$'
        ],
        "ta": [
            r'^(vanakkam|vanakam|vanakkam\s*ji|vanakkum|epadi\s*irukinga|kaalai\s*vanakkam|mikka\s*vanakkam)(\s+(seva\s*ai|sevaai))?[\s!.,?]*$',
            r'^(வணக்கம்|காலை\s*வணக்கம்|எப்படி\s*இருக்கிறீர்கள்)(\s+(சேவா\s*ஏஐ))?[\s!.,?]*$'
        ],
        "en": [
            r'^(hi+|hii+|hai|hay|helo+|hello+|hey+|hiya|howdy|yo)(\s+(hi+|hii+|hai|hay|helo+|hello+|hey+|there|all|guys|friend|sevaai|seva\s*ai|assistant))?[\s!.,?]*$',
            r'^(good\s*(morning|afternoon|evening|day))(\s+(sevaai|seva\s*ai|all))?[\s!.,?]*$'
        ]
    }

    # Farewell patterns
    FAREWELL_PATTERNS = [
        r'^(bye|goodbye|see\s*you|take\s*care|tata)[\s!.,?]*$',
        r'^(alvida|phir\s*milenge|shubh\s*ratri)[\s!.,?]*$',
        r'^(अलविदा|फिर\s*मिलेंगे|शुभ\s*रात्रि)[\s!.,?]*$',
        r'^(shubha\s*vidaya|matte\s*sigona|shubharatri)[\s!.,?]*$',
        r'^(ಶುಭ\s*ವಿದಾಯ|ಮತ್ತೆ\s*ಸಿಗೋಣ|ಶುಭರಾತ್ರಿ)[\s!.,?]*$',
        r'^(poi\s*varukiren|vidaiperugiren)[\s!.,?]*$',
        r'^(போய்\s*வருகிறேன்|விடைபெறுகிறேன்)[\s!.,?]*$'
    ]

    # Gratitude patterns categorized by language
    LANG_GRATITUDE_PATTERNS = {
        "kn": [
            r'^(dhanyavadagalu|tumba\s*dhanyavadagalu|dhanyavada)[\s!.,?]*$',
            r'^(ಧನ್ಯವಾದಗಳು|ತುಂಬಾ\s*ಧನ್ಯವಾದಗಳು|ಧನ್ಯವಾದ)[\s!.,?]*$'
        ],
        "hi": [
            r'^(dhanyavad|dhanyavaad|shukriya|bahut\s*dhanyavad)[\s!.,?]*$',
            r'^(धन्यवाद|शुक्रिया|बहुत\s*धन्यवाद)[\s!.,?]*$'
        ],
        "ta": [
            r'^(nandri|mikka\s*nandri|romba\s*nandri)[\s!.,?]*$',
            r'^(நன்றி|மிக்க\s*நன்றி|ரொம்ப\s*நன்றி)[\s!.,?]*$'
        ],
        "en": [
            r'^(thanks|thank\s*you|thank\s*you\s*so\s*much|thanks\s*a\s*lot|thx)[\s!.,?]*$'
        ]
    }

    # Capabilities (what the assistant can do)
    CAPABILITIES_PATTERNS = [
        r'\b(what\s*can\s*you\s*do|who\s*are\s*you|what\s*is\s*sevaai|how\s*can\s*you\s*help|tell\s*me\s*about\s*yourself|what\s*do\s*you\s*do)\b',
        r'\b(aap\s*kya\s*kar\s*sakte\s*ho|aap\s*kaun\s*ho|sevaai\s*kya\s*hai)\b',
        r'(आप\s*क्या\s*कर\s*सकते\s*हैं|आप\s*कौन\s*हैं|सेवा\s*एआई\s*क्या\s*है)',
        r'\b(neevu\s*enu\s*madabahudu|neevu\s*yaaru|sevaai\s*andre\s*enu)\b',
        r'(ನೀವು\s*ಏನು\s*ಮಾಡಬಹುದು|ನೀವು\s*ಯಾರು|ಸೇವಾ\s*ಎಐ\s*ಬಗ್ಗೆ\s*ತಿಳಿಸಿ)',
        r'\b(ungalal\s*enna\s*seiya\s*mudiyum|neengal\s*yaar)\b',
        r'(நீங்கள்\s*யார்|என்ன\s*செய்ய\s*முடியும்)'
    ]

    # General help without a specific scheme target
    GENERAL_HELP_PATTERNS = [
        r'^(can\s*you\s*help(\s*me)?|please\s*help(\s*me)?|help\s*me|i\s*need\s*help|help)[\s!.,?]*$',
        r'^(meri\s*madad\s*karo|madad\s*chahiye)[\s!.,?]*$',
        r'^(मेरी\s*मदद\s*करें|मदद\s*चाहिए)[\s!.,?]*$',
        r'^(sahaya\s*madi|nanage\s*sahaya)[\s!.,?]*$',
        r'^(ಸಹಾಯ\s*ಮಾಡಿ|ನನಗೆ\s*ಸಹಾಯ\s*ಮಾಡಿ)[\s!.,?]*$',
        r'^(udhavi\s*seiyungal|enakku\s*udhavi)[\s!.,?]*$',
        r'^(உதவி\s*செய்யுங்கள்)$'
    ]

    # Common general-chat topics that do not require civic scheme retrieval.
    UNSUPPORTED_PATTERNS = [
        r'\b(rocket|cricket\s*score|movie\s*ticket|weather\s*forecast|bitcoin|crypto|recipe|joke)\b',
        r'\b(write\s*my\s*homework|play\s*a\s*game)\b'
    ]

    # Reset / restart conversation patterns
    RESET_PATTERNS = [
        r'^(clear|reset|restart|start\s*over|new\s*chat|new\s*conversation)[\s!.,?]*$',
        r'^(naya\s*chat|reset\s*karo)[\s!.,?]*$',
        r'^(ಹೊಸ\s*ಚಾಟ್|ರೀಸೆಟ್)[\s!.,?]*$',
        r'^(പുതിയ|புதிய\s*உரையாடல்)[\s!.,?]*$'
    ]

    # Eligibility enquiry patterns
    ELIGIBILITY_PATTERNS = [
        r'\b(?:income\s+(?:limit|threshold)|subsidy\s+(?:eligibility|criteria|limit))\b',
        r'\bhow\s+can\s+i\s+(?:know|check|find\s+out)\s+(?:if\s+)?i\s+am\s+eligible\b',
        r'\bhow\s+do\s+i\s+know\s+(?:if\s+)?i\s+(?:am\s+)?eligible\b',
        r'\bhow\s+do\s+i\s+know\s+(?:if\s+)?i\s+qualify\b',
        r'\b(am\s*i\s*eligible|can\s*i\s*get|do\s*i\s*qualify|who\s*is\s*eligible|who\s*can\s*apply|eligibility(\s*criteria)?)\b',
        r'\b(patrata|patra\s*hai|kya\s*mujhe\s*mil\s*sakta|kaun\s*aavedan\s*kar\s*sakta|kya\s*main\s*patra\s*hoon)\b',
        r'(पात्रता|पात्र\s*हैं|क्या\s*मैं\s*पात्र\s*हूँ|क्या\s*मुझे\s*मिलेगा|कौन\s*आवेदन\s*कर\s*सकता|कौन\s*पात्र\s*है)',
        r'\b(arhate|arhata|arharu|arhale|arhane|arhara|nanage\s*siguttada|yaaru\s*arharu|arharagidini)\b',
        r'(ಅರ್ಹತೆ|ಅರ್ಹರಾ|ಅರ್ಹರೇ|ಅರ್ಹಳೇ|ಅರ್ಹನೇ|ಅರ್ಹತೆಯೇ|ನಾನು\s*ಇದಕ್ಕೆ\s*ಅರ್ಹಳೇ|ನಾನು\s*ಅರ್ಹಳೇ|ನಾನು\s*ಅರ್ಹನೇ|ನನಗೆ\s*ಸಿಗುತ್ತದೆಯೇ|ಯಾರು\s*ಅರ್ಹರು|ಅರ್ಹತೆಯ\s*ಮಾನದಂಡ)',
        r'\b(thaguthi|thakuthi|enakku\s*kidaikkuma|yaar\s*vinnappikkalam|enakku\s*thaguthi\s*ullatha)\b',
        r'(தகுதி|தகுதியானவரா|எனக்கு\s*தகுதி\s*உள்ளதா|எனக்கு\s*கிடைக்குமா|யார்\s*விண்ணப்பிக்கலாம்)'
    ]

    # Affirmative short answers
    AFFIRMATIVE_PATTERNS = {
        "kn": [
            r'^(ಹೌದು|ಸರಿ|ತಿಳಿಸಿ|ಹೇಳಿ|ಖಂಡಿತ|ಖಂಡಿತವಾಗಿ|ಆಯ್ತು|ಆಯಿತು|ಹೌದು\s*ತಿಳಿಸಿ|ಸರಿ\s*ಹೇಳಿ|ವಿವರ\s*ತಿಳಿಸಿ|ಮುಂದೆ\s*ತಿಳಿಸಿ|ತಿಳಿಯಲು\s*ಇಷ್ಟ|haudu|sari|thilisi|tilisi|aythu|aithu)[\s!.,?]*$'
        ],
        "en": [
            r'^(yes|yeah|yep|sure|ok|okay|tell\s*me\s*more|please\s*explain|go\s*ahead|yes\s*please|continue|more\s*details|i\s*would\s*like\s*to\s*know)[\s!.,?]*$'
        ],
        "hi": [
            r'^(हाँ|हां|ठीक\s*है|बताइए|बताओ|अवश्य|और\s*बताओ|haan|thik\s*hai|bataiye|zaroor)[\s!.,?]*$'
        ],
        "ta": [
            r'^(ஆம்|சரி|சொல்லுங்கள்|கூறுங்கள்|நிச்சயமாக|மேலும்\s*சொல்லுங்கள்|aam|sari|sollungal)[\s!.,?]*$'
        ]
    }

    # Negative short answers
    NEGATIVE_PATTERNS = {
        "kn": [r'^(ಇಲ್ಲ|ಬೇಡ|ನಂತರ|illa|beda)[\s!.,?]*$'],
        "en": [r'^(no|nope|not\s*now|later|no\s*thanks)[\s!.,?]*$'],
        "hi": [r'^(नहीं|ना|बाद\s*में|nahi|nahin)[\s!.,?]*$'],
        "ta": [r'^(இல்லை|வேண்டாம்|illai|vendaam)[\s!.,?]*$']
    }

    # Document enquiry patterns
    DOCUMENT_PATTERNS = [
        r'\b(documents?|records?|papers?|proofs?|what\s*documents|which\s*documents|document\s*list|required\s*documents)\b',
        r'\b(dastavez|kagaz|kounse\s*dastavez|praman\s*patra)\b',
        r'(दस्तावेज|दस्तावेज़|कागजात|प्रमाण\s*पत्र|कौन\s*से\s*दस्तावेज)',
        r'\b(dakale|dakhalegalu|yava\s*dakale|patra|pramanapatra)\b',
        r'(ದಾಖಲೆಗಳು|ಯಾವ\s*ದಾಖಲೆ|ದಾಖಲಾತಿಗಳು|ಪ್ರಮಾಣಪತ್ರ)',
        r'\b(aavanam|aavanangal|enna\s*aavanangal|saandrithazh)\b',
        r'(ஆவணங்கள்|என்ன\s*ஆவணங்கள்|சான்றிதழ்)'
    ]

    # Application process patterns
    APPLICATION_PATTERNS = [
        r'\b(how\s*(?:to|do\s*i|can\s*i)\s*apply|where\s*(?:to|do\s*i|can\s*i)\s*apply|how\s*apply|apply\s*process|application\s*(?:process|procedure|steps)|online\s*apply|steps\s*to\s*apply)\b',
        r'\b(kaise\s*aavedan\s*kare|kahan\s*aavedan|aavedan\s*prakriya|apply\s*kaise)\b',
        r'(आवेदन\s*कैसे\s*करें|कहाँ\s*आवेदन|आवेदन\s*प्रक्रिया)',
        r'\b(hege\s*arji\s*sallisu|elli\s*arji|arji\s*vidhana|arji\s*hege)\b',
        r'(ಹೇಗೆ\s*ಅರ್ಜಿ\s*ಸಲ್ಲಿಸುವುದು|ಅರ್ಜಿ\s*ಸಲ್ಲಿಸುವುದು\s*ಹೇಗೆ|ಎಲ್ಲಿ\s*ಅರ್ಜಿ|ಅರ್ಜಿ\s*ವಿಧಾನ)',
        r'\b(eppadi\s*vinnappippathu|engu\s*vinnappikka|vinnappikkum\s*murai)\b',
        r'(எப்படி\s*விண்ணப்பிப்பது|விண்ணப்பிக்கும்\s*முறை|எங்கு\s*விண்ணப்பிக்க)'
    ]

    # Status tracking patterns
    STATUS_PATTERNS = [
        r'\b(status|track\s*application|application\s*status|check\s*status|benificiary\s*status)\b',
        r'\b(aavedan\s*sthiti|status\s*kaise\s*dekhe|track\s*kare)\b',
        r'(आवेदन\s*की\s*स्थिति|स्थिति\s*जांचें|स्टेटस)',
        r'\b(arji\s*stithi|stithi\s*parishilisi|status\s*check)\b',
        r'(ಅರ್ಜಿಯ\s*ಸ್ಥಿತಿ|ಸ್ಥಿತಿ\s*ಪರಿಶೀಲಿಸಿ|ಸ್ಟೇಟಸ್)',
        r'\b(vinnappa\s*nilai|nilaiyai\s*ariya|status\s*paarkka)\b',
        r'(விண்ணப்ப\s*நிலை|நிலையை\s*அறிய)'
    ]

    # Nearby civic center / service point patterns
    NEARBY_PATTERNS = [
        r'\b(nearby|nearest|service\s*centre|service\s*center|csc|seva\s*sindhu|tehsildar|grama\s*one|karnataka\s*one|where\s*is\s*csc|location)\b',
        r'\b(nazdeeki|samip|seva\s*kendra|csc\s*kendra|kahan\s*hai)\b',
        r'(नजदीकी|निकटतम|सेवा\s*केंद्र|सीएससी|कहाँ\s*है)',
        r'\b(hattirada|samipada|seva\s*kendra|csc\s*kendra|elli\s*ide)\b',
        r'(ಹತ್ತಿರದ|ಸಮೀಪದ|ಸೇವಾ\s*ಕೇಂದ್ರ|ಗ್ರಾಮ\s*ಒನ್|ಎಲ್ಲಿದೆ)',
        r'\b(arugil|samiabamana|sevai\s*maiyam|e-sevai|engu\s*ullathu)\b',
        r'(அருகிலுள்ள|சேவை\s*மையம்|இ-சேவை|எங்கு\s*உள்ளது)'
    ]

    # Language Switch Patterns
    LANGUAGE_SWITCH_PATTERNS = {
        "kn": [
            r'\b(explain\s+in\s+kannada|in\s+kannada|kannada\s+dali\s+heli|kannadadalli|tell\s+in\s+kannada)\b',
            r'(ಕನ್ನಡದಲ್ಲಿ\s*ತಿಳಿಸಿ|ಕನ್ನಡದಲ್ಲಿ\s*ಹೇಳಿ|ಕನ್ನಡದಲ್ಲಿ|ಕನ್ನಡ)'
        ],
        "hi": [
            r'\b(explain\s+in\s+hindi|in\s+hindi|hindi\s+me\s+batao|hindi\s+mein|tell\s+in\s+hindi)\b',
            r'(हिंदी\s*में\s*बताएं|हिंदी\s*में|हिन्दी\s*में|हिंदी)'
        ],
        "ta": [
            r'\b(explain\s+in\s+tamil|in\s+tamil|tamilil\s+sollungal|tamil\s+la|tell\s+in\s+tamil)\b',
            r'(தமிழில்\s*சொல்லுங்கள்|தமிழில்\s*கூறுங்கள்|தமிழில்|தமிழ்)'
        ],
        "en": [
            r'\b(explain\s+in\s+english|in\s+english|tell\s+in\s+english)\b',
            r'(ಇಂಗ್ಲಿಷ್‌ನಲ್ಲಿ|अंग्रेजी\s*में|ஆங்கிலத்தில்)'
        ]
    }

    # Persona & Category Direct Inquiry Patterns
    STUDENT_INTRO_PATTERNS = [
        r'^(i am (a )?student|i\'m a student|student|studying in college|studying in school)[\s!.,?]*$',
        r'^(?:i am|i\'m)\s+studying\s+(?:in\s+)?(?:college|school|university)[\s!.,?]*$',
        r'^(ನಾನು\s*(ಒಬ್ಬ\s*)?ವಿದ್ಯಾರ್ಥಿ|ವಿದ್ಯಾರ್ಥಿ)[\s!.,?]*$',
        r'^(मैं\s*(एक\s*)?छात्र\s*हूँ|मैं\s*छात्र\s*हूँ|छात्र|विद्यार्थी)[\s!.,?]*$',
        r'^(நான்\s*(ஒரு\s*)?மாணவன்|நான்\s*மாணவர்|மாணவர்)[\s!.,?]*$'
    ]

    STUDENT_ASSISTANCE_PATTERNS = [
        r'\b(?:i am|i\'m)\s+(?:a\s+)?student\b.*\b(?:schemes?|scholarships?|financial assistance|financial aid|education funding|apply)\b',
        r'\b(?:i am|i\'m)\s+studying\s+(?:in|at)\s+(?:college|school|university)\b.*\b(?:schemes?|scholarships?|financial assistance|financial aid|available)\b',
        r'\b(?:help|assist)\s+me\s+(?:to\s+)?find\b.*\b(?:scholarship|financial assistance|financial aid|education funding)\b',
        r'\bfinancial assistance\b.*\b(?:education|stud(?:y|ies))\b',
        r'\b(?:education|stud(?:y|ies))\b.*\bfinancial assistance\b',
    ]

    SCHOLARSHIP_PATTERNS = [
        r'\b(scholarship|scholarships|fellowship|stipend|post-?matric|pre-?matric)\b',
        r'(ಶಿಷ್ಯವೇತನ|ವಿದ್ಯಾರ್ಥಿವೇತನ|ಸ್ಕಾಲರ್‌ಶಿಪ್)',
        r'(छात्रवृत्ति|स्कॉलरशिप|वजीफा)',
        r'(கல்வி\s*உதவித்தொகை|ஸ்காலர்ஷிப்)'
    ]

    FARMER_INTRO_PATTERNS = [
        r'\b((i am|i\'m|my\s+(father|dad|family|husband|brother|parent)\s+is)\s+(a\s+)?farmer|father is a farmer|we are farmers)\b',
        r'(ನಾನು\s*(ಒಬ್ಬ\s*)?ರೈತ|ನನ್ನ\s*ತಂದೆ\s*ರೈತ|ತಂದೆ\s*ರೈತ|ತಂದೆ\s*ರೈತರು|ರೈತ\s*ಕುಟುಂಬ|ರೈತನಾಗಿದ್ದೇನೆ|ನಾನು\s*ಕೃಷಿಕ)',
        r'(मैं\s*(एक\s*)?किसान\s*हूँ|किसान\s*हूँ|हम\s*किसान\s*हैं|मेरे\s*पिता\s*किसान|पिता\s*किसान)',
        r'(நான்\s*(ஒரு\s*)?விவசாயி|விவசாயியாக\s*உள்ளேன்|என்\s*தந்தை\s*விவசாயி)'
    ]

    WOMEN_WELFARE_PATTERNS = [
        r'\b(women\s*welfare|schemes?\s*for\s*women|woman\s*schemes?|female\s*welfare|gruha\s*lakshmi|maternity|i am (a )?(woman|female)|girl|mother|housewife|homemaker)\b',
        r'(ಮಹಿಳಾ\s*ಯೋಜನೆ|ಮಹಿಳಾ\s*ಕಲ್ಯಾಣ|ಗೃಹಲಕ್ಷ್ಮಿ|ಗೃಹ\s*ಲಕ್ಷ್ಮಿ|ಮಹಿಳೆಯರಿಗೆ\s*ಯೋಜನೆ|ನಾನು\s*ಮಹಿಳೆ|ಕರ್ನಾಟಕದ\s*ಮಹಿಳೆ|ಮಹಿಳೆಯರಿಗೆ\s*ಯಾವುದಾದರೂ\s*ಯೋಜನೆ)',
        r'(महिला\s*कल्याण|महिलाओं\s*के\s*लिए\s*योजना|महिला\s*योजनाएं|गृहलक्ष्मी|मैं\s*महिला\s*हूँ)',
        r'(பெண்கள்\s*நலன்|பெண்களுக்கான\s*திட்டம்|மகளிர்\s*திட்டம்|கிருஹலக்ஷ்மி|நான்\s*பெண்)'
    ]

    HEALTH_SCHEME_PATTERNS = [
        r'\b(health\s*schemes?|healthcare|medical\s*assistance|hospital\s*schemes?|ayushman|pm-?jay|health\s*insurance|cashless\s*hospital|treatment)\b',
        r'(ಆರೋಗ್ಯ\s*ಯೋಜನೆ|ಆಸ್ಪತ್ರೆ\s*ವೆಚ್ಚ|ಆಯುಷ್ಮಾನ್|ಚಿಕಿತ್ಸಾ\s*ಸಹಾಯ)',
        r'(स्वास्थ्य\s*योजना|अस्पताल\s*योजना|आयुष्मान|इलाज\s*की\s*योजना|चिकित्सा\s*सहायता)',
        r'(சுகாதார\s*திட்டம்|மருத்துவ\s*திட்டம்|ஆயுஷ்மான்|மருத்துவமனை\s*உதவி)'
    ]

    # Specific common scheme keywords
    SCHEME_KEYWORDS = [
        r'\b(pm-?kisan|kisan\s*samman|fasal\s*bima|fasal\s*bheema|pmfby|pm-?jay|ayushman(\s*bharat)?|gruha\s*lakshmi|gruhalaxmi|vidya\s*lakshmi|vidyalaxmi|stand[\s-]?up(\s+india)?|scholarship|skolarship|post-?matric)\b',
        r'\b(schem(?:e|es|s)|yojan(?:a|as|e)|benefits?|subsid(?:y|ies)|ration|pension|aadhaar|aadhar|caste\s+certificate|income\s+certificate|domicile|public\s+service)\b',
        r'\b(farmer|kissan|krishi|agriculture|student|education\s*loan|pension|ration|bpl|subsidy|women|woman|health|hospital)\b',
        r'(ಕಿಸಾನ್|ಪ್ರಧಾನಮಂತ್ರಿ\s*ಕಿಸಾನ್|ಬೆಳೆ\s*ವಿಮೆ|ಫಸಲ್\s*ಬಿಮಾ|ಗೃಹಲಕ್ಷ್ಮಿ|ವಿದ್ಯಾಲಕ್ಷ್ಮಿ|ಆಯುಷ್ಮಾನ್|ಶಿಷ್ಯವೇತನ|ವಿದ್ಯಾರ್ಥಿವೇತನ|ರೈತ|ವಿದ್ಯಾರ್ಥಿ|ಮಹಿಳೆ|ಆರೋಗ್ಯ)',
        r'(किसान|प्रधानमंत्री\s*किसान|फसल\s*बीमा|गृहलक्ष्मी|विद्यालक्ष्मी|आयुष्मान|छात्रवृत्ति|कृषि|पेंशन|महिला|स्वास्थ्य)',
        r'(விவசாயி|கிசான்|பயிர்\s*காப்பீடு|கிருஹலக்ஷ்மி|வித்யாலக்ஷ்மி|ஆயுஷ்மான்|கல்வி\s*உதவித்தொகை|பெண்|சுகாதாரம்)'
    ]

    SCHEME_ALIAS_MAP = {
        "Stand Up India": [
            r'\bstand[\s-]?up(?:\s+india|\s+scheme)\b'
        ],
        "PM-KISAN": [
            r'\bpm[\s-]?kisan\b', r'\bkisan\s*samman\b',
            r'ಪ್ರಧಾನ\s*ಮಂತ್ರಿ\s*ಕಿಸಾನ್', r'ಪ್ರಧಾನಮಂತ್ರಿ\s*ಕಿಸಾನ್', r'ಪಿಎಂ[\s-]?ಕಿಸಾನ್',
            r'प्रधानमंत्री\s*किसान', r'पीएम[\s-]?किसान',
            r'பிரதான்\s*மந்திரி\s*கிசான்', r'பிஎம்[\s-]?கிசான்'
        ],
        "PMFBY": [
            r'\bpmfby\b', r'\bfasal\s*b[ih]e?ma\b', r'\bcrop\s*insurance\b',
            r'ಫಸಲ್\s*ಬಿಮಾ', r'ಬೆಳೆ\s*ವಿಮೆ',
            r'फसल\s*बीमा',
            r'பயிர்\s*காப்பீ'
        ],
        "Vidya Lakshmi": [
            r'\bvidya\s*la[xk]shmi\b', r'\beducation\s*loan\b',
            r'ವಿದ್ಯಾಲಕ್ಷ್ಮಿ', r'ಶಿಕ್ಷಣ\s*ಸಾಲ',
            r'विद्यालक्ष्मी', r'शिक्षा\s*ऋण',
            r'வித்யாலக்ஷ்மி', r'கல்விக்\s*கடன்'
        ],
        "Gruha Lakshmi": [
            r'\bgruha\s*la[xk]shmi\b', r'\bgruhalakshmi\b',
            r'ಗೃಹಲಕ್ಷ್ಮಿ', r'ಗೃಹ\s*ಲಕ್ಷ್ಮಿ',
            r'गृहलक्ष्मी',
            r'கிருஹலக்ஷ்மி', r'கிரகலட்சுமி'
        ],
        "Ayushman Bharat": [
            r'\bayushm[ae]n\b', r'\bpm[\s-]?jay\b', r'\bjan\s*arogya\b',
            r'ಆಯುಷ್ಮಾನ್',
            r'आयुष्मान',
            r'ஆயுஷ்மான்'
        ],
        "Post-Matric Scholarship": [
            r'\bpost[\s-]?matric\b', r'\bssp\b', r'\bnsp\b',
            r'ಮೆಟ್ರಿಕ್\s*ನಂತರದ',
            r'पोस्ट[\s-]?मैट्रिक',
            r'பத்தாம்\s*வகுப்புக்கு\s*பிந்தைய'
        ],
    }

    ALTERNATIVE_PATTERNS = [
        r'\b(apart\s+from|other\s+than|besides|except|instead\s+of|what\s+else|anything\s+else|any\s+other\s+schemes?|other\s+schemes?|different\s+schemes?|another\s+scheme|more\s+schemes?)\b',
        r'(ಬಿಟ್ಟರೆ|ಇದನ್ನು\s*ಬಿಟ್ಟರೆ|ಈ\s*ಯೋಜನೆ\s*ಬಿಟ್ಟರೆ|ಬೇರೆ\s*(?:ಯಾವ|ಯೋಜನೆ)|ಮತ್ತೆ\s*ಯಾವ|ಇನ್ನಾವ\s*ಯೋಜನೆ|ಇತರ\s*ಯೋಜನೆ)',
        r'(इसके\s*अलावा|को\s*छोड़कर|के\s*अलावा|दूसरी\s*योजना|अन्य\s*योजना|और\s*कौन\s*सी\s*योजना)',
        r'(இது\s*தவிர|தவிர\s*வேறு|வேறு\s*(?:என்ன|திட்டம்)|மற்ற\s*திட்ட)'
    ]

    SIMPLE_EXPLAIN_PATTERNS = [
        r'\b(explain\s*(?:it\s*)?simply|in\s*simple\s*(?:words|terms|language)|simply|easier|easy\s*words|plain\s*language|simplify)\b',
        r'(ಸರಳವಾಗಿ|ಸುಲಭವಾಗಿ|ಸರಳ\s*ಭಾಷೆಯಲ್ಲಿ|ಅರ್ಥವಾಗುವಂತೆ)',
        r'(सरल\s*भाषा|सरल\s*शब्दों|आसान\s*भाषा|आसानी\s*से\s*समझाएं)',
        r'(எளிமையாக|சுலபமாக|எளிய\s*தமிழில்)'
    ]

    COMPARE_PATTERNS = [
        r'\b(compare|comparison|difference\s+between|versus|vs\.?|which\s+is\s+better)\b',
        r'(ಹೋಲಿಕೆ|ವ್ಯತ್ಯಾಸ|ಯಾವುದು\s*ಉತ್ತಮ)',
        r'(तुलना|अंतर|कौन\s*सा\s*बेहतर)',
        r'(ஒப்பிடு|வித்தியாசம்|எது\s*சிறந்தது)'
    ]

    BENEFITS_PATTERNS = [
        r'\b(benefits?|how\s+much\s+(?:money|amount|assistance)|financial\s+(?:help|support|benefit)|what\s+will\s+i\s+get)\b',
        r'(ಪ್ರಯೋಜನ|ಲಾಭ|ಎಷ್ಟು\s*ಹಣ|ಸಹಾಯಧನ|ಏನು\s*ಸಿಗುತ್ತದೆ)',
        r'(लाभ|फायदा|कितना\s*पैसा|क्या\s*मिलेगा)',
        r'(நன்மை|பயன்|எவ்வளவு\s*பணம்|என்ன\s*கிடைக்கும்)'
    ]

    PROFILE_UPDATE_PATTERNS = [
        r"\b(?:i am|i'm|my age is)\s+\d{1,3}\s*(?:years?|yrs?)?(?:\s+old)?\b",
        r"\b(?:i have|we have|my family has)\s+\d{1,2}\s+(?:children|kids)\b",
        r"\b(?:i live in|i'm from|i am from|i reside in|i study in|"
        r"i am studying in|my state is)\s+(?:[a-z][a-z ]{1,80})\b",
        r"\b(?:my|our)\b.{0,30}\bincome\b.{0,20}"
        r"(?:zero|nil|\d[\d,]*(?:\.\d+)?(?:\s*(?:lakhs?|lacs?|lac|lakh))?)\b",
        r"\b(?:family|household)\s+income\s+(?:is\s+)?low\b",
        r"\b(?:i am|i'm)\s+(?:a\s+)?(?:woman|female|man|male|girl|boy)\b",
        r"\b(?:i am|i'm)\s+(?:currently\s+)?(?:in|at)\s+(?:college|school|university)\b",
    ]

    def detect_explicit_schemes(self, query: str) -> List[str]:
        """Returns canonical scheme keys explicitly mentioned in the query."""
        if not query:
            return []
        found = []
        q_low = query.lower()
        for canonical, patterns in self.SCHEME_ALIAS_MAP.items():
            for pat in patterns:
                if re.search(pat, q_low, re.IGNORECASE) or re.search(pat, query):
                    if canonical not in found:
                        found.append(canonical)
                    break
        return found

    def is_alternative_request(self, query: str) -> bool:
        if not query:
            return False
        q_low = query.lower()
        return any(re.search(p, q_low, re.IGNORECASE) or re.search(p, query) for p in self.ALTERNATIVE_PATTERNS)

    def is_simple_explanation_request(self, query: str) -> bool:
        if not query:
            return False
        q_low = query.lower()
        return any(re.search(p, q_low, re.IGNORECASE) or re.search(p, query) for p in self.SIMPLE_EXPLAIN_PATTERNS)

    def is_comparison_request(self, query: str) -> bool:
        if not query:
            return False
        q_low = query.lower()
        return any(re.search(p, q_low, re.IGNORECASE) or re.search(p, query) for p in self.COMPARE_PATTERNS)

    def is_benefits_request(self, query: str) -> bool:
        if not query:
            return False
        q_low = query.lower()
        return any(re.search(p, q_low, re.IGNORECASE) or re.search(p, query) for p in self.BENEFITS_PATTERNS)

    def detect_script_language(self, query: str) -> Optional[str]:
        """Detect native Indic script language from the citizen's message."""
        if not query:
            return None
        if re.search(r'[\u0A00-\u0A7F]', query):
            return "pa"
        if re.search(r'[\u0C80-\u0CFF]', query):
            return "kn"
        if re.search(r'[\u0C00-\u0C7F]', query):
            return "te"
        if re.search(r'[\u0B80-\u0BFF]', query):
            return "ta"
        if re.search(r'[\u0D00-\u0D7F]', query):
            return "ml"
        if re.search(r'[\u0900-\u097F]', query):
            return "hi"
        return None

    def classify_intent(self, query: str, context: Optional[Dict[str, Any]] = None) -> Tuple[str, float, Dict[str, Any]]:
        """
        Classifies user query into one of the recognized intents.
        Returns:
            intent: str (e.g. 'GREETING', 'FAREWELL', 'GRATITUDE', 'CAPABILITIES_HELP', etc.)
            confidence: float (0.0 - 1.0)
            meta: Dict[str, Any]
        """
        if not query or not query.strip():
            return "EMPTY", 1.0, {}

        text = query.strip()
        text_lower = text.lower()
        clean_text = re.sub(r'[^\w\s\u0900-\u0D7F]', ' ', text_lower).strip()

        # 1. Exact or short greetings check — never treat information-seeking text as a greeting
        if not self.is_information_seeking(text):
            for lang, patterns in self.LANG_GREETING_PATTERNS.items():
                for pattern in patterns:
                    if re.match(pattern, clean_text, re.IGNORECASE) or re.match(pattern, text, re.IGNORECASE):
                        words = clean_text.split()
                        if len(words) <= 4:
                            return "GREETING", 0.98, {"greeting_type": "standard", "greeting_lang": lang}

        # 2. Farewells
        for pattern in self.FAREWELL_PATTERNS:
            if re.match(pattern, clean_text, re.IGNORECASE) or re.match(pattern, text, re.IGNORECASE):
                if len(clean_text.split()) <= 4:
                    return "FAREWELL", 0.95, {}

        # 3. Gratitude
        for lang, patterns in self.LANG_GRATITUDE_PATTERNS.items():
            for pattern in patterns:
                if re.match(pattern, clean_text, re.IGNORECASE) or re.match(pattern, text, re.IGNORECASE):
                    if len(clean_text.split()) <= 5:
                        return "GRATITUDE", 0.95, {"gratitude_lang": lang}

        # 4. Reset Conversation
        for pattern in self.RESET_PATTERNS:
            if re.match(pattern, clean_text, re.IGNORECASE):
                return "RESET", 0.99, {}

        # 4b. Affirmative / Negative short answers
        for lang, patterns in self.AFFIRMATIVE_PATTERNS.items():
            for pattern in patterns:
                if re.match(pattern, clean_text, re.IGNORECASE) or re.match(pattern, text, re.IGNORECASE):
                    return "AFFIRMATIVE", 0.96, {"lang": lang}

        for lang, patterns in self.NEGATIVE_PATTERNS.items():
            for pattern in patterns:
                if re.match(pattern, clean_text, re.IGNORECASE) or re.match(pattern, text, re.IGNORECASE):
                    return "NEGATIVE", 0.96, {"lang": lang}

        # 4c. Language Switch Request (e.g. "Explain in Kannada", "ಕನ್ನಡದಲ್ಲಿ ತಿಳಿಸಿ")
        for target_lang, patterns in self.LANGUAGE_SWITCH_PATTERNS.items():
            for pattern in patterns:
                if re.search(pattern, text_lower, re.IGNORECASE) or re.search(pattern, text):
                    return "LANGUAGE_SWITCH", 0.97, {"target_lang": target_lang}

        explicit_schemes = self.detect_explicit_schemes(text)
        is_alt = self.is_alternative_request(text)

        # 4d. Alternative Schemes Request (e.g. "Apart from PM-KISAN, what else is available?")
        if is_alt:
            return "ALTERNATIVE_SCHEMES", 0.96, {"explicit_schemes": explicit_schemes}

        # 4e. Compare Schemes Request
        if self.is_comparison_request(text):
            return "COMPARE_SCHEMES", 0.94, {"explicit_schemes": explicit_schemes}

        # 4f. Simple Explanation Request
        if self.is_simple_explanation_request(text):
            return "EXPLAIN_SIMPLY", 0.94, {"explicit_schemes": explicit_schemes}

        # 4g. Conversational Introductions & Personas (only when NOT explicitly asking for scheme list/alternatives)
        if any(
            re.search(pattern, clean_text, re.IGNORECASE)
            or re.search(pattern, text, re.IGNORECASE)
            for pattern in self.STUDENT_ASSISTANCE_PATTERNS
        ):
            return "STUDENT_INTRO", 0.95, {
                "explicit_schemes": explicit_schemes,
                "student_assistance": True,
            }

        for pattern in self.STUDENT_INTRO_PATTERNS:
            if re.match(pattern, clean_text, re.IGNORECASE) or re.match(pattern, text, re.IGNORECASE):
                return "STUDENT_INTRO", 0.95, {}

        asks_for_schemes_list = bool(re.search(
            r'\b(?:which|what)\b.{0,30}\b(?:schemes?|yojanas?)\b'
            r'|\b(?:any|are\s+there|is\s+there)\b.{0,40}\bschemes?\b'
            r'|\bavailable\b',
            text_lower
        )) or any(w in text for w in ["ಯಾವ ಯಾವ ಯೋಜನೆ", "ಯಾವ ಯೋಜನೆ", "ಲಭ್ಯವಿದೆ", "कौन सी योजना", "उपलब्ध", "என்ன திட்ட"])

        for pattern in self.FARMER_INTRO_PATTERNS:
            if re.search(pattern, clean_text, re.IGNORECASE) or re.search(pattern, text, re.IGNORECASE):
                if not explicit_schemes and not is_alt and not asks_for_schemes_list and not any(w in text_lower for w in ["document", "apply", "ದಾಖಲೆ", "ಅರ್ಜಿ", "दस्तावेज", "आवेदन", "ஆவண", "விண்ணப்ப"]):
                    return "FARMER_INTRO", 0.95, {}

        # 5. Check if this is a follow-up answer to a pending assistant question
        if context and context.get("pending_question") and not explicit_schemes:
            pending = context.get("pending_question")
            if self._is_plausible_follow_up_answer(text, pending):
                return "FOLLOW_UP_RESPONSE", 0.90, {"pending_question": pending}

        # 6. Specific Document Enquiry
        for pattern in self.DOCUMENT_PATTERNS:
            if re.search(pattern, text_lower, re.IGNORECASE) or re.search(pattern, text):
                return "DOCUMENT_ENQUIRY", 0.90, {"explicit_schemes": explicit_schemes}

        # 7. Application Process Enquiry
        for pattern in self.APPLICATION_PATTERNS:
            if re.search(pattern, text_lower, re.IGNORECASE) or re.search(pattern, text):
                return "APPLICATION_PROCESS", 0.90, {"explicit_schemes": explicit_schemes}

        # 8. Eligibility Enquiry
        for pattern in self.ELIGIBILITY_PATTERNS:
            if re.search(pattern, text_lower, re.IGNORECASE) or re.search(pattern, text):
                return "ELIGIBILITY_ENQUIRY", 0.90, {"explicit_schemes": explicit_schemes}

        # 9. Benefits Enquiry
        if self.is_benefits_request(text) and not asks_for_schemes_list:
            return "BENEFITS_ENQUIRY", 0.90, {"explicit_schemes": explicit_schemes}

        # 10. Scholarship Enquiry
        for pattern in self.SCHOLARSHIP_PATTERNS:
            if re.search(pattern, text_lower, re.IGNORECASE) or re.search(pattern, text):
                return "SCHOLARSHIP_ENQUIRY", 0.92, {"explicit_schemes": explicit_schemes}

        # 11. Women Welfare Schemes Enquiry
        for pattern in self.WOMEN_WELFARE_PATTERNS:
            if re.search(pattern, text_lower, re.IGNORECASE) or re.search(pattern, text):
                if asks_for_schemes_list and not explicit_schemes:
                    return "SCHEME_ENQUIRY", 0.90, {"explicit_schemes": []}
                return "WOMEN_WELFARE_ENQUIRY", 0.92, {"explicit_schemes": explicit_schemes}

        # 12. Health Schemes Enquiry
        for pattern in self.HEALTH_SCHEME_PATTERNS:
            if re.search(pattern, text_lower, re.IGNORECASE) or re.search(pattern, text):
                return "HEALTH_SCHEME_ENQUIRY", 0.92, {"explicit_schemes": explicit_schemes}

        # 13. Application Status Enquiry
        for pattern in self.STATUS_PATTERNS:
            if re.search(pattern, text_lower, re.IGNORECASE) or re.search(pattern, text):
                return "STATUS_ENQUIRY", 0.88, {}

        # 14. Nearby Center / Location Service Enquiry
        for pattern in self.NEARBY_PATTERNS:
            if re.search(pattern, text_lower, re.IGNORECASE) or re.search(pattern, text):
                return "NEARBY_SERVICE", 0.88, {}

        has_scheme_target = bool(explicit_schemes) or any(re.search(sk, text_lower) or re.search(sk, text) for sk in self.SCHEME_KEYWORDS)

        # 15. Capabilities / General Help
        if not has_scheme_target:
            for pattern in self.CAPABILITIES_PATTERNS:
                if re.search(pattern, text_lower, re.IGNORECASE) or re.search(pattern, text):
                    return "CAPABILITIES_HELP", 0.92, {}
            for pattern in self.GENERAL_HELP_PATTERNS:
                if re.search(pattern, text_lower, re.IGNORECASE) or re.search(pattern, text):
                    return "GENERAL_HELP", 0.92, {}

        # 16. Unsupported / unrelated requests
        for pattern in self.UNSUPPORTED_PATTERNS:
            if re.search(pattern, text_lower, re.IGNORECASE):
                return "GENERAL_CHAT", 0.90, {"fallback": True}

        # 17. Specific or general Government Scheme Enquiry
        for pattern in self.SCHEME_KEYWORDS:
            if re.search(pattern, text_lower, re.IGNORECASE) or re.search(pattern, text):
                return "SCHEME_ENQUIRY", 0.85, {"explicit_schemes": explicit_schemes}

        if any(
            re.search(pattern, text_lower, re.IGNORECASE)
            for pattern in self.PROFILE_UPDATE_PATTERNS
        ) or any(
            re.search(pattern, text)
            for pattern in (
                r"(?:ನನಗೆ|ನನ್ನ\s*ವಯಸ್ಸು)\s*\d{1,3}\s*(?:ವರ್ಷ|ವಯಸ್ಸು)",
                r"(?:मेरी\s*उम्र|मैं)\s*\d{1,3}\s*(?:साल|वर्ष)",
                r"(?:எனக்கு|என்\s*வயது)\s*\d{1,3}\s*(?:வயது|ஆண்டு)",
                r"நான்\s*(?:பெண்|ஆண்)",
            )
        ):
            return "PROFILE_UPDATE", 0.90, {}

        # 18. Short unclear query vs general conversation
        words = text.split()
        if len(words) == 1 and len(text) <= 3 and not re.search(r'\d', text):
            return "UNCLEAR", 0.70, {"reason": "too_short"}

        return "GENERAL_CHAT", 0.60, {"fallback": True}

    def _is_plausible_follow_up_answer(self, text: str, pending_question: str) -> bool:
        """Determines if user input is an answer to a pending assistant question."""
        t_low = text.lower().strip()
        words = t_low.split()

        if pending_question == "ASK_STATE":
            indian_states = [
                "karnataka", "tamil nadu", "tamilnadu", "andhra pradesh", "telangana",
                "maharashtra", "kerala", "uttar pradesh", "bihar", "punjab", "haryana",
                "rajasthan", "gujarat", "madhya pradesh", "odisha", "west bengal", "delhi",
                "ಕರ್ನಾಟಕ", "ತಮಿಳುನಾಡು", "ಕೇರಳ", "ಆಂಧ್ರಪ್ರದೇಶ", "ತೆಲಂಗಾಣ", "ಮಹಾರಾಷ್ಟ್ರ",
                "कर्नाटक", "तमिलनाडु", "उत्तर प्रदेश", "बिहार", "महाराष्ट्र", "गुजरात"
            ]
            return any(s in t_low for s in indian_states) or len(words) <= 4

        elif pending_question in ["ASK_LAND_OWNERSHIP", "ASK_LAND_AREA"]:
            land_terms = ["acre", "acres", "hectare", "hectares", "guntas", "bigha", "yes", "no", "own", "owns", "tenant", "sharecropper", "ಹೌದು", "ಇಲ್ಲ", "ಎಕರೆ", "गुंठा", "हाँ", "नहीं", "एकड़", "ஆம்", "இல்லை"]
            return any(lt in t_low for lt in land_terms) or bool(re.search(r'\d+', t_low)) or len(words) <= 5

        elif pending_question in ["ASK_INCOME", "ASK_ANNUAL_INCOME"]:
            return bool(re.search(r'\d+', t_low)) or any(w in t_low for w in ["lakh", "lakhs", "thousand", "rupees", "rs", "₹", "low", "zero", "nil", "ಸಾಕಷ್ಟು", "ಕಡಿಮೆ", "ಶೂನ್ಯ", "ಸೊನ್ನೆ", "शून्य", "பூஜ்ஜியம்", "பூஜ்யம்", "പൂജ്യം"])

        elif pending_question == "ASK_AGE":
            age_match = re.search(r"\b\d{1,3}\b", t_low)
            return bool(age_match and int(age_match.group()) <= 120)

        elif pending_question in ["ASK_OCCUPATION"]:
            occs = [
                "farmer", "cultivator", "student", "worker", "laborer",
                "labourer", "artisan", "unemployed", "homemaker",
                "home maker", "housewife", "weaver", "ರೈತ", "ವಿದ್ಯಾರ್ಥಿ",
                "ಕಾರ್ಮಿಕ", "ಕಲಾವಿದ", "ನೇಕಾರ", "किसान", "छात्र", "मजदूर",
                "कारीगर", "बुनकर", "விவசாயி", "மாணவர்", "தொழிலாளர்",
                "நெசவாளர்",
            ]
            return any(o in t_low for o in occs) or len(words) <= 4

        elif pending_question in ["ASK_COURSE", "ASK_EDUCATION"]:
            edu_terms = [
                "btech", "b.e", "degree", "diploma", "bsc", "bcom", "ba",
                "mbbs", "bca", "mca", "mba", "msc", "mcom", "phd",
                "engineering", "arts", "science", "commerce", "college",
                "school", "pu", "puc", "pre-university", "intermediate",
                "class", "grade", "standard", "10th", "11th", "12th",
                "first year", "second year", "third year", "masters",
                "ಪಿಯು", "ಪಿಯುಸಿ", "ತರಗತಿ", "ಕಾಲೇಜು", "ಶಾಲೆ",
                "कक्षा", "पीयू", "पीयूसी", "11वीं", "12वीं", "कॉलेज",
                "स्कूल", "டிப்ளமோ", "வகுப்பு", "கல்லூரி", "பள்ளி",
            ]
            return any(e in t_low for e in edu_terms)

        elif pending_question in ["ASK_HEAD_OF_FAMILY", "ASK_TAXPAYER", "CONFIRM_GRUHA_LAKSHMI", "CONFIRM_SCHEME", "ASK_ELIGIBILITY_OR_PROCESS"]:
            confirm_terms = ["yes", "no", "ok", "sure", "ಹೌದು", "ಇಲ್ಲ", "ಸರಿ", "ತಿಳಿಸಿ", "ಆಯ್ತು", "ಹೇಳಿ", "ಅರ್ಹತೆ", "ವಿಧಾನ", "ದಾಖಲೆ", "ಮುಖ್ಯಸ್ಥೆ", "ಹೆಡ್", "हाँ", "नहीं", "बताइए", "ஆம்", "இல்லை"]
            return any(c in t_low for c in confirm_terms) or len(words) <= 6

        return len(words) <= 6

    def is_information_seeking(self, query: str) -> bool:
        """True when the citizen is asking for scheme/service information, not only sharing context."""
        if not query:
            return False
        t = query.lower()
        markers = [
            r'\b(scheme|schemes|yojana|yojane|thittam|benefit|benefits|subsidy|scholarship|loan|apply|application|document|documents|eligibility|eligible|available|portal|how|what|which|tell|list|find)\b',
            r'(ಯೋಜನೆ|ಅರ್ಹತೆ|ದಾಖಲೆ|ಲಭ್ಯ)',
            r'(योजना|पात्रता|दस्तावेज|उपलब्ध)',
            r'(திட்டம்|தகுதி|ஆவண)'
        ]
        return any(re.search(m, t) or re.search(m, query) for m in markers)

intent_recognizer = IntentRecognizer()
