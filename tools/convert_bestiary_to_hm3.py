#!/usr/bin/env python3
"""Deterministic converter from upstream Foundry VTT module (hm-bestiary) to FGU HarnMaster3.5E."""

import glob
import html
from html.parser import HTMLParser
import json
import math
import os
import re
import shutil
import sys
import xml.etree.ElementTree as ET
from PIL import Image

sys.stdout.reconfigure(encoding="utf-8")

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UPSTREAM_DIR = os.path.join(ROOT_DIR, "upstream")
UPSTREAM_PACKS = os.path.join(UPSTREAM_DIR, "packs")
UPSTREAM_IMAGES = os.path.join(UPSTREAM_DIR, "assets", "images")
IMAGES_DIR = os.path.join(ROOT_DIR, "images")
TOKENS_DIR = os.path.join(ROOT_DIR, "tokens")
DB_PATH = os.path.join(ROOT_DIR, "db.xml")

PACK_CATEGORIES = [
    ("animals", "Animals", "Beast"),
    ("gargun", "Gargun", "Gargun"),
    ("ivashu", "Ivashu", "Ivashu"),
]

NPC_ABILITY_KEYS = [
    ("agility", "Agility"),
    ("aura", "Aura"),
    ("comeliness", "Comeliness"),
    ("dexterity", "Dexterity"),
    ("endurance", "Endurance"),
    ("eyesight", "Eyesight"),
    ("fly", "Fly"),
    ("hearing", "Hearing"),
    ("intelligence", "Intelligence"),
    ("morality", "Morality"),
    ("move", "Move"),
    ("smell", "Smell"),
    ("stamina", "Stamina"),
    ("strength", "Strength"),
    ("swim", "Swim"),
    ("voice", "Voice"),
    ("will", "Will"),
]

FOUNDRY_LOC_TO_CODE = {
    "skull": "Sk",
    "face": "Fa",
    "neck": "Nk",
    "shoulder": "Sh",
    "upper arm": "Ua",
    "elbow": "El",
    "forearm": "Fo",
    "hand": "Ha",
    "thorax": "Tx",
    "chest": "Ch",
    "back": "Bk",
    "abdomen": "Ab",
    "groin": "Gr",
    "hip": "Hp",
    "thigh": "Th",
    "knee": "Kn",
    "calf": "Ca",
    "foot": "Ft",
}

CREATURE_LOC_TO_CODE = {
    "head": "he",
    "skull": "sk",
    "face": "fa",
    "neck": "nk",
    "thorax": "tx",
    "torso": "tx",
    "chest": "ch",
    "back": "bk",
    "abdomen": "ab",
    "groin": "gr",
    "flank": "fl",
    "quarter": "qu",
    "shoulder": "sh",
    "hip": "hp",
    "fore leg": "fo",
    "foreleg": "fo",
    "fore limb": "fo",
    "forelimb": "fo",
    "hind leg": "hi",
    "hindleg": "hi",
    "hind limb": "hi",
    "hindlimb": "hi",
    "leg": "lg",
    "wing": "wi",
    "tail": "ta",
    "tentacle": "te",
    "arm": "ar",
    "horn": "hr",
}

