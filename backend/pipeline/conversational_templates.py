from typing import Dict, Any, List, Optional

class ConversationalTemplates:
    """
    Deterministic native localized responses and conversational templates
    for English, Kannada, Hindi, and Tamil.
    Provides fast, friendly, high-quality responses for common dialogue
    without external network calls.
    """

    RESPONSES = {
        "en": {
            "greeting": (
                "Hello! 😊 Welcome to SevaAI. How can I help you today?\n\n"
                "I can help you explore government schemes, check eligibility, "
                "find required documents, and discover public services."
            ),
            "farewell": (
                "Goodbye! Thank you for visiting SevaAI. Wishing you the best with your public services and applications. "
                "Feel free to return whenever you need assistance!"
            ),
            "gratitude": (
                "You're very welcome! 😊 Feel free to ask if you need details about any other government scheme."
            ),
            "capabilities": (
                "I am **SevaAI**, your official civic services copilot! Here is what I can do for you:\n\n"
                "• **Explore Government Schemes**: Search farmer assistance, education loans, scholarships, healthcare, and women welfare programs.\n"
                "• **Check Eligibility**: Evaluate whether you or your family qualify for specific schemes.\n"
                "• **Document Guidance**: Get the complete checklist of required certificates and papers.\n"
                "• **Application Steps**: Clear guidance on how and where to apply (online & offline).\n"
                "• **Nearby Service Centres**: Find nearest CSCs, Grama One, Seva Sindhu centres, and Tehsildar offices.\n\n"
                "How would you like to get started?"
            ),
            "general_help": (
                "Certainly! Tell me what you need help with. Are you looking for a government scheme, "
                "financial assistance, a scholarship, or information about a public service?"
            ),
            "reset": (
                "Your conversation session has been refreshed. What would you like to enquire about today?"
            ),
            "unclear": (
                "I didn't quite catch that. Could you please share a few more details? "
                "For example, you can mention your occupation (like farmer or student) or the scheme you are interested in."
            ),
            "student_intro": "That's great! Are you looking for a scholarship, an education loan, or financial assistance for your studies?",
            "profile_update_ack": "Thanks for sharing. I’ll use that information only to guide this chat. What would you like help with?",
            "student_ask_state": "Which state are you studying in? I’ll look for verified education-related assistance available there.",
            "checking_state_schemes": "Let me check the verified government information available for {state} students.",
            "farmer_intro": "Sure—I can help. Are you looking for farm income support, crop insurance, or help checking a particular scheme?",
            "women_intro": "Certainly! There are government welfare schemes available for women in Karnataka, such as the Gruha Lakshmi Scheme. Would you like to know more about it?",
            "women_ask_state": "I can look for verified women-focused schemes. Which state do you or the person you’re asking about live in?",
            "women_benefit_summary": "Under the Gruha Lakshmi Scheme, eligible women heads of households receive financial assistance of ₹2,000 per month. Would you like to know the eligibility criteria and application procedure?",
            "women_ask_head_of_family": "To verify your eligibility, a few details regarding your family ration card and income tax are required. First, are you listed as the head of the family on your family's ration card?",
            "women_ask_taxpayer": "Thank you. Are you or your husband income tax payers or GST return filers?",
            "health_intro": "Certainly! The government provides comprehensive healthcare and health assurance schemes. Are you looking for cashless hospitalization coverage (like Ayushman Bharat PM-JAY), medicines assistance, or health cards?",
            "followup_state": "Which state do you or your father live in? (e.g. Karnataka, Tamil Nadu, Uttar Pradesh)",
            "followup_land": "Do you own cultivable agricultural land in your name, and approximately how many acres?",
            "followup_course": "Which course or level of education are you currently pursuing, and have you secured admission?",
            "farmer_ask_state": "Certainly! Which state do you or your father live in? (e.g. Karnataka, Tamil Nadu, Uttar Pradesh)",
            "farmer_ask_land": "Do you or your father own cultivable agricultural land in your name, and approximately how many acres?",
            "student_ask_course": "What are you studying now—school (which class), PU/12th, ITI/diploma, or a college degree? You can share your class or course.",
            "followup_income": "What is your approximate annual family income (in ₹)?",
            "followup_category": "Do you belong to General, OBC, SC, ST, or an economically weaker section (EWS)?",
            "eligibility_ask_age": "How old are you?",
            "eligibility_ask_state": "Which state do you live in?",
            "eligibility_ask_income": "What is your approximate annual family income?",
            "eligibility_income_clarification": "I couldn’t tell whether that amount is your annual family income or a scheme benefit. Please share only your approximate annual family income.",
            "eligibility_ask_education": "What level or course are you studying?",
            "eligibility_ask_category": "Which social category applies to you, if you’re comfortable sharing?",
            "eligibility_ask_gender": "What is your gender, if you’re comfortable sharing?",
            "eligibility_ask_occupation": "What is your occupation?",
            "eligibility_ask_land_ownership": "Do you own agricultural land?",
            "eligibility_ask_land_area": "About how many hectares of agricultural land do you own?",
            "eligibility_ask_crop": "Is your crop notified under this scheme?",
            "eligibility_ask_taxpayer": "Are you an income-tax payer?",
            "eligibility_ask_family_head": "Are you listed as the head of your family on the ration card?",
            "eligibility_unknown": "I can’t determine your eligibility from the verified rules and information available.",
            "eligibility_matched": "The details you shared match the structured rules available for {scheme}. The government authority makes the final decision.",
            "eligibility_not_matched": "The details you shared do not match one or more structured rules available for {scheme}. The government authority makes the final decision.",
            "eligibility_future_age": "Based on the scheme’s verified age rule, you may meet that age condition when you turn {age}. Other eligibility rules will still apply.",
            "abstain_unverified": (
                "Verified government information is currently unavailable for this specific request. "
                "Please consult the official government portal or visit your nearest Common Service Centre (CSC) or Grama One centre."
            ),
            "general_chat_unavailable": (
                "The general chat model is currently unavailable. "
                "I can still help with government schemes and civic services using SevaAI's verified records."
            ),
            "status_guidance": (
                "To check your official application or beneficiary status:\n\n"
                "1. **PM-KISAN**: Visit https://pmkisan.gov.in/ -> Click 'Know Your Status' and enter your Registration Number or Mobile/Aadhaar.\n"
                "2. **Karnataka Gruha Lakshmi**: Visit https://sevasindhugs.karnataka.gov.in/ or check DBT Karnataka app.\n"
                "3. **PM-JAY Ayushman Card**: Check status at https://beneficiary.nha.gov.in/ using your mobile or Aadhaar.\n"
                "4. **Scholarships**: Check National Scholarship Portal at https://scholarships.gov.in/ or Karnataka SSP at https://ssp.postmatric.karnataka.gov.in/.\n\n"
                "Would you like guidance for a specific scheme?"
            )
        },

        "kn": {
            "greeting": (
                "ನಮಸ್ಕಾರ! 😊 ಸೇವಾAI ಗೆ ಸ್ವಾಗತ. ನಿಮಗೆ ಯಾವ ಸರ್ಕಾರಿ ಯೋಜನೆಯ ಬಗ್ಗೆ ಮಾಹಿತಿ ಬೇಕು?"
            ),
            "farewell": (
                "ಶುಭ ವಿದಾಯ! SevaAI ಬಳಸಿದ್ದಕ್ಕಾಗಿ ಧನ್ಯವಾದಗಳು. ನಿಮ್ಮ ಸರ್ಕಾರಿ ಸೇವೆಗಳು ಮತ್ತು ಅರ್ಜಿಗಳಲ್ಲಿ ಶುಭವಾಗಲಿ. "
                "ಯಾವುದೇ ನೆರವು ಬೇಕಾದಾಗ ಮತ್ತೆ ಸಂಪರ್ಕಿಸಿ!"
            ),
            "gratitude": (
                "ನಿಮಗೆ ಸಂತೋಷದಿಂದ ಸ್ವಾಗತ! 😊 ಬೇರೆ ಯಾವುದೇ ಸರ್ಕಾರಿ ಯೋಜನೆಗಳ ಬಗ್ಗೆ ಮಾಹಿತಿ ಬೇಕಾದರೆ ಹಿಂಜರಿಯದೆ ಕೇಳಿ."
            ),
            "capabilities": (
                "ನಾನು **SevaAI**, ಸಾರ್ವಜನಿಕ ಸೇವೆಗಳ ನಿಮ್ಮ ಅಧಿಕೃತ AI ಸಹಾಯಕ! ನಾನು ನಿಮಗೆ ಈ ಕೆಳಗಿನಂತೆ ಸಹಾಯ ಮಾಡಬಲ್ಲೆ:\n\n"
                "• **ಸರ್ಕಾರಿ ಯೋಜನೆಗಳ ಅನ್ವೇಷಣೆ**: ರೈತರ ನೆರವು, ಶೈಕ್ಷಣಿಕ ಸಾಲ, ವಿದ್ಯಾರ್ಥಿವೇತನ, ಆರೋಗ್ಯ ಮತ್ತು ಮಹಿಳಾ ಕಲ್ಯಾಣ ಯೋಜನೆಗಳು.\n"
                "• **ಅರ್ಹತಾ ಪರಿಶೀಲನೆ**: ನೀವು ಯೋಜನೆಗಳಿಗೆ ಅರ್ಹರೇ ಎಂಬುದನ್ನು ನಿಯಮಾನುಸಾರ ತಿಳಿಯಿರಿ.\n"
                "• **ಅಗತ್ಯ ದಾಖಲೆಗಳ ಪಟ್ಟಿ**: ಬೇಕಾಗುವ ಪ್ರಮಾಣಪತ್ರಗಳು ಮತ್ತು ಕಾಗದಪತ್ರಗಳ ಪರಿಶೀಲನಾ ಪಟ್ಟಿ.\n"
                "• **ಅರ್ಜಿ ಸಲ್ಲಿಕೆ ವಿಧಾನ**: ಆನ್‌ಲೈನ್ ಮತ್ತು ಆಫ್‌ಲೈನ್‌ನಲ್ಲಿ ಹೇಗೆ ಅರ್ಜಿ ಸಲ್ಲಿಸಬೇಕೆಂಬ ಮಾರ್ಗದರ್ಶನ.\n"
                "• **ಹತ್ತಿರದ ಸೇವಾ ಕೇಂದ್ರಗಳು**: ಸಮೀಪದ ಗ್ರಾಮ ಒನ್, ಸೇವಾ ಸಿಂಧು, ಸಿಎಸ್‌ಸಿ ಕೇಂದ್ರಗಳ ವಿಳಾಸ.\n\n"
                "ನಾವು ಎಲ್ಲಿಂದ ಪ್ರಾರಂಭಿಸೋಣ?"
            ),
            "general_help": (
                "ಖಂಡಿತವಾಗಿಯೂ! ನಿಮಗೆ ಯಾವ ರೀತಿಯ ಸಹಾಯ ಬೇಕು ಎಂದು ತಿಳಿಸಿ. ನೀವು ಸರ್ಕಾರಿ ಯೋಜನೆ, "
                "ಆರ್ಥಿಕ ನೆರವು, ವಿದ್ಯಾರ್ಥಿವೇತನ ಅಥವಾ ಸಾರ್ವಜನಿಕ ಸೇವೆಗಳ ಬಗ್ಗೆ ಹುಡುಕುತ್ತಿದ್ದೀರಾ?"
            ),
            "reset": (
                "ನಿಮ್ಮ ಸಂಭಾಷಣೆಯನ್ನು ಮರುಹೊಂದಿಸಲಾಗಿದೆ. ಇಂದು ನೀವು ಯಾವ ಯೋಜನೆಯ ಬಗ್ಗೆ ತಿಳಿಯಲು ಬಯಸುತ್ತೀರಿ?"
            ),
            "unclear": (
                "ನಿಮ್ಮ ಸಂದೇಶ ಸಂಪೂರ್ಣವಾಗಿ ಸ್ಪಷ್ಟವಾಗಿಲ್ಲ. ದಯವಿಟ್ಟು ಇನ್ನಷ್ಟು ವಿವರಗಳನ್ನು ನೀಡಿ. "
                "ಉದಾಹರಣೆಗೆ: ನೀವು ರೈತರೇ, ವಿದ್ಯಾರ್ಥಿಯೇ ಅಥವಾ ಯಾವ ಯೋಜನೆಯ ಮಾಹಿತಿ ಬೇಕು ಎಂದು ತಿಳಿಸಿ."
            ),
            "student_intro": "ಉತ್ತಮ! ನೀವು ವಿದ್ಯಾರ್ಥಿವೇತನ (Scholarship), ಉನ್ನತ ಶಿಕ್ಷಣ ಸಾಲ ಅಥವಾ ನಿಮ್ಮ ವ್ಯಾಸಂಗಕ್ಕೆ ಆರ್ಥಿಕ ನೆರವನ್ನು ಹುಡುಕುತ್ತಿದ್ದೀರಾ?",
            "profile_update_ack": "ಹಂಚಿಕೊಂಡಿದ್ದಕ್ಕೆ ಧನ್ಯವಾದಗಳು. ಈ ಚಾಟ್‌ನಲ್ಲಿ ನಿಮಗೆ ಮಾರ್ಗದರ್ಶನ ನೀಡಲು ಮಾತ್ರ ಈ ಮಾಹಿತಿಯನ್ನು ಬಳಸುತ್ತೇನೆ. ನಿಮಗೆ ಯಾವ ಸಹಾಯ ಬೇಕು?",
            "student_ask_state": "ನೀವು ಯಾವ ರಾಜ್ಯದಲ್ಲಿ ವ್ಯಾಸಂಗ ಮಾಡುತ್ತಿದ್ದೀರಿ? ಅಲ್ಲಿ ಲಭ್ಯವಿರುವ ಪರಿಶೀಲಿತ ಶಿಕ್ಷಣ ಸಹಾಯವನ್ನು ಹುಡುಕುತ್ತೇನೆ.",
            "checking_state_schemes": "{state} ವಿದ್ಯಾರ್ಥಿಗಳಿಗೆ ಲಭ್ಯವಿರುವ ಪರಿಶೀಲಿಸಿದ ಸರ್ಕಾರಿ ಮಾಹಿತಿಯನ್ನು ಪರಿಶೀಲಿಸುತ್ತಿದ್ದೇನೆ.",
            "farmer_intro": "ಖಂಡಿತ, ನಾನು ಸಹಾಯ ಮಾಡುತ್ತೇನೆ. ನಿಮಗೆ ಕೃಷಿ ಆದಾಯ ನೆರವು, ಬೆಳೆ ವಿಮೆ ಅಥವಾ ನಿರ್ದಿಷ್ಟ ಯೋಜನೆಯ ಅರ್ಹತೆ ಪರಿಶೀಲಿಸುವ ಸಹಾಯ ಬೇಕೇ?",
            "women_intro": "ಖಂಡಿತವಾಗಿಯೂ! ಕರ್ನಾಟಕದ ಮಹಿಳೆಯರಿಗೆ ಲಭ್ಯವಿರುವ ಕೆಲವು ಯೋಜನೆಗಳಿವೆ. ಉದಾಹರಣೆಗೆ ಗೃಹಲಕ್ಷ್ಮಿ ಯೋಜನೆ. ಇದರ ಬಗ್ಗೆ ತಿಳಿದುಕೊಳ್ಳಲು ಇಷ್ಟವಿದೆಯೇ?",
            "women_ask_state": "ಮಹಿಳೆಯರಿಗೆ ಲಭ್ಯವಿರುವ ಪರಿಶೀಲಿತ ಯೋಜನೆಗಳನ್ನು ಹುಡುಕಲು ಸಹಾಯ ಮಾಡುತ್ತೇನೆ. ನೀವು ಅಥವಾ ನೀವು ಕೇಳುತ್ತಿರುವ ವ್ಯಕ್ತಿ ಯಾವ ರಾಜ್ಯದಲ್ಲಿ ವಾಸಿಸುತ್ತೀರಿ?",
            "women_benefit_summary": "ಗೃಹಲಕ್ಷ್ಮಿ ಯೋಜನೆಯಡಿ ಅರ್ಹ ಕುಟುಂಬದ ಮಹಿಳಾ ಮುಖ್ಯಸ್ಥರಿಗೆ ತಿಂಗಳಿಗೆ ₹2,000 ಆರ್ಥಿಕ ನೆರವು ನೀಡಲಾಗುತ್ತದೆ. ಇದರ ಅರ್ಹತೆ ಮತ್ತು ಅರ್ಜಿ ಸಲ್ಲಿಸುವ ವಿಧಾನವನ್ನು ತಿಳಿಸಬೇಕೇ?",
            "women_ask_head_of_family": "ಅದನ್ನು ಪರಿಶೀಲಿಸಲು ನಿಮ್ಮ ಕುಟುಂಬದ ಪಡಿತರ ಚೀಟಿ ಮತ್ತು ಆದಾಯ ತೆರಿಗೆ ಸಂಬಂಧಿತ ಕೆಲವು ವಿವರಗಳು ಬೇಕಾಗಬಹುದು. ಮೊದಲು, ನಿಮ್ಮ ಕುಟುಂಬದ ಪಡಿತರ ಚೀಟಿಯಲ್ಲಿ ನೀವು ಕುಟುಂಬದ ಮುಖ್ಯಸ್ಥೆಯಾಗಿ ನಮೂದಾಗಿದ್ದೀರಾ?",
            "women_ask_taxpayer": "ಧನ್ಯವಾದಗಳು. ನೀವು ಅಥವಾ ನಿಮ್ಮ ಪತಿ ಆದಾಯ ತೆರಿಗೆ (Income Tax) ಅಥವಾ GST ಪಾವತಿದಾರರೇ?",
            "health_intro": "ಖಂಡಿತ! ಸರ್ಕಾರವು ಸಮಗ್ರ ಆರೋಗ್ಯ ರಕ್ಷಣೆ ಮತ್ತು ಚಿಕಿತ್ಸಾ ಯೋಜನೆಗಳನ್ನು ಒದಗಿಸುತ್ತದೆ. ನೀವು ಆಯುಷ್ಮಾನ್ ಭಾರತ್ (PM-JAY) ನಂತಹ ನಗದುರಹಿತ ಆಸ್ಪತ್ರೆ ಚಿಕಿತ್ಸೆ ಅಥವಾ ಆರೋಗ್ಯ ವಿಮೆಯ ಬಗ್ಗೆ ತಿಳಿಯಲು ಬಯಸುವಿರಾ?",
            "followup_state": "ನೀವು ಅಥವಾ ನಿಮ್ಮ ಕುಟುಂಬ ಯಾವ ರಾಜ್ಯದಲ್ಲಿ ವಾಸಿಸುತ್ತಿದ್ದೀರಿ? (ಉದಾ: ಕರ್ನಾಟಕ, ತಮಿಳುನಾಡು)",
            "followup_land": "ನಿಮ್ಮ ಅಥವಾ ನಿಮ್ಮ ತಂದೆಯ ಹೆಸರಿನಲ್ಲಿ ಸಾಗುವಳಿ ಜಮೀನು ಇದೆಯೇ, ಮತ್ತು ಸುಮಾರು ಎಷ್ಟು ಎಕರೆ?",
            "followup_course": "ನೀವು ಯಾವ ಕೋರ್ಸ್ ಅಥವಾ ತರಗತಿಯಲ್ಲಿ ಓದುತ್ತಿದ್ದೀರಿ? ಕಾಲೇಜು ಪ್ರವೇಶ ಪಡೆದಿದ್ದೀರಾ?",
            "farmer_ask_state": "ಖಂಡಿತ! ನೀವು ಅಥವಾ ನಿಮ್ಮ ಕುಟುಂಬ ಯಾವ ರಾಜ್ಯದಲ್ಲಿ ವಾಸಿಸುತ್ತಿದ್ದೀರಿ? (ಉದಾ: ಕರ್ನಾಟಕ, ತಮಿಳುನಾಡು)",
            "farmer_ask_land": "ನಿಮ್ಮ ಅಥವಾ ನಿಮ್ಮ ತಂದೆಯ ಹೆಸರಿನಲ್ಲಿ ಸಾಗುವಳಿ ಜಮೀನು ಇದೆಯೇ, ಮತ್ತು ಸುಮಾರು ಎಷ್ಟು ಎಕರೆ?",
            "student_ask_course": "ನೀವು ಈಗ ಏನು ಓದುತ್ತಿದ್ದೀರಿ—ಶಾಲೆ (ಯಾವ ತರಗತಿ), ಪಿಯು/12ನೇ ತರಗತಿ, ಐಟಿಐ/ಡಿಪ್ಲೊಮಾ ಅಥವಾ ಕಾಲೇಜು ಪದವಿ? ನಿಮ್ಮ ತರಗತಿ ಅಥವಾ ಕೋರ್ಸ್ ಹೇಳಿ.",
            "followup_income": "ನಿಮ್ಮ ಕುಟುಂಬದ ಅಂದಾಜು ವಾರ್ಷಿಕ ಆದಾಯ ಎಷ್ಟು (₹ ಗಳಲ್ಲಿ)?",
            "followup_category": "ನೀವು ಸಾಮಾನ್ಯ, ಒಬಿಸಿ, ಎಸ್ಸಿ, ಎಸ್ಟಿ ಅಥವಾ ಇಡಬ್ಲ್ಯೂಎಸ್ ವರ್ಗಕ್ಕೆ ಸೇರಿದವರೇ?",
            "eligibility_ask_age": "ನಿಮ್ಮ ವಯಸ್ಸು ಎಷ್ಟು?",
            "eligibility_ask_state": "ನೀವು ಯಾವ ರಾಜ್ಯದಲ್ಲಿ ವಾಸಿಸುತ್ತೀರಿ?",
            "eligibility_ask_income": "ನಿಮ್ಮ ಕುಟುಂಬದ ಅಂದಾಜು ವಾರ್ಷಿಕ ಆದಾಯ ಎಷ್ಟು?",
            "eligibility_income_clarification": "ಆ ಮೊತ್ತವು ನಿಮ್ಮ ಕುಟುಂಬದ ವಾರ್ಷಿಕ ಆದಾಯವೇ ಅಥವಾ ಯೋಜನೆಯ ಪ್ರಯೋಜನದ ಮೊತ್ತವೇ ಎಂಬುದು ಸ್ಪಷ್ಟವಾಗಿಲ್ಲ. ದಯವಿಟ್ಟು ನಿಮ್ಮ ಕುಟುಂಬದ ಅಂದಾಜು ವಾರ್ಷಿಕ ಆದಾಯವನ್ನು ಮಾತ್ರ ತಿಳಿಸಿ.",
            "eligibility_ask_education": "ನೀವು ಯಾವ ತರಗತಿ ಅಥವಾ ಕೋರ್ಸ್ ಓದುತ್ತಿದ್ದೀರಿ?",
            "eligibility_ask_category": "ನಿಮಗೆ ಅನ್ವಯಿಸುವ ಸಾಮಾಜಿಕ ವರ್ಗ ಯಾವುದು? ಹಂಚಿಕೊಳ್ಳಲು ಇಷ್ಟವಿದ್ದರೆ ತಿಳಿಸಿ.",
            "eligibility_ask_gender": "ಹಂಚಿಕೊಳ್ಳಲು ಇಷ್ಟವಿದ್ದರೆ, ನಿಮ್ಮ ಲಿಂಗ ಯಾವುದು?",
            "eligibility_ask_occupation": "ನಿಮ್ಮ ವೃತ್ತಿ ಯಾವುದು?",
            "eligibility_ask_land_ownership": "ನಿಮ್ಮ ಹೆಸರಿನಲ್ಲಿ ಕೃಷಿ ಭೂಮಿ ಇದೆಯೇ?",
            "eligibility_ask_land_area": "ನಿಮ್ಮ ಕೃಷಿ ಭೂಮಿ ಸುಮಾರು ಎಷ್ಟು ಹೆಕ್ಟೇರ್ ಇದೆ?",
            "eligibility_ask_crop": "ಈ ಯೋಜನೆಯಡಿ ನಿಮ್ಮ ಬೆಳೆ ಅಧಿಸೂಚಿತವಾಗಿದೆಯೇ?",
            "eligibility_ask_taxpayer": "ನೀವು ಆದಾಯ ತೆರಿಗೆ ಪಾವತಿಸುತ್ತೀರಾ?",
            "eligibility_ask_family_head": "ಪಡಿತರ ಚೀಟಿಯಲ್ಲಿ ನೀವು ಕುಟುಂಬದ ಮುಖ್ಯಸ್ಥೆಯಾಗಿ ನಮೂದಾಗಿದ್ದೀರಾ?",
            "eligibility_unknown": "ಲಭ್ಯವಿರುವ ಪರಿಶೀಲಿತ ನಿಯಮಗಳು ಮತ್ತು ಮಾಹಿತಿಯಿಂದ ನಿಮ್ಮ ಅರ್ಹತೆಯನ್ನು ನಿರ್ಧರಿಸಲು ಸಾಧ್ಯವಿಲ್ಲ.",
            "eligibility_matched": "ನೀವು ಹಂಚಿಕೊಂಡ ವಿವರಗಳು {scheme} ಯೋಜನೆಯ ಲಭ್ಯವಿರುವ ನಿಯಮಗಳಿಗೆ ಹೊಂದಿಕೆಯಾಗುತ್ತವೆ. ಅಂತಿಮ ನಿರ್ಧಾರವನ್ನು ಸರ್ಕಾರಿ ಪ್ರಾಧಿಕಾರವೇ ತೆಗೆದುಕೊಳ್ಳುತ್ತದೆ.",
            "eligibility_not_matched": "ನೀವು ಹಂಚಿಕೊಂಡ ವಿವರಗಳು {scheme} ಯೋಜನೆಯ ಒಂದು ಅಥವಾ ಹೆಚ್ಚಿನ ನಿಯಮಗಳಿಗೆ ಹೊಂದಿಕೆಯಾಗುವುದಿಲ್ಲ. ಅಂತಿಮ ನಿರ್ಧಾರವನ್ನು ಸರ್ಕಾರಿ ಪ್ರಾಧಿಕಾರವೇ ತೆಗೆದುಕೊಳ್ಳುತ್ತದೆ.",
            "eligibility_future_age": "ಯೋಜನೆಯ ಪರಿಶೀಲಿತ ವಯಸ್ಸಿನ ನಿಯಮದ ಪ್ರಕಾರ, ನೀವು {age} ವರ್ಷ ವಯಸ್ಸಾದಾಗ ಆ ವಯಸ್ಸಿನ ಮಾನದಂಡವನ್ನು ಪೂರೈಸಬಹುದು. ಇತರ ಅರ್ಹತಾ ನಿಯಮಗಳೂ ಅನ್ವಯಿಸುತ್ತವೆ.",
            "abstain_unverified": (
                "ಈ ನಿರ್ದಿಷ್ಟ ಪ್ರಶ್ನೆಗೆ ಅಧಿಕೃತವಾಗಿ ಪರಿಶೀಲಿಸಿದ ಸರ್ಕಾರಿ ಮಾಹಿತಿ ಸದ್ಯಕ್ಕೆ ಲಭ್ಯವಿಲ್ಲ. "
                "ದಯವಿಟ್ಟು ಅಧಿಕೃತ ಸರ್ಕಾರಿ ಪೋರ್ಟಲ್ ಅಥವಾ ನಿಮ್ಮ ಹತ್ತಿರದ ಗ್ರಾಮ ಒನ್ / ಸೇವಾ ಸಿಂಧು / CSC ಕೇಂದ್ರವನ್ನು ಸಂಪರ್ಕಿಸಿ."
            ),
            "general_chat_unavailable": (
                "ಸಾಮಾನ್ಯ ಚಾಟ್ ಮಾದರಿ ಸದ್ಯಕ್ಕೆ ಲಭ್ಯವಿಲ್ಲ. "
                "ಆದರೆ SevaAI ಯ ಪರಿಶೀಲಿಸಿದ ದಾಖಲೆಗಳ ಆಧಾರದ ಮೇಲೆ ಸರ್ಕಾರಿ ಯೋಜನೆಗಳು ಮತ್ತು ಸಾರ್ವಜನಿಕ ಸೇವೆಗಳ ಬಗ್ಗೆ ಸಹಾಯ ಮಾಡಬಹುದು."
            ),
            "status_guidance": (
                "ನಿಮ್ಮ ಅರ್ಜಿಯ ಸ್ಥಿತಿಯನ್ನು ಪರಿಶೀಲಿಸಲು:\n\n"
                "1. **ಪಿಎಂ-ಕಿಸಾನ್**: https://pmkisan.gov.in/ ಗೆ ಭೇಟಿ ನೀಡಿ 'Know Your Status' ಕ್ಲಿಕ್ ಮಾಡಿ.\n"
                "2. **ಗೃಹಲಕ್ಷ್ಮಿ ಯೋಜನೆ**: https://sevasindhugs.karnataka.gov.in/ ಅಥವಾ ಡಿಬಿಟಿ ಕರ್ನಾಟಕ ಆಪ್ ಪರಿಶೀಲಿಸಿ.\n"
                "3. **ಆಯುಷ್ಮಾನ್ ಕಾರ್ಡ್**: https://beneficiary.nha.gov.in/ ನಲ್ಲಿ ಆಧಾರ್ ಮೂಲಕ ಪರಿಶೀಲಿಸಿ.\n"
                "4. **ವಿದ್ಯಾರ್ಥಿವೇತನ (SSP/NSP)**: https://scholarships.gov.in/ ಅಥವಾ https://ssp.postmatric.karnataka.gov.in/ ನಲ್ಲಿ ಲಾಗಿನ್ ಆಗಿ ನೋಡಿ."
            )
        },

        "hi": {
            "greeting": (
                "नमस्ते! 😊 SevaAI में आपका स्वागत है। आज मैं आपकी क्या सहायता कर सकता हूँ?\n\n"
                "मैं सरकारी योजनाओं की खोज करने, आपकी पात्रता जांचने, आवश्यक दस्तावेजों की सूची जानने "
                "और सार्वजनिक सेवाओं को प्राप्त करने में आपकी मदद कर सकता हूँ।"
            ),
            "farewell": (
                "अलविदा! SevaAI का उपयोग करने के लिए धन्यवाद। आपके आवेदनों और सेवाओं के लिए शुभकामनाएं। "
                "जब भी जरूरत हो, बेझिझक दोबारा पूछें!"
            ),
            "gratitude": (
                "आपका बहुत स्वागत है! 😊 मुझे आपकी सहायता करके खुशी हुई।"
            ),
            "capabilities": (
                "मैं **SevaAI** हूँ, सरकारी नागरिक सेवाओं के लिए आपका सहायक! मैं आपके लिए यह कर सकता हूँ:\n\n"
                "• **सरकारी योजनाएं खोजें**: किसान सहायता, शिक्षा ऋण, छात्रवृत्ति, स्वास्थ्य और महिला कल्याण योजनाएं।\n"
                "• **पात्रता जांचें**: जानें कि क्या आप या आपका परिवार किसी योजना के लिए पात्र हैं।\n"
                "• **आवश्यक दस्तावेज**: आवेदन के लिए जरूरी कागजातों और प्रमाण पत्रों की पूरी सूची।\n"
                "• **आवेदन प्रक्रिया**: ऑनलाइन और ऑफलाइन आवेदन करने के आसान चरण।\n"
                "• **नजदीकी सेवा केंद्र**: नजदीकी सीएससी (CSC) और सरकारी सेवा केंद्रों का पता लगाएं।\n\n"
                "आप किस बारे में जानना चाहते हैं?"
            ),
            "general_help": (
                "बिल्कुल! बताइए कि आपको किस प्रकार की मदद चाहिए। क्या आप किसी सरकारी योजना, "
                "वित्तीय सहायता, छात्रवृत्ति या सार्वजनिक सेवा के बारे में जानकारी चाहते हैं?"
            ),
            "reset": (
                "आपकी बातचीत को रीसेट कर दिया गया है। आज आप किस सरकारी योजना के बारे में जानकारी चाहते हैं?"
            ),
            "unclear": (
                "मुझे आपकी बात पूरी तरह समझ नहीं आई। कृपया कुछ और विवरण दें। "
                "जैसे कि आपका व्यवसाय क्या है (किसान, छात्र) या आप किस योजना के बारे में जानना चाहते हैं?"
            ),
            "student_intro": "बहुत बढ़िया! क्या आप छात्रवृत्ति (Scholarship), शिक्षा ऋण (Education Loan), या अपनी पढ़ाई के लिए वित्तीय सहायता तलाश रहे हैं?",
            "profile_update_ack": "बताने के लिए धन्यवाद। मैं इस जानकारी का उपयोग केवल इसी बातचीत में आपकी मदद के लिए करूँगा। आपको किस बारे में सहायता चाहिए?",
            "student_ask_state": "आप किस राज्य में पढ़ाई कर रहे हैं? मैं वहाँ उपलब्ध सत्यापित शिक्षा-संबंधी सहायता खोजूँगा।",
            "checking_state_schemes": "{state} के छात्रों के लिए उपलब्ध सत्यापित सरकारी जानकारी की जाँच कर रहा हूँ।",
            "farmer_intro": "ज़रूर, मैं मदद करूँगा। आपको खेती के लिए आय सहायता, फसल बीमा, या किसी खास योजना की पात्रता जाँचने में मदद चाहिए?",
            "women_intro": "अवश्य! कर्नाटक में महिलाओं के लिए कई सरकारी योजनाएं उपलब्ध हैं, जैसे गृहलक्ष्मी योजना। क्या आप इसके बारे में जानना चाहती हैं?",
            "women_ask_state": "मैं महिलाओं के लिए सत्यापित योजनाएँ खोज सकता हूँ। आप या जिनके बारे में पूछ रहे हैं, वे किस राज्य में रहते हैं?",
            "women_benefit_summary": "गृहलक्ष्मी योजना के तहत पात्र परिवार की महिला मुखिया को प्रति माह ₹2,000 की वित्तीय सहायता प्रदान की जाती है। क्या आप इसकी पात्रता और आवेदन प्रक्रिया जानना चाहती हैं?",
            "women_ask_head_of_family": "आपकी पात्रता की जांच करने के लिए राशन कार्ड और आयकर से संबंधित कुछ विवरणों की आवश्यकता होगी। पहले, क्या आप अपने राशन कार्ड में परिवार की मुखिया के रूप में नामित हैं?",
            "women_ask_taxpayer": "धन्यवाद। क्या आप या आपके पति आयकर दाता या जीएसटी रिटर्न दाखिल करने वाले हैं?",
            "health_intro": "अवश्य! सरकार व्यापक स्वास्थ्य सुरक्षा योजनाएं प्रदान करती है। क्या आप आयुष्मान भारत (PM-JAY) जैसी कैशलेस अस्पताल भर्ती और स्वास्थ्य सुरक्षा योजना के बारे में जानना चाहते हैं?",
            "followup_state": "आप या आपका परिवार किस राज्य में रहते हैं? (उदा. कर्नाटक, उत्तर प्रदेश, बिहार, मध्य प्रदेश)",
            "followup_land": "क्या आपके या आपके पिता के नाम पर कृषि योग्य भूमि है, और लगभग कितने एकड़?",
            "followup_course": "आप किस पाठ्यक्रम या कक्षा में पढ़ाई कर रहे हैं, और क्या आपका कॉलेज में दाखिला हो चुका है?",
            "farmer_ask_state": "ज़रूर! आप या आपका परिवार किस राज्य में रहते हैं?",
            "farmer_ask_land": "क्या आपके या आपके पिता के नाम पर कृषि योग्य भूमि है, और लगभग कितने एकड़?",
            "student_ask_course": "आप अभी क्या पढ़ रहे हैं—स्कूल (कौन-सी कक्षा), पीयू/12वीं, आईटीआई/डिप्लोमा या कॉलेज की डिग्री? अपनी कक्षा या कोर्स बताइए।",
            "followup_income": "आपके परिवार की अनुमानित वार्षिक आय (₹ में) कितनी है?",
            "followup_category": "क्या आप सामान्य, ओबीसी, एससी, एसटी या ईडब्ल्यूएस वर्ग से संबंधित हैं?",
            "eligibility_ask_age": "आपकी उम्र कितनी है?",
            "eligibility_ask_state": "आप किस राज्य में रहते हैं?",
            "eligibility_ask_income": "आपके परिवार की लगभग वार्षिक आय कितनी है?",
            "eligibility_income_clarification": "यह स्पष्ट नहीं है कि बताई गई राशि आपके परिवार की वार्षिक आय है या योजना का लाभ। कृपया केवल अपने परिवार की अनुमानित वार्षिक आय बताएं।",
            "eligibility_ask_education": "आप किस कक्षा या पाठ्यक्रम में पढ़ रहे हैं?",
            "eligibility_ask_category": "यदि आप साझा करना चाहें, तो आपकी सामाजिक श्रेणी क्या है?",
            "eligibility_ask_gender": "यदि आप साझा करना चाहें, तो आपका लिंग क्या है?",
            "eligibility_ask_occupation": "आपका पेशा क्या है?",
            "eligibility_ask_land_ownership": "क्या आपके पास कृषि भूमि है?",
            "eligibility_ask_land_area": "आपके पास लगभग कितने हेक्टेयर कृषि भूमि है?",
            "eligibility_ask_crop": "क्या आपकी फसल इस योजना के तहत अधिसूचित है?",
            "eligibility_ask_taxpayer": "क्या आप आयकर देते हैं?",
            "eligibility_ask_family_head": "क्या राशन कार्ड में आपको परिवार के मुखिया के रूप में दर्ज किया गया है?",
            "eligibility_unknown": "उपलब्ध सत्यापित नियमों और जानकारी से आपकी पात्रता तय नहीं हो सकती।",
            "eligibility_matched": "आपके बताए विवरण {scheme} के उपलब्ध संरचित नियमों से मेल खाते हैं। अंतिम निर्णय सरकारी प्राधिकरण का होगा।",
            "eligibility_not_matched": "आपके बताए विवरण {scheme} के एक या अधिक संरचित नियमों से मेल नहीं खाते। अंतिम निर्णय सरकारी प्राधिकरण का होगा।",
            "eligibility_future_age": "योजना के सत्यापित आयु नियम के अनुसार, {age} वर्ष के होने पर आप यह आयु शर्त पूरी कर सकते हैं। अन्य पात्रता नियम भी लागू होंगे।",
            "abstain_unverified": (
                "इस विशिष्ट अनुरोध के लिए आधिकारिक सत्यापित सरकारी जानकारी वर्तमान में उपलब्ध नहीं है। "
                "कृपया आधिकारिक सरकारी पोर्टल या निकटतम जन सेवा केंद्र (CSC) से संपर्क करें।"
            ),
            "general_chat_unavailable": (
                "सामान्य बातचीत का मॉडल अभी उपलब्ध नहीं है। "
                "SevaAI के सत्यापित रिकॉर्ड से सरकारी योजनाओं और नागरिक सेवाओं के बारे में सहायता उपलब्ध है।"
            ),
            "status_guidance": (
                "अपने आवेदन की स्थिति (Status) जांचने के लिए:\n\n"
                "1. **पीएम-किसान**: https://pmkisan.gov.in/ पर जाएं और 'Know Your Status' पर क्लिक करें।\n"
                "2. **आयुष्मान भारत (PM-JAY)**: https://beneficiary.nha.gov.in/ पर मोबाइल/आधार से जांचें।\n"
                "3. **राष्ट्रीय छात्रवृत्ति (NSP)**: https://scholarships.gov.in/ पर लॉगिन करके जांचें।"
            )
        },

        "ta": {
            "greeting": (
                "வணக்கம்! 😊 SevaAI-க்கு வரவேற்கிறோம். இன்று நான் உங்களுக்கு எவ்வாறு உதவ முடியும்?\n\n"
                "அரசு நலத்திட்டங்களை கண்டறியவும், தகுதியை சரிபார்க்கவும், தேவையான ஆவணங்களை அறியவும், "
                "பொது சேவைகளை அணுகவும் நான் உதவ முடியும்."
            ),
            "farewell": (
                "போய் வருகிறேன்! SevaAI-ஐப் பயன்படுத்தியதற்கு நன்றி. உங்கள் விண்ணப்பங்களுக்கு வாழ்த்துகள். "
                "உதவி தேவைப்படும் போதெல்லாம் மீண்டும் வருக!"
            ),
            "gratitude": (
                "மிக்க மகிழ்ச்சி! 😊 உங்களுக்கு உதவ முடிந்ததில் மகிழ்ச்சி. வேறு ஏதேனும் திட்டம் பற்றி அறிய விரும்புகிறீர்களா?"
            ),
            "capabilities": (
                "நான் **SevaAI**, உங்கள் அரசு சேவை வழிகாட்டி! நான் உங்களுக்கு செய்யக்கூடிய உதவிகள்:\n\n"
                "• **அரசு திட்டங்களை அறிதல்**: விவசாயிகள் உதவி, கல்வி கடன், கல்வி உதவித்தொகை, சுகாதாரம் மற்றும் பெண்கள் நலத்திட்டங்கள்.\n"
                "• **தகுதி சரிபார்ப்பு**: நீங்கள் திட்டங்களுக்கு தகுதியானவரா என்பதை உறுதி செய்தல்.\n"
                "• **தேவையான ஆவணங்கள்**: விண்ணப்பிக்க தேவையான சான்றிதழ்களின் பட்டியல்.\n"
                "• **விண்ணப்பிக்கும் முறை**: ஆன்லைன் மற்றும் ஆஃப்லைன் விண்ணப்ப வழிமுறைகள்.\n"
                "• **அருகிலுள்ள சேவை மையங்கள்**: அருகிலுள்ள இ-சேவை மையங்கள் மற்றும் அலுவலகங்கள்.\n\n"
                "எதை பற்றி தெரிந்து கொள்ள விரும்புகிறீர்கள்?"
            ),
            "general_help": (
                "நிச்சயமாக! உங்களுக்கு என்ன உதவி தேவை என்று கூறுங்கள். நீங்கள் அரசு திட்டம், "
                "நிதி உதவி, கல்வி உதவித்தொகை அல்லது பொது சேவை பற்றி தேடுகிறீர்களா?"
            ),
            "reset": (
                "உங்கள் உரையாடல் புதுப்பிக்கப்பட்டது. இன்று நீங்கள் என்ன திட்டம் பற்றி அறிய விரும்புகிறீர்கள்?"
            ),
            "unclear": (
                "உங்கள் கேள்வி தெளிவாக இல்லை. தயவுசெய்து கூடுதல் விவரங்களை பகிரவும். "
                "உதாரணமாக: நீங்கள் விவசாயியா, மாணவரா அல்லது எந்த திட்டம் வேண்டும் என்று கூறவும்."
            ),
            "student_intro": "மிக்க மகிழ்ச்சி! நீங்கள் கல்வி உதவித்தொகை (Scholarship), கல்விக்கடன் அல்லது உங்கள் படிப்புக்கான நிதி உதவியைத் தேடுகிறீர்களா?",
            "profile_update_ack": "பகிர்ந்ததற்கு நன்றி. இந்த உரையாடலில் உங்களுக்கு வழிகாட்ட இந்தத் தகவலை மட்டும் பயன்படுத்துவேன். உங்களுக்கு என்ன உதவி வேண்டும்?",
            "student_ask_state": "நீங்கள் எந்த மாநிலத்தில் படிக்கிறீர்கள்? அங்கு கிடைக்கும் சரிபார்க்கப்பட்ட கல்வி உதவிகளைத் தேடுகிறேன்.",
            "checking_state_schemes": "{state} மாணவர்களுக்கு கிடைக்கக்கூடிய சரிபார்க்கப்பட்ட அரசுத் தகவல்களைச் சரிபார்க்கிறேன்.",
            "farmer_intro": "நிச்சயமாக உதவுகிறேன். விவசாய வருமான உதவி, பயிர் காப்பீடு, அல்லது ஒரு குறிப்பிட்ட திட்டத்தின் தகுதியைச் சரிபார்க்க வேண்டுமா?",
            "women_intro": "நிச்சயமாக! கர்நாடகாவில் பெண்களுக்கு கிடைக்கும் திட்டங்கள் உள்ளன, உதாரணமாக கிருஹலக்ஷ்மி திட்டம். இதைப் பற்றி தெரிந்து கொள்ள விரும்புகிறீர்களா?",
            "women_ask_state": "பெண்களுக்கான சரிபார்க்கப்பட்ட திட்டங்களைத் தேட உதவுகிறேன். நீங்கள் அல்லது நீங்கள் கேட்கும் நபர் எந்த மாநிலத்தில் வசிக்கிறார்?",
            "women_benefit_summary": "கிருஹலக்ஷ்மி திட்டத்தின் கீழ் தகுதியுள்ள குடும்பத் தலைவிகளுக்கு மாதம் ₹2,000 நிதியுதவி வழங்கப்படுகிறது. இதன் தகுதி மற்றும் விண்ணப்பிக்கும் முறையைத் தெரிவிக்கவா?",
            "women_ask_head_of_family": "உங்கள் தகுதியைச் சரிபார்க்க ரேஷன் கார்டு மற்றும் வருமான வரி தொடர்பான சில விவரங்கள் தேவைப்படலாம். முதலில், உங்கள் குடும்ப ரேஷன் கார்டில் நீங்கள் குடும்பத் தலைவியாக உள்ளீர்களா?",
            "women_ask_taxpayer": "நன்றி. நீங்களோ அல்லது உங்கள் கணவரோ வருமான வரி அல்லது ஜிஎஸ்டி செலுத்துபவரா?",
            "health_intro": "நிச்சயமாக! அரசு விரிவான மருத்துவக் காப்பீடு மற்றும் நலத்திட்டங்களை வழங்குகிறது. நீங்கள் ஆயுஷ்மான் பாரத் (PM-JAY) போன்ற பணமில்லா மருத்துவ சிகிச்சை திட்டத்தைப் பற்றி அறிய விரும்புகிறீர்களா?",
            "followup_state": "நீங்கள் அல்லது உங்கள் குடும்பம் எந்த மாநிலத்தில் வசிக்கிறீர்கள்? (உதா: தமிழ்நாடு, கர்நாடகா)",
            "followup_land": "உங்கள் அல்லது உங்கள் தந்தையின் பெயரில் விவசாய நிலம் உள்ளதா, தோராயமாக எத்தனை ஏக்கர்?",
            "followup_course": "நீங்கள் என்ன படிப்பு படிக்கிறீர்கள்? கல்லூரியில் இடம் கிடைத்துவிட்டதா?",
            "farmer_ask_state": "நிச்சயமாக! நீங்கள் அல்லது உங்கள் குடும்பம் எந்த மாநிலத்தில் வசிக்கிறீர்கள்?",
            "farmer_ask_land": "உங்கள் அல்லது உங்கள் தந்தையின் பெயரில் விவசாய நிலம் உள்ளதா, தோராயமாக எத்தனை ஏக்கர்?",
            "student_ask_course": "நீங்கள் இப்போது என்ன படிக்கிறீர்கள்—பள்ளி (எந்த வகுப்பு), PU/12ஆம் வகுப்பு, ITI/டிப்ளமோ அல்லது கல்லூரிப் பட்டப்படிப்பா? உங்கள் வகுப்பு அல்லது பாடநெறியைச் சொல்லுங்கள்.",
            "followup_income": "உங்கள் குடும்பத்தின் ஆண்டு வருமானம் (₹-ல்) தோராயமாக எவ்வளவு?",
            "followup_category": "நீங்கள் பொது, பிசி, எம்பிசி, எஸ்சி அல்லது எஸ்டி பிரிவைச் சேர்ந்தவரா?",
            "eligibility_ask_age": "உங்கள் வயது என்ன?",
            "eligibility_ask_state": "நீங்கள் எந்த மாநிலத்தில் வசிக்கிறீர்கள்?",
            "eligibility_ask_income": "உங்கள் குடும்பத்தின் தோராயமான ஆண்டு வருமானம் என்ன?",
            "eligibility_income_clarification": "நீங்கள் கூறிய தொகை உங்கள் குடும்பத்தின் ஆண்டு வருமானமா அல்லது திட்டப் பயன் தொகையா என்பது தெளிவாக இல்லை. உங்கள் குடும்பத்தின் தோராயமான ஆண்டு வருமானத்தை மட்டும் பகிரவும்.",
            "eligibility_ask_education": "நீங்கள் எந்த வகுப்பு அல்லது படிப்பில் உள்ளீர்கள்?",
            "eligibility_ask_category": "பகிர விரும்பினால், உங்கள் சமூகப் பிரிவு என்ன?",
            "eligibility_ask_gender": "பகிர விரும்பினால், உங்கள் பாலினம் என்ன?",
            "eligibility_ask_occupation": "உங்கள் தொழில் என்ன?",
            "eligibility_ask_land_ownership": "உங்களுக்குச் சொந்தமான விவசாய நிலம் உள்ளதா?",
            "eligibility_ask_land_area": "உங்களிடம் சுமார் எத்தனை ஹெக்டேர் விவசாய நிலம் உள்ளது?",
            "eligibility_ask_crop": "இந்தத் திட்டத்தின் கீழ் உங்கள் பயிர் அறிவிக்கப்பட்டுள்ளதா?",
            "eligibility_ask_taxpayer": "நீங்கள் வருமான வரி செலுத்துகிறீர்களா?",
            "eligibility_ask_family_head": "ரேஷன் அட்டையில் குடும்பத் தலைவராக நீங்கள் பதிவு செய்யப்பட்டுள்ளீர்களா?",
            "eligibility_unknown": "கிடைக்கும் சரிபார்க்கப்பட்ட விதிகள் மற்றும் தகவல்களைக் கொண்டு உங்கள் தகுதியை முடிவு செய்ய முடியவில்லை.",
            "eligibility_matched": "நீங்கள் பகிர்ந்த விவரங்கள் {scheme} திட்டத்தின் கிடைக்கும் விதிகளுடன் பொருந்துகின்றன. இறுதி முடிவை அரசு அதிகாரமே எடுக்கும்.",
            "eligibility_not_matched": "நீங்கள் பகிர்ந்த விவரங்கள் {scheme} திட்டத்தின் ஒன்று அல்லது அதற்கு மேற்பட்ட விதிகளுடன் பொருந்தவில்லை. இறுதி முடிவை அரசு அதிகாரமே எடுக்கும்.",
            "eligibility_future_age": "திட்டத்தின் சரிபார்க்கப்பட்ட வயது விதிப்படி, {age} வயதை அடையும்போது அந்த வயது நிபந்தனையை நீங்கள் பூர்த்தி செய்யலாம். மற்ற தகுதி விதிகளும் பொருந்தும்.",
            "abstain_unverified": (
                "இந்த கேள்விக்கு சரிபார்க்கப்பட்ட அரசு தகவல் தற்போது கிடைக்கவில்லை. "
                "தயவுசெய்து அதிகாரப்பூர்வ அரசு இணையதளம் அல்லது அருகிலுள்ள இ-சேவை மையத்தை தொடர்பு கொள்ளவும்."
            ),
            "general_chat_unavailable": (
                "பொதுவான உரையாடல் மாதிரி தற்போது கிடைக்கவில்லை. "
                "SevaAI-யின் சரிபார்க்கப்பட்ட பதிவுகளிலிருந்து அரசு திட்டங்கள் மற்றும் குடிமக்கள் சேவைகள் குறித்து உதவ முடியும்."
            ),
            "status_guidance": (
                "உங்கள் விண்ணப்ப நிலையை அறிய:\n\n"
                "1. **பிஎம்-கிசான்**: https://pmkisan.gov.in/ சென்று 'Know Your Status' பார்க்கவும்.\n"
                "2. **ஆயுஷ்மான் அட்டை**: https://beneficiary.nha.gov.in/ தளத்தில் சரிபார்க்கவும்.\n"
                "3. **கல்வி உதவித்தொகை**: https://scholarships.gov.in/ தளத்தில் சரிபார்க்கவும்."
            )
        }
    }

    @classmethod
    def get_template(cls, key: str, language: str = "en") -> str:
        lang = language if language in cls.RESPONSES else "en"
        lang_dict = cls.RESPONSES.get(lang, cls.RESPONSES["en"])
        return lang_dict.get(key, cls.RESPONSES["en"].get(key, ""))

    @classmethod
    def get_followup_suggestions(cls, intent: str, language: str = "en") -> List[str]:
        """Provides smart, contextual quick-reply suggestions for the citizen."""
        suggestions = {
            "en": {
                "greeting": ["Find schemes for farmers", "Help me find a scholarship", "Check my eligibility", "Which documents do I need?"],
                "student_intro": ["Scholarship", "Higher education loan", "Check my eligibility"],
                "student_ask_course": ["School / PU", "ITI / Diploma", "College degree"],
                "farmer_intro": ["Financial assistance (PM-KISAN)", "Crop insurance (PMFBY)", "Check my eligibility"],
                "women_intro": ["Gruha Lakshmi Scheme", "Required documents", "How to apply in Seva Sindhu"],
                "health_intro": ["Ayushman Bharat (PM-JAY)", "Check hospital coverage", "How to get Ayushman Card"],
                "scheme_farmer": ["What are the eligibility criteria?", "Which documents are required?", "How do I apply online?", "Find nearby service centre"],
                "scheme_education": ["Am I eligible for interest subsidy?", "What documents do I need?", "How to apply on Vidya Lakshmi?"],
                "scheme_women": ["Who is eligible for Gruha Lakshmi?", "What documents are required?", "How to apply in Seva Sindhu?"],
                "scheme_health": ["What is covered under PM-JAY?", "Which documents are needed?", "How to apply for Ayushman Card?"],
                "scheme_general": ["Check my eligibility", "Required documents", "How to apply", "Find nearby service centre"],
                "eligibility": ["Check another scheme", "Which documents do I need?", "Where can I apply?"]
            },
            "kn": {
                "greeting": ["ರೈತರ ಯೋಜನೆಗಳು", "ವಿದ್ಯಾರ್ಥಿವೇತನ ಮತ್ತು ಸಾಲ", "ಅರ್ಹತೆ ಪರಿಶೀಲಿಸಿ", "ಬೇಕಾಗುವ ದಾಖಲೆಗಳು"],
                "student_intro": ["ವಿದ್ಯಾರ್ಥಿವೇತನ (Scholarship)", "ಉನ್ನತ ಶಿಕ್ಷಣ ಸಾಲ", "ಅರ್ಹತೆ ಪರಿಶೀಲಿಸಿ"],
                "student_ask_course": ["ಶಾಲೆ / ಪಿಯು", "ಐಟಿಐ / ಡಿಪ್ಲೊಮಾ", "ಕಾಲೇಜು ಪದವಿ"],
                "farmer_intro": ["ನೇರ ಆರ್ಥಿಕ ನೆರವು (ಪಿಎಂ-ಕಿಸಾನ್)", "ಬೆಳೆ ವಿಮೆ (PMFBY)", "ಅರ್ಹತೆ ಪರಿಶೀಲಿಸಿ"],
                "women_intro": ["ಗೃಹಲಕ್ಷ್ಮಿ ಯೋಜನೆ", "ಬೇಕಾಗುವ ದಾಖಲೆಗಳು", "ಸೇವಾ ಸಿಂಧುವಿನಲ್ಲಿ ಅರ್ಜಿ ಹೇಗೆ?"],
                "health_intro": ["ಆಯುಷ್ಮಾನ್ ಭಾರತ್ (PM-JAY)", "ಆಸ್ಪತ್ರೆ ಚಿಕಿತ್ಸಾ ರಕ್ಷಣೆ", "ಆಯುಷ್ಮಾನ್ ಕಾರ್ಡ್ ಪಡೆಯುವುದು ಹೇಗೆ?"],
                "scheme_farmer": ["ಅರ್ಹತೆಯ ಮಾನದಂಡಗಳೇನು?", "ಯಾವ ದಾಖಲೆಗಳು ಬೇಕು?", "ಆನ್‌ಲೈನ್‌ನಲ್ಲಿ ಅರ್ಜಿ ಹೇಗೆ?", "ಹತ್ತಿರದ ಸೇವಾ ಕೇಂದ್ರ"],
                "scheme_education": ["ಬಡ್ಡಿ ಸಬ್ಸಿಡಿಗೆ ಯಾರು ಅರ್ಹರು?", "ಯಾವ ದಾಖಲೆಗಳು ಬೇಕು?", "ಅರ್ಜಿ ಸಲ್ಲಿಸುವುದು ಹೇಗೆ?"],
                "scheme_women": ["ಗೃಹಲಕ್ಷ್ಮಿ ಯೋಜನೆಗೆ ಯಾರು ಅರ್ಹರು?", "ಯಾವ ದಾಖಲೆಗಳು ಬೇಕು?", "ಸೇವಾ ಸಿಂಧುವಿನಲ್ಲಿ ಅರ್ಜಿ ಹೇಗೆ?"],
                "scheme_health": ["ಯಾವ ಚಿಕಿತ್ಸೆಗಳು ಲಭ್ಯವಿದೆ?", "ಯಾವ ದಾಖಲೆಗಳು ಬೇಕು?", "ಕಾರ್ಡ್ ಪಡೆಯುವುದು ಹೇಗೆ?"],
                "scheme_general": ["ಅರ್ಹತೆ ಪರಿಶೀಲಿಸಿ", "ಅಗತ್ಯ ದಾಖಲೆಗಳು", "ಅರ್ಜಿ ಸಲ್ಲಿಸುವ ವಿಧಾನ", "ಹತ್ತಿರದ ಸೇವಾ ಕೇಂದ್ರ"],
                "eligibility": ["ಇನ್ನೊಂದು ಯೋಜನೆ ನೋಡಿ", "ಅಗತ್ಯ ದಾಖಲೆಗಳು", "ಎಲ್ಲಿ ಅರ್ಜಿ ಸಲ್ಲಿಸಬೇಕು?"]
            },
            "hi": {
                "greeting": ["किसानों के लिए योजनाएं", "छात्रवृत्ति और शिक्षा ऋण", "मेरी पात्रता जांचें", "जरूरी दस्तावेज"],
                "student_intro": ["छात्रवृत्ति (Scholarship)", "शिक्षा ऋण (Education Loan)", "पात्रता जांचें"],
                "student_ask_course": ["स्कूल / पीयू", "आईटीआई / डिप्लोमा", "कॉलेज की डिग्री"],
                "farmer_intro": ["वित्तीय सहायता (पीएम-किसान)", "फसल बीमा (PMFBY)", "पात्रता जांचें"],
                "women_intro": ["गृहलक्ष्मी योजना", "आवश्यक दस्तावेज", "आवेदन कैसे करें?"],
                "health_intro": ["आयुष्मान भारत (PM-JAY)", "अस्पताल कवरेज", "आयुष्मान कार्ड कैसे बनवाएं?"],
                "scheme_farmer": ["पात्रता के क्या नियम हैं?", "कौन से दस्तावेज चाहिए?", "आवेदन कैसे करें?", "नजदीकी सेवा केंद्र"],
                "scheme_education": ["ब्याज सब्सिडी के नियम क्या हैं?", "कौन से दस्तावेज चाहिए?", "आवेदन कैसे करें?"],
                "scheme_women": ["गृहलक्ष्मी योजना के लिए कौन पात्र है?", "आवश्यक दस्तावेज", "आवेदन कैसे करें?"],
                "scheme_health": ["क्या सुविधाएं उपलब्ध हैं?", "आवश्यक दस्तावेज", "आवेदन कैसे करें?"],
                "scheme_general": ["पात्रता जांचें", "आवश्यक दस्तावेज", "आवेदन कैसे करें", "नजदीकी सेवा केंद्र"],
                "eligibility": ["दूसरी योजना जांचें", "आवश्यक दस्तावेज", "आवेदन कहाँ करें?"]
            },
            "ta": {
                "greeting": ["விவசாயிகள் திட்டங்கள்", "கல்வி உதவித்தொகை & கடன்", "தகுதி சரிபார்க்க", "தேவையான ஆவணங்கள்"],
                "student_intro": ["கல்வி உதவித்தொகை", "கல்விக்கடன்", "தகுதி சரிபார்க்க"],
                "student_ask_course": ["பள்ளி / PU", "ITI / டிப்ளமோ", "கல்லூரிப் பட்டப்படிப்பு"],
                "farmer_intro": ["நிதி உதவி (பிஎம்-கிசான்)", "பயிர் காப்பீடு (PMFBY)", "தகுதி சரிபார்க்க"],
                "women_intro": ["கிருஹலக்ஷ்மி திட்டம்", "தேவையான ஆவணங்கள்", "விண்ணப்பிக்கும் முறை"],
                "health_intro": ["ஆயுஷ்மான் பாரத் (PM-JAY)", "மருத்துவமனை சிகிச்சை", "அட்டை பெறுவது எப்படி?"],
                "scheme_farmer": ["தகுதி வரம்புகள் என்ன?", "என்ன ஆவணங்கள் தேவை?", "விண்ணப்பிப்பது எப்படி?", "அருகிலுள்ள இ-சேவை மையம்"],
                "scheme_education": ["வட்டி மானியத்திற்கு யார் தகுதியானவர்?", "என்ன ஆவணங்கள் தேவை?", "விண்ணப்பிப்பது எப்படி?"],
                "scheme_women": ["கிருஹலக்ஷ்மிக்கு யார் தகுதியானவர்?", "என்ன ஆவணங்கள் தேவை?", "எங்கு விண்ணப்பிப்பது?"],
                "scheme_health": ["என்ன நன்மைகள் உண்டு?", "தேவையான ஆவணங்கள்", "எங்கு விண்ணப்பிப்பது?"],
                "scheme_general": ["தகுதி சரிபார்க்க", "தேவையான ஆவணங்கள்", "விண்ணப்பிக்கும் முறை", "அருகிலுள்ள சேவை மையம்"],
                "eligibility": ["மற்றொரு திட்டம்", "தேவையான ஆவணங்கள்", "எங்கு விண்ணப்பிக்கலாம்?"]
            }
        }
        lang_code = language if language in suggestions else "en"
        return suggestions[lang_code].get(intent, suggestions[lang_code].get("greeting", []))

conversational_templates = ConversationalTemplates()
