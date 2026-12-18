#!/usr/bin/env python3
"""Build verified static catalog JSON and optimized WebP assets for manoftechllc.com."""

from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import book_media_unique
import local_ai_studio
import media_builder
import stl_renderer

ROOT = Path(__file__).resolve().parents[1]
ASSETS_PRINTS = ROOT / "assets" / "prints"
ASSETS_STUDIO = ROOT / "assets" / "studio"
DATA_DIR = ROOT / "data"

PIPELINE_DIR = Path.home() / "Desktop" / "A Follower of Christ" / "Publishing_Pipelines"
CHANNEL_CSV = PIPELINE_DIR / "automation_state" / "product_channel_catalog.csv"
WD_OUTPUT = PIPELINE_DIR / "wide_digital" / "output"
PAYHIP_LIVE_LEDGER = WD_OUTPUT / "payhip_live_ledger.json"
PAYHIP_PUBLISHED_LEDGER = WD_OUTPUT / "payhip_published_ledger.json"
D2D_PUBLISHED_LEDGER = WD_OUTPUT / "d2d_published_ledger.json"
B2R_LIVE_STORES = WD_OUTPUT / "b2r_live_stores.json"
GUMROAD_LIVE_LEDGER = WD_OUTPUT / "gumroad_live_ledger.json"
DIRECT_PACKETS_JSON = WD_OUTPUT / "direct_storefront_packets.json"
PRIORITY_RUSH_STRIPE_URL = "https://buy.stripe.com/4gM5kC9yx4RB6U60Ho9k41y"
HIDDEN_OR_DELETED_PAYHIP_SLUGS = {"ngsvb", "jo1pa", "vnu9f", "fz9bv"}


def _is_dataless(p: Path) -> bool:
    """Return True when a macOS APFS path is iCloud-evicted (SF_DATALESS) and unsafe for blocking reads."""
    try:
        return bool(getattr(os.lstat(p), "st_flags", 0) & 0x40000000)
    except OSError:
        return False


def _is_ready_file(p: Path) -> bool:
    return p.is_file() and not _is_dataless(p)


def resolve_latest_live_csv() -> Path:
    candidates = sorted(
        (p for p in PIPELINE_DIR.glob("LIVE_AND_SUBMITTED_PRODUCTS_*.csv") if _is_ready_file(p)),
        key=lambda p: p.name,
        reverse=True,
    )
    if candidates:
        return candidates[0]
    return PIPELINE_DIR / "LIVE_AND_SUBMITTED_PRODUCTS_2026-12-07.csv"


LIVE_CSV = resolve_latest_live_csv()
PRINTS_JSON = (
    Path.home() / "Documents" / "3-D Printed Items" / "3d_print_shop" / "catalog" / "products.json"
)
DIGITAL_PRINTS_JSON = (
    Path.home() / "Documents" / "3-D Printed Items" / "3d_print_shop" / "catalog" / "digital_products.json"
)
STRIPE_EXPORT_JSON = (
    Path.home() / "Documents" / "3-D Printed Items" / "3d_print_shop" / "marketing_assets" / "exports" / "stripe_products.json"
)
PREVIEWS_DIR = (
    Path.home() / "Documents" / "3-D Printed Items" / "3d_print_shop" / "marketing_assets" / "previews"
)
STUDIO_DIR = (
    Path.home() / "Documents" / "3-D Printed Items" / "3d_print_shop" / "marketing_assets" / "studio_renders"
)


_PSALTER_LANG_SPECS: dict[str, tuple[str, str]] = {
    "afr": ("af", "Afrikaans"),
    "aka": ("ak", "Akan (Asante Twi)"),
    "amh": ("am", "Amharic"),
    "apc": ("apc", "Arabic (Levantine)"),
    "arb": ("ar", "Arabic"),
    "ary": ("ary", "Arabic (Moroccan)"),
    "arz": ("arz", "Arabic (Egyptian)"),
    "asm": ("as", "Assamese"),
    "azj": ("az", "Azerbaijani"),
    "bam": ("bm", "Bambara"),
    "ben": ("bn", "Bengali"),
    "bho": ("bho", "Bhojpuri"),
    "bod": ("bo", "Tibetan"),
    "bul": ("bg", "Bulgarian"),
    "cat": ("ca", "Catalan"),
    "ceb": ("ceb", "Cebuano"),
    "ces": ("cs", "Czech"),
    "chr": ("chr", "Cherokee"),
    "ckb": ("ckb", "Central Kurdish"),
    "cmn-Hans": ("zh-Hans", "Chinese (Simplified)"),
    "cmn-Hant": ("zh-Hant", "Chinese (Traditional)"),
    "cym": ("cy", "Welsh"),
    "dan": ("da", "Danish"),
    "de-DE": ("de", "German"),
    "ell": ("el", "Greek"),
    "en-AU-PEV": ("en-AU", "English (Australia PEV)"),
    "en-GB": ("en-GB", "English (UK)"),
    "en-US": ("en", "English (US)"),
    "es-419": ("es", "Spanish (Latin America)"),
    "es-ES": ("es", "Spanish (Spain)"),
    "eus": ("eu", "Basque"),
    "fin": ("fi", "Finnish"),
    "fr-FR": ("fr", "French"),
    "gle": ("ga", "Irish"),
    "grn": ("gn", "Guarani"),
    "guj": ("gu", "Gujarati"),
    "hat": ("ht", "Haitian Creole"),
    "hau": ("ha", "Hausa"),
    "haw": ("haw", "Hawaiian"),
    "heb": ("he", "Hebrew"),
    "hil": ("hil", "Hiligaynon"),
    "hin": ("hi", "Hindi"),
    "hrv": ("hr", "Croatian"),
    "hun": ("hu", "Hungarian"),
    "hye": ("hy", "Armenian"),
    "ibo": ("ig", "Igbo"),
    "ilo": ("ilo", "Iloko"),
    "ind": ("id", "Indonesian"),
    "ita": ("it", "Italian"),
    "jav": ("jv", "Javanese"),
    "jpn": ("ja", "Japanese"),
    "kan": ("kn", "Kannada"),
    "kat": ("ka", "Georgian"),
    "kaz": ("kk", "Kazakh"),
    "khk": ("mn", "Mongolian"),
    "khm": ("km", "Khmer"),
    "kik": ("ki", "Kikuyu"),
    "kin": ("rw", "Kinyarwanda"),
    "kor": ("ko", "Korean"),
    "lao": ("lo", "Lao"),
    "lin": ("ln", "Lingala"),
    "lit": ("lt", "Lithuanian"),
    "lug": ("lg", "Ganda"),
    "mad": ("mad", "Madurese"),
    "mai": ("mai", "Maithili"),
    "mal": ("ml", "Malayalam"),
    "mar": ("mr", "Marathi"),
    "mlg": ("mg", "Malagasy"),
    "mri": ("mi", "Māori"),
    "msa": ("ms", "Malay"),
    "mya": ("my", "Burmese"),
    "nan": ("nan", "Min Nan Chinese"),
    "nep": ("ne", "Nepali"),
    "nld": ("nl", "Dutch"),
    "nob": ("nb", "Norwegian Bokmål"),
    "nya": ("ny", "Chichewa"),
    "ori": ("or", "Odia"),
    "orm": ("om", "Oromo"),
    "pan": ("pa", "Punjabi"),
    "pcm": ("pcm", "Nigerian Pidgin"),
    "pes": ("fa", "Persian"),
    "pol": ("pl", "Polish"),
    "pt-BR": ("pt-BR", "Portuguese (Brazil)"),
    "pt-PT": ("pt-PT", "Portuguese (Portugal)"),
    "pus": ("ps", "Pashto"),
    "qub": ("qu", "Quechua"),
    "ron": ("ro", "Romanian"),
    "run": ("rn", "Rundi"),
    "rus": ("ru", "Russian"),
    "sat": ("sat", "Santali"),
    "sin": ("si", "Sinhala"),
    "slk": ("sk", "Slovak"),
    "sna": ("sn", "Shona"),
    "snd": ("sd", "Sindhi"),
    "som": ("so", "Somali"),
    "sqi": ("sq", "Albanian"),
    "srp": ("sr", "Serbian"),
    "sun": ("su", "Sundanese"),
    "swe": ("sv", "Swedish"),
    "swh": ("sw", "Swahili"),
    "tam": ("ta", "Tamil"),
    "tel": ("te", "Telugu"),
    "tgk": ("tg", "Tajik"),
    "tgl": ("tl", "Tagalog"),
    "tha": ("th", "Thai"),
    "tir": ("ti", "Tigrinya"),
    "tpi": ("tpi", "Tok Pisin"),
    "tur": ("tr", "Turkish"),
    "uig": ("ug", "Uyghur"),
    "ukr": ("uk", "Ukrainian"),
    "urd": ("ur", "Urdu"),
    "uzn": ("uz", "Uzbek"),
    "vie": ("vi", "Vietnamese"),
    "wol": ("wo", "Wolof"),
    "wuu": ("wuu", "Wu Chinese"),
    "xho": ("xh", "Xhosa"),
    "yor": ("yo", "Yoruba"),
    "yue": ("yue", "Cantonese"),
    "zgh": ("zgh", "Standard Moroccan Tamazight"),
    "zul": ("zu", "Zulu"),
}
_PSALTER_SPECS_LOW = {k.casefold(): (k, v[0], v[1]) for k, v in _PSALTER_LANG_SPECS.items()}


def _resolve_direct_release_lang(key: str, title: str, explicit: str = "") -> tuple[str, str]:
    """Resolve (BCP-47 code, display label) for ledger/Psalter/multi-language editions."""
    combined_key = f"{key} {explicit}".casefold()
    if "34_languages" in combined_key or "34-language" in combined_key or "34 language" in combined_key:
        return "multi", "34-Language Multilingual"
    for tok in re.findall(r"([a-z]{2,3}(?:-[A-Za-z0-9]{2,4})*)", key):
        hit = _PSALTER_SPECS_LOW.get(tok.casefold())
        if hit and f"_{hit[0].casefold()}" in f"_{key.casefold()}":
            return hit[1], hit[2]
    m = re.search(r"\s+[—-]\s+([^()]+?)\s*(?:\(|$)", title)
    if m:
        phrase = m.group(1).strip()
        plow = phrase.casefold()
        for _, (bcp, lbl) in _PSALTER_LANG_SPECS.items():
            if lbl.casefold() == plow or lbl.casefold().replace(" (", " / ").rstrip(")") == plow:
                return bcp, lbl
        if "akan" in plow or "asante twi" in plow or "twi" in plow:
            return "ak", "Akan (Asante Twi)"
        if "arabic" in plow:
            return "ar", "Arabic"
        if "spanish" in plow or "español" in plow:
            return "es", "Spanish (Latin America)"
        if "american english" in plow or "english" in plow:
            return "en", "English (US)"
    if "akan" in title.casefold() or "asante twi" in title.casefold():
        return "ak", "Akan (Asante Twi)"
    if "afrikaans" in title.casefold():
        return "af", "Afrikaans"
    if "amharic" in title.casefold() or "አማርኛ" in title:
        return "am", "Amharic"
    if "arabic" in title.casefold():
        return "ar", "Arabic"
    if "spanish" in title.casefold() or "español" in title.casefold():
        return "es", "Spanish (Latin America)"
    t_low = title.casefold()
    for _, (bcp, lbl) in _PSALTER_LANG_SPECS.items():
        base_lbl = lbl.split("(", 1)[0].strip().casefold()
        if lbl.casefold() in t_low or (len(base_lbl) >= 4 and re.search(rf"\b{re.escape(base_lbl)}\b", t_low)):
            return bcp, lbl
    return normalize_lang_code(key or explicit, title), (explicit or "English (US)")


