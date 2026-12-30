कार्तिकेय युनिकोड फन्ट (Kartikeya Unicode v1.0)
================================================

नेपाली देवनागरी र अङ्ग्रेजी अक्षर तथा दुवै अंक (०–९ र 0–9) सहित तयार पारिएको
बोल्ड डिस्प्ले युनिकोड फन्ट (OpenType TrueType + WOFF2)।

मुख्य विशेषताहरू:
- शुद्ध नेपाली देवनागरी रूपहरू (झ, ५, ८, ९) पूर्वनिर्धारित रूपमा सक्रिय
- वैकल्पिक हिन्दी शैलीको 'झ' OpenType सुविधा ss01 मार्फत उपलब्ध
- मौलिक बोल्ड शैलीका देवनागरी अंकहरू (० १ २ ३ ४ ५ ६ ७ ८ ९)
- वजन र उचाइ मिल्दो बोल्ड अङ्ग्रेजी अक्षर (A–Z, a–z), अंक (0–9) र चिह्नहरू (₹, ©, ®, ™ आदि)
- पूर्ण संयुक्ताक्षर समर्थन: क्ष, त्र, ज्ञ, श्र, राष्ट्र, अन्तर्राष्ट्रिय, काठमाडौँ, गर्छौँ, गर्‍यो,
  र्‍याली, श्रीमद्भगवद्गीता, स्वतन्त्रता, स्वास्थ्य, अङ्क, गङ्गा, सङ्घ, ब्रह्मा, हृदय, रुपैयाँ, रूख, सुरु, गुरु, ॐ आदि
- पूर्ण OpenType dev2 तथा deva सेपिङ (HarfBuzz, DirectWrite, CoreText, LibreOffice, MS Word, Chrome, Firefox)

फाइलहरू:
- Kartikeya-Regular.ttf           : Desktop / PDF / Word / Photoshop का लागि
- webfonts/Kartikeya-Regular.woff2: वेबसाइटका लागि
- webfonts/kartikeya.css          : CSS @font-face नियम
- kartikeya_specimen.png          : नमुना तस्बिर

इन्स्टल गर्ने तरिका:
--------------------
1. Windows:
   Kartikeya-Regular.ttf मा Right-click गरी "Install" (वा "Install for all users") थिच्नुहोस्।
   MS Word, PowerPoint, Photoshop, LibreOffice आदिमा "Kartikeya" नामले प्रयोग गर्नुहोस्।

2. macOS:
   Kartikeya-Regular.ttf मा Double-click गरी Font Book बाट "Install Font" थिच्नुहोस्।

3. Linux:
   mkdir -p ~/.local/share/fonts/kartikeya
   cp Kartikeya-Regular.ttf ~/.local/share/fonts/kartikeya/
   fc-cache -fv

4. Website / CSS:
   webfonts/ फोल्डरका फाइलहरू आफ्नो साइटमा राखी:
     <link rel="stylesheet" href="./webfonts/kartikeya.css" />
     body { font-family: 'Kartikeya', sans-serif; }

नोट / Attribution:
------------------
- Devanagari outlines converted from user-provided source outlines.
- Matched English/Latin outlines derived from Montserrat-Bold
  (Copyright 2011 The Montserrat Project Authors, SIL Open Font License 1.1).
