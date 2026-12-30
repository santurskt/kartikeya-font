# कार्तिकेय — Kartikeya Unicode Font (v1.0)

**कार्तिकेय (Kartikeya)** नेपाली देवनागरी युनिकोड र अङ्ग्रेजी अक्षर तथा दुवै अंक (**०–९** र **0–9**) सहित तयार पारिएको **बोल्ड डिस्प्ले युनिकोड फन्ट** हो।

**Kartikeya** is a bold Nepali Devanagari Unicode display typeface with pure Nepali default forms (`झ`, `५`, `८`, `९`), authentic Devanagari digits (`०–९`), optically matched English/Latin letters and digits (`A–Z`, `a–z`, `0–9`, `₹`, punctuation), and full OpenType `dev2` + `deva` shaping.

![Kartikeya Unicode Font Specimen](docs/kartikeya_specimen.png)

---

## विशेषताहरू / Highlights

- **स्वचालित शुद्ध नेपाली रूप (Pure Nepali Defaults):** कुनै अतिरिक्त भाषा सेटिङ बिना नै शुद्ध नेपाली **`झ`**, **`५`**, **`८`**, **`९`** पूर्वनिर्धारित रूपमा सक्रिय छन्। वैकल्पिक हिन्दी शैलीको **`झ`** OpenType सुविधा **`ss01`** मार्फत उपलब्ध छ।
- **मौलिक देवनागरी र अङ्ग्रेजी अंक (`०–९` र `0–9`):** मौलिक बोल्ड देवनागरी अंक **`० १ २ ३ ४ ५ ६ ७ ८ ९`** सँग वजन र उचाइ मिल्ने `Montserrat-Bold` आधारित अङ्ग्रेजी अंक **`0 1 2 3 4 5 6 7 8 9`**, `A–Z`, `a–z`, र चिह्नहरू (`₹`, `©`, `®`, `™`, `—`, `…`)।
- **पूर्ण OpenType सेपिङ (`dev2` + `deva`):** `nukt`, `akhn`, `rphf`, `rkrf`, `blwf`, `half`, `cjct`, `pres` (७ चौडाइको `ि` — जस्तै **`वैकल्पिक`**, **`स्वस्ति`**, **`शान्ति`**), `abvs` (३-मात्रा संयोजन — **`गर्छौँ`**, **`काठमाडौँ`**, **`कीं`**, **`श्रीं`**), `blws` (`रु`, `रू`, `हृ`, `दृ`), र `abvm`/`blwm` एङ्करसहित।
- **सही नेपाली आधा `र` (Eyelash `र्‍`) र संयुक्ताक्षर:** **`र्‍याल`**, **`गर्‍यो`**, **`र्‍याली`**, **`भर्‍याङ`**, **`राष्ट्र`**, **`अन्तर्राष्ट्रिय`**, **`श्रीमद्भगवद्गीता`**, **`स्वतन्त्रता`**, **`स्वास्थ्य`**, **`रुपैयाँ`**, **`सुरु`**, **`गुरु`**, **`विद्या`**, **`युद्ध`**, **`अङ्क`**, **`सङ्घ`**, **`ब्रह्मा`**, **`हृदय`**, **`ॐ`** लगायत सबै प्रमुख संयुक्ताक्षरहरू स्पष्ट र सफा देखिन्छन्।

---

## समावेश फाइलहरू / Files

| Type | File | Description |
| :--- | :--- | :--- |
| **Desktop (`.ttf`)** | `fonts/ttf/Kartikeya-Regular.ttf` | MS Word, LibreOffice, Photoshop, PDF का लागि |
| **Webfont (`.woff2`)** | `fonts/webfonts/Kartikeya-Regular.woff2` | वेबसाइटका लागि छिटो लोड हुने वेबफन्ट |
| **Web CSS** | `fonts/webfonts/kartikeya.css` | `@font-face` नियम (`font-family: 'Kartikeya'`) |
| **Release ZIP** | `releases/Kartikeya-Unicode.zip` | TTF + WOFF2 + CSS + नमुना तस्बिर + `README.txt` |

---

## डाउनलोड र इन्स्टल / Download & Installation

**[⬇️ Kartikeya-Unicode.zip (TTF + WOFF2 + CSS + Specimen + README) डाउनलोड गर्नुहोस्](https://github.com/santurskt/kartikeya-font/raw/main/releases/Kartikeya-Unicode.zip)**  
*(वा `fonts/ttf/Kartikeya-Regular.ttf` सिधै डाउनलोड गर्न सक्नुहुन्छ।)*

### Windows
1. ZIP अनजिप गरी `Kartikeya-Regular.ttf` मा Right-click → **Install** (वा **Install for all users**) थिच्नुहोस्।
2. MS Word, PowerPoint, Photoshop, LibreOffice आदिमा **Kartikeya** नामले प्रयोग गर्नुहोस्।

### macOS
1. `Kartikeya-Regular.ttf` मा Double-click गरी **Font Book** बाट **Install Font** क्लिक गर्नुहोस्।

### Linux
```bash
mkdir -p ~/.local/share/fonts/kartikeya
cp fonts/ttf/Kartikeya-Regular.ttf ~/.local/share/fonts/kartikeya/
fc-cache -fv
```

### Website / CSS (`@font-face`)
```html
<link rel="stylesheet" href="./fonts/webfonts/kartikeya.css" />
<style>
  body {
    font-family: 'Kartikeya', sans-serif;
    font-weight: 400;
  }
</style>
```

---

## Attribution / स्रोत नोट

- Devanagari outlines converted from user-provided legacy source outlines (excluded from this repository via `.gitignore`).
- Matched English/Latin outlines (`A–Z`, `a–z`, `0–9`, punctuation) derived from **Montserrat-Bold** (Copyright 2011 The Montserrat Project Authors, licensed under the SIL Open Font License, Version 1.1).