def normalize_lang_code(raw: str, title: str = "") -> str:
    low = f"{raw} {title}".casefold()
    if "34-language" in low or "34 language" in low or "multilingual" in low:
        return "multi"
    for tok in re.findall(r"_([a-z]{2,3}(?:-[A-Za-z0-9]{2,4})*)(?=_|$|\b)", raw):
        hit = _PSALTER_SPECS_LOW.get(tok.casefold())
        if hit:
            return hit[1]
    if "_aka" in low or "akan" in low or "asante twi" in low:
        return "ak"
    if "_pol" in low or "polish" in low or "polski" in low or "gdańska" in low:
        return "pl"
    if "_ces" in low or "czech" in low or "česk" in low or "kralická" in low or "nový zákon" in low:
        return "cs"
    if "_pt-br" in low or "brazil" in low or "brasil" in low:
        return "pt-BR"
    if "_pt-pt" in low or "portugal" in low:
        return "pt-PT"
    if "portuguese" in low or "português" in low:
        return "pt-BR"
    if "_de-de" in low or "german" in low or "deutsch" in low or "lutherbibel" in low:
        return "de"
    if "_fr-fr" in low or "french" in low or "français" in low or "louis segond" in low:
        return "fr"
    if "_it-it" in low or "italian" in low or "italiano" in low or "bibbia" in low:
        return "it"
    if "_swh" in low or "swahili" in low or "kiswahili" in low or "biblia ya kasi" in low:
        return "sw"
    if "_tgl" in low or "tagalog" in low or "filipino" in low or "bibliyang" in low:
        return "tl"
    if "_nld" in low or "dutch" in low or "nederlands" in low or "bijbel" in low:
        return "nl"
    if "_swe" in low or "swedish" in low or "svenska" in low or "bibeln" in low:
        return "sv"
    if "_afr" in low or "afrikaans" in low:
        return "af"
    if "_ibo" in low or "igbo" in low or "baịbụlụ" in low:
        return "ig"
    if "_vie" in low or "vietnamese" in low or "tiếng việt" in low or "kinh thánh" in low:
        return "vi"
    if "_rus" in low or "russian" in low or "русский" in low:
        return "ru"
    if "_jpn" in low or "japanese" in low:
        return "ja"
    if "_hin" in low or "hindi" in low:
        return "hi"
    if "_ben" in low or "bengali" in low:
        return "bn"
    if "_tam" in low or "tamil" in low:
        return "ta"
    if "_tha" in low or "thai" in low:
        return "th"
    if "_urd" in low or "urdu" in low:
        return "ur"
    if "_kor" in low or "korean" in low:
        return "ko"
    if "_arb" in low or "arabic" in low:
        return "ar"
    if "cmn-hant" in low or "chinese (traditional)" in low or "traditional chinese" in low or "繁體" in title:
        return "zh-Hant"
    if "cmn-hans" in low or "chinese (simplified)" in low or "simplified chinese" in low or "简体" in title:
        return "zh-Hans"
    if "_es-419" in low or "_es-es" in low or "spanish" in low or "español" in low:
        return "es"
    if "commonwealth" in low or "_en-gb" in low or "en-gb" in low:
        return "en-GB"
    # Unicode script fallback for raw CSV entries lacking explicit language columns
    if any("\uac00" <= c <= "\ud7af" for c in title):
        return "ko"
    if any("\u3040" <= c <= "\u30ff" for c in title):
        return "ja"
    if any("\u4e00" <= c <= "\u9fff" for c in title):
        return "zh-Hant" if any(c in title for c in ("聖", "經", "約", "從", "進", "卷")) else "zh-Hans"
    if any("\u0400" <= c <= "\u04ff" for c in title):
        return "ru"
    if any("\u0980" <= c <= "\u09ff" for c in title):
        return "bn"
    if any("\u0b80" <= c <= "\u0bff" for c in title):
        return "ta"
    if any("\u0e00" <= c <= "\u0e7f" for c in title):
        return "th"
    if any("\u0900" <= c <= "\u097f" for c in title):
        return "hi"
    if any("\u0600" <= c <= "\u06ff" for c in title):
        return "ur" if any(k in title for k in ("بائبل", "مومنٹم", "مختصر", "ٹ")) else "ar"
    if any(k in title.casefold() for k in ("la biblia", "el nuevo testamento", "oraciones", "liberación", "devocional", "salmos de", "arraigados")):
        return "es"
    return "en"


_LANG_LABELS_BY_SUFFIX = {
    **{f"_{k}": v[1] for k, v in _PSALTER_LANG_SPECS.items()},
    **{f"_{k.lower()}": v[1] for k, v in _PSALTER_LANG_SPECS.items()},
    "_en-US": "English (US)",
    "_en-BSB": "English (BSB)",
    "_en-ASV": "English (ASV)",
    "_en-GB": "English (UK)",
    "_en-WEB": "English (WEB)",
    "_es-419": "Spanish (Latin America)",
    "_es-ES": "Spanish (Spain)",
    "_pt-BR": "Portuguese (Brazil)",
    "_pt-PT": "Portuguese (Portugal)",
    "_fr-FR": "French",
    "_de-DE": "German",
    "_it-it": "Italian",
    "_it-IT": "Italian",
    "_cmn-hant": "Chinese (Traditional)",
    "_cmn-Hant": "Chinese (Traditional)",
    "_cmn-hans": "Chinese (Simplified)",
    "_cmn-Hans": "Chinese (Simplified)",
}

_LANG_CODE_DEFAULT_LABEL = {
    **{v[0]: v[1] for v in _PSALTER_LANG_SPECS.values()},
    "multi": "Multilingual",
    "en": "English (US)",
    "en-GB": "English (UK)",
    "es": "Spanish",
    "pt-BR": "Portuguese (Brazil)",
    "pt-PT": "Portuguese (Portugal)",
    "fr": "French",
    "de": "German",
    "it": "Italian",
    "tl": "Tagalog",
    "sw": "Swahili",
    "ar": "Arabic",
    "af": "Afrikaans",
    "ak": "Akan (Asante Twi)",
    "ja": "Japanese",
    "hi": "Hindi",
    "nl": "Dutch",
    "sv": "Swedish",
    "pl": "Polish",
    "cs": "Czech",
    "ko": "Korean",
    "ru": "Russian",
    "bn": "Bengali",
    "ta": "Tamil",
    "th": "Thai",
    "ur": "Urdu",
    "vi": "Vietnamese",
    "ig": "Igbo",
    "zh-Hant": "Chinese (Traditional)",
    "zh-Hans": "Chinese (Simplified)",
}


def _infer_language_label(key: str, default: str = "English (US)", lang_code: str = "") -> str:
    low_key = key.lower()
    for suf, lbl in _LANG_LABELS_BY_SUFFIX.items():
        if key.endswith(suf) or low_key.endswith(suf.lower()):
            return lbl
    if key.startswith("en_us_"):
        return "English (US)"
    if lang_code and lang_code in _LANG_CODE_DEFAULT_LABEL and lang_code != "en":
        return _LANG_CODE_DEFAULT_LABEL[lang_code]
    return default


def _clean_d2d_title(title: str, key: str = "", lang_code: str = "") -> str:
    """Remove spurious Berean Standard Bible edition suffixes on non-BSB titles and disambiguate US vs BSB."""
    cleaned = title.strip()
    is_bsb_key = key.lower().endswith("_en-bsb")
    has_spurious_bsb = cleaned.endswith("(Berean Standard Bible ed.)")
    if has_spurious_bsb and not is_bsb_key:
        if "Berean Standard Bible" not in cleaned[:-len("(Berean Standard Bible ed.)")]:
            cleaned = cleaned[:-len("(Berean Standard Bible ed.)")].strip()
    if key.lower().endswith("_en-us") and "Edition)" not in cleaned and "(US" not in cleaned and "U.S." not in cleaned:
        cleaned = f"{cleaned} (US Edition)"
    elif is_bsb_key and "Berean" not in cleaned and "BSB" not in cleaned:
        cleaned = f"{cleaned} (BSB Edition)"
    elif lang_code == "en" and not key and "Berean Standard Bible" in title and "(UK" in cleaned:
        cleaned = cleaned.replace(" (Berean Standard Bible ed.)", "").strip()
    return cleaned


def _allocate_unique_book_id(base_id: str, raw_key: str, used_ids_ci: set[str]) -> str:
    """Return a globally unique case-insensitive book ID, disambiguating Base62 case collisions deterministically."""
    cand = base_id.lower()
    if cand not in used_ids_ci:
        used_ids_ci.add(cand)
        return cand
    digest = hashlib.sha1(raw_key.encode("utf-8")).hexdigest()[:4]
    disambiguated = f"{cand}-{digest}"
    while disambiguated in used_ids_ci:
        digest = hashlib.sha1(f"{raw_key}:{disambiguated}".encode("utf-8")).hexdigest()[:4]
        disambiguated = f"{cand}-{digest}"
    used_ids_ci.add(disambiguated)
    return disambiguated


def classify_book_category(title: str) -> str:
    t = title.casefold()
    if "biblical psalms in song" in t or "classic christian hymns" in t or "sacred music" in t or "worship & revival" in t or "songbook" in t:
        return "Sacred Music & Worship Albums"
    if "graphic bible" in t or "comic" in t:
        return "Graphic Bibles & Visual Vaults"
    if "free bible study" in t or "free genesis" in t:
        return "Free Bibles & Starter Packs"
    if "color" in t or "poster" in t or "slide" in t or "word search" in t or "puzzle" in t:
        return "Coloring, Puzzles & Classroom"
    if "deliverance" in t or "warfare" in t or "strongholds" in t or "armor" in t or "chains" in t:
        return "Deliverance & Spiritual Warfare"
    if "devotional" in t or "gratitude" in t or "peace" in t or "wilderness" in t or "proverbs" in t or "covenant home" in t or "anxiety" in t:
        return "Devotionals & Christian Living"
    if "prayer" in t or "praying" in t or "psalms" in t or "courtroom" in t or "hospital" in t or "midnight" in t:
        return "Prayer & Psalms"
    return "Bibles & Study Editions"


