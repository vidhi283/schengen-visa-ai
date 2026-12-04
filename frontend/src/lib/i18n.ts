export type LangCode = 'en' | 'es' | 'fr' | 'hi';

export interface Translations {
  topics_label: string;
  topics: { label: string; q: string }[];
  header_title: string;
  header_subtitle: string;
  ai_active: string;
  welcome_heading: string;
  welcome_subtext: string;
  suggestions: string[];
  input_placeholder: string;
  disclaimer: string;
  feedback_thanks: string;
}

export const translations: Record<LangCode, Translations> = {
  en: {
    topics_label: 'TOPICS',
    topics: [
      { label: 'Required Documents',    q: 'What documents do I need for a Schengen visa?' },
      { label: '90/180 Day Rule',        q: 'How does the 90/180 day rule work?' },
      { label: 'Financial Requirements', q: 'What are the financial requirements for a Schengen visa?' },
      { label: 'Travel Insurance',       q: 'What travel insurance is required for a Schengen visa?' },
      { label: 'Which Embassy',          q: 'Which embassy should I apply to for a Schengen visa?' },
      { label: 'Visa Fees',              q: 'How much does a Schengen visa cost?' },
      { label: 'Processing Time',        q: 'How long does it take to process a Schengen visa?' }
    ],
    header_title: 'Schengen Visa Q&A',
    header_subtitle: 'Answers from official EU documentation',
    ai_active: 'AI Active',
    welcome_heading: 'Ask anything about Schengen visas',
    welcome_subtext: 'Questions are answered using official EU sources. Always verify with your local embassy.',
    suggestions: ['What documents do I need?', 'How much does it cost?', 'How long does processing take?'],
    input_placeholder: 'Ask a question about Schengen visas…',
    disclaimer: 'AI answers are for guidance only. Always verify with the official embassy.',
    feedback_thanks: 'Thanks for your feedback!'
  },

  es: {
    topics_label: 'TEMAS',
    topics: [
      { label: 'Documentos Requeridos',    q: '¿Qué documentos necesito para una visa Schengen?' },
      { label: 'Regla 90/180 Días',        q: '¿Cómo funciona la regla de 90/180 días?' },
      { label: 'Requisitos Financieros',   q: '¿Cuáles son los requisitos financieros para una visa Schengen?' },
      { label: 'Seguro de Viaje',          q: '¿Qué seguro de viaje se requiere para una visa Schengen?' },
      { label: 'Qué Embajada',             q: '¿A qué embajada debo solicitar una visa Schengen?' },
      { label: 'Tarifas de Visa',          q: '¿Cuánto cuesta una visa Schengen?' },
      { label: 'Tiempo de Procesamiento',  q: '¿Cuánto tiempo tarda en procesarse una visa Schengen?' }
    ],
    header_title: 'Preguntas sobre Visa Schengen',
    header_subtitle: 'Respuestas de documentación oficial de la UE',
    ai_active: 'IA Activa',
    welcome_heading: 'Pregunta cualquier cosa sobre visas Schengen',
    welcome_subtext: 'Las preguntas se responden con fuentes oficiales de la UE. Siempre verifica con tu embajada local.',
    suggestions: ['¿Qué documentos necesito?', '¿Cuánto cuesta?', '¿Cuánto tarda el proceso?'],
    input_placeholder: 'Haz una pregunta sobre visas Schengen…',
    disclaimer: 'Las respuestas de IA son solo orientativas. Verifica siempre con la embajada oficial.',
    feedback_thanks: '¡Gracias por tu opinión!'
  },

  fr: {
    topics_label: 'SUJETS',
    topics: [
      { label: 'Documents Requis',        q: 'Quels documents faut-il pour un visa Schengen ?' },
      { label: 'Règle 90/180 Jours',      q: 'Comment fonctionne la règle des 90/180 jours ?' },
      { label: 'Exigences Financières',   q: 'Quelles sont les exigences financières pour un visa Schengen ?' },
      { label: 'Assurance Voyage',        q: 'Quelle assurance voyage est requise pour un visa Schengen ?' },
      { label: 'Quelle Ambassade',        q: 'À quelle ambassade dois-je faire ma demande de visa Schengen ?' },
      { label: 'Frais de Visa',           q: 'Combien coûte un visa Schengen ?' },
      { label: 'Délai de Traitement',     q: 'Combien de temps prend le traitement d\'un visa Schengen ?' }
    ],
    header_title: 'Questions Visa Schengen',
    header_subtitle: 'Réponses tirées de la documentation officielle de l\'UE',
    ai_active: 'IA Active',
    welcome_heading: 'Posez toute question sur les visas Schengen',
    welcome_subtext: 'Les questions sont traitées à partir de sources officielles de l\'UE. Vérifiez toujours auprès de votre ambassade locale.',
    suggestions: ['Quels documents faut-il ?', 'Quel est le coût ?', 'Combien de temps dure le traitement ?'],
    input_placeholder: 'Posez une question sur les visas Schengen…',
    disclaimer: 'Les réponses de l\'IA sont indicatives. Vérifiez toujours auprès de l\'ambassade officielle.',
    feedback_thanks: 'Merci pour votre retour !'
  },

  hi: {
    topics_label: 'विषय',
    topics: [
      { label: 'आवश्यक दस्तावेज़',      q: 'शेंगेन वीज़ा के लिए कौन से दस्तावेज़ चाहिए?' },
      { label: '90/180 दिन का नियम',    q: '90/180 दिन का नियम कैसे काम करता है?' },
      { label: 'वित्तीय आवश्यकताएं',    q: 'शेंगेन वीज़ा के लिए वित्तीय आवश्यकताएं क्या हैं?' },
      { label: 'यात्रा बीमा',           q: 'शेंगेन वीज़ा के लिए कौन सा यात्रा बीमा चाहिए?' },
      { label: 'कौन सा दूतावास',        q: 'शेंगेन वीज़ा के लिए किस दूतावास में आवेदन करें?' },
      { label: 'वीज़ा शुल्क',           q: 'शेंगेन वीज़ा की फीस कितनी है?' },
      { label: 'प्रसंस्करण समय',        q: 'शेंगेन वीज़ा में कितना समय लगता है?' }
    ],
    header_title: 'शेंगेन वीज़ा प्रश्नोत्तर',
    header_subtitle: 'EU की आधिकारिक दस्तावेज़ीकरण से उत्तर',
    ai_active: 'AI सक्रिय',
    welcome_heading: 'शेंगेन वीज़ा के बारे में कुछ भी पूछें',
    welcome_subtext: 'प्रश्नों के उत्तर EU के आधिकारिक स्रोतों से दिए जाते हैं। हमेशा अपने स्थानीय दूतावास से सत्यापित करें।',
    suggestions: ['मुझे कौन से दस्तावेज़ चाहिए?', 'इसमें कितना खर्च होता है?', 'प्रसंस्करण में कितना समय लगता है?'],
    input_placeholder: 'शेंगेन वीज़ा के बारे में प्रश्न पूछें…',
    disclaimer: 'AI उत्तर केवल मार्गदर्शन के लिए हैं। आधिकारिक दूतावास से हमेशा सत्यापित करें।',
    feedback_thanks: 'आपकी प्रतिक्रिया के लिए धन्यवाद!'
  }
};
