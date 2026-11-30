/**
 * Browser Speech Recognition (STT) wrapper for supported Indian languages.
 */

export const isSpeechRecognitionSupported = () => {
  return Boolean(window.SpeechRecognition || window.webkitSpeechRecognition);
};

export const isSpeechSynthesisSupported = () => {
  return typeof window !== 'undefined' && 'speechSynthesis' in window;
};

export const getSpeechRecognition = () => {
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRecognition) {
    return null;
  }
  return new SpeechRecognition();
};

export const getLangLocale = (langCode) => {
  switch (langCode) {
    case 'kn':
      return 'kn-IN';
    case 'hi':
      return 'hi-IN';
    case 'ta':
      return 'ta-IN';
    case 'te':
      return 'te-IN';
    case 'ml':
      return 'ml-IN';
    case 'mr':
      return 'mr-IN';
    case 'pa':
      return 'pa-IN';
    default:
      return 'en-IN';
  }
};
