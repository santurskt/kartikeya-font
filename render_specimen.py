#!/usr/bin/env python3
"""
Render a publication-ready specimen sheet for Kartikeya Unicode (कार्तिकेय युनिकोड)
using HarfBuzz (hb-view) for ALL Devanagari & English text (zero tofu anywhere!).
"""

import os
import shutil
import subprocess
import tempfile
from PIL import Image, ImageDraw

FONT_PATH = "/home/antigravity/kartikeya-font/fonts/ttf/Kartikeya-Regular.ttf"
OUT_SPECIMEN = "/home/antigravity/kartikeya-font/docs/kartikeya_specimen.png"
ARTIFACT_SPECIMEN = (
    "/home/antigravity/.gemini/jetski/brain/"
    "v1/default/jetski_remote_agents_3p_devbox/7e36c3a5-4a3e-4c05-895c-4efeec1be9a5/"
    "kartikeya_specimen.png"
)


def hb_img(text, size=48, fg="#161D29", bg="#FFFFFF", margin=10, features=None):
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
        p = tmp.name
    try:
        cmd = [
            "hb-view", FONT_PATH,
            f"--font-size={size}",
            f"--margin={margin}",
            f"--foreground={fg}",
            f"--background={bg}",
            "-O", "png",
            "-o", p,
        ]
        if features:
            cmd.append(f"--features={features}")
        cmd.append(text)
        subprocess.run(cmd, check=True, capture_output=True)
        return Image.open(p).convert("RGB")
    finally:
        if os.path.exists(p):
            os.remove(p)


def paste_fit(canvas, im, x, y, max_w=None, center=False):
    if max_w is not None and im.size[0] > max_w:
        sc = max_w / im.size[0]
        im = im.resize((int(im.size[0] * sc), int(im.size[1] * sc)), Image.Resampling.LANCZOS)
    if center and max_w is not None:
        x = x + (max_w - im.size[0]) // 2
    canvas.paste(im, (x, y))
    return y + im.size[1]


