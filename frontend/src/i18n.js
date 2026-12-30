import i18n from "i18next";
import { initReactI18next } from "react-i18next";

i18n.use(initReactI18next).init({
  resources: {
    en: {
      translation: {
        nav: {
          dashboard: "Dashboard",
          funding: "Funding Analytics",
          colleges: "College Insights",
          assistant: "AI Assistant",
          reports: "Reports",
          about: "About",
        },
        tagline: "Explore • Analyse • Understand",
        heroLead: "Discover Insights into",
        heroFocus: "Karnataka's College Funding",
        heroSubtitle: "Explore, Analyse and Understand KSCST Student Project Funding.",
      },
    },
    kn: {
      translation: {
        nav: {
          dashboard: "ಡ್ಯಾಶ್‌ಬೋರ್ಡ್",
          funding: "ಅನುದಾನ ವಿಶ್ಲೇಷಣೆ",
          colleges: "ಕಾಲೇಜು ಮಾಹಿತಿ",
          assistant: "AI ಸಹಾಯಕ",
          reports: "ವರದಿಗಳು",
          about: "ನಮ್ಮ ಬಗ್ಗೆ",
        },
        tagline: "ಅನ್ವೇಷಿಸಿ • ವಿಶ್ಲೇಷಿಸಿ • ಅರ್ಥಮಾಡಿಕೊಳ್ಳಿ",
        heroLead: "ಒಳನೋಟಗಳನ್ನು ಅನ್ವೇಷಿಸಿ",
        heroFocus: "ಕರ್ನಾಟಕದ ಕಾಲೇಜು ಅನುದಾನ",
        heroSubtitle: "KSCST ವಿದ್ಯಾರ್ಥಿ ಯೋಜನಾ ಅನುದಾನವನ್ನು ಅನ್ವೇಷಿಸಿ ಮತ್ತು ಅರ್ಥಮಾಡಿಕೊಳ್ಳಿ.",
      },
    },
    hi: {
      translation: {
        nav: {
          dashboard: "डैशबोर्ड",
          funding: "फंडिंग विश्लेषण",
          colleges: "कॉलेज जानकारी",
          assistant: "AI सहायक",
          reports: "रिपोर्ट",
          about: "परिचय",
        },
        tagline: "खोजें • विश्लेषण करें • समझें",
        heroLead: "जानकारी खोजें",
        heroFocus: "कर्नाटक के कॉलेज फंडिंग",
        heroSubtitle: "KSCST छात्र परियोजना फंडिंग को जानें और समझें।",
      },
    },
  },
  lng: "en",
  fallbackLng: "en",
  interpolation: { escapeValue: false },
});

export default i18n;