HUMANOID_HIT_ROWS = [
    {"loc": "sk", "res": "Skull",     "rank": 10, "lat": 0, "from": 1,  "to": 5,   "f_hi": 1,  "t_hi": 15,  "f_lo": 0,  "t_lo": 0},
    {"loc": "fa", "res": "Face",      "rank": 11, "lat": 0, "from": 6,  "to": 10,  "f_hi": 16, "t_hi": 30,  "f_lo": 0,  "t_lo": 0},
    {"loc": "nk", "res": "Neck",      "rank": 12, "lat": 0, "from": 11, "to": 15,  "f_hi": 31, "t_hi": 45,  "f_lo": 0,  "t_lo": 0},
    {"loc": "sh", "res": "Shoulder",  "rank": 13, "lat": 1, "from": 16, "to": 27,  "f_hi": 46, "t_hi": 57,  "f_lo": 0,  "t_lo": 0},
    {"loc": "ua", "res": "Upper Arm", "rank": 14, "lat": 1, "from": 28, "to": 33,  "f_hi": 58, "t_hi": 69,  "f_lo": 0,  "t_lo": 0},
    {"loc": "el", "res": "Elbow",     "rank": 15, "lat": 1, "from": 34, "to": 35,  "f_hi": 70, "t_hi": 73,  "f_lo": 0,  "t_lo": 0},
    {"loc": "fo", "res": "Forearm",   "rank": 16, "lat": 1, "from": 36, "to": 39,  "f_hi": 74, "t_hi": 81,  "f_lo": 1,  "t_lo": 6},
    {"loc": "ha", "res": "Hand",      "rank": 17, "lat": 1, "from": 40, "to": 43,  "f_hi": 82, "t_hi": 85,  "f_lo": 7,  "t_lo": 12},
    {"loc": "tx", "res": "Thorax",    "rank": 18, "lat": 0, "from": 44, "to": 60,  "f_hi": 86, "t_hi": 95,  "f_lo": 13, "t_lo": 19},
    {"loc": "ab", "res": "Abdomen",   "rank": 19, "lat": 0, "from": 61, "to": 70,  "f_hi": 96, "t_hi": 100, "f_lo": 20, "t_lo": 29},
    {"loc": "gr", "res": "Groin",     "rank": 20, "lat": 0, "from": 71, "to": 74,  "f_hi": 0,  "t_hi": 0,   "f_lo": 30, "t_lo": 35},
    {"loc": "hp", "res": "Hip",       "rank": 21, "lat": 1, "from": 75, "to": 80,  "f_hi": 0,  "t_hi": 0,   "f_lo": 36, "t_lo": 49},
    {"loc": "th", "res": "Thigh",     "rank": 22, "lat": 1, "from": 81, "to": 88,  "f_hi": 0,  "t_hi": 0,   "f_lo": 50, "t_lo": 69},
    {"loc": "kn", "res": "Knee",      "rank": 23, "lat": 1, "from": 89, "to": 90,  "f_hi": 0,  "t_hi": 0,   "f_lo": 70, "t_lo": 77},
    {"loc": "ca", "res": "Calf",      "rank": 24, "lat": 1, "from": 91, "to": 96,  "f_hi": 0,  "t_hi": 0,   "f_lo": 78, "t_lo": 91},
    {"loc": "ft", "res": "Foot",      "rank": 25, "lat": 1, "from": 97, "to": 100, "f_hi": 0,  "t_hi": 0,   "f_lo": 92, "t_lo": 100},
]

SIZE_BY_NAME = {
    "Bear, Black": "Large",
    "Bear, Brown": "Large",
    "Boar, Razorback": "Medium",
    "Cat, Cheetah": "Medium",
    "Cat, Dracofelas": "Large",
    "Cat, Lion": "Large",
    "Cat, Mountain Lion (Cougar)": "Medium",
    "Cat, Tiger": "Large",
    "Cattle, Bull": "Large",
    "Cattle, Cow": "Large",
    "Cattle, Oxen": "Large",
    "Deer, Great": "Large",
    "Deer, Northern": "Medium",
    "Dog, Mastiff": "Medium",
    "Dog, Wolfhound": "Medium",
    "Horse, Chelni": "Large",
    "Horse, Donkey": "Medium",
    "Horse, Hacherdad": "Large",
    "Horse, Hodiri": "Large",
    "Horse, Khanset": "Large",
    "Horse, Lankum": "Large",
    "Horse, Reksyni": "Large",
    "Horse, Unicorn": "Large",
    "Snake, Adder": "Small",
    "Snake, Asp": "Small",
    "Snake, Constrictor": "Large",
    "Snake, Harbaalese Rattlingsnake": "Small",
    "Wolf, Black": "Medium",
    "Wolf, Snow": "Medium",
    "Wolf, Winter": "Medium",
    "Gargu-Arak": "Small",
    "Gargu-Hyeka": "Medium",
    "Gargu-Khanu": "Large",
    "Gargu-Kyani": "Small",
    "Gargu-Viasal": "Medium",
    "Aklash": "Large",
    "Arthynnod": "Medium",
    "Baethyr": "Medium",
    "Cromulloch": "Large",
    "Kulicida": "Small",
    "Nolah": "Medium",
    "Polan-Tekek": "Medium",
    "Skaigeth": "Small",
    "Umbath": "Medium",
    "Vlasta": "Small",
}


