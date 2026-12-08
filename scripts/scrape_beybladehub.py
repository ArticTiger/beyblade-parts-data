#!/usr/bin/env python3
"""
BeybladeHub Parts Scraper
Scrapes blades, ratchets and bits from beybladehub.app and writes
parts/blades-v2.json, parts/ratchets-v2.json and parts/bits-v2.json.

BeybladeHub renders each part as a card (not a <table> row):
    <div id="blade-...">, <div id="ratchet-...">, <div id="bit-...">
The visible part of a card shows the name and type badge. A hidden
<div class="hidden"> holds the details as label/value span pairs:
    <span class="inline-flex"><span class="text-gray-500">Weight</span><span>34.8g</span></span>
"""

import hashlib
import json
import os
import re
from typing import Any, Callable, Dict, List, Optional

import requests
from bs4 import BeautifulSoup, Tag

BASE_URL = "https://beybladehub.app/en/parts"
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
OUTPUT_DIR = "parts"
TYPE_KEYWORDS = ("ATTACK", "DEFENSE", "STAMINA", "BALANCE")
PART_CODE_RE = re.compile(r"(BXG|UXG|CXG|BX|UX|CX|M)-\d+[A-Z0-9-]*")


def fetch_page(url: str) -> BeautifulSoup:
    """Download a parts listing page and parse it."""
    response = requests.get(url, headers=HEADERS, timeout=30)
    response.raise_for_status()
    return BeautifulSoup(response.text, "html.parser")


def normalize_type(text: str) -> str:
    """Map a badge label such as 'Attack' to ATTACK / DEFENSE / STAMINA / BALANCE."""
    upper = text.upper()
    for keyword in TYPE_KEYWORDS:
        if keyword in upper:
            return keyword
    return "UNKNOWN"


def card_type(card: Tag) -> str:
    """Read the type from the visible badge (ignores text inside the hidden details)."""
    hidden = card.find("div", class_="hidden")
    for span in card.find_all("span"):
        if hidden is not None and any(parent is hidden for parent in span.parents):
            continue
        text = span.get_text(strip=True)
        if len(text) <= 12 and normalize_type(text) != "UNKNOWN":
            return normalize_type(text)
    return "UNKNOWN"


def card_name(card: Tag) -> str:
    """Visible name/code of a card (the bold title line)."""
    title = card.select_one("div.text-sm.font-bold.text-white")
    return title.get_text(strip=True) if title else ""


def visible_code(card: Tag) -> str:
    """Product code from the visible badges (e.g. 'CX-20'), used when no 'Code' detail exists."""
    hidden = card.find("div", class_="hidden")
    for span in card.find_all("span"):
        if hidden is not None and any(parent is hidden for parent in span.parents):
            continue
        match = PART_CODE_RE.fullmatch(span.get_text(strip=True))
        if match:
            return span.get_text(strip=True)
    return ""


def card_details(card: Tag) -> Dict[str, str]:
    """Return {label: value} for every label/value span pair in the hidden details."""
    hidden = card.find("div", class_="hidden")
    details: Dict[str, str] = {}
    if hidden is None:
        return details
    for label_el in hidden.find_all("span", class_="text-gray-500"):
        value_el = label_el.find_next_sibling("span")
        if value_el is not None:
            details[label_el.get_text(strip=True)] = value_el.get_text(strip=True)
    return details


def detail_value(details: Dict[str, str], keyword: str) -> Optional[str]:
    """Return the value whose label contains keyword (case-insensitive)."""
    for label, value in details.items():
        if keyword.lower() in label.lower():
            return value
    return None


def first_number(text: Optional[str]) -> Optional[int]:
    """Return the first integer found in text, or None."""
    match = re.search(r"\d+", text or "")
    return int(match.group()) if match else None


def first_decimal(text: Optional[str]) -> Optional[float]:
    """Return the first decimal number found in text, or None."""
    match = re.search(r"\d+(?:\.\d+)?", text or "")
    return float(match.group()) if match else None