def build_books_catalog() -> list[dict]:
    live_csv = resolve_latest_live_csv()
    c1 = list(csv.DictReader(CHANNEL_CSV.open(newline="", encoding="utf-8-sig"))) if _is_ready_file(CHANNEL_CSV) else []
    c2 = list(csv.DictReader(live_csv.open(newline="", encoding="utf-8-sig"))) if _is_ready_file(live_csv) else []

    by_url: dict[str, dict] = {}
    for row in c1:
        url = row.get("product_url", "").strip()
        if url.startswith("https://payhip.com/b/") and row.get("platform_status") == "active_public_listing":
            title = row.get("product_title", "").strip()
            price = float(row["price_usd"]) if row.get("price_usd", "").strip() else 0.0
            lcode = normalize_lang_code(row.get("language", ""), title)
            raw_ll = row.get("language", "").replace("(listing)", "").strip()
            llabel = _LANG_CODE_DEFAULT_LABEL.get(lcode, "English") if (not raw_ll or (raw_ll.casefold() == "english" and lcode != "en")) else raw_ll
            by_url[url] = {
                "id": f"payhip-{url.rsplit('/', 1)[-1].lower()}",
                "division": "books",
                "platform": "Payhip",
                "title": title,
                "category": classify_book_category(title),
                "language": lcode,
                "languageLabel": llabel,
                "priceUsd": price,
                "format": row.get("format", "Digital download (PDF/EPUB)").strip(),
                "description": row.get("notes", "").strip(),
                "url": url,
                "status": "live",
                "regions": "global",
            }

    for row in c2:
        url = row.get("Product URL", "").strip()
        st = row.get("Status", "").strip()
        plat = row.get("Platform", "").strip()
        if not url.startswith("http"):
            continue

        if url.startswith("https://payhip.com/b/") and "Live" in st:
            title = row.get("Product name", "").strip()
            price = float(row["Price per unit (USD)"]) if row.get("Price per unit (USD)", "").strip() else 0.0
            if url not in by_url:
                lcode = normalize_lang_code(row.get("Language", ""), title)
                raw_ll = row.get("Language", "").strip()
                llabel = _LANG_CODE_DEFAULT_LABEL.get(lcode, "English") if (not raw_ll or (raw_ll.casefold() == "english" and lcode != "en")) else raw_ll
                by_url[url] = {
                    "id": f"payhip-{url.rsplit('/', 1)[-1].lower()}",
                    "division": "books",
                    "platform": "Payhip",
                    "title": title,
                    "category": classify_book_category(title),
                    "language": lcode,
                    "languageLabel": llabel,
                    "priceUsd": price,
                    "format": row.get("Unit sold (what the buyer gets)", "Digital download").strip(),
                    "description": row.get("Description", "").strip(),
                    "url": url,
                    "status": "live",
                    "regions": "global",
                }
            else:
                desc = row.get("Description", "").strip()
                if desc and len(desc) > len(by_url[url]["description"]):
                    by_url[url]["description"] = desc
                if not by_url[url]["priceUsd"] and price:
                    by_url[url]["priceUsd"] = price
                fmt = row.get("Unit sold (what the buyer gets)", "").strip()
                if fmt and fmt != "Digital resource":
                    by_url[url]["format"] = fmt

        elif plat == "Amazon KDP" and "Live" in st:
            asin = url.rsplit("/dp/", 1)[-1].split("?")[0]
            title = row.get("Product name", "").strip()
            price = float(row["Price per unit (USD)"]) if row.get("Price per unit (USD)", "").strip() else 4.99
            lcode = normalize_lang_code(row.get("Language", ""), title)
            raw_ll = row.get("Language", "").strip()
            llabel = _LANG_CODE_DEFAULT_LABEL.get(lcode, "English") if (not raw_ll or (raw_ll.casefold() == "english" and lcode != "en")) else raw_ll
            by_url[url] = {
                "id": f"kdp-{asin.lower()}",
                "division": "books",
                "platform": "Amazon Kindle",
                "asin": asin,
                "title": title,
                "category": classify_book_category(title),
                "language": lcode,
                "languageLabel": llabel,
                "priceUsd": price,
                "format": "Kindle eBook (Worldwide Amazon Storefronts)",
                "description": row.get("Description", "").strip(),
                "url": url,
                "status": "live",
                "regions": "amazon_localized",
            }

        elif plat.startswith("Draft2Digital") and url.startswith("https://books2read.com/"):
            url_clean = url.rstrip("/")
            slug = url_clean.rsplit("/", 1)[-1]
            if not slug or slug.lower() == "create" or "/links/ubl/create" in url_clean:
                continue
            title = _clean_d2d_title(row.get("Product name", "").strip())
            price = float(row["Price per unit (USD)"]) if row.get("Price per unit (USD)", "").strip() else 4.99
            if url_clean in by_url:
                continue
            used_ids_ci = {v["id"].casefold() for v in by_url.values()}
            bid = _allocate_unique_book_id(f"d2d-{slug.lower()}", slug, used_ids_ci)
            lcode = normalize_lang_code(row.get("Language", ""), title)
            raw_ll = row.get("Language", "").strip()
            if not raw_ll or (raw_ll.casefold() == "english" and lcode != "en"):
                llabel = _LANG_CODE_DEFAULT_LABEL.get(lcode, "English")
            else:
                llabel = raw_ll
            by_url[url_clean] = {
                "id": bid,
                "division": "books",
                "platform": "Global Retailers (Apple Books, Kobo, B&N)",
                "title": title,
                "category": classify_book_category(title),
                "language": lcode,
                "languageLabel": llabel,
                "priceUsd": price,
                "format": "Wide EPUB via Books2Read (150+ countries)",
                "description": row.get("Description", "").strip(),
                "url": url_clean,
                "status": "live",
                "regions": "global",
            }

    CUSTOM_BOOK_COPY = {
        "payhip-bwprs": "Complete 9-book Berean Standard Bible devotional and Scripture study collection featuring 31 Days of Unshakeable Peace, Proverbs Wisdom in 3 Minutes, 40 Days Through the Wilderness, Blue-Collar & Entrepreneur Devotional, 100 Days of Gratitude & Praise, Names & Covenant Promises of God, Rooted in Christ, The Covenant Home, and Light in the Valley.",
        "payhip-zpmh7": "Complete 7-book Berean Standard Bible prayer library covering bold Scriptural prayers, midnight watch peace, praying God's promises for children and grandchildren, 5-minute morning resets, large-print bedside healing prayers, courtroom petition journals, and the prayers of Jesus and the apostles.",
        "payhip-twmu7": "Complete 7-book Christian deliverance and spiritual warfare library: 21-Day Deliverance Manual, Spiritual Warfare Pocket Guide, Breaking Strongholds, Prayers That Break Chains for Families, Armor of God Tactical Field Guide, Complete Scripture Deliverance Manual, and Psalms of Deliverance.",
        "payhip-uaqcx": "Flagship 12-title Berean Standard Bible study library anchored by the Momentum Bible (all 66 books ordered shortest-to-longest), Fast-Track New Testament, reading plans, workbooks, and Scripture study journals.",
        "payhip-p4t20": "Full 691-page Open English Bible (Commonwealth spelling edition) featuring the complete New Testament and selected Old Testament books formatted in a clean, distraction-free study PDF.",
        "payhip-bspnj": "Full 691-page Open English Bible (U.S. spelling edition) featuring the complete New Testament and selected Old Testament books formatted in a clean, distraction-free study PDF.",
    }
    # Merge verified public live additions from payhip_live_ledger.json (albums, comic vaults, bundles)
    packets_by_id: dict[str, dict] = {}
    if _is_ready_file(DIRECT_PACKETS_JSON):
        dp_raw = json.loads(DIRECT_PACKETS_JSON.read_text(encoding="utf-8"))
        for pkt in dp_raw.get("bundles", []):
            if pkt.get("bundle_id"):
                packets_by_id[pkt["bundle_id"]] = pkt

    if _is_ready_file(PAYHIP_LIVE_LEDGER):
        plive = json.loads(PAYHIP_LIVE_LEDGER.read_text(encoding="utf-8"))
        for key, rec in plive.items():
            if not isinstance(rec, dict):
                continue
            url = str(rec.get("url") or "").strip()
            if not url.startswith("https://payhip.com/b/") or rec.get("status") not in ("live_added", "live"):
                continue
            slug = url.rsplit("/", 1)[-1].casefold()
            if slug in HIDDEN_OR_DELETED_PAYHIP_SLUGS:
                continue
            bundle_key = key.split("|", 1)[-1] if "|" in key else key
            pkt = packets_by_id.get(bundle_key) or (
                packets_by_id.get("DIRECT_BIBLE_MOMENTUM_AND_WORKBOOKS_BUNDLE")
                if bundle_key == "DIRECT_BIBLE_MOMENTUM_WORKBOOKS"
                else (packets_by_id.get("DIRECT_GLOBAL_OUTREACH_34_LANG_EPUB_VAULT") if bundle_key == "DIRECT_GLOBAL_OUTREACH_34_LANGUAGES" else {})
            )
            title = str(rec.get("title") or pkt.get("title") or bundle_key).strip()
            price_val = rec.get("price_usd", pkt.get("price_usd", 0.0))
            price = float(price_val) if str(price_val).strip() else 0.0
            lang_code, lang_raw = _resolve_direct_release_lang(bundle_key, title)

            pitch = str(pkt.get("pitch") or "").strip()
            is_music = "MUSIC_" in bundle_key
            fmt = (
                "High-Resolution Audio Album ZIP (MP3/WAV + Artwork & License)"
                if is_music
                else ("34-Language EPUB Outreach ZIP" if "34_LANGUAGES" in bundle_key else "Instant Digital Download (PDF / EPUB / ZIP)")
            )
            desc = pitch or CUSTOM_BOOK_COPY.get(f"payhip-{slug}") or f"{title} — {fmt} ({lang_raw})."
            if url not in by_url:
                by_url[url] = {
                    "id": f"payhip-{slug}",
                    "division": "books",
                    "platform": "Payhip",
                    "title": title,
                    "category": classify_book_category(title),
                    "language": lang_code,
                    "languageLabel": lang_raw,
                    "priceUsd": price,
                    "format": fmt,
                    "description": desc,
                    "url": url,
                    "status": "live",
                    "regions": "global",
                }
            else:
                if by_url[url].get("language") in ("", "en") and lang_code != "en":
                    by_url[url]["language"] = lang_code
                    by_url[url]["languageLabel"] = lang_raw
                if pitch and len(pitch) > len(by_url[url].get("description", "")):
                    by_url[url]["description"] = pitch

    # Merge published_active single-book/album releases from payhip_published_ledger.json
    if _is_ready_file(PAYHIP_PUBLISHED_LEDGER):
        try:
            raw_ppub = PAYHIP_PUBLISHED_LEDGER.read_text(encoding="utf-8")
            ppub = json.loads(raw_ppub) if raw_ppub.strip() else {}
        except (OSError, json.JSONDecodeError):
            ppub = {}
        for key, rec in ppub.items():
            if not isinstance(rec, dict) or key.startswith("payhip|"):
                continue
            url = str(rec.get("url") or "").strip()
            if not url.startswith("https://payhip.com/b/") or rec.get("status") not in ("published_active", "live", "live_added"):
                continue
            slug = url.rsplit("/", 1)[-1].casefold()
            if slug in HIDDEN_OR_DELETED_PAYHIP_SLUGS or url in by_url:
                continue
            title = str(rec.get("title") or key).strip()
            price_val = rec.get("price_usd", 4.99)
            try:
                price = float(price_val) if str(price_val).strip() else 4.99
            except ValueError:
                price = 4.99
            lang_raw = _infer_language_label(key, default="English (US)")
            fmt = "Digital Sheet Music & Audio Guide (PDF/EPUB)" if key.startswith("music_") else "Instant Digital Download (EPUB / PDF)"
            by_url[url] = {
                "id": f"payhip-{slug}",
                "division": "books",
                "platform": "Payhip",
                "title": title,
                "category": classify_book_category(title),
                "language": normalize_lang_code(key, title),
                "languageLabel": lang_raw,
                "priceUsd": price,
                "format": fmt,
                "description": f"{title} — {fmt} ({lang_raw}).",
                "url": url,
                "status": "live",
                "regions": "global",
            }

    # Merge and normalize wide Books2Read UBL releases from d2d_published_ledger.json
    used_ids_ci = {v["id"].casefold() for v in by_url.values()}
    if _is_ready_file(D2D_PUBLISHED_LEDGER):
        dpub = json.loads(D2D_PUBLISHED_LEDGER.read_text(encoding="utf-8"))
        for key, rec in dpub.items():
            if not isinstance(rec, dict):
                continue
            ubl = str(rec.get("ubl") or "").strip().rstrip("/")
            if not ubl.startswith("https://books2read.com/") or "/links/ubl/create" in ubl:
                continue
            raw_slug = ubl.rsplit("/", 1)[-1]
            if not raw_slug or raw_slug.lower() == "create":
                continue
            raw_title = str(rec.get("title") or key).strip()
            lang_code = normalize_lang_code(key, raw_title)
            title = _clean_d2d_title(raw_title, key, lang_code)
            lang_label = _infer_language_label(key, default=_LANG_CODE_DEFAULT_LABEL.get(lang_code, "English (US)"), lang_code=lang_code)
            price_val = rec.get("price_usd", 4.99)
            try:
                price = float(price_val) if str(price_val).strip() else 4.99
            except ValueError:
                price = 4.99
            if ubl in by_url:
                existing_d2d = by_url[ubl]
                existing_d2d["title"] = title
                existing_d2d["category"] = classify_book_category(title)
                existing_d2d["language"] = lang_code
                existing_d2d["languageLabel"] = lang_label
                if not existing_d2d.get("description") or "(Berean Standard Bible ed.)" in existing_d2d.get("description", ""):
                    existing_d2d["description"] = (
                        f"{title} — Wide distribution via Books2Read ({rec.get('channels') or 'Apple Books, Kobo, B&N, Libraries'})."
                    )
                continue
            bid = _allocate_unique_book_id(f"d2d-{raw_slug.lower()}", raw_slug, used_ids_ci)
            by_url[ubl] = {
                "id": bid,
                "division": "books",
                "platform": "Global Retailers (Apple Books, Kobo, B&N)",
                "title": title,
                "category": classify_book_category(title),
                "language": lang_code,
                "languageLabel": lang_label,
                "priceUsd": price,
                "format": "Wide EPUB via Books2Read (150+ countries)",
                "description": f"{title} — Wide distribution via Books2Read ({rec.get('channels') or 'Apple Books, Kobo, B&N, Libraries'}).",
                "url": ubl,
                "status": "live",
                "regions": "global",
            }

    # Filter out any accidental hidden/deleted entries from legacy CSVs
    by_url = {u: v for u, v in by_url.items() if v["id"].removeprefix("payhip-") not in HIDDEN_OR_DELETED_PAYHIP_SLUGS}

    # Merge verified public Gumroad storefront products & sibling links
    gumroad_sibling_by_payhip: dict[str, list[str]] = {}
    GUMROAD_TO_EXISTING = {
        "dczoq": "payhip-kbrg6",
        "obhgl": "payhip-9h3ch",
        "dnavm": "payhip-qicz7",
        "gkzpl": "payhip-5lysd",
        "gsdqz": "payhip-un8mc",
        "wqvice": "payhip-fdvkw",
        "clfki": "payhip-1bx0v",
        "argtrq": "payhip-wizte",
        "nxusrt": "payhip-bwprs",
        "qhmrl": "payhip-zpmh7",
        "tasmm": "payhip-twmu7",
        "reecso": "payhip-axhcg",
        "uswjsv": "payhip-8ucof",
        "cdaun": "payhip-1sitp",
        "jaeviz": "payhip-yafvr",
        "zxfdw": "payhip-y4jnl",
        "xhsfnw": "payhip-4tcxv",
        "gbygdr": "payhip-3u1np",
        "gwwygl": "payhip-x9c5g",
        "hswmwa": "payhip-j0tdj",
        "izdpkk": "payhip-rpn03",
        "ggkxw": "payhip-gvsas",
        "gissbg": "payhip-e4ux7",
        "apsjiq": "payhip-bgsih",
        "exzkh": "payhip-xpepx",
    }
    payhip_id_by_norm_title = {
        re.sub(r"[^a-z0-9]+", " ", re.sub(r"\(.*?\)", "", str(v.get("title") or "")).casefold()).strip(): v["id"]
        for v in by_url.values()
        if v.get("id", "").startswith("payhip-")
    }
    if _is_ready_file(GUMROAD_LIVE_LEDGER):
        glive = json.loads(GUMROAD_LIVE_LEDGER.read_text(encoding="utf-8"))
        for gkey, grec in glive.items():
            if not isinstance(grec, dict) or grec.get("status") != "published":
                continue
            gid = str(grec.get("id") or "").strip().lower()
            gurl = str(grec.get("live_url") or "").strip()
            gtitle = str(grec.get("title") or "").strip()
            if not gid or not gurl.startswith("https://laynefaler.gumroad.com/l/"):
                continue
            if gid in GUMROAD_TO_EXISTING:
                gumroad_sibling_by_payhip.setdefault(GUMROAD_TO_EXISTING[gid], []).append(gurl)
                continue
            gnorm = re.sub(r"[^a-z0-9]+", " ", re.sub(r"\(.*?\)", "", gtitle).casefold()).strip()
            if gnorm in payhip_id_by_norm_title:
                gumroad_sibling_by_payhip.setdefault(payhip_id_by_norm_title[gnorm], []).append(gurl)
                continue
            raw_price = str(grec.get("price") or "0").replace("$", "").replace("+", "").strip()
            try:
                gprice = float(raw_price) if raw_price else 0.0
            except ValueError:
                gprice = 0.0
            glang_code, glang_raw = _resolve_direct_release_lang("", gtitle)
            is_audio = "MP3 Album" in gtitle or "Psalter" in gtitle or "Psalms" in gtitle or "Hymns" in gtitle
            gfmt = (
                "High-Resolution Audio Album ZIP (320kbps MP3 + Artwork & License)"
                if is_audio
                else "Instant Digital Download (PDF / EPUB / ZIP)"
            )
            gum_entry = {
                "id": f"gumroad-{gid}",
                "division": "books",
                "platform": "Gumroad",
                "title": gtitle,
                "category": classify_book_category(gtitle),
                "language": glang_code,
                "languageLabel": glang_raw,
                "priceUsd": gprice,
                "format": gfmt,
                "description": f"{gtitle} — {gfmt} ({glang_raw}). Instant global delivery via Gumroad.",
                "url": gurl,
                "status": "live",
                "regions": "global",
            }
            if gprice <= 0:
                gum_entry["priceLabel"] = "Free ($0+ Open Ministry)"
            by_url[gurl] = gum_entry

    internal_markers = (
        "payhip analytics",
        "independently checked",
        "seller visits",
        "checkout starts",
        "performance fields",
        "payhip active listing verified",
        "add to cart and buy now",
    )

    books = list(by_url.values())
    for b in books:
        raw_desc = (b.get("description") or "").strip()
        low = raw_desc.casefold()
        if b["id"] in CUSTOM_BOOK_COPY:
            b["description"] = CUSTOM_BOOK_COPY[b["id"]]
        elif not raw_desc or any(m in low for m in internal_markers):
            b["description"] = f"{b['title']} — {b['format']} ({b.get('languageLabel') or 'Multilingual'})."

    # Link sibling editions (Payhip + Gumroad + Amazon Kindle + Books2Read) across same normalized book title
    def _norm_book(t: str) -> str:
        t = re.sub(r"\(.*?\)", "", t).casefold()
        return re.sub(r"[^a-z0-9]+", " ", t).strip()

    b2r_by_ubl: dict[str, dict] = {}
    if _is_ready_file(B2R_LIVE_STORES):
        b2r_raw = json.loads(B2R_LIVE_STORES.read_text(encoding="utf-8"))
        for slug, rec in (b2r_raw.get("by_slug") or {}).items():
            if not isinstance(rec, dict):
                continue
            ubl_key = str(rec.get("ubl") or f"https://books2read.com/u/{slug}").strip().rstrip("/")
            if ubl_key and isinstance(rec.get("stores"), dict):
                b2r_by_ubl[ubl_key] = rec["stores"]

    _RETAIL_LABELS = {
        "Apple Books": ("Apple Books Store", "apple-books"),
        "Smashwords": ("Smashwords eBook Store", "smashwords"),
        "Everand": ("Everand (Scribd)", "everand"),
        "Kobo": ("Kobo eBook Store", "kobo"),
        "Barnes & Noble": ("Barnes & Noble NOOK", "barnes-noble"),
        "Angus & Robertson": ("Angus & Robertson", "angus-robertson"),
        "Fable": ("Fable Store", "fable"),
        "Thalia": ("Thalia / Tolino", "thalia"),
        "Vivlio": ("Vivlio eBook Store", "vivlio"),
    }

    def _append_b2r_direct_stores(ubl_url: str, target_links: list[dict], seen_u: set[str]) -> None:
        stores = b2r_by_ubl.get(ubl_url.rstrip("/"))
        if not stores:
            return
        for store_name, store_url in stores.items():
            s_url = str(store_url or "").strip()
            if not s_url or s_url in seen_u:
                continue
            lbl, ltype = _RETAIL_LABELS.get(
                store_name,
                (store_name, re.sub(r"[^a-z0-9]+", "-", store_name.casefold()).strip("-") or "store"),
            )
            target_links.append({"label": lbl, "url": s_url, "type": ltype})
            seen_u.add(s_url)

    groups: dict[str, list[dict]] = {}
    for b in books:
        groups.setdefault(_norm_book(b["title"]), []).append(b)
    for b in books:
        grp = groups.get(_norm_book(b["title"]), [b])
        links: list[dict] = []
        seen_u: set[str] = set()
        # Own primary link first
        primary_lbl = (
            "Payhip Instant Download" if b["platform"] == "Payhip"
            else ("Gumroad Storefront" if b["platform"] == "Gumroad"
            else ("Amazon Kindle Store" if b["platform"] == "Amazon Kindle" else "Books2Read (Apple/Kobo/B&N)"))
        )
        links.append({"label": primary_lbl, "url": b["url"], "type": b["platform"].split()[0].lower()})
        seen_u.add(b["url"])
        _append_b2r_direct_stores(b["url"], links, seen_u)
        for gurl in gumroad_sibling_by_payhip.get(b["id"], []):
            if gurl not in seen_u:
                links.append({"label": "Gumroad Storefront", "url": gurl, "type": "gumroad"})
                seen_u.add(gurl)
        b_is_bsb = "bsb" in b.get("title", "").casefold() or "berean" in b.get("title", "").casefold()
        is_d2d_book = b["platform"] == "Global Retailers (Apple Books, Kobo, B&N)"
        for sib in grp:
            if sib["url"] in seen_u:
                continue
            seen_u.add(sib["url"])
            lbl = (
                "Payhip Instant Download" if sib["platform"] == "Payhip"
                else ("Gumroad Storefront" if sib["platform"] == "Gumroad"
                else ("Amazon Kindle Store" if sib["platform"] == "Amazon Kindle" else "Books2Read (Apple/Kobo/B&N)"))
            )
            entry_l: dict = {"label": lbl, "url": sib["url"], "type": sib["platform"].split()[0].lower()}
            if sib.get("asin"):
                entry_l["asin"] = sib["asin"]
            links.append(entry_l)
            sib_is_bsb = "bsb" in sib.get("title", "").casefold() or "berean" in sib.get("title", "").casefold()
            if not is_d2d_book and sib.get("language") == b.get("language") and sib_is_bsb == b_is_bsb:
                _append_b2r_direct_stores(sib["url"], links, seen_u)
        if b["id"] == "payhip-axhcg":
            if "https://laynefaler.gumroad.com/l/gbopo" not in seen_u:
                links.append({"label": "Gumroad Free Genesis Comic Starter", "url": "https://laynefaler.gumroad.com/l/gbopo", "type": "gumroad"})
        b["links"] = links

    books.sort(key=lambda x: (-x["priceUsd"], x["title"].casefold()))
    return books


