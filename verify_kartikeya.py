#!/usr/bin/env python3
"""
Verify Kartikeya-Regular.ttf with HarfBuzz (hb-shape) and render visual QA proof PNG
using hb-view (Cairo + HarfBuzz shaping).
"""

import os
import subprocess
import tempfile
from PIL import Image, ImageDraw, ImageFont

FONT_PATH = "/home/antigravity/kartikeya-font/fonts/ttf/Kartikeya-Regular.ttf"
OUT_QA = "/home/antigravity/kartikeya-font/debug/qa_proof.png"

TEST_CASES = [
    ("अ आ इ ई उ ऊ ऋ ए ऐ ओ औ अं अः", ["a", "aa", "i", "ii", "u", "uu", "rVocalic", "e", "ai", "o", "au"]),
    ("क ख ग घ ङ च छ ज झ ञ", ["ka", "jha", "nga", "nya"]),
    ("ट ठ ड ढ ण त थ द ध न", ["tta", "nna", "dha", "na"]),
    ("प फ ब भ म य र ल व श ष स ह", ["pa", "pha", "ssa", "sa", "ha"]),
    ("क्ष त्र ज्ञ श्र", ["kssa", "tra", "jnya", "shra"]),
    ("० १ २ ३ ४ ५ ६ ७ ८ ९", ["zero.deva", "one.deva", "five.deva", "eight.deva", "nine.deva"]),
    ("0 1 2 3 4 5 6 7 8 9", ["lat.zero", "lat.one", "lat.five", "lat.eight", "lat.nine"]),
    ("कि की कु कू कृ के कै को कौ कं कः", ["matraI", "matraIi", "matraU", "matraUu", "matraR", "matraE", "matraAi", "matraO", "matraAu"]),
    ("रि कि चि ति नि पि मि लि षि क्षि श्रि त्रिम", ["matraI."]),
    ("राष्ट्र", ["sstra"]),
    ("राष्ट्रिय", ["sstra", "matraI."]),
    ("अन्तर्राष्ट्रिय", ["sstra", "reph"]),
    ("काठमाडौँ", ["matraAu_chandrabindu"]),
    ("गर्छौँ", ["matraAu_reph_chandra"]),
    ("हौँ छौँ आउँछौँ", ["matraAu_chandrabindu"]),
    ("आर्थिक", ["reph"]),
    ("धार्मिक", ["reph"]),
    ("वार्षिक", ["reph"]),
    ("निर्माण", ["reph"]),
    ("कार्तिकेय", ["ka", "matraAa", "matraI.", "ta", "reph", "ka", "matraE", "ya"]),
    ("श्रीमद्भगवद्गीता", ["shra", "matraIi"]),
    ("स्वतन्त्रता स्वास्थ्य", ["sa_half", "tra"]),
    ("प्रविधि", ["pa_rakar", "matraI."]),
    ("दृष्टि सृष्टि पुष्टि", ["dri", "ssta", "matraI."]),
    ("भक्ति शक्ति मुक्त व्यक्ति", ["kta", "matraI."]),
    ("सम्पत्ति प्राप्त गुप्त", ["ma_half", "tta_ta", "pa_rakar", "pta"]),
    ("द्वारा युद्ध विद्या उद्योग", ["dva", "d_dha", "dya"]),
    ("द्या द्य विद्या विद्यालय उद्यान वन्द्या उद्योग पद्य गद्य विद्युत् द्योतक द्यि", ["dya", "matraAa", "matraI.0", "matraI.1", "matraU", "matraO"]),
    ("अङ्क गङ्गा सङ्घ शङ्ख", ["ngka", "ngga", "nggha", "ngkha"]),
    ("ब्रह्मा ब्राह्मण हृदय", ["ba_rakar", "hma", "hri"]),
    ("रुपैयाँ सुरु गुरु रु. ५००/- रूख", ["ru", "ruu"]),
    ("र्‍याल गर्‍यो र्‍याली भर्‍याङ मर्‍यो पर्‍यो", ["ra_eyelash"]),
    ("वैकल्पिक स्वस्ति शान्ति", ["matraI.4"]),
    ("कीं र्कैं श्रीं दीँ गर्छों र्को कोँ", ["matraIi_anusvara", "matraIi_chandrabindu", "matraO_reph", "matraO_chandrabindu"]),
    ("पुँजी हुँदै आँखा पाँच गाँस", ["chandrabindu"]),
    ("ट्ट ट्ठ ड्ड ड्ढ ठ्ठ ट्र ट्रक ड्राफ्ट छ्र", ["tt_tta", "tt_ttha", "dd_dda", "dd_ddha", "tth_ttha", "tta_rakar", "dda_rakar", "cha_rakar"]),
    ("ॐ कार्तिकेयाय नमः। स्वस्ति॥", ["om", "danda", "dblDanda"]),
    ("किं सृष्टि न्त्रि स्त्र स्ति स्मि न्ति", ["matraI."]),
    ("क्र ख्र ग्र घ्र च्र ज्र झ्र प्र फ्र ब्र भ्र म्र य्र ल्र व्र स्र ह्र", ["ka_rakar", "pa_rakar", "sa_rakar", "ha_rakar"]),
    ("पक्का पद्धति उद्गम सद्भाव अद्भुत पद्म", ["kka", "d_dha", "dga", "dbha", "dma"]),
    ("कार्तिकेय युनिकोड २०८३ / Kartikeya Unicode 2026", ["lat.K", "lat.i", "lat.two", "two.deva", "reph"]),
    ("ABCDEFGHIJKLMNOPQRSTUVWXYZ", ["lat.A", "lat.Z"]),
    ("abcdefghijklmnopqrstuvwxyz", ["lat.a", "lat.i", "lat.j", "lat.z"]),
    ("। ॥ ! ? @ # $ % ^ & * ( ) - + = ₹ © ® ™", ["danda", "dblDanda", "lat.uni20B9"]),
]