def unique_ids(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Make every 'id' unique by suffixing duplicates with a counter."""
    seen = set()
    for item in items:
        base = item["id"]
        counter = 2
        while item["id"] in seen:
            item["id"] = f"{base}-{counter}"
            counter += 1
        seen.add(item["id"])
    return items


def generate_hash(filepath: str) -> str:
    """SHA-256 of a file, used for the manifest integrity check."""
    with open(filepath, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


SERIES_ENUM = ("BX", "UX", "CX", "COLLABORATION", "REISSUE")
BADGE_SERIES = {"BX": "BX", "UX": "UX", "CX": "CX"}


def series_for(code: str, badge: str = "") -> str:
    """Map a product code (BX-01, UXG-30, ...) or visible series badge to a Series enum value.

    The app parses series with Series.valueOf, so the result must always be one of SERIES_ENUM.
    The visible badge is authoritative; the code prefix is the fallback; anything else is BX,
    the series BeybladeHub shows for those cards.
    """
    if re.match(r"^(BXG|UXG|CXG)", code):
        return "COLLABORATION"
    if badge in BADGE_SERIES:
        return BADGE_SERIES[badge]
    prefix = code.split("-")[0] if "-" in code else ""
    if prefix in BADGE_SERIES:
        return prefix
    return "BX"


def visible_series_badge(card: Tag) -> str:
    """Return the series badge (BX / UX / CX) shown on the card, or ''."""
    hidden = card.find("div", class_="hidden")
    for span in card.find_all("span"):
        if hidden is not None and any(parent is hidden for parent in span.parents):
            continue
        text = span.get_text(strip=True)
        if text in BADGE_SERIES:
            return text
    return ""


def contact_points(match: Optional["re.Match[str]"]) -> int:
    """Blade contact points from the 'N blade contact points' sentence, 0 when absent or out of range.

    Valid values are 0-10 (schema). A larger number means the page text matched some other stat,
    so it is discarded rather than stored.
    """
    if not match:
        return 0
    value = int(match.group(1))
    return value if 0 <= value <= 10 else 0


def safe_id(text: str) -> str:
    """Lowercase id limited to [a-z0-9-], as required by the schema."""
    return re.sub(r"[^a-z0-9-]", "", text.lower().replace(" ", "-"))


def parse_blade(card: Tag) -> Optional[Dict[str, Any]]:
    """Build a blade record from one blade card."""
    name = card_name(card)
    if not name:
        return None
    details = card_details(card)
    text = card.get_text(" ", strip=True)
    hidden = card.find("div", class_="hidden")
    hidden_text = hidden.get_text(" ", strip=True) if hidden else ""

    code = detail_value(details, "Code") or visible_code(card)
    abbr_match = re.search(r"\(([^)]+)\) is a", text)
    abbreviation = abbr_match.group(1) if abbr_match else "".join(c for c in name if c.isupper())[:6]
    abbreviation = abbreviation[:10]  # schema maxLength is 10; assist blades show a long id here
    contact_match = re.search(r"(\d+)\s*blade contact points", text)
    sample_match = re.search(r"(\d+)\s*筆", text)
    weight_badge = card.find("span", class_="tabular-nums")
    weight = first_decimal(weight_badge.get_text(strip=True) if weight_badge else None)
    if weight is None:
        weight = first_decimal(detail_value(details, "Weight"))
    if weight is None:
        listed = re.search(r"listed weight is (\d+(?:\.\d+)?)\s*g", text)
        weight = float(listed.group(1)) if listed else None
    spin = "LEFT" if "Left-spin" in hidden_text else "RIGHT"

    return {
        "id": safe_id(name.replace(" ", "").replace(".", "")),
        "name": name,
        "abbreviation": abbreviation,
        "type": card_type(card),
        "weight": weight if weight is not None else 0.0,
        "weightRange": None,
        "code": code,
        "spinDirection": spin,
        "contactPoints": contact_points(contact_match),
        "series": series_for(code, visible_series_badge(card)),
        "releaseDate": "2024-01-01",
        "isLeftSpin": spin == "LEFT",
        "isFused": False,
        "communityMeasured": "實測" in text,
        "sampleCount": int(sample_match.group(1)) if sample_match else None,
        "source": "beybladehub.app",
    }


def parse_ratchet(card: Tag) -> Optional[Dict[str, Any]]:
    """Build a ratchet record from one ratchet card."""
    details = card_details(card)
    hidden = card.find("div", class_="hidden")
    code_el = hidden.select_one('span[translate="no"]') if hidden else None
    code = code_el.get_text(strip=True) if code_el else card_name(card)
    if not code:
        return None
    text = card.get_text(" ", strip=True)
    included = sorted({m.group(0) for m in PART_CODE_RE.finditer(text)})

    return {
        "id": code.lower(),
        "code": code,
        "type": card_type(card),
        "height": first_number(detail_value(details, "Height")) or 0,
        "contactPoints": first_number(detail_value(details, "Contact")) or 0,
        "weightClass": detail_value(details, "Weight") or "",
        "includedProducts": included,
        "isSimple": "Simple" in text or "簡易" in text,
        "isMetal": "Metal" in text or code.startswith("M-"),
    }


def parse_bit(card: Tag) -> Optional[Dict[str, Any]]:
    """Build a bit record from one bit card."""
    code = card_name(card)
    if not code:
        return None
    details = card_details(card)
    hidden = card.find("div", class_="hidden")
    name_el = hidden.select_one('span[translate="no"]') if hidden else None
    name = name_el.get_text(strip=True) if name_el else code
    tip_el = hidden.find("span", string=re.compile(r"\btip$")) if hidden else None
    if tip_el is None and hidden is not None:
        tip_el = next((s for s in hidden.find_all("span") if re.search(r"\btip$", s.get_text(" ", strip=True))), None)
    tip_words = tip_el.get_text(" ", strip=True).split() if tip_el else []
    tip_shape = tip_words[0].upper().replace("-", "_") if len(tip_words) > 1 else "UNKNOWN"
    text = card.get_text(" ", strip=True)
    included = sorted({m.group(0) for m in PART_CODE_RE.finditer(text)})

    return {
        "id": code.lower(),
        "code": code,
        "name": name,
        "type": card_type(card),
        "tipShape": tip_shape,
        "gearTeeth": first_number(detail_value(details, "GEAR")),
        "shaftWidth": first_number(detail_value(details, "SHAFT")),
        "height": detail_value(details, "Height") or "",
        "weightClass": detail_value(details, "Weight") or "",
        "xDashBehavior": "",
        "includedProducts": included,
        "isFused": "Fused" in text or "融合" in text,
        "switchableHeight": "↔" in text,
    }


def scrape_category(path: str, prefix: str, parser: Callable[[Tag], Optional[Dict[str, Any]]]) -> List[Dict[str, Any]]:
    """Fetch one listing page and parse every card whose id starts with prefix-."""
    print(f"Scraping {path}...")
    soup = fetch_page(f"{BASE_URL}/{path}")
    cards = soup.find_all("div", id=re.compile(rf"^{prefix}-"))
    print(f"Found {len(cards)} {path} cards")

    items: List[Dict[str, Any]] = []
    for card in cards:
        try:
            item = parser(card)
        except Exception as e:
            print(f"Error parsing {prefix} card: {e}")
            continue
        if item:
            items.append(item)
    print(f"Scraped {len(items)} {path}")
    return unique_ids(items)


def write_json(path: str, data: List[Dict[str, Any]]) -> None:
    """Write data as UTF-8 JSON, keeping the existing file if data is empty."""
    if not data:
        print(f"WARNING: no data scraped for {path}; keeping the existing file")
        return
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"Wrote {len(data)} records to {path}")


def main() -> None:
    """Scrape all three categories and write them under parts/."""
    os.makedirs(os.path.join(OUTPUT_DIR, "meta"), exist_ok=True)

    blades = scrape_category("blades", "blade", parse_blade)
    ratchets = scrape_category("ratchets", "ratchet", parse_ratchet)
    bits = scrape_category("bits", "bit", parse_bit)

    write_json(os.path.join(OUTPUT_DIR, "blades-v2.json"), blades)
    write_json(os.path.join(OUTPUT_DIR, "ratchets-v2.json"), ratchets)
    write_json(os.path.join(OUTPUT_DIR, "bits-v2.json"), bits)
    print("Done! Files written to parts/")


if __name__ == "__main__":
    main()