def convert_images() -> dict[str, str]:
    ASSETS_PRINTS.mkdir(parents=True, exist_ok=True)
    ASSETS_STUDIO.mkdir(parents=True, exist_ok=True)

    # Convert studio renders when source directory is present, and preserve existing committed WebPs
    studio_map = {}
    if STUDIO_DIR.exists():
        for png in sorted(STUDIO_DIR.glob("*.png")):
            if not _is_ready_file(png):
                continue
            out = ASSETS_STUDIO / f"{png.stem}.webp"
            if not out.exists() or png.stat().st_mtime > out.stat().st_mtime:
                with Image.open(png) as im:
                    im.thumbnail((1280, 960), Image.Resampling.LANCZOS)
                    local_ai_studio.atomic_save_webp(im, out, quality=82, method=4)
            studio_map[png.stem] = f"assets/studio/{out.name}"
    for webp in sorted(ASSETS_STUDIO.glob("*.webp")):
        studio_map.setdefault(webp.stem, f"assets/studio/{webp.name}")

    return studio_map


def build_prints_catalog(studio_map: dict[str, str]) -> list[dict]:
    if not _is_ready_file(PRINTS_JSON):
        prior_catalog = DATA_DIR / "catalog.json"
        if _is_ready_file(prior_catalog):
            prior_prints = json.loads(prior_catalog.read_text(encoding="utf-8")).get("prints", [])
            print(f"[prints] {PRINTS_JSON} not found; preserving {len(prior_prints)} existing prints from catalog.json.")
            return prior_prints
        raise FileNotFoundError(PRINTS_JSON)
    raw = json.loads(PRINTS_JSON.read_text(encoding="utf-8"))
    out = []
    # Only stocked tri-material hardware (White PLA loaded now, Black PLA, Black PA 612 CF)
    sellable_raw = [
        p
        for p in raw["products"]
        if bool(p.get("available_now"))
        and p.get("status", "active") == "active"
        and p.get("filament_key") in {"white_pla", "black_pla", "pa612_cf"}
    ]
    stl_galleries = stl_renderer.build_all_print_galleries(sellable_raw)
    products_by_sku = {p["sku"]: p for p in sellable_raw}
    all_products_by_sku = {p["sku"]: p for p in raw["products"]}

    stripe_by_sku: dict[str, str] = {}
    bundles_raw: list[dict] = []
    if _is_ready_file(STRIPE_EXPORT_JSON):
        sp = json.loads(STRIPE_EXPORT_JSON.read_text(encoding="utf-8"))
        for row in sp.get("products", []):
            if row.get("sku") and row.get("payment_link"):
                stripe_by_sku[row["sku"]] = str(row["payment_link"]).strip()
        bundles_raw = sp.get("bundles", [])

    # Feature Holiday & Desk Stripe Bundles first with composite multi-SKU galleries
    bundle_meta = {
        "BUNDLE-XMAS-STOCKING": {
            "category": "Holiday & Winter Gift Bundles",
            "desc": "4-Pack Viral Christmas Stocking Stuffer Bundle: Secret Gift-Card Puzzle Box (BLK-MAZEBOX-21) + Pass-Through Vortex Cone (BLK-VORTEX-01) + Articulated Flexi Dragon (BLK-FLEX-REX) + Knurled Cryptex (BLK-CRYPTEX-14). Save 20% + stack XMAS20.",
            "note": "Save ~20% vs single items · Stack XMAS20 for extra 20% off",
        },
        "BUNDLE-XMAS-COZY": {
            "category": "Holiday & Winter Gift Bundles",
            "desc": "Cozy Holiday Home & Host 3-Pack: Modern Twisted Spiral Holiday Tree (BLK-XMAS-06) + 95mm Fluted Planter Pot (BLK-WAVE-05) + 4-Piece Hex Coasters (BLK-COAST-25). Save 20% + stack XMAS20.",
            "note": "Save ~20% vs single items · Stack XMAS20 for extra 20% off",
        },
        "BUNDLE-XMAS-TREE-ORNAMENTS": {
            "category": "Holiday & Winter Gift Bundles",
            "desc": "Winter Holiday Tree & Snowflake Ornament Set: Modern Twisted Holiday Tree (BLK-XMAS-06) + Faceted Winter Snowflake Ornament 6-Pack (BLK-SNOW-6PK). Save ~15% + stack XMAS20.",
            "note": "Save ~15% vs single items · Stack XMAS20 at checkout",
        },
        "BUNDLE-XMAS-APPLE-WFH": {
            "category": "Workspace & Desk Gift Bundles",
            "desc": "Apple 3-in-1 & Desk Command Holiday Bundle: 3-in-1 Phone, Watch & Earbuds Tree Stand (BLK-APL-3IN1) + 5-Slot Cable Anchor (BLK-CABLE-01) + Modular 3x2 EDC Valet & Gridfinity Tray (BLK-GRID-04). Save ~14% + stack XMAS20.",
            "note": "Save ~14% vs single items · Top Apple & WFH gift set",
        },
        "BUNDLE-XMAS-NASA-SPACE": {
            "category": "NASA & Aerospace Gift Bundles",
            "desc": "Space Explorer NASA Collector 3-Pack: Saturn V Silhouette Tower (BLK-NASA-SAT) + NASA Hubble 1:120 Model (BLK-NASA-HUB) + Lunar Crater Coaster Pair (BLK-NASA-MOON). Save ~15% + stack XMAS20.",
            "note": "Save ~15% vs single items · NASA collector holiday box",
        },
        "BUNDLE-XMAS-RPG-GAME": {
            "category": "Gaming & Battlestation Bundles",
            "desc": "Tabletop RPG & Card Gamer Gift Set: Baffle RPG Dice Tower + Tray (BLK-CASTLE-TOW) + 100-Card TCG Deck Box (BLK-DECK-26) + Dual 0-99 Rotary Health Counter Dial (BLK-LIFE-DIAL). Save ~15% + stack XMAS20.",
            "note": "Save ~15% vs single items · Ultimate gamer & D&D gift",
        },
        "BUNDLE-HOLIDAY-2PK": {
            "category": "Holiday & Winter Gift Bundles",
            "desc": "2-piece Matte Black PLA Holiday Shelf Pair: 95mm Fluted Ribbed Planter Pot (BLK-WAVE-05) + 125mm Modern Twisted Spiral Holiday Tree (BLK-XMAS-06). Save ~10% and ship together in 1 box with instant Stripe Checkout.",
            "note": "Save ~10% vs single items · Ships together before Christmas",
        },
        "BUNDLE-DESK-3PK": {
            "category": "Workspace & Desk Gift Bundles",
            "desc": "3-piece Matte Black PLA Desk Command Kit: 5-Slot Architectural Cable Anchor (BLK-CABLE-01), Under-Desk Headphone Hook (BLK-HEAD-02), and 62-Degree MagSafe Dock (BLK-DESK-03). Save ~10% with instant Stripe Checkout.",
            "note": "Save ~10% vs single items · Top tech gift bundle",
        },
        "BUNDLE-GAMER-3PK": {
            "category": "Gaming & Battlestation Bundles",
            "desc": "3-piece Matte Black PLA Gamer Command Pack: Dual Controller Vertical Tower (BLK-CTRL-13), Under-Desk Headphone Hook (BLK-HEAD-02), and 4-Piece Hex-Bevel Coaster Set (BLK-COAST-25). Save ~10% with instant Stripe Checkout.",
            "note": "Save ~10% vs single items · Ready-to-ship battlestation kit",
        },
        "BUNDLE-FIDGET-MEGA6": {
            "category": "Viral Fidgets & Puzzles",
            "desc": "6-Piece Viral Fidget Gift Box in Matte Black PLA: Vortex Spiral Cone (BLK-VORTEX-01), Twisted Pyramid (BLK-PYRAMID-02), Helical Ring Core (BLK-TORUS-05), 4-Ring Gimbal Gyro (BLK-GYRO-07), Planetary Gear Coaster (BLK-HERRCOAST-28) & Flexi Axolotl (BLK-FLEX-AXOL). Save ~19% + stack XMAS20.",
            "note": "Save ~19% vs single items · Ultimate holiday fidget box",
        },
        "BUNDLE-KITCHEN-BARISTA": {
            "category": "Home, Kitchen & Battery",
            "desc": "3-Piece Coffee & Kitchen Organizer Set in Matte Black PLA: 3-Lane Coffee Pod Gravity Organizer (BLK-COFFEE-30), 4-Pack Pantry Pour-Spout Nozzles (BLK-POURSPOUT) & 6-Pack Serrated Bag Clips (BLK-BAGCLIPS). Save ~17% + stack XMAS20.",
            "note": "Save ~17% vs single items · Kitchen & barista gift set",
        },
        "BUNDLE-PLANTER-TRIO": {
            "category": "Planters, Decor & Craft",
            "desc": "3-Piece Architectural Planter Trio in Matte Black PLA: Self-Watering Ribbed Planter Pot (BLK-SW-PLANTER), 120mm Tall Cylinder Planter (BLK-SUCC-FLUT) & 76mm Desktop Mini Planter (BLK-MINI-POT). Save ~16% + stack XMAS20.",
            "note": "Save ~16% vs single items · Architectural planter gift trio",
        },
        "BUNDLE-SKADIS-STUDIO": {
            "category": "Skadis & Printer Upgrades",
            "desc": "4-Piece IKEA Skadis Creator Wall Organizer Bundle in Matte Black PLA: Deep Tilted Cup (BLK-SKD-CUP), 160mm Floating Shelf (BLK-SKD-SHELF), 5-Peg Rail (BLK-SKD-HOOK5) & Over-Ear Headset Saddle (BLK-SKD-HEAD). Save ~16% + stack XMAS20.",
            "note": "Save ~16% vs single items · Complete Skadis creator pegboard kit",
        },
        "BUNDLE-GRIDFINITY-PRO": {
            "category": "Gridfinity Modular Systems",
            "desc": "4-Piece Gridfinity Workstation Bundle in Matte Black PLA: 4x4 Drawer Matrix Baseplate (BLK-GF-BP4X4), 1x2x4 Curved Scoop Bin (BLK-GF-1X2X4), 2x2x4 Quad-Cell Organizer (BLK-GF-2X2X4) & 25-Socket Hex Bit Block (BLK-GF-HEX25). Save ~17% + stack XMAS20.",
            "note": "Save ~17% vs single items · Maker & workshop Gridfinity starter box",
        },
        "BUNDLE-PRO-AXIAL": {
            "category": "Axial-Flux & Energy Hardware",
            "desc": "Save 11%: 3-Piece Matte Black PLA Axial-Flux Mechanical Prototyping Kit: 12-Slot Coil-Winding Jig (BLK-AF-JIG) + 165mm 9-Coil Stator Carrier Frame (BLK-AF-STATOR) + 3-Blade Wind Hub & Spinner Cone (BLK-AF-HUB). Unassembled mechanical frames/jigs only; zero magnets or live wiring.",
            "note": "Save ~11% vs single items · Stack SAVE15 for extra 15% off",
        },
        "BUNDLE-PRO-AUTO": {
            "category": "Classic Auto & Restoration NLA Hardware",
            "desc": "Save 10%: Classic Auto Restomod Dash & Trim 3-Piece Kit in Matte Black PLA: 16-Pc Vintage Door & Sunroof Clip Assortment (BLK-AUTO-CLIPS) + Dual 52mm Angled Gauge Pod (BLK-AUTO-POD) + 1-DIN 4-Toggle Switch & Voltmeter Bezel (BLK-AUTO-BEZEL). Interior test-fitment & restomod prototyping.",
            "note": "Save ~10% vs single items · Classic 80s–90s cabin restoration hardware",
        },
        "BUNDLE-PRO-B2B": {
            "category": "Industrial B2B, Robotics & Marine Hardware",
            "desc": "Save 10%: Industrial Automation EOAT & Conveyor Line Recovery 3-Pack: 6-Pack Bottling Guide Rail Brackets (BLK-IND-CONVEY) + ISO 50mm 4-Port Vacuum Gripper Manifold (BLK-IND-VAC) + 4-Pack 25mm Optical Bench Split Pipe Clamps (BLK-IND-COLLAR). Ships ready for cobot & packaging cells.",
            "note": "Save ~10% vs single items · Rapid factory & robotics prototyping",
        },
        "BUNDLE-PRO-ARCH": {
            "category": "Architectural & Real Estate Massing Models",
            "desc": "Save 12%: Monochrome Architect Studio Presentation Duo in Matte Black PLA: 1:100 Lift-Off ADU Floorplan Massing Model (BLK-ARCH-ADU) + Stepped Hillside Contour Residence Model (BLK-ARCH-HILL) on display plinths for client & planning reviews.",
            "note": "Save ~12% vs single items · Request custom Revit/Rhino quotes via storefront",
        },
    }
    for b in bundles_raw:
        bsku = str(b.get("id") or "").strip()
        pl_url = str(b.get("payment_link") or "").strip()
        if not bsku or not pl_url.startswith("https://buy.stripe.com/"):
            continue
        fam_id = str(b.get("bundle_family") or re.sub(r"^(?:WHT|CF)-", "", bsku)).strip()
        fil_key = str(b.get("filament_key") or ("white_pla" if bsku.startswith("WHT-") else ("pa612_cf" if bsku.startswith("CF-") else "black_pla"))).strip()
        fil_label = str(b.get("filament") or {
            "white_pla": "White PLA (Bundle Set)",
            "black_pla": "Black PLA (Bundle Set)",
            "pa612_cf": "Black PA 612 CF (Bundle Set)",
        }.get(fil_key, "Black PLA (Bundle Set)"))
        fil_short = fil_label.replace(" (Bundle Set)", "")
        inc_skus = [it["sku"] for it in (b.get("items") or []) if it.get("sku")]
        bm = bundle_meta.get(fam_id, {})
        base_desc = bm.get("desc") or f"ForgeLayer Studio multi-piece gift bundle ({bsku})."
        if fil_key != "black_pla":
            target_pfx = "WHT-" if fil_key == "white_pla" else "CF-"
            base_desc = base_desc.replace("Matte Black PLA", fil_short).replace("BLK-", target_pfx)
        bundle_price = round(float(b.get("unit_amount_cents", 0)) / 100.0, 2)
        gallery = stl_renderer.render_collection_gallery(
            bsku,
            b.get("name") or bsku,
            bm.get("note", "Holiday Bundle · Ships Together in 1 Box"),
            inc_skus,
            products_by_sku,
            is_digital=False,
            price_usd=bundle_price,
            filament=fil_short,
            filament_key=fil_key,
        )
        out.append({
            "id": f"print-{bsku.lower()}",
            "sku": bsku,
            "division": "prints",
            "title": b.get("name") or bsku,
            "category": bm.get("category", "Holiday & Gift Bundles"),
            "filament": fil_label,
            "filamentKey": fil_key,
            "designFamily": fam_id,
            "familyBaseName": re.sub(r"\s+—\s+(White PLA|Black PA 612 CF)$", "", str(b.get("name") or fam_id)).replace("Matte Black ", ""),
            "phase": 1 if fil_key in ("white_pla", "black_pla") else 2,
            "isBundle": True,
            "availableNow": True,
            "priceUsd": bundle_price,
            "bundleNote": bm.get("note", "Save ~10% bundle discount · Ships together in 1 box"),
            "description": base_desc,
            "dims": f"Multi-piece {fil_short} boxed set",
            "tags": ["christmas", "holiday", "gift", "bundle", bsku.lower(), fam_id.lower(), fil_key.replace("_", "-")],
            "image": gallery[0],
            "gallery": gallery,
            "language": "multi",
            "regions": "global",
            "status": "in_stock",
            "stripeUrl": pl_url,
            "shippingRushUrl": PRIORITY_RUSH_STRIPE_URL,
            "promoCode": "XMAS20",
            "url": pl_url,
            "links": [
                {"label": "Buy Now · Stripe Checkout (Use XMAS20)", "url": pl_url, "type": "stripe"},
                {"label": "Add 2-3 Day Rush Priority Shipping ($9.95)", "url": PRIORITY_RUSH_STRIPE_URL, "type": "stripe"},
            ],
        })

    for p in sellable_raw:
        sku = p["sku"]
        bbox = p.get("cad_stats", {}).get("bbox_mm", {})
        dims = f"{bbox.get('x', 0):.0f}×{bbox.get('y', 0):.0f}×{bbox.get('z', 0):.0f} mm" if bbox else ""
        mins = round((p.get("print_time_seconds") or 0) / 60)
        grams = p.get("slice_metrics", {}).get("filament_grams") or p.get("cad_stats", {}).get("estimated_filament_g")
        gallery = stl_galleries.get(sku) or [f"assets/prints/{sku}.webp"]
        img_path = gallery[0]
        pl_url = (p.get("stripe_payment_link") or stripe_by_sku.get(sku) or "").strip()
        entry = {
            "id": f"print-{sku.lower()}",
            "sku": sku,
            "division": "prints",
            "title": p["name"],
            "category": p["category"],
            "filament": p["filament"],
            "filamentKey": p.get("filament_key", ""),
            "designFamily": p.get("design_family", ""),
            "familyBaseName": p.get("family_base_name", p["name"]),
            "priorityRank": int(p.get("priority_rank") or 99999),
            "salesPriorityScore": float(p.get("sales_priority_score") or 0.0),
            "phase": p["phase"],
            "availableNow": bool(p["available_now"]),
            "priceUsd": float(p["retail_price"]),
            "bundleNote": p.get("bundle_note", ""),
            "description": p.get("short_desc", ""),
            "dims": dims,
            "grams": round(float(grams), 1) if grams else None,
            "printMinutes": mins,
            "tags": p.get("tags", []),
            "image": img_path,
            "gallery": gallery,
            "language": "multi",
            "regions": "global",
            "status": "in_stock" if p["available_now"] else "phase2_upcoming",
        }
        if pl_url.startswith("https://buy.stripe.com/"):
            entry["stripeUrl"] = pl_url
            entry["shippingRushUrl"] = PRIORITY_RUSH_STRIPE_URL
            entry["promoCode"] = "XMAS20"
            entry["url"] = pl_url
            entry["links"] = [
                {"label": "Buy Now · Stripe Checkout (Use XMAS20)", "url": pl_url, "type": "stripe"},
                {"label": "Add 2-3 Day Rush Priority Shipping ($9.95)", "url": PRIORITY_RUSH_STRIPE_URL, "type": "stripe"},
            ]
        out.append(entry)

    # Also include Instant Digital STL/3MF Creator Packs from digital_products.json
    if _is_ready_file(DIGITAL_PRINTS_JSON):
        dig_raw = json.loads(DIGITAL_PRINTS_JSON.read_text(encoding="utf-8"))
        for d in dig_raw.get("digital_products", []):
            dsku = str(d.get("sku") or "").strip()
            pl_url = str(d.get("stripe_payment_link") or stripe_by_sku.get(dsku) or "").strip()
            if not dsku or not pl_url.startswith("https://buy.stripe.com/"):
                continue
            dig_price = float(d.get("retail_price", 0.0))
            gallery = stl_renderer.render_collection_gallery(
                dsku,
                d.get("name") or dsku,
                d.get("bundle_note", "Instant STL + 3MF ZIP · No Shipping Wait"),
                list(d.get("included_skus") or []),
                all_products_by_sku,
                is_digital=True,
                price_usd=dig_price,
            )
            dentry = {
                "id": f"print-{dsku.lower()}",
                "sku": dsku,
                "division": "prints",
                "title": d.get("name") or dsku,
                "category": d.get("category", "Digital STL Instant Downloads"),
                "filament": d.get("filament", "Digital STL/3MF Instant Download"),
                "phase": 0,
                "isDigital": True,
                "fulfillmentType": "digital",
                "availableNow": True,
                "priceUsd": float(d.get("retail_price", 0.0)),
                "bundleNote": d.get("bundle_note", "Instant Digital STL + 3MF ZIP · No Shipping Wait"),
                "description": d.get("short_desc", ""),
                "dims": "Digital STL + 3MF Instant Download",
                "tags": [*list(d.get("tags", [])), "digital", "stl", "instant delivery"],
                "image": gallery[0],
                "gallery": gallery,
                "language": "multi",
                "regions": "global",
                "status": "in_stock",
                "stripeUrl": pl_url,
                "promoCode": "XMAS20",
                "url": pl_url,
                "links": [{"label": "Buy STL Pack · Instant Download (Use XMAS20)", "url": pl_url, "type": "stripe"}],
            }
            out.append(dentry)

    # Flush all queued bundle/collection local AI lifestyle renders in one persistent MPS pass
    stl_renderer.flush_collection_ai_jobs()

    # Add Holiday Priority Rush Express Upgrade SKU with unique visual cards
    rush_gallery = stl_renderer.render_priority_rush_gallery()
    out.append({
        "id": "print-ship-priority-xmas",
        "sku": "SHIP-PRIORITY-XMAS",
        "division": "prints",
        "title": "Holiday Express Priority Rush Print & 2-3 Day Shipping Upgrade",
        "category": "Express Shipping & Rush Upgrades",
        "filament": "Priority Production Queue + 2-3 Day Express Carrier",
        "phase": 1,
        "availableNow": True,
        "priceUsd": 9.95,
        "bundleNote": "Front-of-Queue Same/Next-Day Print + USPS Priority / UPS 2-3 Day Upgrade",
        "description": "Add to any physical Matte Black PLA 3D print or Holiday Gift Bundle order to jump to the front of the print queue and ship via 2-3 Day Priority carrier from Los Angeles, CA in time for Christmas.",
        "dims": "Order Upgrade · Flat Rate US",
        "tags": ["christmas", "holiday", "rush", "shipping", "express", "gift"],
        "image": rush_gallery[0],
        "gallery": rush_gallery,
        "language": "multi",
        "regions": "global",
        "status": "in_stock",
        "stripeUrl": PRIORITY_RUSH_STRIPE_URL,
        "promoCode": "XMAS20",
        "url": PRIORITY_RUSH_STRIPE_URL,
        "links": [{"label": "Add 2-3 Day Priority Rush ($9.95)", "url": PRIORITY_RUSH_STRIPE_URL, "type": "stripe"}],
    })

    # Prioritize Gift Bundles, Digital STL Packs, Live Stripe Checkout links, then strict top-selling Priority Rank -> lowest
    out.sort(key=lambda x: (
        not bool(x.get("isBundle")),
        not bool(x.get("isDigital")),
        not bool(x.get("stripeUrl")),
        int(x.get("priorityRank") or 99999),
        not bool(x.get("availableNow")),
        str(x.get("sku") or ""),
    ))
    return out