def main():
    W = 1920
    PAD = 56
    INNER_W = W - 2 * PAD

    NAVY = (20, 30, 52)
    GOLD = (214, 148, 36)
    CARD_BG = (247, 249, 252)
    CARD_BORDER = (218, 226, 238)
    MUTED = "#4A5A75"
    INK = "#141C2B"
    ACCENT = "#8B2D16"

    t_title = hb_img("ॐ श्री कार्तिकेय युनिकोड ॐ", size=88, fg="#FFFFFF", bg="#141E34", margin=10)
    t_sub = hb_img("Kartikeya Unicode  |  नेपाली देवनागरी र अङ्ग्रेजी फन्ट  |  Regular v1.0", size=34, fg="#E5C07B", bg="#141E34", margin=8)

    # Card 1: Digits Showcase
    c1_hdr = hb_img("१. देवनागरी र अङ्ग्रेजी अंक  |  Devanagari & English Digits", size=34, fg="#141E34", bg="#F7F9FC", margin=6)
    c1_deva = hb_img("०  १  २  ३  ४  ५  ६  ७  ८  ९", size=84, fg=ACCENT, bg="#FFFFFF", margin=14)
    c1_lat = hb_img("0  1  2  3  4  5  6  7  8  9", size=84, fg="#141E34", bg="#FFFFFF", margin=14)
    c1_deva_tight = hb_img("०१२३४५६७८९", size=54, fg=ACCENT, bg="#F7F9FC", margin=8)
    c1_lat_tight = hb_img("0123456789", size=54, fg="#141E34", bg="#F7F9FC", margin=8)
    c1_mix = hb_img("वि.सं. २०८३ / 2026 AD   |   १२,३४,५६७.८९  /  12,34,567.89   |   रु. १,२५,५००/-  |  Rs. 1,25,500/-", size=38, fg=INK, bg="#F7F9FC", margin=10)

    # Card 2: Vowels & Pure Nepali Consonants
    c2_hdr = hb_img("२. स्वर र व्यञ्जन वर्ण  |  Vowels & Pure Nepali Consonants (झ, ५, ८, ९)", size=34, fg="#141E34", bg="#F7F9FC", margin=6)
    c2_lines = [
        hb_img("अ  आ  इ  ई  उ  ऊ  ऋ  ॠ  ए  ऐ  ओ  औ  अं  अः", size=52, fg=INK, bg="#FFFFFF", margin=8),
        hb_img("क  ख  ग  घ  ङ    च  छ  ज  झ  ञ    ट  ठ  ड  ढ  ण", size=52, fg=INK, bg="#FFFFFF", margin=8),
        hb_img("त  थ  द  ध  न    प  फ  ब  भ  म    य  र  ल  व", size=52, fg=INK, bg="#FFFFFF", margin=8),
        hb_img("श  ष  स  ह    क्ष  त्र  ज्ञ  श्र    ॐ  ।  ॥  ऽ  ॰", size=52, fg=INK, bg="#FFFFFF", margin=8),
    ]

    # Card 3: Barakhari & Conjuncts
    c3_hdr = hb_img("३. बाह्रखरी र संयुक्ताक्षर  |  Barakhari, Matra & Nepali Conjuncts", size=34, fg="#141E34", bg="#F7F9FC", margin=6)
    c3_lines = [
        hb_img("कि की कु कू कृ के कै को कौ कं कः   |   झि झी झु झू झे झै झो झौ झं झः", size=46, fg=INK, bg="#FFFFFF", margin=8),
        hb_img("राष्ट्र  राष्ट्रिय  अन्तर्राष्ट्रिय  काठमाडौँ  गर्छौँ  हौँ  छौँ  आउँछौँ  पुँजी  हुँदै", size=48, fg=ACCENT, bg="#FFFFFF", margin=8),
        hb_img("आर्थिक  धार्मिक  वार्षिक  निर्माण  सूर्य  दृष्टि  सृष्टि  भक्ति  शक्ति  प्रविधि", size=46, fg=INK, bg="#FFFFFF", margin=8),
        hb_img("श्रीमद्भगवद्गीता  स्वतन्त्रता  स्वास्थ्य  सम्पत्ति  विद्या  विद्यालय  उद्योग  युद्ध  द्वारा  अङ्क  सङ्घ", size=46, fg=INK, bg="#FFFFFF", margin=8),
        hb_img("ब्रह्मा  ब्राह्मण  हृदय  रुपैयाँ  रूख  सुरु  गुरु  र्‍याल  गर्‍यो  र्‍याली  भर्‍याङ  ट्रक  ड्राफ्ट  कीं  श्रीं", size=44, fg=INK, bg="#FFFFFF", margin=8),
        hb_img("क्र  ख्र  ग्र  घ्र  च्र  ज्र  झ्र  प्र  फ्र  ब्र  भ्र  म्र  य्र  ल्र  व्र  स्र  ह्र  ट्ट  ट्ठ  ड्ड", size=44, fg=INK, bg="#FFFFFF", margin=8),
    ]

    # Card 4: Bilingual Display & English Alphabet
    c4_hdr = hb_img("४. नेपाली र अङ्ग्रेजी सह-प्रयोग  |  Bilingual Typography & Latin Set", size=34, fg="#141E34", bg="#F7F9FC", margin=6)
    c4_headline = hb_img("नेपालको संविधान २०८३ — Constitution of Nepal 2026", size=50, fg="#141E34", bg="#FFFFFF", margin=10)
    c4_para = hb_img("कार्तिकेय युनिकोड फन्टमा नेपाली देवनागरी र अङ्ग्रेजी दुवै अक्षर तथा अंक सन्तुलित रूपमा तयार पारिएका छन्।", size=36, fg=INK, bg="#FFFFFF", margin=8)
    c4_para2 = hb_img("Designed for posters, headlines, banners, invitations, certificates, and modern Nepali digital publishing.", size=32, fg=MUTED, bg="#FFFFFF", margin=8)
    c4_lat_up = hb_img("A B C D E F G H I J K L M N O P Q R S T U V W X Y Z", size=42, fg="#141E34", bg="#FFFFFF", margin=8)
    c4_lat_lo = hb_img("a b c d e f g h i j k l m n o p q r s t u v w x y z", size=42, fg="#141E34", bg="#FFFFFF", margin=8)
    c4_sym = hb_img("! @ # $ % ^ & * ( ) - _ + = [ ] { } : ; ' \" , . / ?  |  ₹  ©  ®  ™  —  …", size=36, fg=MUTED, bg="#FFFFFF", margin=8)

    # Card 5: Alternate ss01 line
    c5_hdr = hb_img("वैकल्पिक झ (ss01)  |  Default Pure Nepali vs Alternate Devanagari", size=28, fg="#4A5A75", bg="#F7F9FC", margin=6)
    c5_def = hb_img("Default (शुद्ध नेपाली झ):  झ  झा  झि  झी  झु  झू  झे  झै  झो  झौ  झन्झट  झर्ना", size=38, fg=INK, bg="#FFFFFF", margin=8)
    c5_alt = hb_img("ss01 (वैकल्पिक झ):  झ  झा  झि  झी  झु  झू  झे  झै  झो  झौ  झन्झट  झर्ना", size=38, fg=MUTED, bg="#FFFFFF", margin=8, features="ss01")

    footer_im = hb_img("Kartikeya Unicode v1.0  |  UPM 2048  |  OpenType dev2 + deva  |  TTF + WOFF2  |  २०८३ / 2026", size=24, fg="#CFD9E8", bg="#141E34", margin=8)

    banner_h = 240
    c1_h = c1_hdr.size[1] + 24 + max(c1_deva.size[1], c1_lat.size[1]) + 16 + c1_deva_tight.size[1] + 12 + c1_mix.size[1] + 54
    c2_h = c2_hdr.size[1] + 28 + sum(im.size[1] + 8 for im in c2_lines) + 28
    c3_h = c3_hdr.size[1] + 28 + sum(im.size[1] + 8 for im in c3_lines) + 28
    c4_h = c4_hdr.size[1] + 28 + c4_headline.size[1] + c4_para.size[1] + c4_para2.size[1] + c4_lat_up.size[1] + c4_lat_lo.size[1] + c4_sym.size[1] + 58
    c5_h = c5_hdr.size[1] + 24 + c5_def.size[1] + c5_alt.size[1] + 34
    footer_h = 72

    total_h = banner_h + 32 + c1_h + 26 + c2_h + 26 + c3_h + 26 + c4_h + 26 + c5_h + 36 + footer_h
    canvas = Image.new("RGB", (W, total_h), (255, 255, 255))
    draw = ImageDraw.Draw(canvas)

    draw.rectangle([0, 0, W, banner_h], fill=NAVY)
    draw.rectangle([0, banner_h - 10, W, banner_h], fill=GOLD)
    paste_fit(canvas, t_title, PAD, 32, max_w=INNER_W, center=True)
    paste_fit(canvas, t_sub, PAD, 152, max_w=INNER_W, center=True)

    y = banner_h + 32

    def draw_card(y_top, h):
        draw.rounded_rectangle([PAD, y_top, W - PAD, y_top + h], radius=16, fill=(255, 255, 255), outline=CARD_BORDER, width=2)
        draw.rounded_rectangle([PAD, y_top, W - PAD, y_top + 60], radius=16, fill=CARD_BG, outline=CARD_BORDER, width=2)
        draw.rectangle([PAD + 2, y_top + 42, W - PAD - 2, y_top + 60], fill=CARD_BG)
        draw.line([(PAD, y_top + 60), (W - PAD, y_top + 60)], fill=CARD_BORDER, width=2)

    draw_card(y, c1_h)
    paste_fit(canvas, c1_hdr, PAD + 26, y + 6, max_w=INNER_W - 52)
    cy = y + 76
    half_w = (INNER_W - 72) // 2
    draw.rounded_rectangle([PAD + 24, cy, PAD + 24 + half_w, cy + c1_deva.size[1] + 12], radius=12, fill=(255, 252, 248), outline=(232, 212, 196), width=2)
    draw.rounded_rectangle([PAD + 48 + half_w, cy, W - PAD - 24, cy + c1_lat.size[1] + 12], radius=12, fill=(248, 250, 253), outline=CARD_BORDER, width=2)
    paste_fit(canvas, c1_deva, PAD + 30, cy + 6, max_w=half_w - 12, center=True)
    paste_fit(canvas, c1_lat, PAD + 54 + half_w, cy + 6, max_w=half_w - 12, center=True)
    cy += max(c1_deva.size[1], c1_lat.size[1]) + 28
    draw.rounded_rectangle([PAD + 24, cy, W - PAD - 24, cy + c1_deva_tight.size[1] + 16], radius=10, fill=CARD_BG, outline=CARD_BORDER, width=1)
    paste_fit(canvas, c1_deva_tight, PAD + 30, cy + 8, max_w=half_w - 12, center=True)
    paste_fit(canvas, c1_lat_tight, PAD + 54 + half_w, cy + 8, max_w=half_w - 12, center=True)
    cy += c1_deva_tight.size[1] + 28
    draw.rounded_rectangle([PAD + 24, cy, W - PAD - 24, cy + c1_mix.size[1] + 10], radius=10, fill=CARD_BG, outline=CARD_BORDER, width=1)
    paste_fit(canvas, c1_mix, PAD + 32, cy + 5, max_w=INNER_W - 64, center=True)
    y += c1_h + 26

    draw_card(y, c2_h)
    paste_fit(canvas, c2_hdr, PAD + 26, y + 6, max_w=INNER_W - 52)
    cy = y + 76
    for im in c2_lines:
        cy = paste_fit(canvas, im, PAD + 32, cy, max_w=INNER_W - 64, center=True) + 8
    y += c2_h + 26

    draw_card(y, c3_h)
    paste_fit(canvas, c3_hdr, PAD + 26, y + 6, max_w=INNER_W - 52)
    cy = y + 76
    for im in c3_lines:
        cy = paste_fit(canvas, im, PAD + 32, cy, max_w=INNER_W - 64, center=True) + 8
    y += c3_h + 26

    draw_card(y, c4_h)
    paste_fit(canvas, c4_hdr, PAD + 26, y + 6, max_w=INNER_W - 52)
    cy = y + 76
    cy = paste_fit(canvas, c4_headline, PAD + 32, cy, max_w=INNER_W - 64, center=True) + 10
    cy = paste_fit(canvas, c4_para, PAD + 32, cy, max_w=INNER_W - 64, center=True) + 4
    cy = paste_fit(canvas, c4_para2, PAD + 32, cy, max_w=INNER_W - 64, center=True) + 12
    draw.line([(PAD + 48, cy), (W - PAD - 48, cy)], fill=CARD_BORDER, width=1)
    cy += 12
    cy = paste_fit(canvas, c4_lat_up, PAD + 32, cy, max_w=INNER_W - 64, center=True) + 4
    cy = paste_fit(canvas, c4_lat_lo, PAD + 32, cy, max_w=INNER_W - 64, center=True) + 4
    cy = paste_fit(canvas, c4_sym, PAD + 32, cy, max_w=INNER_W - 64, center=True)
    y += c4_h + 26

    draw_card(y, c5_h)
    paste_fit(canvas, c5_hdr, PAD + 26, y + 8, max_w=INNER_W - 52)
    cy = y + 74
    cy = paste_fit(canvas, c5_def, PAD + 36, cy, max_w=INNER_W - 72) + 6
    cy = paste_fit(canvas, c5_alt, PAD + 36, cy, max_w=INNER_W - 72)
    y += c5_h + 36

    draw.rectangle([0, total_h - footer_h, W, total_h], fill=NAVY)
    draw.rectangle([0, total_h - footer_h, W, total_h - footer_h + 4], fill=GOLD)
    paste_fit(canvas, footer_im, PAD, total_h - footer_h + 18, max_w=INNER_W, center=True)

    os.makedirs(os.path.dirname(OUT_SPECIMEN), exist_ok=True)
    canvas.save(OUT_SPECIMEN)
    shutil.copy2(OUT_SPECIMEN, ARTIFACT_SPECIMEN)
    print(f"Saved {OUT_SPECIMEN} ({canvas.size[0]}x{canvas.size[1]})")
    print(f"Copied to {ARTIFACT_SPECIMEN}")


if __name__ == "__main__":
    main()