def run_hb_shape_names(text, extra_args=None):
    cmd = ["hb-shape", FONT_PATH, "--no-positions", "--no-clusters"]
    if extra_args:
        cmd.extend(extra_args)
    cmd.append(text)
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return res.stdout.strip()


def render_line_hb(text, font_size=54, margin=24, fg="#111111", bg="#FFFFFF", features=None):
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
        tmp_path = tmp.name
    try:
        cmd = [
            "hb-view", FONT_PATH,
            f"--font-size={font_size}",
            f"--margin={margin}",
            f"--foreground={fg}",
            f"--background={bg}",
            "-O", "png",
            "-o", tmp_path,
        ]
        if features:
            cmd.append(f"--features={features}")
        cmd.append(text)
        subprocess.run(cmd, check=True, capture_output=True)
        return Image.open(tmp_path).convert("RGB")
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


def verify_shaping():
    print("=== HARFBUZZ SHAPING VERIFICATION (dev2) ===")
    notdef_errors = []
    warn_misses = []
    for text, expects in TEST_CASES:
        out = run_hb_shape_names(text)
        tokens = [t.strip() for t in out.strip("[]").split("|")]
        if any(t == ".notdef" or t.startswith("gid0") for t in tokens):
            notdef_errors.append((text, out))
        for exp in expects:
            if exp not in out:
                warn_misses.append((text, exp, out))
        if any(k in text for k in ["कार्तिकेय", "राष्ट्र", "काठमाडौँ", "गर्छौँ", "आर्थिक", "गर्‍यो", "रुपैयाँ", "स्वास्थ्य", "अङ्क", "ब्रह्मा", "दृष्टि", "द्वारा", "०"]):
            print(f"  {text:42s} -> {out}")

    print("\n=== HARFBUZZ DEVA (legacy) CHECK ===")
    for word in ["कार्तिकेय", "राष्ट्र", "काठमाडौँ", "गर्छौँ", "आर्थिक", "प्रविधि", "दृष्टि", "गर्‍यो", "अङ्क", "ब्रह्मा", "रुपैयाँ", "स्वास्थ्य"]:
        out = run_hb_shape_names(word, ["--script=deva"])
        print(f"  [deva] {word:16s} -> {out}")
        if ".notdef" in out:
            notdef_errors.append((f"[deva] {word}", out))

    print("\n=== CHECK ss01 ALTERNATE झ ===")
    print("  default झ:", run_hb_shape_names("झ झा झि झु झ्"))
    print("  ss01    झ:", run_hb_shape_names("झ झा झि झु झ्", ["--features=ss01"]))

    print(f"\n.notdef count: {len(notdef_errors)}")
    for t, o in notdef_errors:
        print(f"  ERROR .notdef in {t!r}: {o}")

    print(f"expectation notes: {len(warn_misses)}")
    for t, e, o in warn_misses:
        print(f"  NOTE missing '{e}' in {t!r} -> {o}")

    return len(notdef_errors) == 0 and len(warn_misses) == 0