def build_software_catalog() -> list[dict]:
    return [
        {
            "id": "soft-localkeep-ai",
            "division": "software",
            "category": "AI Workspace & Desktop",
            "title": "Local Keep AI",
            "subtitle": "Local-First Private AI Platform, Desktop Apps & CLI",
            "description": "Run open-weight AI models privately on your own hardware or connect cloud models. Ships with a Free browser tier, Desktop apps for macOS/Windows/Linux, Python CLI (local-keep-ai-cli), and 12 IDE/engine integrations.",
            "priceUsd": 0.0,
            "priceLabel": "Free tier · Plans from $19.99/mo",
            "pricingTiers": [
                "Free ($0/mo)",
                "Starter ($19.99/mo)",
                "Pro ($49.99/mo)",
                "Premium ($99.99/mo)",
                "Ultra ($199.99/mo)",
            ],
            "platforms": ["Web", "Apple App Store", "Windows (Microsoft Store)", "macOS / Linux / Windows (GitHub Releases)", "Python CLI (PyPI)"],
            "language": "multi",
            "languagesCount": 42,
            "status": "live",
            "url": "https://localkeep.ai",
            "links": [
                {"label": "Open Web App", "url": "https://localkeep.ai", "type": "web"},
                {"label": "Apple App Store", "url": "https://apps.apple.com/us/app/local-keep-ai/id6766969757?uo=4", "type": "appstore"},
                {"label": "Microsoft Store", "url": "https://apps.microsoft.com/detail/9nqwj9qjh409", "type": "msstore"},
                {"label": "Desktop Binaries (desktop-v1.28.57)", "url": "https://github.com/laynef/sage-desktop-releases/releases/tag/desktop-v1.28.57", "type": "github"},
                {"label": "CLI on PyPI (v1.28.57)", "url": "https://pypi.org/project/local-keep-ai-cli/", "type": "pypi"},
            ],
        },
        {
            "id": "soft-fire-app",
            "division": "software",
            "category": "Mobile & Personal Finance",
            "title": "F.I.R.E. — Financial Independence Retire Early",
            "subtitle": "Stocks, Debt Payoff & Passive Income Android App",
            "description": "Track investments, reduce debt, model compound growth, and plan your path to financial independence and early retirement from Android.",
            "priceUsd": 0.0,
            "priceLabel": "Free on Google Play",
            "platforms": ["Android (Google Play)"],
            "language": "multi",
            "languagesCount": 80,
            "status": "live",
            "url": "https://play.google.com/store/apps/details?id=org.fireinvestments.prod",
            "playPackage": "org.fireinvestments.prod",
            "links": [
                {"label": "Google Play Store", "url": "https://play.google.com/store/apps/details?id=org.fireinvestments.prod", "type": "play"},
            ],
        },
        {
            "id": "soft-answermate-pro",
            "division": "software",
            "category": "Browser Extensions",
            "title": "AnswerMate Pro — AI Study Assistant",
            "subtitle": "100% Free AI Homework Helper & Study Extension",
            "description": "Get step-by-step study explanations, topic breakdowns, and instant question assistance directly in Chrome with zero ads.",
            "priceUsd": 0.0,
            "priceLabel": "Free on Chrome Web Store",
            "platforms": ["Google Chrome / Chromium"],
            "language": "multi",
            "status": "live",
            "url": "https://chromewebstore.google.com/detail/answermate-pro-ai-study-a/lgbagbdioahbpoodmihgdalmccfmdnph",
            "links": [
                {"label": "Chrome Web Store", "url": "https://chromewebstore.google.com/detail/answermate-pro-ai-study-a/lgbagbdioahbpoodmihgdalmccfmdnph", "type": "cws"},
            ],
        },
        {
            "id": "soft-hired-always",
            "division": "software",
            "category": "Browser Extensions",
            "title": "Hired Always — AI Job Application Assistant",
            "subtitle": "100% Free Forever Job Autofill & Application Tracker",
            "description": "Autofill job applications across Greenhouse, Lever, Workday, Ashby, BambooHR, Workable, Jobvite, and SmartRecruiters while tracking every application locally.",
            "priceUsd": 0.0,
            "priceLabel": "Free on Chrome Web Store",
            "platforms": ["Google Chrome / Chromium"],
            "language": "multi",
            "status": "live",
            "url": "https://chromewebstore.google.com/detail/free-ai-job-application-c/kedoofhdliinkiibdljbplolfnbhaiia",
            "links": [
                {"label": "Chrome Web Store", "url": "https://chromewebstore.google.com/detail/free-ai-job-application-c/kedoofhdliinkiibdljbplolfnbhaiia", "type": "cws"},
            ],
        },
        {
            "id": "soft-bibletrumper",
            "division": "software",
            "category": "Web Platforms & Study Tools",
            "title": "BibleTrumper Sanctuary",
            "subtitle": "Free Online Bible Reader & Original-Language Study Suite",
            "description": "Read Scripture online, compare translations, look up verses, and explore original-language Bible study resources completely free.",
            "priceUsd": 0.0,
            "priceLabel": "Free Forever",
            "platforms": ["Web / PWA"],
            "language": "multi",
            "status": "live",
            "url": "https://www.bibletrumper.net/",
            "links": [
                {"label": "Open BibleTrumper", "url": "https://www.bibletrumper.net/", "type": "web"},
            ],
        },
        # IDE, Game Engine & VCS Integrations (Local Keep AI)
        {
            "id": "int-vscode",
            "division": "software",
            "category": "IDE & Game Engine Plugins",
            "title": "Local Keep AI for VS Code",
            "subtitle": "Sidebar chat, inline refactoring & command palette for VS Code",
            "description": "Run local or cloud AI directly in Visual Studio Code 1.85+ via Local Keep AI CLI.",
            "priceUsd": 0.0,
            "priceLabel": "Free · Open Source",
            "platforms": ["VS Code"],
            "language": "multi",
            "status": "live",
            "url": "https://open-vsx.org/extension/localkeepai/local-keep-ai",
            "links": [
                {"label": "Open VSX", "url": "https://open-vsx.org/extension/localkeepai/local-keep-ai", "type": "marketplace"},
                {"label": "GitHub Source", "url": "https://github.com/laynef/localkeep-vscode", "type": "github"},
            ],
        },
        {
            "id": "int-cursor",
            "division": "software",
            "category": "IDE & Game Engine Plugins",
            "title": "Local Keep AI for Cursor",
            "subtitle": "Private offline LLM extension via Open VSX",
            "description": "Bring private local models into Cursor via Open VSX alongside Cursor's built-in features.",
            "priceUsd": 0.0,
            "priceLabel": "Free · Open Source",
            "platforms": ["Cursor"],
            "language": "multi",
            "status": "live",
            "url": "https://open-vsx.org/extension/localkeepai/local-keep-ai-cursor",
            "links": [
                {"label": "Open VSX", "url": "https://open-vsx.org/extension/localkeepai/local-keep-ai-cursor", "type": "marketplace"},
                {"label": "GitHub Source", "url": "https://github.com/laynef/localkeep-cursor", "type": "github"},
            ],
        },
        {
            "id": "int-jetbrains",
            "division": "software",
            "category": "IDE & Game Engine Plugins",
            "title": "Local Keep AI for JetBrains IDEs",
            "subtitle": "IntelliJ, PyCharm, WebStorm, GoLand, CLion & Android Studio",
            "description": "Dedicated tool window and right-click Explain/Refactor actions across JetBrains 2023.1+ IDEs.",
            "priceUsd": 0.0,
            "priceLabel": "Free · Open Source",
            "platforms": ["JetBrains"],
            "language": "multi",
            "status": "live",
            "url": "https://plugins.jetbrains.com/plugin/33470-local-keep-ai",
            "links": [
                {"label": "JetBrains Marketplace", "url": "https://plugins.jetbrains.com/plugin/33470-local-keep-ai", "type": "marketplace"},
                {"label": "GitHub Source", "url": "https://github.com/laynef/localkeep-jetbrains", "type": "github"},
            ],
        },
        {
            "id": "int-eclipse",
            "division": "software",
            "category": "IDE & Game Engine Plugins",
            "title": "Local Keep AI for Eclipse",
            "subtitle": "Local-first AI chat, file explanation & test generation in Eclipse",
            "description": "Eclipse 2023-03+ plugin supporting 1,000+ local and hosted models via Eclipse Marketplace and GitHub Pages update site.",
            "priceUsd": 0.0,
            "priceLabel": "Free · Open Source",
            "platforms": ["Eclipse IDE"],
            "language": "multi",
            "status": "live",
            "url": "https://marketplace.eclipse.org/content/local-keep-ai",
            "links": [
                {"label": "Eclipse Marketplace", "url": "https://marketplace.eclipse.org/content/local-keep-ai", "type": "marketplace"},
                {"label": "GitHub Source", "url": "https://github.com/laynef/localkeep-eclipse", "type": "github"},
            ],
        },
        {
            "id": "int-godot",
            "division": "software",
            "category": "IDE & Game Engine Plugins",
            "title": "Local Keep AI for Godot 4",
            "subtitle": "In-editor AI dock & script helper in Godot Asset Library",
            "description": "Godot 4.0+ editor addon to inspect and explain GDScript/C# scripts using local models.",
            "priceUsd": 0.0,
            "priceLabel": "Free · Open Source",
            "platforms": ["Godot 4"],
            "language": "multi",
            "status": "live",
            "url": "https://godotengine.org/asset-library/asset/5402",
            "links": [
                {"label": "Godot Asset Library", "url": "https://godotengine.org/asset-library/asset/5402", "type": "marketplace"},
                {"label": "GitHub Source", "url": "https://github.com/laynef/localkeep-godot", "type": "github"},
            ],
        },
        {
            "id": "int-unity",
            "division": "software",
            "category": "IDE & Game Engine Plugins",
            "title": "Local Keep AI for Unity Editor",
            "subtitle": "C# script explanation, NUnit test generation & refactoring via OpenUPM",
            "description": "Dockable chat window and Assets context-menu tools for Unity 2021.3 LTS+.",
            "priceUsd": 0.0,
            "priceLabel": "Free · Open Source",
            "platforms": ["Unity Editor"],
            "language": "multi",
            "status": "live",
            "url": "https://openupm.com/packages/ai.localkeep.unity/",
            "links": [
                {"label": "OpenUPM Registry", "url": "https://openupm.com/packages/ai.localkeep.unity/", "type": "marketplace"},
                {"label": "GitHub Source", "url": "https://github.com/laynef/localkeep-unity", "type": "github"},
            ],
        },
        {
            "id": "int-unreal",
            "division": "software",
            "category": "IDE & Game Engine Plugins",
            "title": "Local Keep AI for Unreal Engine",
            "subtitle": "Dockable UE 5.3+ C++ editor AI chat plugin",
            "description": "Async Unreal Editor slate panel backed by your local or cloud Local Keep AI CLI session.",
            "priceUsd": 0.0,
            "priceLabel": "Free · Open Source",
            "platforms": ["Unreal Engine 5"],
            "language": "multi",
            "status": "live",
            "url": "https://github.com/laynef/localkeep-unreal/releases/latest",
            "links": [
                {"label": "Download Release", "url": "https://github.com/laynef/localkeep-unreal/releases/latest", "type": "github"},
            ],
        },
        {
            "id": "int-neovim",
            "division": "software",
            "category": "IDE & Game Engine Plugins",
            "title": "lk.nvim — Local Keep AI for Neovim / Vim",
            "subtitle": "Floating chat window & :Sage commands with zero daemon overhead",
            "description": "Install via lazy.nvim or vim-plug for Neovim 0.9+.",
            "priceUsd": 0.0,
            "priceLabel": "Free · Open Source",
            "platforms": ["Neovim / Vim"],
            "language": "multi",
            "status": "live",
            "url": "https://github.com/laynef/lk.nvim",
            "links": [{"label": "GitHub Repo", "url": "https://github.com/laynef/lk.nvim", "type": "github"}],
        },
        {
            "id": "int-sublime",
            "division": "software",
            "category": "IDE & Game Engine Plugins",
            "title": "Local Keep AI for Sublime Text",
            "subtitle": "Command-palette AI coding commands for Sublime Text 4",
            "description": "Explain selection, refactor, generate tests, and run agentic tasks directly in Sublime Text build 4107+.",
            "priceUsd": 0.0,
            "priceLabel": "Free · Open Source",
            "platforms": ["Sublime Text 4"],
            "language": "multi",
            "status": "live",
            "url": "https://github.com/laynef/localkeep-sublime",
            "links": [{"label": "GitHub Repo", "url": "https://github.com/laynef/localkeep-sublime", "type": "github"}],
        },
        {
            "id": "int-zed",
            "division": "software",
            "category": "IDE & Game Engine Plugins",
            "title": "Local Keep AI for Zed",
            "subtitle": "Context server extension for Zed's agent panel",
            "description": "Exposes local models and project file context inside Zed's native agent panel.",
            "priceUsd": 0.0,
            "priceLabel": "Free · Open Source",
            "platforms": ["Zed Editor"],
            "language": "multi",
            "status": "live",
            "url": "https://github.com/laynef/localkeep-zed",
            "links": [{"label": "GitHub Repo", "url": "https://github.com/laynef/localkeep-zed", "type": "github"}],
        },
        {
            "id": "int-gh-cli",
            "division": "software",
            "category": "Developer & Open-Source Tools",
            "title": "gh-lk — GitHub CLI Extension",
            "subtitle": "Review PRs, summarize diffs & draft descriptions locally",
            "description": "Run `gh extension install laynef/gh-lk` for private local AI PR reviews in your terminal.",
            "priceUsd": 0.0,
            "priceLabel": "Free · Open Source",
            "platforms": ["GitHub CLI"],
            "language": "multi",
            "status": "live",
            "url": "https://github.com/laynef/gh-lk",
            "links": [{"label": "GitHub Repo", "url": "https://github.com/laynef/gh-lk", "type": "github"}],
        },
        {
            "id": "int-git-hooks",
            "division": "software",
            "category": "Developer & Open-Source Tools",
            "title": "Local Keep AI Git Hooks",
            "subtitle": "Automatic local commit message drafting from staged diffs",
            "description": "Lightweight git hooks that draft commit messages strictly from staged diffs.",
            "priceUsd": 0.0,
            "priceLabel": "Free · Open Source",
            "platforms": ["Git"],
            "language": "multi",
            "status": "live",
            "url": "https://github.com/laynef/localkeep-git-hooks",
            "links": [{"label": "GitHub Repo", "url": "https://github.com/laynef/localkeep-git-hooks", "type": "github"}],
        },
        {
            "id": "dev-npm-cli-builder",
            "division": "software",
            "category": "Developer & Open-Source Tools",
            "title": "@lfaler/cli-builder",
            "subtitle": "Build custom Node.js CLIs with automatic unit tests",
            "description": "Open-source npm package for scaffolding CLI commands with automatically generated tests.",
            "priceUsd": 0.0,
            "priceLabel": "Free · npm",
            "platforms": ["Node.js / npm"],
            "language": "multi",
            "status": "live",
            "url": "https://www.npmjs.com/package/@lfaler/cli-builder",
            "links": [
                {"label": "npm Package", "url": "https://www.npmjs.com/package/@lfaler/cli-builder", "type": "npm"},
                {"label": "GitHub", "url": "https://github.com/laynef/CLI-Builder", "type": "github"},
            ],
        },
        {
            "id": "dev-npm-csv-json",
            "division": "software",
            "category": "Developer & Open-Source Tools",
            "title": "@lfaler/csv-to-json",
            "subtitle": "CLI CSV to JSON converter for database migrations",
            "description": "Fast Node.js CLI tool converting CSV datasets into JSON for Mongo/SQL migrations.",
            "priceUsd": 0.0,
            "priceLabel": "Free · npm",
            "platforms": ["Node.js / npm"],
            "language": "multi",
            "status": "live",
            "url": "https://www.npmjs.com/package/@lfaler/csv-to-json",
            "links": [
                {"label": "npm Package", "url": "https://www.npmjs.com/package/@lfaler/csv-to-json", "type": "npm"},
                {"label": "GitHub", "url": "https://github.com/laynef/CSV-to-JSON", "type": "github"},
            ],
        },
        {
            "id": "dev-npm-retro-rn",
            "division": "software",
            "category": "Developer & Open-Source Tools",
            "title": "@lfaler/retro-react-native",
            "subtitle": "Convert web CSS into React Native StyleSheet JSON",
            "description": "Open-source utility transforming CSS stylesheets into React Native style objects.",
            "priceUsd": 0.0,
            "priceLabel": "Free · npm",
            "platforms": ["React Native / npm"],
            "language": "multi",
            "status": "live",
            "url": "https://www.npmjs.com/package/@lfaler/retro-react-native",
            "links": [
                {"label": "npm Package", "url": "https://www.npmjs.com/package/@lfaler/retro-react-native", "type": "npm"},
                {"label": "GitHub", "url": "https://github.com/laynef/Web-CSS-to-React-Native-Styles-Convertor", "type": "github"},
            ],
        },
        {
            "id": "dev-node-multithreaded",
            "division": "software",
            "category": "Developer & Open-Source Tools",
            "title": "Make-Your-Nodejs-Server-Multithreaded",
            "subtitle": "Single-file multithreading scaling helper for Node.js servers",
            "description": "Drop-in worker/cluster utility for scaling Node.js HTTP servers across CPU cores.",
            "priceUsd": 0.0,
            "priceLabel": "Free · Open Source",
            "platforms": ["Node.js"],
            "language": "multi",
            "status": "live",
            "url": "https://github.com/laynef/Make-Your-Nodejs-Server-Multithreaded",
            "links": [{"label": "GitHub Repo", "url": "https://github.com/laynef/Make-Your-Nodejs-Server-Multithreaded", "type": "github"}],
        },
        {
            "id": "dev-railsonnode",
            "division": "software",
            "category": "Developer & Open-Source Tools",
            "title": "RailsOnNode & Scaffolding Suite",
            "subtitle": "Full-stack Node.js framework with automatic API docs & generators",
            "description": "Open-source backend scaffolding tools across Node.js (RailsOnNode), Ruby on Rails (RailsPlusPlus), and Laravel (LaravelPlusPlus).",
            "priceUsd": 0.0,
            "priceLabel": "Free · Open Source",
            "platforms": ["Node.js / Rails / Laravel"],
            "language": "multi",
            "status": "live",
            "url": "https://github.com/laynef/RailsOnNode",
            "links": [
                {"label": "RailsOnNode", "url": "https://github.com/laynef/RailsOnNode", "type": "github"},
                {"label": "RailsPlusPlus", "url": "https://github.com/laynef/RailsPlusPlus", "type": "github"},
                {"label": "LaravelPlusPlus", "url": "https://github.com/laynef/LaravelPlusPlus", "type": "github"},
            ],
        },
        {
            "id": "dev-honeybee",
            "division": "software",
            "category": "Developer & Open-Source Tools",
            "title": "HoneyBee Spellchecker & Secure CORS",
            "subtitle": "Fast spellchecking & strict non-wildcard Node.js CORS middleware",
            "description": "Open-source developer utilities including HoneyBee Spellchecker and node-secure-cors.",
            "priceUsd": 0.0,
            "priceLabel": "Free · Open Source",
            "platforms": ["JavaScript / Node.js"],
            "language": "multi",
            "status": "live",
            "url": "https://github.com/laynef/HoneyBeeSpellchecker",
            "links": [
                {"label": "HoneyBee Spellchecker", "url": "https://github.com/laynef/HoneyBeeSpellchecker", "type": "github"},
                {"label": "node-secure-cors", "url": "https://github.com/laynef/node-secure-cors", "type": "github"},
            ],
        },
        {
            "id": "npm-lfaler-ai-chat-assist",
            "division": "software",
            "category": "Developer & Open-Source Tools",
            "title": "@lfaler/ai-chat-assist",
            "subtitle": "Embeddable AI customer support chat widget SDK for websites",
            "description": "AI-powered chat support bot SDK for websites — embed intelligent customer support in minutes via npm.",
            "priceUsd": 0.0,
            "priceLabel": "Free · npm v1.0.0",
            "platforms": ["Node.js / npm"],
            "language": "multi",
            "status": "live",
            "url": "https://www.npmjs.com/package/@lfaler/ai-chat-assist",
            "links": [{"label": "npm Package", "url": "https://www.npmjs.com/package/@lfaler/ai-chat-assist", "type": "npm"}],
        },
        {
            "id": "npm-lfaler-honeybee-spellcheck",
            "division": "software",
            "category": "Developer & Open-Source Tools",
            "title": "@lfaler/honeybee-spellcheck",
            "subtitle": "Fast fuzzy spellchecking package for Node.js & web apps",
            "description": "Lightweight JavaScript spellchecking module (`npm i -S @lfaler/honeybee-spellcheck`) built by Man Of Tech LLC.",
            "priceUsd": 0.0,
            "priceLabel": "Free · npm v1.0.0",
            "platforms": ["Node.js / npm"],
            "language": "multi",
            "status": "live",
            "url": "https://www.npmjs.com/package/@lfaler/honeybee-spellcheck",
            "links": [{"label": "npm Package", "url": "https://www.npmjs.com/package/@lfaler/honeybee-spellcheck", "type": "npm"}],
        },
        {
            "id": "npm-lfaler-all_directories",
            "division": "software",
            "category": "Developer & Open-Source Tools",
            "title": "@lfaler/all_directories",
            "subtitle": "Recursive directory traversal helper utility for Node.js",
            "description": "@lfaler/all_directories npm utility package by Man Of Tech LLC.",
            "priceUsd": 0.0,
            "priceLabel": "Free · npm v1.0.4",
            "platforms": ["Node.js / npm"],
            "language": "multi",
            "status": "live",
            "url": "https://www.npmjs.com/package/@lfaler/all_directories",
            "links": [{"label": "npm Package", "url": "https://www.npmjs.com/package/@lfaler/all_directories", "type": "npm"}],
        },
        {
            "id": "soft-local-keep-mobile",
            "division": "software",
            "category": "AI Workspace & Desktop",
            "title": "Local Keep AI Mobile",
            "subtitle": "On-Device & Cloud Private AI Assistant for Android",
            "description": "Mobile companion for Local Keep AI across Android devices on Google Play.",
            "priceUsd": 0.0,
            "priceLabel": "Free on Google Play",
            "platforms": ["Android (Google Play)"],
            "language": "multi",
            "status": "live",
            "playPackage": "com.sageworksai.mobile",
            "url": "https://play.google.com/store/apps/details?id=com.sageworksai.mobile",
            "links": [{"label": "Google Play Store", "url": "https://play.google.com/store/apps/details?id=com.sageworksai.mobile", "type": "play"}],
        },
        {
            "id": "gh-lilybellmelody",
            "division": "software",
            "category": "Web Platforms & Media",
            "title": "Lily Bell Melody",
            "subtitle": "Music, Cinema Reels & Guided Affirmations Web Sanctuary",
            "description": "Official free-forever web platform for Lily Bell Melody featuring music releases, cinema reels, affirmations, and pop-art galleries.",
            "priceUsd": 0.0,
            "priceLabel": "Free · Live Web App & GitHub",
            "platforms": ["Web / HTML5", "GitHub Pages"],
            "language": "multi",
            "status": "live",
            "url": "https://lilybellmelody.com",
            "links": [
                {"label": "Visit LilyBellMelody.com", "url": "https://lilybellmelody.com", "type": "web"},
                {"label": "GitHub Source", "url": "https://github.com/laynef/lilybellmelody", "type": "github"},
            ],
        },
    ]