def sub_typed(parent, tag, ftype, val):
    el = ET.SubElement(parent, tag, {"type": ftype})
    el.text = "" if val is None else str(val)
    return el


def set_formattedtext(parent, tag, inner_xml):
    el = ET.SubElement(parent, tag, {"type": "formattedtext"})
    wrapped = f"<root>{inner_xml}</root>"
    try:
        frag = ET.fromstring(wrapped)
        el.text = frag.text
        for child in frag:
            el.append(child)
    except ET.ParseError:
        p = ET.SubElement(el, "p")
        p.text = re.sub(r"<[^>]+>", "", inner_xml).strip()
    return el


def escape_text(text):
    return html.escape(text or "", quote=False)


class FguHtmlSanitizer(HTMLParser):
    """Convert Foundry HTML into clean FGU formattedtext XML."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out = []
        self.in_p = False
        self.in_li = False
        self.in_h = False
        self.in_bold = False
        self.in_italic = False
        self.in_list = False

    def _ensure_p(self):
        if not self.in_p and not self.in_li and not self.in_h:
            self.out.append("<p>")
            self.in_p = True

    def _close_p(self):
        if self.in_bold:
            self.out.append("</b>")
            self.in_bold = False
        if self.in_italic:
            self.out.append("</i>")
            self.in_italic = False
        if self.in_p:
            self.out.append("</p>")
            self.in_p = False

    def handle_starttag(self, tag, attrs):
        t = tag.lower()
        if t in ("h1", "h2", "h3", "h4"):
            self._close_p()
            self.out.append("<h>")
            self.in_h = True
        elif t == "p":
            self._close_p()
            self.out.append("<p>")
            self.in_p = True
        elif t in ("ul", "ol"):
            self._close_p()
            if not self.in_list:
                self.out.append("<list>")
                self.in_list = True
        elif t == "li":
            self._close_p()
            self.out.append("<li>")
            self.in_li = True
        elif t in ("strong", "b"):
            self._ensure_p()
            if not self.in_bold and not self.in_h:
                self.out.append("<b>")
                self.in_bold = True
        elif t in ("em", "i"):
            self._ensure_p()
            if not self.in_italic and not self.in_h:
                self.out.append("<i>")
                self.in_italic = True
        elif t == "br":
            if self.in_p:
                self._close_p()

    def handle_endtag(self, tag):
        t = tag.lower()
        if t in ("h1", "h2", "h3", "h4"):
            if self.in_h:
                self.out.append("</h>")
                self.in_h = False
        elif t == "p":
            self._close_p()
        elif t in ("ul", "ol"):
            if self.in_list:
                self.out.append("</list>")
                self.in_list = False
        elif t == "li":
            if self.in_bold:
                self.out.append("</b>")
                self.in_bold = False
            if self.in_italic:
                self.out.append("</i>")
                self.in_italic = False
            if self.in_li:
                self.out.append("</li>")
                self.in_li = False
        elif t in ("strong", "b"):
            if self.in_bold:
                self.out.append("</b>")
                self.in_bold = False
        elif t in ("em", "i"):
            if self.in_italic:
                self.out.append("</i>")
                self.in_italic = False

    def handle_data(self, data):
        if not data or not data.strip():
            if self.in_p or self.in_li or self.in_h:
                self.out.append(" ")
            return
        self._ensure_p()
        self.out.append(escape_text(data))

    def get_fgu_xml(self):
        self._close_p()
        if self.in_li:
            self.out.append("</li>")
            self.in_li = False
        if self.in_list:
            self.out.append("</list>")
            self.in_list = False
        if self.in_h:
            self.out.append("</h>")
            self.in_h = False
        res = "".join(self.out)
        res = re.sub(r"<p>\s*</p>", "", res)
        return res


def sync_assets():
    """Copy and convert upstream/assets/images into campaign images/ and tokens/."""
    os.makedirs(IMAGES_DIR, exist_ok=True)
    os.makedirs(TOKENS_DIR, exist_ok=True)
    if not os.path.isdir(UPSTREAM_IMAGES):
        return {}

    asset_map = {}
    for fname in sorted(os.listdir(UPSTREAM_IMAGES)):
        src = os.path.join(UPSTREAM_IMAGES, fname)
        if not os.path.isfile(src):
            continue
        stem, ext = os.path.splitext(fname)
        webp_name = f"{stem}.webp"
        is_token = stem.endswith("-token")
        dst_dir = TOKENS_DIR if is_token else IMAGES_DIR
        dst = os.path.join(dst_dir, webp_name)

        if ext.lower() == ".webp":
            shutil.copy2(src, dst)
        else:
            with Image.open(src) as im:
                im.save(dst, "WEBP", quality=75, method=6)

        rel_prefix = "campaign/tokens" if is_token else "campaign/images"
        asset_map[fname] = f"{rel_prefix}/{webp_name}"
        asset_map[webp_name] = f"{rel_prefix}/{webp_name}"
    return asset_map


def split_specialized_skill(raw_name):
    raw = raw_name.strip()
    m = re.match(r"^(.+?)\s*\(([^)]+)\)$", raw)
    if m:
        focus = m.group(1).strip()
        base = m.group(2).strip()
        return base, focus, f"{base} - {focus}"
    if raw == "Round Shield":
        return "Shield", "Round Shield", "Shield - Round Shield"
    return raw, "", raw


def locations_to_coverage(locations):
    codes = []
    seen = set()
    for loc in locations or []:
        c = FOUNDRY_LOC_TO_CODE.get(loc.strip().lower())
        if c and c not in seen:
            seen.add(c)
            codes.append(c)
    return " ".join(codes)


def compute_zone_protection(armorgear_items):
    totals = {}
    for it in armorgear_items:
        sysd = it["system"]
        if not sysd.get("isEquipped", False):
            continue
        prot = sysd.get("protection", {})
        b = int(prot.get("blunt", 0) or 0)
        e = int(prot.get("edged", 0) or 0)
        p = int(prot.get("piercing", 0) or 0)
        f = int(prot.get("fire", 0) or 0)
        for loc in sysd.get("locations", []):
            code = FOUNDRY_LOC_TO_CODE.get(loc.strip().lower())
            if not code:
                continue
            cur = totals.setdefault(code.lower(), {"b": 0, "e": 0, "p": 0, "f": 0})
            cur["b"] += b
            cur["e"] += e
            cur["p"] += p
            cur["f"] += f
            if code.lower() == "tx":
                for alias in ("ch", "bk"):
                    acur = totals.setdefault(alias, {"b": 0, "e": 0, "p": 0, "f": 0})
                    acur["b"] += b
                    acur["e"] += e
                    acur["p"] += p
                    acur["f"] += f
    return totals


def format_aspects_text(b, e, p):
    parts = []
    if b > 0:
        parts.append(f"{b}B")
    if e > 0:
        parts.append(f"{e}E")
    if p > 0:
        parts.append(f"{p}P")
    return " ".join(parts) if parts else ""


def map_creature_loc_code(name):
    low = name.strip().lower()
    if low in CREATURE_LOC_TO_CODE:
        return CREATURE_LOC_TO_CODE[low]
    for k, v in CREATURE_LOC_TO_CODE.items():
        if k in low:
            return v
    return re.sub(r"[^a-z]", "", low)[:2] or "bd"


def build_creature_hit_rows(armor_locs):
    """Collapse Left/Right pairs and scale probWeight.mid to 1..100."""
    if not armor_locs:
        return [{"res": "Body", "loc": "bd", "lat": 0, "from": 1, "to": 100, "b": 0, "e": 0, "p": 0, "f": 0}]
    merged = []
    idx_by_base = {}
    for al in armor_locs:
        raw_name = al["name"].strip()
        s = al["system"]
        pw = int((s.get("probWeight") or {}).get("mid", 0) or 0)
        if pw <= 0:
            pw = int((s.get("probWeight") or {}).get("high", 0) or 0)
        b = max(0, int(s.get("blunt", 0) or 0))
        e = max(0, int(s.get("edged", 0) or 0))
        p = max(0, int(s.get("piercing", 0) or 0))
        f = max(0, int(s.get("fire", 0) or 0))

        m = re.match(r"^(?:Left|Right)\s+(.+)$", raw_name, re.I)
        if m:
            base = m.group(1).strip()
            lat = 1
        else:
            base = raw_name
            lat = 0

        key = base.lower()
        if key in idx_by_base:
            merged[idx_by_base[key]]["pw"] += pw
            merged[idx_by_base[key]]["lat"] = 1
        else:
            idx_by_base[key] = len(merged)
            merged.append({
                "res": base,
                "loc": map_creature_loc_code(base),
                "lat": lat,
                "pw": max(1, pw),
                "b": b, "e": e, "p": p, "f": f,
            })

    total_pw = sum(r["pw"] for r in merged)
    if total_pw <= 0:
        return []

    # Scale to exact 100 using largest remainder
    exact = [r["pw"] * 100.0 / total_pw for r in merged]
    floored = [int(math.floor(x)) for x in exact]
    rem = 100 - sum(floored)
    order = sorted(range(len(merged)), key=lambda i: exact[i] - floored[i], reverse=True)
    for i in order[:rem]:
        floored[i] += 1

    rows = []
    cur = 1
    for i, r in enumerate(merged):
        span = floored[i]
        if span <= 0:
            continue
        r_copy = dict(r)
        r_copy["from"] = cur
        r_copy["to"] = cur + span - 1
        cur += span
        rows.append(r_copy)
    if rows:
        rows[-1]["to"] = 100
    return rows


def resolve_asset_ref(foundry_path, asset_map, fallback_letter):
    if foundry_path and "mystery-man.svg" not in foundry_path:
        fname = os.path.basename(foundry_path)
        if fname in asset_map:
            return asset_map[fname]
        stem = os.path.splitext(fname)[0] + ".webp"
        if stem in asset_map:
            return asset_map[stem]
    return f"tokens/Medium/{fallback_letter}.png@Letter Tokens"


def build_npc(root_cat, npc_id, actor_json, group_name, default_type, asset_map):
    sysd = actor_json["system"]
    npc_name = actor_json["name"].strip()
    is_creature = (actor_json.get("type") == "creature")
    items = actor_json.get("items", [])
    skills = [i for i in items if i["type"] == "skill"]
    psionics = [i for i in items if i["type"] == "psionic"]
    armors = [i for i in items if i["type"] == "armorgear"]
    weapons = [i for i in items if i["type"] == "weapongear"]
    missiles = [i for i in items if i["type"] == "missilegear"]
    armor_locs = [i for i in items if i["type"] == "armorlocation"]

    npc = ET.SubElement(root_cat, npc_id)
    sub_typed(npc, "group", "string", group_name)
    sub_typed(npc, "locked", "number", 1)
    sub_typed(npc, "name", "string", npc_name)
    sub_typed(npc, "nonid_name", "string", npc_name)
    sub_typed(npc, "size", "string", SIZE_BY_NAME.get(npc_name, "Medium"))
    species = (sysd.get("species") or "").strip()
    sub_typed(npc, "type", "string", species or default_type)

    letter_match = re.search(r"[a-z]", npc_name.lower())
    letter = letter_match.group(0) if letter_match else "a"

    tok_src = actor_json.get("prototypeToken", {}).get("texture", {}).get("src", "")
    img_src = actor_json.get("img", "")
    tok_ref = resolve_asset_ref(tok_src, asset_map, letter)
    pic_ref = resolve_asset_ref(img_src, asset_map, letter)
    sub_typed(npc, "token", "token", tok_ref)
    sub_typed(npc, "picture", "token", pic_ref)

    # Full-body token3Dflat if available
    flat_candidate = None
    if img_src and "-headshot" in img_src:
        flat_name = os.path.splitext(os.path.basename(img_src))[0].replace("-headshot", "") + ".webp"
        if flat_name in asset_map:
            flat_candidate = asset_map[flat_name]
    if flat_candidate:
        sub_typed(npc, "token3Dflat", "token", flat_candidate)

    # Abilities
    ab_src = sysd.get("abilities", {})
    str_v = int(ab_src.get("strength", {}).get("base", 10) or 0)
    sta_v = int(ab_src.get("stamina", {}).get("base", 10) or 0)
    wil_v = int(ab_src.get("will", {}).get("base", 10) or 0)
    end_v = int((sysd.get("endurance") or {}).get("base", 0) or round((str_v + sta_v + wil_v) / 3.0))
    move_v = round(int((sysd.get("move") or {}).get("base", 60) or 60) / 5.0)
    swim_v = int(round((str_v + sta_v) / 2.0)) if is_creature else 8

    ab_node = ET.SubElement(npc, "abilities")
    for key, title in NPC_ABILITY_KEYS:
        if key == "endurance":
            val = end_v
        elif key == "move":
            val = move_v
        elif key == "fly":
            val = 0
        elif key == "swim":
            val = swim_v
        else:
            val = int(ab_src.get(key, {}).get("base", 0) or 0)
        el = ET.SubElement(ab_node, key)
        sub_typed(el, "name", "string", title)
        if val > 0 or key in ("move", "endurance"):
            sub_typed(el, "score", "number", val)

    sub_typed(npc, "hp", "number", end_v)
    init_ml = next((int(s["system"].get("masteryLevel", 0) or 0) for s in skills if s["name"].strip().lower() == "initiative"), 50)
    if init_ml <= 0:
        init_ml = 50
    init_el = ET.SubElement(npc, "initiative")
    sub_typed(init_el, "total", "number", init_ml)

    # Map weapons to combat skills
    weapon_aspects_by_skill = {}
    for wpn in weapons:
        ws = wpn["system"]
        ask = (ws.get("assocSkill") or wpn["name"]).strip()
        asp = format_aspects_text(
            int(ws.get("blunt", 0) or 0),
            int(ws.get("edged", 0) or 0),
            int(ws.get("piercing", 0) or 0),
        )
        if asp:
            weapon_aspects_by_skill[ask.lower()] = asp

    # Strict .agent/rules/npc-and-modules.md ordering:
    # 1. Initiative, 2. Dodge, 3. Unarmed, 4. Combat skills alpha (with aspects), 5. Standard skills alpha
    init_entry = None
    dodge_entry = None
    unarmed_entry = None
    combat_entries = []
    standard_entries = []
    skill_ml_map = {}

    for sk in skills + psionics:
        sname = sk["name"].strip()
        _, _, sdisp = split_specialized_skill(sname)
        ml = int(sk["system"].get("masteryLevel", 0) or 0)
        if ml <= 0:
            continue
        skill_ml_map[sname.lower()] = ml
        skill_ml_map[sdisp.lower()] = ml
        stype = sk["system"].get("type", "Physical")
        low = sname.lower()

        if low == "initiative":
            init_entry = f"Initiative {ml}"
        elif low == "dodge":
            dodge_entry = f"Dodge {ml}"
        elif low == "unarmed":
            asp = weapon_aspects_by_skill.get("unarmed", "")
            unarmed_entry = f"Unarmed {ml} {asp}".strip()
        elif stype == "Combat" or low in weapon_aspects_by_skill:
            asp = weapon_aspects_by_skill.get(low, "")
            short_sk = re.sub(r"\s*\([^)]+\)\s*$", "", sname).strip()
            entry = f"{short_sk} {ml} {asp}".strip() if asp else f"{short_sk} {ml}"
            combat_entries.append((short_sk.lower(), entry))
        else:
            standard_entries.append((sname.lower(), f"{sname} {ml}"))

    ordered_skills = []
    if init_entry:
        ordered_skills.append(init_entry)
    if dodge_entry:
        ordered_skills.append(dodge_entry)
    if unarmed_entry:
        ordered_skills.append(unarmed_entry)
    ordered_skills.extend(e for _, e in sorted(combat_entries, key=lambda x: x[0]))
    ordered_skills.extend(e for _, e in sorted(standard_entries, key=lambda x: x[0]))
    sub_typed(npc, "skills", "string", ", ".join(ordered_skills))

    # Actions (ONLY weapongear / missilegear, never Dodge or non-attack skills)
    if weapons:
        acts_el = ET.SubElement(npc, "actions")
        missile_by_skill = {}
        for ms in missiles:
            missile_by_skill.setdefault((ms["system"].get("assocSkill") or "").lower(), []).append(ms)

        for act_idx, wpn in enumerate(weapons, 1):
            ws = wpn["system"]
            ask = (ws.get("assocSkill") or wpn["name"]).strip()
            base_ml = skill_ml_map.get(ask.lower())
            if base_ml is None:
                _, _, disp = split_specialized_skill(ask)
                base_ml = skill_ml_map.get(disp.lower(), 50)
            aml = base_ml + int(ws.get("attack", 0) or 0)
            dml = base_ml + int(ws.get("defense", 0) or 0)
            asp = format_aspects_text(
                int(ws.get("blunt", 0) or 0),
                int(ws.get("edged", 0) or 0),
                int(ws.get("piercing", 0) or 0),
            )
            desc_parts = [f"Melee AML: {aml}, DML: {dml}" + (f", Aspects: {asp}" if asp else "")]

            matched_ms = missile_by_skill.get(ask.lower(), [])
            if matched_ms:
                msys = matched_ms[0]["system"]
                r_imp = int((msys.get("impact") or {}).get("short", 6) or 6)
                r_asp = (msys.get("weaponAspect") or "P")[0].upper()
                desc_parts.append(f"Ranged AML: {base_ml}, Aspects: {r_imp}{r_asp}")

            an = ET.SubElement(acts_el, f"id-{act_idx:05d}")
            sub_typed(an, "name", "string", wpn["name"].strip())
            sub_typed(an, "desc", "string", ", ".join(desc_parts))

    # Hitlocations & Armor
    if is_creature:
        rows = build_creature_hit_rows(armor_locs)
        b_arm = rows[0]["b"] if rows else 0
        e_arm = rows[0]["e"] if rows else 0
        p_arm = rows[0]["p"] if rows else 0
        f_arm = rows[0]["f"] if rows else 0
        hl_el = ET.SubElement(npc, "hitlocations")
        sub_typed(hl_el, "armor_blunt", "number", b_arm)
        sub_typed(hl_el, "armor_edge", "number", e_arm)
        sub_typed(hl_el, "armor_fire", "number", f_arm)
        sub_typed(hl_el, "armor_point", "number", p_arm)
        trows = ET.SubElement(ET.SubElement(hl_el, "main"), "tablerows")
        for ridx, r in enumerate(rows, 1):
            row = ET.SubElement(trows, f"id-{ridx:05d}")
            sub_typed(row, "armor_blunt", "number", r["b"])
            sub_typed(row, "armor_edge", "number", r["e"])
            sub_typed(row, "armor_fire", "number", r["f"])
            sub_typed(row, "armor_point", "number", r["p"])
            sub_typed(row, "fromrange", "number", r["from"])
            sub_typed(row, "islateral", "number", r["lat"])
            sub_typed(row, "location", "string", r["loc"])
            sub_typed(row, "result", "string", r["res"])
            sub_typed(row, "torange", "number", r["to"])
    else:
        if armors:
            sub_typed(npc, "armor_worn", "string", ", ".join(sorted(a["name"] for a in armors)))
        eq_wt = 0.0
        if armors:
            inv_el = ET.SubElement(npc, "inventorylist")
            for aidx, arm in enumerate(armors, 1):
                asys = arm["system"]
                wt = float(asys.get("weight", 0) or 0)
                eq_wt += wt
                prot = asys.get("protection", {})
                inode = ET.SubElement(inv_el, f"id-{aidx:05d}")
                sub_typed(inode, "armor_blunt", "number", int(prot.get("blunt", 0) or 0))
                sub_typed(inode, "armor_coverage", "string", locations_to_coverage(asys.get("locations", [])))
                sub_typed(inode, "armor_edge", "number", int(prot.get("edged", 0) or 0))
                sub_typed(inode, "armor_fire", "number", int(prot.get("fire", 0) or 0))
                sub_typed(inode, "armor_point", "number", int(prot.get("piercing", 0) or 0))
                sub_typed(inode, "carried", "number", 2 if asys.get("isEquipped") else 1)
                sub_typed(inode, "count", "number", 1)
                sub_typed(inode, "locked", "number", 1)
                sub_typed(inode, "name", "string", arm["name"])
                sub_typed(inode, "nonid_name", "string", arm["name"])
                sub_typed(inode, "subtype", "string", asys.get("material", "Cloth"))
                sub_typed(inode, "type", "string", "Armor")
                sub_typed(inode, "weight", "number", round(wt, 2))
        for wpn in weapons:
            eq_wt += float(wpn["system"].get("weight", 0) or 0) * max(1, int(wpn["system"].get("quantity", 1) or 1))

        base_enc = round((str_v + sta_v + wil_v) / 3.0, 1)
        enc_lvl = int(eq_wt // base_enc) if base_enc > 0 else 0
        enc_el = ET.SubElement(npc, "encumbrance")
        sub_typed(enc_el, "equipped", "number", round(eq_wt, 1))
        sub_typed(enc_el, "level", "number", enc_lvl)
        sub_typed(enc_el, "load", "number", round(eq_wt, 1))
        sub_typed(enc_el, "penalty", "number", enc_lvl)
        sub_typed(enc_el, "state", "string", f"Penalty: -{enc_lvl * 5}%")

        zone_prot = compute_zone_protection(armors)
        hl_el = ET.SubElement(npc, "hitlocations")
        trows = ET.SubElement(ET.SubElement(hl_el, "main"), "tablerows")
        for ridx, r in enumerate(HUMANOID_HIT_ROWS, 1):
            zp = zone_prot.get(r["loc"], {"b": 0, "e": 0, "p": 0, "f": 0})
            row = ET.SubElement(trows, f"id-{ridx:05d}")
            sub_typed(row, "armor_blunt", "number", zp["b"])
            sub_typed(row, "armor_edge", "number", zp["e"])
            sub_typed(row, "armor_fire", "number", zp["f"])
            sub_typed(row, "armor_point", "number", zp["p"])
            sub_typed(row, "fromrange", "number", r["from"])
            if r["f_hi"] or r["t_hi"]:
                sub_typed(row, "fromrange_high", "number", r["f_hi"])
                sub_typed(row, "torange_high", "number", r["t_hi"])
            if r["f_lo"] or r["t_lo"]:
                sub_typed(row, "fromrange_low", "number", r["f_lo"])
                sub_typed(row, "torange_low", "number", r["t_lo"])
            if r["lat"]:
                sub_typed(row, "islateral", "number", 1)
            sub_typed(row, "location", "string", r["loc"])
            sub_typed(row, "result", "string", r["res"])
            sub_typed(row, "torange", "number", r["to"])

    # Text / Description
    desc_html = (sysd.get("description") or "").strip()
    bio_html = (sysd.get("biography") or "").strip()
    combined_html = "\n".join(x for x in (desc_html, bio_html) if x)
    if combined_html:
        san = FguHtmlSanitizer()
        san.feed(combined_html)
        fgu_txt = san.get_fgu_xml()
        if fgu_txt:
            set_formattedtext(npc, "text", fgu_txt)


def main():
    asset_map = sync_assets()

    root = ET.Element("root", {
        "version": "4.6",
        "dataversion": "20241002",
        "release": "8.1|CoreRPG:6",
    })
    npc_root = ET.SubElement(root, "npc")

    npc_counter = 0
    for pack_dir, cat_name, default_type in PACK_CATEGORIES:
        src_dir = os.path.join(UPSTREAM_PACKS, pack_dir, "_source")
        files = sorted(glob.glob(os.path.join(src_dir, "*.json")))
        actors = []
        for fp in files:
            with open(fp, "r", encoding="utf-8") as f:
                actors.append(json.load(f))
        actors.sort(key=lambda a: a.get("name", "").lower())

        cat_el = ET.SubElement(npc_root, "category", {
            "name": cat_name,
            "baseicon": "0",
            "decalicon": "0",
        })
        for act in actors:
            npc_counter += 1
            build_npc(cat_el, f"id-{npc_counter:05d}", act, cat_name, default_type, asset_map)

    tree = ET.ElementTree(root)
    ET.indent(tree, space="\t")
    tree.write(DB_PATH, encoding="utf-8", xml_declaration=True)
    print(f"Generated {DB_PATH} with {npc_counter} NPCs across {len(PACK_CATEGORIES)} categories.")
    print(f"Synced {len(os.listdir(IMAGES_DIR))} images and {len(os.listdir(TOKENS_DIR))} tokens.")


if __name__ == "__main__":
    main()