def build_qa_sheet():
    print("\n=== RENDERING VISUAL QA PROOF PNG ===")
    sections = [
        ("1. Kartikeya Title, Eyelash Ra (gid 114), matraI Clusters & ru/sa_half", [
            ("कार्तिकेय युनिकोड २०८३  |  Kartikeya Unicode 2026", 54),
            ("र्‍याल  गर्‍यो  र्‍याली  भर्‍याङ  मर्‍यो  पर्‍यो", 64),
            ("वैकल्पिक  स्वस्ति  शान्ति  अन्तर्राष्ट्रिय", 54),
            ("द्या  विद्या  विद्यालय  उद्यान  उद्योग  पद्य  गद्य  विद्युत्  द्योतक  वन्द्या", 56),
            ("रुपैयाँ  रुपियाँ  सुरु  गुरु  रु. ५००/-  रूख  रुद्र  अरुण", 52),
            ("स्वतन्त्रता  स्वास्थ्य  सृष्टि  स्ती  स्त्र  स्पष्ट  अस्पताल  संस्कार", 50),
        ]),
        ("2. Vowels & Pure Nepali Consonants (default Nepali jha, 5, 8, 9)", [
            ("अ आ इ ई उ ऊ ऋ ॠ ए ऐ ओ औ अं अः", 50),
            ("क ख ग घ ङ  च छ ज झ ञ  ट ठ ड ढ ण", 50),
            ("त थ द ध न  प फ ब भ म  य र ल व", 50),
            ("श ष स ह  क्ष त्र ज्ञ श्र  ॐ । ॥ ऽ ॰", 50),
        ]),
        ("3. Barakhari, Matra-I & Stress Conjuncts", [
            ("कि की कु कू कृ के कै को कौ कं कः  |  झि झी झु झू झे झै झो झौ", 46),
            ("कीं र्कैं श्रीं दीँ गर्छों र्को कोँ काठमाडौँ गर्छौँ हौँ छौँ आउँछौँ पुँजी हुँदै", 48),
            ("राष्ट्र राष्ट्रिय अन्तर्राष्ट्रिय दृष्टि सृष्टि पुष्टि आर्थिक धार्मिक वार्षिक निर्माण", 46),
            ("श्रीमद्भगवद्गीता प्रविधि भक्ति शक्ति सम्पत्ति विद्या उद्योग युद्ध द्वारा अङ्क गङ्गा सङ्घ", 46),
            ("ब्रह्मा ब्राह्मण हृदय गर्‍यो र्‍याली ट्रक ड्राफ्ट क्र ख्र ग्र घ्र प्र फ्र ब्र भ्र म्र स्र ह्र", 46),
        ]),
        ("4. Devanagari Digits (0-9) vs English Digits (0-9) & Bilingual Balance", [
            ("० १ २ ३ ४ ५ ६ ७ ८ ९   |   ०१२३४५६७८९", 52),
            ("0 1 2 3 4 5 6 7 8 9   |   0123456789", 52),
            ("२०८३ / 2026   १२,३४,५६७.८९   12,34,567.89   रु. १,२५,५००/-  Rs. 1,25,500/-", 44),
            ("ABCDEFGHIJKLMNOPQRSTUVWXYZ  abcdefghijklmnopqrstuvwxyz  !@#$%&*()-+=₹©®™", 38),
        ]),
    ]

    hdr_font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 20)
    sub_font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 14)

    canvas_w = 1800
    rendered_items = []
    for sec_title, lines in sections:
        rendered_items.append(("header", sec_title, None))
        for txt, fsz in lines:
            rendered_items.append(("line", txt, render_line_hb(txt, font_size=fsz, margin=12)))

    rendered_items.append(("header", "5. Pure Nepali Jha (Default) vs Alternate Hindi Jha (ss01)", None))
    rendered_items.append(("line", "default", render_line_hb("Default Pure Nepali: झ झा झि झी झु झू झे झै झो झौ झन्झट झर्ना", font_size=46, margin=12)))
    rendered_items.append(("line", "ss01", render_line_hb("ss01 Alternate: झ झा झि झी झु झू झे झै झो झौ झन्झट झर्ना", font_size=46, margin=12, features="ss01")))

    total_h = 90 + sum(44 if k == "header" else im.size[1] + 8 for k, _, im in rendered_items) + 30
    canvas = Image.new("RGB", (canvas_w, total_h), (255, 255, 255))
    draw = ImageDraw.Draw(canvas)
    draw.rectangle([0, 0, canvas_w, 72], fill=(24, 32, 48))
    draw.text((32, 18), "Kartikeya Unicode - Shaping & Visual QA Proof", fill=(255, 255, 255), font=hdr_font)
    draw.text((32, 46), "Rendered natively via HarfBuzz 8.3.0 (hb-view) | UPM=2048 | Pure Nepali Defaults", fill=(195, 208, 226), font=sub_font)

    y = 84
    for kind, label, im in rendered_items:
        if kind == "header":
            draw.rectangle([24, y + 6, canvas_w - 24, y + 36], fill=(238, 242, 248))
            draw.text((36, y + 10), label, fill=(28, 45, 78), font=hdr_font)
            y += 44
        else:
            if im.size[0] > canvas_w - 48:
                scale = (canvas_w - 48) / im.size[0]
                im = im.resize((int(im.size[0] * scale), int(im.size[1] * scale)), Image.Resampling.LANCZOS)
            canvas.paste(im, (30, y))
            y += im.size[1] + 8

    canvas.save(OUT_QA)
    print(f"Saved {OUT_QA} ({canvas.size[0]}x{canvas.size[1]})")


if __name__ == "__main__":
    ok = verify_shaping()
    build_qa_sheet()
    if not ok:
        raise SystemExit(1)