def attach_software_galleries(software: list[dict], sw_galleries: dict[str, list[str]]) -> list[str]:
    pkg_commands = {
        "dev-npm-cli-builder": ("npm install @lfaler/cli-builder", ["Fluent CLI command & flag builder", "Zero boilerplate argument parsing", "Automated help menus & validation"]),
        "dev-npm-csv-json": ("npm install @lfaler/csv-to-json", ["Streams large CSV files to clean JSON", "Automatic header normalization", "Node.js TypeScript/ESM ready"]),
        "dev-npm-retro-rn": ("npm install @lfaler/retro-react-native", ["Translates CSS rules into React Native styles", "Speeds up cross-platform UI styling", "Lightweight AST transform"]),
        "dev-node-multithreaded": ("git clone https://github.com/laynef/Make-Your-Nodejs-Server-Multithreaded", ["Drop-in cluster & worker scaling helper", "Distributes traffic across all CPU cores", "Zero rewrite needed for Node servers"]),
        "dev-railsonnode": ("git clone https://github.com/laynef/RailsOnNode", ["Full-stack Node.js MVC & API generator", "Paired RailsPlusPlus & LaravelPlusPlus suites", "Automatic route & OpenAPI scaffolding"]),
        "dev-honeybee": ("git clone https://github.com/laynef/HoneyBeeSpellchecker", ["Fast spellchecking & edit-distance scoring", "Includes node-secure-cors strict middleware", "Zero external runtime bloat"]),
        "npm-lfaler-ai-chat-assist": ("npm install @lfaler/ai-chat-assist", ["Drop-in website AI support chat SDK", "Customizable customer Q&A widget", "Instant npm integration"]),
        "npm-lfaler-honeybee-spellcheck": ("npm install @lfaler/honeybee-spellcheck", ["Sub-millisecond suggestion ranking", "Zero heavy native binary deps", "Node.js & bundler compatible"]),
        "npm-lfaler-all_directories": ("npm install @lfaler/all_directories", ["Simple recursive directory enumeration", "Clean Node.js automation helper", "Zero external bloat"]),
    }
    fallback = sw_galleries.get("__fallback__", [])
    for s in software:
        if s["id"] in sw_galleries and sw_galleries[s["id"]]:
            gallery = media_builder.enhance_software_gallery(s, sw_galleries[s["id"]])
        elif s["id"] in pkg_commands:
            cmd, feats = pkg_commands[s["id"]]
            gallery = media_builder.build_package_gallery(s["id"], s["title"], s.get("subtitle", ""), s.get("url", ""), cmd, feats)
        else:
            existing_gal = [g for g in (s.get("gallery") or []) if g and (ROOT / g).exists()]
            seed_gal = existing_gal if existing_gal else list(fallback)
            gallery = media_builder.enhance_software_gallery(s, seed_gal)
        s["gallery"] = gallery
        s["image"] = gallery[0]
    return fallback


def _collect_ai_scene_targets(software: list[dict], books: list[dict]) -> list[dict]:
    """Build lightweight metadata records for all items needing bespoke local sd-turbo scenes."""
    targets: list[dict] = [*software, *books]
    if _is_ready_file(PRINTS_JSON):
        raw = json.loads(PRINTS_JSON.read_text(encoding="utf-8"))
        for p in raw.get("products", []):
            targets.append({
                "id": f"print-{p['sku'].lower()}",
                "division": "prints",
                "category": p.get("category", ""),
                "title": p.get("name", p["sku"]),
                "filament": p.get("filament", "Black PLA"),
                "isBundle": False,
            })
    if _is_ready_file(STRIPE_EXPORT_JSON):
        sp = json.loads(STRIPE_EXPORT_JSON.read_text(encoding="utf-8"))
        for b in sp.get("bundles", []):
            bsku = str(b.get("id") or "").strip()
            if bsku:
                targets.append({
                    "id": f"print-{bsku.lower()}",
                    "division": "prints",
                    "category": "Holiday & Gift Bundles",
                    "title": b.get("name") or bsku,
                    "isBundle": True,
                })
    if _is_ready_file(DIGITAL_PRINTS_JSON):
        dg = json.loads(DIGITAL_PRINTS_JSON.read_text(encoding="utf-8"))
        for d in dg.get("digital_products", []):
            dsku = str(d.get("sku") or "").strip()
            if dsku:
                targets.append({
                    "id": f"print-{dsku.lower()}",
                    "division": "prints",
                    "category": d.get("category", "Digital STL"),
                    "title": d.get("name") or dsku,
                    "isBundle": False,
                })
    targets.append({
        "id": "print-ship-priority-xmas",
        "division": "prints",
        "category": "Holiday & Gift Bundles",
        "title": "Holiday Express Priority Rush Box",
        "isBundle": True,
    })
    return targets


def _preserve_live_software_state(software: list[dict]) -> list[dict]:
    """Preserve previously live-synced versions, store links, and dynamic software entries across offline rebuilds."""
    prior_file = DATA_DIR / "catalog.json"
    if not prior_file.exists():
        return software
    try:
        prior_sw = json.loads(prior_file.read_text(encoding="utf-8")).get("software", [])
    except Exception:
        return software
    if not isinstance(prior_sw, list):
        return software

    by_id = {x["id"]: x for x in software if isinstance(x, dict) and x.get("id")}
    for prev in prior_sw:
        if not isinstance(prev, dict) or not prev.get("id"):
            continue
        pid = prev["id"]
        cur = by_id.get(pid)
        if cur is None:
            gal = [g for g in (prev.get("gallery") or []) if g and (ROOT / g).exists()]
            if len(gal) >= 5:
                software.append(prev)
                by_id[pid] = prev
            continue

        prev_price = str(prev.get("priceLabel") or "")
        cur_price = str(cur.get("priceLabel") or "")
        if re.search(r"v\d+\.\d+", prev_price) and not re.search(r"v\d+\.\d+", cur_price):
            cur["priceLabel"] = prev_price

        cur_links = cur.setdefault("links", [])
        cur_by_type = {str(l.get("type") or ""): l for l in cur_links if isinstance(l, dict)}
        for plnk in prev.get("links") or []:
            if not isinstance(plnk, dict):
                continue
            pt = str(plnk.get("type") or "")
            plbl = str(plnk.get("label") or "")
            if pt == "appstore" and "appstore" not in cur_by_type:
                cur_links.insert(1 if cur_links else 0, dict(plnk))
                cur_by_type["appstore"] = plnk
            elif pt in ("github", "pypi") and pt in cur_by_type and re.search(r"\(desktop-v|\(v\d+", plbl):
                clbl = str(cur_by_type[pt].get("label") or "")
                if not re.search(r"\(desktop-v|\(v\d+", clbl):
                    cur_by_type[pt]["label"] = plbl
                    if plnk.get("url"):
                        cur_by_type[pt]["url"] = plnk["url"]

        cur_plats = cur.setdefault("platforms", [])
        for plat in prev.get("platforms") or []:
            if plat == "Apple App Store" and plat not in cur_plats:
                cur_plats.append(plat)
    return software


def _preserve_live_books_state(books: list[dict]) -> list[dict]:
    """Preserve books backed by ledgers when external ledger files are temporarily iCloud-evicted."""
    prior_file = DATA_DIR / "catalog.json"
    if not _is_ready_file(prior_file):
        return books
    try:
        prior_books = json.loads(prior_file.read_text(encoding="utf-8")).get("books", [])
    except Exception:
        return books
    if not isinstance(prior_books, list):
        return books
    seen_ids = {str(b.get("id") or "").casefold() for b in books if isinstance(b, dict)}
    seen_urls = {str(b.get("url") or "").strip() for b in books if isinstance(b, dict) and b.get("url")}
    for prev in prior_books:
        if not isinstance(prev, dict) or not prev.get("id"):
            continue
        pid = str(prev["id"])
        purl = str(prev.get("url") or "").strip()
        if pid.casefold() in seen_ids or (purl and purl in seen_urls):
            continue
        books.append(prev)
        seen_ids.add(pid.casefold())
        if purl:
            seen_urls.add(purl)
    return books


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    studio_map = convert_images()

    software = _preserve_live_software_state(build_software_catalog())
    books = _preserve_live_books_state(build_books_catalog())
    local_ai_studio.ensure_ai_scenes(_collect_ai_scene_targets(software, books))

    sw_galleries = media_builder.build_software_galleries()
    attach_software_galleries(software, sw_galleries)

    book_galleries = book_media_unique.build_all_book_galleries(books)
    for b in books:
        g = book_galleries.get(b["id"], [])
        b["gallery"] = g
        b["image"] = g[0] if g else ""

    prints = build_prints_catalog(studio_map)

    # Tag holiday gift funnels across all divisions for high-conversion Christmas filtering
    holiday_kws = ("xmas", "holiday", "snow", "tree", "candle", "controller", "magsafe", "coaster", "coffee", "bible", "prayer", "devotional", "library", "vault", "gift", "bundle", "local keep", "rush", "hymn", "psalm")
    for item in [*software, *books, *prints]:
        gtags: set[str] = set()
        text_hay = f"{item.get('title', '')} {item.get('sku', '')} {item.get('category', '')} {' '.join(item.get('tags', []))}".casefold()
        if item.get("isBundle") or "bundle" in text_hay or "library" in text_hay or "vault" in text_hay:
            gtags.add("bundle")
        if item.get("stripeUrl"):
            gtags.add("stripe-instant")
        if 0 < float(item.get("priceUsd") or 0) <= 20.0:
            gtags.add("under-20")
        if any(k in text_hay for k in holiday_kws) or item.get("isBundle") or item.get("stripeUrl"):
            gtags.add("holiday-gift")
        if item.get("division") in ("books", "software") or item.get("isDigital"):
            gtags.add("instant-digital")
        item["giftTags"] = sorted(gtags)
        item["detailPath"] = f"p/{item['id']}/"
        item["redirectPath"] = f"go/{item['id']}/"
        if item.get("sku"):
            item["skuRedirectPath"] = f"go/{item['sku'].lower()}/"

    # Strict zero-shared-image & minimum-5-assets invariant across ALL divisions and products
    img_owners: dict[str, list[str]] = {}
    under_five: list[tuple[str, int]] = []
    for item in [*software, *books, *prints]:
        gal = [x for x in (item.get("gallery") or []) if x]
        if len(gal) < 5:
            under_five.append((item["id"], len(gal)))
        for im in gal:
            img_owners.setdefault(im, []).append(item["id"])
    shared = {im: own for im, own in img_owners.items() if len(own) > 1}
    if shared:
        sample = list(shared.items())[:10]
        raise RuntimeError(f"Duplicate/shared product images across catalog ({len(shared)}): {sample}")
    if under_five:
        raise RuntimeError(f"Items with fewer than 5 product images ({len(under_five)}): {under_five[:10]}")

    stripe_count = sum(1 for item in [*software, *books, *prints] if item.get("stripeUrl"))
    bundle_count = sum(1 for item in [*software, *books, *prints] if item.get("isBundle"))

    catalog = {
        "updatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "company": {
            "name": "Man Of Tech LLC",
            "owner": "Layne Faler",
            "domain": "manoftechllc.com",
            "email": "laynefaler@gmail.com",
            "productEmail": "info@localkeep.ai",
            "phone": "+1 (669) 649-8725",
            "address": "611 N Occidental Boulevard, Apt 9, Los Angeles, CA 90026, United States",
        },
        "promo": {
            "code": "XMAS20",
            "percentOff": 20,
            "priorityRushUrl": PRIORITY_RUSH_STRIPE_URL,
            "freeStarterPayhipUrl": "https://payhip.com/b/aXHcg",
            "freeStarterGumroadUrl": "https://laynefaler.gumroad.com/l/reecso",
        },
        "studioImages": studio_map,
        "fallbackGalleries": {
            "software": [],
            "books": [],
            "prints": [],
        },
        "counts": {
            "software": len(software),
            "books": len(books),
            "prints": len(prints),
            "stripe": stripe_count,
            "bundles": bundle_count,
            "total": len(software) + len(books) + len(prints),
        },
        "software": software,
        "books": books,
        "prints": prints,
    }
    out_file = DATA_DIR / "catalog.json"
    out_file.write_text(json.dumps(catalog, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"Wrote {out_file}: {catalog['counts']} ({out_file.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
