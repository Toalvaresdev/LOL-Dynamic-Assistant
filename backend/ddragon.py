"""Riot Data Dragon synchronizer: items, champions, runesReforged, spells & local disk cache."""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Any

import httpx

from backend.models import (
    ArchetypeTag,
    CatalogItem,
    ChampionInfo,
    ChampionSpellInfo,
    CompositionTag,
    CounterTag,
    ItemStats,
    RuneNode,
    StarterItemInfo,
)
from backend.paths import get_cache_dir

logger = logging.getLogger("lol_assistant.ddragon")

DDRAGON_BASE_URL = "https://ddragon.leagueoflegends.com"
DDRAGON_IMG_URL = f"{DDRAGON_BASE_URL}/cdn/img"
VERSIONS_URL = f"{DDRAGON_BASE_URL}/api/versions.json"
DEFAULT_LOCALE = "es_MX"
DEFAULT_FALLBACK_VERSION = "15.1.1"

ALL_ARCHETYPES: list[ArchetypeTag] = [
    "AD_CARRY",
    "AD_ASSASSIN",
    "AD_BRUISER",
    "AP_MAGE",
    "AP_ASSASSIN",
    "TANK",
    "ENCHANTER_SUPPORT",
]

_HTML_TAG_RE = re.compile(r"<[^>]+>")
_WHITESPACE_RE = re.compile(r"\s+")

_STAT_PATTERNS: dict[str, list[re.Pattern[str]]] = {
    "ability_haste": [
        re.compile(r"(\d+(?:\.\d+)?)\s*(?:de\s+)?aceleraci[oó]n\s+de\s+habilidad", re.IGNORECASE),
        re.compile(r"(\d+(?:\.\d+)?)\s*ability\s+haste", re.IGNORECASE),
    ],
    "lethality": [
        re.compile(r"(\d+(?:\.\d+)?)\s*(?:de\s+)?letalidad", re.IGNORECASE),
        re.compile(r"(\d+(?:\.\d+)?)\s*lethality", re.IGNORECASE),
    ],
    "armor_pen_pct": [
        re.compile(r"(\d+(?:\.\d+)?)%\s*(?:de\s+)?penetraci[oó]n\s+de\s+armadura", re.IGNORECASE),
        re.compile(r"(\d+(?:\.\d+)?)%\s*armor\s+penetration", re.IGNORECASE),
    ],
    "magic_pen_pct": [
        re.compile(r"(\d+(?:\.\d+)?)%\s*(?:de\s+)?penetraci[oó]n\s+m[aá]gica", re.IGNORECASE),
        re.compile(r"(\d+(?:\.\d+)?)%\s*magic\s+penetration", re.IGNORECASE),
    ],
    "magic_pen_flat": [
        re.compile(r"(\d+(?:\.\d+)?)\s*(?:de\s+)?penetraci[oó]n\s+m[aá]gica(?!\s*%)", re.IGNORECASE),
        re.compile(r"(\d+(?:\.\d+)?)\s*magic\s+penetration(?!\s*%)", re.IGNORECASE),
    ],
    "tenacity": [
        re.compile(r"(\d+(?:\.\d+)?)%\s*(?:de\s+)?tenacidad", re.IGNORECASE),
        re.compile(r"(\d+(?:\.\d+)?)%\s*tenacity", re.IGNORECASE),
    ],
    "omnivamp": [
        re.compile(r"(\d+(?:\.\d+)?)%\s*(?:de\s+)?omnivampirismo", re.IGNORECASE),
        re.compile(r"(\d+(?:\.\d+)?)%\s*omnivamp", re.IGNORECASE),
    ],
    "heal_shield_power": [
        re.compile(r"(\d+(?:\.\d+)?)%\s*(?:de\s+)?poder\s+de\s+curaci[oó]n\s+y\s+escudo", re.IGNORECASE),
        re.compile(r"(\d+(?:\.\d+)?)%\s*heal\s+and\s+shield\s+power", re.IGNORECASE),
    ],
}

_KNOWN_HEALING_COUNTERS = {3123, 3916, 3076, 3033, 6609, 3165, 3075}
_KNOWN_ANTI_TANK_ITEMS = {
    3035, 3036, 3033, 6694, 3071, 3153, 6653, 3135, 3137, 4630, 3302, 6692, 3124,
}
_KNOWN_TENACITY_ITEMS = {3111, 3053, 3091, 3140, 3139, 3102, 3814, 3222}

SUPPORT_QUEST_ITEM_IDS = {
    3865,  # Atlas Mundial
    3866,  # Brújula Rúnica
    3867,  # Recompensa de Mundos
    3869,  # Oposición Celestial
    3870,  # Tejesueños
    3871,  # Canción de Sangre
    3876,  # Trineo del Solsticio
    3877,  # Púa de Reino de Zaz'Zak
}

_SUPPORT_ECONOMY_ITEM_IDS = {
    3222, 3190, 3109, 3050, 3107, 3504, 6616, 6617, 6620, 2065, 4005, 3011, 3916, 3165, 3076,
}

_UNIVERSAL_DEFENSIVE_ITEM_IDS = {3157, 3026}

# Standard Min 0:00 starter items (500g budget)
_STARTER_ITEM_FALLBACKS: dict[int, tuple[str, int]] = {
    1055: ("Espada de Doran", 450),
    1054: ("Escudo de Doran", 450),
    1056: ("Anillo de Doran", 400),
    2003: ("Poción de Vida", 50),
    3865: ("Atlas Mundial", 400),
    1101: ("Cría de Garraígnea", 450),
    1102: ("Cría de Brisa", 450),
    1103: ("Cría de Pisotón", 450),
    3070: ("Lágrima de la Diosa", 400),
    1082: ("Sello Oscuro", 350),
    1036: ("Espada Larga", 350),
}

# Stat Shards (Season 14/15 official IDs + icons)
STAT_SHARDS: dict[int, tuple[str, str]] = {
    5008: ("+9 Fuerza Adaptable", "perk-images/StatMods/StatModsAdaptiveForceIcon.png"),
    5005: ("+10% Vel. Ataque", "perk-images/StatMods/StatModsAttackSpeedIcon.png"),
    5007: ("+8 Aceleración", "perk-images/StatMods/StatModsCDRScalingIcon.png"),
    5010: ("+2% Vel. Movimiento", "perk-images/StatMods/StatModsMovementSpeedIcon.png"),
    5011: ("+65 Vida Plana", "perk-images/StatMods/StatModsHealthPlusIcon.png"),
    5001: ("+10-180 Vida Prog.", "perk-images/StatMods/StatModsHealthScalingIcon.png"),
    5013: ("+10% Tenacidad", "perk-images/StatMods/StatModsTenacityIcon.png"),
}

_EXPLICIT_ITEM_ARCHETYPES: dict[int, list[ArchetypeTag]] = {
    3123: ["AD_CARRY", "AD_ASSASSIN", "AD_BRUISER"],  # Llamado del Verdugo
    3033: ["AD_CARRY"],  # Recordatorio Mortal
    6609: ["AD_ASSASSIN", "AD_BRUISER"],  # Sierraespada Quimopunk
    3916: ["AP_MAGE", "AP_ASSASSIN", "ENCHANTER_SUPPORT"],  # Orbe del Olvido
    3165: ["AP_MAGE", "AP_ASSASSIN", "ENCHANTER_SUPPORT"],  # Morellonomicón
    3076: ["TANK"],  # Chaleco de Zarzas
    3075: ["TANK"],  # Cota de Espinas (solo Tanques!)
    3035: ["AD_CARRY", "AD_ASSASSIN", "AD_BRUISER"],  # Último Suspiro
    3036: ["AD_CARRY"],  # Recuerdos de Lord Dominik
    6694: ["AD_ASSASSIN", "AD_BRUISER"],  # Rencor de Serylda
    3071: ["AD_BRUISER", "AD_ASSASSIN"],  # Cuchilla Oscura
    3153: ["AD_CARRY", "AD_BRUISER"],  # Espada del Rey Arruinado
    3302: ["AD_CARRY", "AD_BRUISER"],  # Terminus
    4630: ["AP_MAGE", "AP_ASSASSIN"],
    3135: ["AP_MAGE", "AP_ASSASSIN"],
    3137: ["AP_MAGE", "AP_ASSASSIN", "ENCHANTER_SUPPORT"],
    6653: ["AP_MAGE", "AP_ASSASSIN"],
    3155: ["AD_CARRY", "AD_ASSASSIN", "AD_BRUISER"],  # Sorbechizos
    3156: ["AD_CARRY", "AD_ASSASSIN", "AD_BRUISER"],  # Fauces de Malmortius
    3140: ["AD_CARRY", "AD_ASSASSIN", "AD_BRUISER"],  # Fajín de Mercurio
    3139: ["AD_CARRY", "AD_BRUISER"],  # Cimitarra Mercurial
    3091: ["AD_CARRY", "AD_BRUISER"],  # Al Filo de la Cordura
    3814: ["AD_ASSASSIN"],  # Filo de la Noche
    6699: ["AD_ASSASSIN"],  # Cicloespada Voltaica
    6692: ["AD_ASSASSIN", "AD_BRUISER"],  # Eclipse
    6697: ["AD_ASSASSIN"],  # Arrogancia / Hubris
    6698: ["AD_ASSASSIN"],  # Hidra Profana
    3142: ["AD_ASSASSIN"],  # Espada Fantasma de Youmuu
    6701: ["AD_ASSASSIN"],  # Oportunidad
    3053: ["AD_BRUISER", "TANK"],  # Guantelete de Sterak
    4632: ["AP_MAGE", "AP_ASSASSIN", "ENCHANTER_SUPPORT"],
    3102: ["AP_MAGE", "AP_ASSASSIN", "ENCHANTER_SUPPORT"],
    3222: ["ENCHANTER_SUPPORT"],
    3026: ["AD_CARRY", "AD_ASSASSIN", "AD_BRUISER"],  # Ángel Guardián
    6333: ["AD_BRUISER", "AD_ASSASSIN"],  # Danza de la Muerte
    2421: ["AP_MAGE", "AP_ASSASSIN", "ENCHANTER_SUPPORT"],
    3157: ["AP_MAGE", "AP_ASSASSIN", "ENCHANTER_SUPPORT"],
    3082: ["TANK"],
    3143: ["TANK"],
    3110: ["TANK"],
    3068: ["TANK"],
    2504: ["TANK"],
    3065: ["TANK", "AD_BRUISER"],
    4401: ["TANK"],
    3190: ["ENCHANTER_SUPPORT", "TANK"],
    3109: ["TANK", "ENCHANTER_SUPPORT"],
    3050: ["TANK", "ENCHANTER_SUPPORT"],
    3047: list(ALL_ARCHETYPES),
    3111: list(ALL_ARCHETYPES),
}

_HYBRID_CHAMPION_PROFILES: dict[str, list[ArchetypeTag]] = {
    "kaisa": ["AD_CARRY", "AP_MAGE", "AP_ASSASSIN"],
    "ezreal": ["AD_CARRY", "AP_MAGE"],
    "udyr": ["AD_BRUISER", "AP_MAGE", "TANK"],
    "shyvana": ["AD_BRUISER", "AP_MAGE", "TANK"],
    "volibear": ["AD_BRUISER", "AP_MAGE", "TANK"],
    "varus": ["AD_CARRY", "AP_MAGE"],
    "kogmaw": ["AD_CARRY", "AP_MAGE"],
    "twitch": ["AD_CARRY", "AP_MAGE"],
    "kayle": ["AP_MAGE", "AD_CARRY"],
    "jax": ["AD_BRUISER", "AP_MAGE"],
    "katarina": ["AP_ASSASSIN", "AD_BRUISER"],
    "akali": ["AP_ASSASSIN", "AP_MAGE"],
    "warwick": ["AD_BRUISER", "TANK", "AP_MAGE"],
    "shaco": ["AD_CARRY", "AP_ASSASSIN", "AP_MAGE"],
    "malphite": ["TANK", "AP_MAGE"],
    "chogath": ["TANK", "AP_MAGE"],
    "gragas": ["AP_MAGE", "TANK"],
    "senna": ["AD_CARRY", "ENCHANTER_SUPPORT"],
    "seraphine": ["ENCHANTER_SUPPORT", "AP_MAGE"],
    "lux": ["AP_MAGE", "ENCHANTER_SUPPORT"],
    "morgana": ["AP_MAGE", "ENCHANTER_SUPPORT"],
    "karma": ["ENCHANTER_SUPPORT", "AP_MAGE"],
    "lulu": ["ENCHANTER_SUPPORT", "AP_MAGE"],
    "soraka": ["ENCHANTER_SUPPORT"],
    "nami": ["ENCHANTER_SUPPORT"],
    "sona": ["ENCHANTER_SUPPORT"],
    "milio": ["ENCHANTER_SUPPORT"],
    "yuumi": ["ENCHANTER_SUPPORT"],
    "janna": ["ENCHANTER_SUPPORT"],
    "leona": ["TANK"],
    "nautilus": ["TANK"],
    "thresh": ["TANK"],
    "alistar": ["TANK"],
    "braum": ["TANK"],
}

# Curated composition tags for key draft picks
_COMP_TAG_OVERRIDES: dict[str, list[CompositionTag]] = {
    "ahri": ["AP", "CC", "POKE"],
    "syndra": ["AP", "CC", "POKE"],
    "orianna": ["AP", "CC", "PEEL", "POKE"],
    "lux": ["AP", "CC", "POKE"],
    "lissandra": ["AP", "CC", "ENGAGE", "PEEL"],
    "galio": ["AP", "TANK", "CC", "ENGAGE", "PEEL"],
    "vex": ["AP", "CC", "PEEL"],
    "brand": ["AP", "POKE"],
    "morgana": ["AP", "CC", "PEEL"],
    "ornn": ["TANK", "CC", "ENGAGE"],
    "malphite": ["AP", "TANK", "CC", "ENGAGE"],
    "shen": ["TANK", "CC", "PEEL"],
    "darius": ["AD", "TANK"],
    "aatrox": ["AD", "TANK", "CC"],
    "garen": ["AD", "TANK"],
    "jax": ["AD", "CC"],
    "amumu": ["AP", "TANK", "CC", "ENGAGE"],
    "sejuani": ["TANK", "CC", "ENGAGE"],
    "vi": ["AD", "CC", "ENGAGE"],
    "jarvaniv": ["AD", "TANK", "CC", "ENGAGE"],
    "lillia": ["AP", "CC", "POKE"],
    "diana": ["AP", "ENGAGE"],
    "leesin": ["AD", "ENGAGE"],
    "jinx": ["AD", "POKE"],
    "caitlyn": ["AD", "POKE"],
    "ezreal": ["AD", "AP", "POKE"],
    "kaisa": ["AD", "AP"],
    "ashe": ["AD", "CC", "ENGAGE", "POKE"],
    "xayah": ["AD", "PEEL"],
    "vayne": ["AD"],
    "janna": ["AP", "CC", "PEEL"],
    "lulu": ["AP", "CC", "PEEL"],
    "braum": ["TANK", "CC", "PEEL"],
    "leona": ["TANK", "CC", "ENGAGE"],
    "nautilus": ["TANK", "CC", "ENGAGE"],
    "thresh": ["TANK", "CC", "ENGAGE", "PEEL"],
    "soraka": ["AP", "PEEL"],
    "nami": ["AP", "CC", "PEEL"],
    "zed": ["AD"],
    "yasuo": ["AD", "CC"],
}

_EXCLUDED_TAGS = {"Consumable", "Trinket", "Vision", "Jungle", "Lane"}
_BOOTS_IDS = {1001, 2422, 3006, 3008, 3009, 3020, 3047, 3111, 3117, 3158, 3010, 3013}
# Season 15/16 Tier 3 Feats-of-Strength boot upgrades (only unlockable conditionally; never normal shop picks)
FEATS_TIER3_BOOTS_IDS = {3168, 3170, 3171, 3172, 3173, 3174, 3175, 3176}
# Complete set of Tier 2 + Tier 3 upgraded boots so owning any upgraded boot stops further boot recommendations
UPGRADED_BOOTS_IDS = {3006, 3008, 3009, 3010, 3013, 3020, 3047, 3111, 3117, 3158} | FEATS_TIER3_BOOTS_IDS


def _strip_html(raw_html: str) -> str:
    text = _HTML_TAG_RE.sub(" ", raw_html or "")
    return _WHITESPACE_RE.sub(" ", text).strip()


def _extract_stats_block(raw_description: str) -> str:
    match = re.search(r"<stats>(.*?)</stats>", raw_description or "", re.IGNORECASE | re.DOTALL)
    if match:
        return _strip_html(match.group(1))
    return _strip_html(raw_description)


def _normalize_key(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (value or "").lower())


def classify_champion_archetypes(
    champ_id: str,
    tags: list[str],
    attack: int,
    magic: int,
    defense: int,
) -> tuple[ArchetypeTag, list[ArchetypeTag]]:
    """Map a champion's Data Dragon tags and base info stats to compatible build archetypes."""
    norm = _normalize_key(champ_id)
    if norm in _HYBRID_CHAMPION_PROFILES:
        profiles = list(_HYBRID_CHAMPION_PROFILES[norm])
        return profiles[0], profiles

    tag_set = set(tags)
    primary_tag = tags[0] if tags else ""
    compatible: list[ArchetypeTag] = []

    def add(arch: ArchetypeTag) -> None:
        if arch not in compatible:
            compatible.append(arch)

    if primary_tag == "Marksman":
        add("AD_CARRY")
        if magic >= 6:
            add("AP_MAGE")
    elif primary_tag == "Mage":
        if "Assassin" in tag_set:
            add("AP_ASSASSIN")
            add("AP_MAGE")
        else:
            add("AP_MAGE")
            if "Support" in tag_set:
                add("ENCHANTER_SUPPORT")
    elif primary_tag == "Assassin":
        if magic > attack:
            add("AP_ASSASSIN")
            add("AP_MAGE")
        else:
            add("AD_ASSASSIN")
            add("AD_BRUISER")
    elif primary_tag == "Tank":
        add("TANK")
        if "Fighter" in tag_set and attack >= 6:
            add("AD_BRUISER")
        elif magic >= 7:
            add("AP_MAGE")
    elif primary_tag == "Fighter":
        if magic >= 7 and magic > attack:
            add("AP_MAGE")
            add("AD_BRUISER")
        else:
            add("AD_BRUISER")
            if "Tank" in tag_set or defense >= 7:
                add("TANK")
            if "Assassin" in tag_set or attack >= 9:
                add("AD_CARRY")
    elif primary_tag == "Support":
        if "Tank" in tag_set or defense >= 7:
            add("TANK")
            add("ENCHANTER_SUPPORT")
        else:
            add("ENCHANTER_SUPPORT")
            if "Mage" in tag_set or magic >= 7:
                add("AP_MAGE")
    else:
        if defense >= 7 and defense >= max(attack, magic):
            add("TANK")
        elif magic > attack:
            add("AP_MAGE")
        else:
            add("AD_BRUISER")

    if not compatible:
        compatible.append("AD_BRUISER")

    return compatible[0], compatible


def classify_champion_comp_tags(
    champ_id: str,
    tags: list[str],
    attack: int,
    magic: int,
    defense: int,
) -> list[CompositionTag]:
    """Derive team-composition tags (AD, AP, TANK, CC, ENGAGE, POKE, PEEL)."""
    norm = _normalize_key(champ_id)
    if norm in _COMP_TAG_OVERRIDES:
        return list(_COMP_TAG_OVERRIDES[norm])

    comp: list[CompositionTag] = []

    def add(tag: CompositionTag) -> None:
        if tag not in comp:
            comp.append(tag)

    tag_set = set(tags)
    if attack >= magic or "Marksman" in tag_set:
        add("AD")
    if magic >= 6 or "Mage" in tag_set:
        add("AP")
    if "Tank" in tag_set or defense >= 7:
        add("TANK")
        add("CC")
        add("ENGAGE")
    if "Mage" in tag_set:
        add("POKE")
        add("CC")
    if "Support" in tag_set:
        add("PEEL")
        add("CC")
    return comp or ["AD"]


class DataDragonService:
    """Downloads, caches, and indexes Riot Data Dragon items, champions, runes, and spells."""

    def __init__(
        self,
        cache_dir: Path | None = None,
        locale: str = DEFAULT_LOCALE,
    ) -> None:
        self.cache_dir = cache_dir or get_cache_dir()
        self.locale = locale
        self.version: str = DEFAULT_FALLBACK_VERSION
        self.items: dict[int, CatalogItem] = {}
        self._raw_item_names: dict[int, tuple[str, int]] = dict(_STARTER_ITEM_FALLBACKS)
        self.champions: dict[str, ChampionInfo] = {}
        self._champion_lookup: dict[str, ChampionInfo] = {}
        self._champion_by_key: dict[int, ChampionInfo] = {}
        self.runes: dict[int, RuneNode] = {}
        self.rune_trees: dict[int, RuneNode] = {}
        self._spell_cache: dict[str, dict[str, ChampionSpellInfo]] = {}
        self._is_synced: bool = False

    async def sync(self) -> None:
        """Synchronize with Riot Data Dragon, using local cache whenever possible."""
        self.cache_dir.mkdir(parents=True, exist_ok=True)

        latest_version = await self._fetch_latest_version()
        if latest_version:
            self.version = latest_version
        else:
            cached_version = self._read_cached_version()
            if cached_version:
                self.version = cached_version
                logger.warning("Using cached Data Dragon version %s (offline fallback)", self.version)

        item_json = await self._load_or_fetch_json(
            cache_filename=f"item_{self.version}_{self.locale}.json",
            url=f"{DDRAGON_BASE_URL}/cdn/{self.version}/data/{self.locale}/item.json",
        )
        champion_json = await self._load_or_fetch_json(
            cache_filename=f"champion_{self.version}_{self.locale}.json",
            url=f"{DDRAGON_BASE_URL}/cdn/{self.version}/data/{self.locale}/champion.json",
        )
        runes_json = await self._load_or_fetch_json(
            cache_filename=f"runesReforged_{self.version}_{self.locale}.json",
            url=f"{DDRAGON_BASE_URL}/cdn/{self.version}/data/{self.locale}/runesReforged.json",
        )

        if item_json:
            self._index_items(item_json)
            self._write_cached_version(self.version)
        else:
            logger.warning("Failed to load item.json; using built-in fallback catalog.")
            self._load_builtin_fallback_items()

        if champion_json:
            self._index_champions(champion_json)
        else:
            logger.warning("Failed to load champion.json; using built-in fallback champions.")
            self._load_builtin_fallback_champions()

        if isinstance(runes_json, list):
            self._index_runes(runes_json)
        else:
            logger.warning("Failed to load runesReforged.json; using built-in fallback runes.")
            self._load_builtin_fallback_runes()

        self._is_synced = True
        logger.info(
            "Data Dragon ready: patch=%s, items=%d, champions=%d, runes=%d",
            self.version,
            len(self.items),
            len(self.champions),
            len(self.runes),
        )

    async def _fetch_latest_version(self) -> str | None:
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.get(VERSIONS_URL)
                resp.raise_for_status()
                versions = resp.json()
                if isinstance(versions, list) and versions:
                    return str(versions[0])
        except Exception as exc:
            logger.warning("Could not fetch Data Dragon versions.json: %s", exc)
        return None

    async def _load_or_fetch_json(self, cache_filename: str, url: str) -> Any:
        cache_path = self.cache_dir / cache_filename
        if cache_path.exists():
            try:
                return json.loads(cache_path.read_text(encoding="utf-8"))
            except Exception as exc:
                logger.warning("Corrupt cache file %s, re-downloading: %s", cache_path, exc)

        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.get(url)
                resp.raise_for_status()
                payload = resp.json()
                cache_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
                return payload
        except Exception as exc:
            logger.warning("Failed downloading %s: %s", url, exc)

        prefix = cache_filename.split("_")[0]
        existing = sorted(self.cache_dir.glob(f"{prefix}_*_{self.locale}.json"), reverse=True)
        for fallback_file in existing:
            try:
                logger.info("Falling back to cached file %s", fallback_file.name)
                return json.loads(fallback_file.read_text(encoding="utf-8"))
            except Exception:
                continue
        return None

    def _read_cached_version(self) -> str | None:
        version_file = self.cache_dir / "version.json"
        if version_file.exists():
            try:
                data = json.loads(version_file.read_text(encoding="utf-8"))
                return data.get("version")
            except Exception:
                return None
        return None

    def _write_cached_version(self, version: str) -> None:
        version_file = self.cache_dir / "version.json"
        try:
            version_file.write_text(json.dumps({"version": version}), encoding="utf-8")
        except Exception as exc:
            logger.warning("Could not persist cached version.json: %s", exc)

    def _index_items(self, raw_payload: dict[str, Any]) -> None:
        data: dict[str, Any] = raw_payload.get("data", {})
        indexed: dict[int, CatalogItem] = {}

        for raw_id, entry in data.items():
            try:
                item_id = int(raw_id)
            except ValueError:
                continue

            if item_id >= 10000 or item_id in FEATS_TIER3_BOOTS_IDS:
                continue

            gold = entry.get("gold", {})
            gold_total = int(gold.get("total", 0))
            self._raw_item_names[item_id] = (str(entry.get("name", f"Item {item_id}")), gold_total)

            maps = entry.get("maps", {})
            if maps.get("11") is not True:
                continue

            is_support_quest = item_id in SUPPORT_QUEST_ITEM_IDS
            if not is_support_quest:
                if not gold.get("purchasable", False):
                    continue
                if entry.get("inStore") is False:
                    continue
                if entry.get("requiredAlly") or entry.get("requiredChampion"):
                    continue
                if entry.get("consumed"):
                    continue

            tags: list[str] = list(entry.get("tags", []))
            if not is_support_quest and (any(t in _EXCLUDED_TAGS for t in tags) or "GoldPer" in tags):
                continue

            if not is_support_quest and gold_total <= 0:
                continue

            from_ids = [int(x) for x in entry.get("from", []) if str(x).isdigit()]
            into_ids = [int(x) for x in entry.get("into", []) if str(x).isdigit() and int(x) < 10000]
            depth = int(entry.get("depth", 1))
            is_boots = ("Boots" in tags) or (item_id in _BOOTS_IDS)

            raw_desc = str(entry.get("description", ""))
            clean_desc = _strip_html(raw_desc)
            plaintext = str(entry.get("plaintext", ""))

            stats = self._parse_item_stats(entry.get("stats", {}), raw_desc)
            counters = [] if is_support_quest else self._detect_counters(item_id, stats, clean_desc, plaintext, tags)
            is_support_item = is_support_quest or (item_id in _SUPPORT_ECONOMY_ITEM_IDS) or (
                stats.heal_shield_power > 0 and gold_total <= 2600
            )
            archetypes = self._detect_item_archetypes(
                item_id=item_id,
                stats=stats,
                tags=tags,
                is_boots=is_boots,
                is_support_item=is_support_item,
                gold_total=gold_total,
            )

            is_complete = (not is_support_quest) and (
                (len(into_ids) == 0 and gold_total >= 2000) or (is_boots and depth >= 2)
            )

            indexed[item_id] = CatalogItem(
                id=item_id,
                name=str(entry.get("name", f"Item {item_id}")),
                gold_total=gold_total,
                gold_base=int(gold.get("base", gold_total)),
                purchasable=bool(gold.get("purchasable", False)),
                from_items=from_ids,
                into_items=into_ids,
                depth=depth,
                is_boots=is_boots,
                is_complete=is_complete,
                is_support_item=is_support_item,
                is_universal_defensive=item_id in _UNIVERSAL_DEFENSIVE_ITEM_IDS,
                tags=tags,
                stats=stats,
                counters=counters,
                archetypes=archetypes,
                icon_url=self.get_item_icon_url(item_id),
                plaintext=plaintext,
                description_clean=clean_desc,
            )

        self.items = indexed

    def _parse_item_stats(self, raw_stats: dict[str, Any], raw_desc: str) -> ItemStats:
        stats_text = _extract_stats_block(raw_desc)
        extracted: dict[str, float] = {}
        for key, patterns in _STAT_PATTERNS.items():
            for pattern in patterns:
                match = pattern.search(stats_text)
                if match:
                    extracted[key] = float(match.group(1))
                    break

        return ItemStats(
            ad=float(raw_stats.get("FlatPhysicalDamageMod", 0.0)),
            ap=float(raw_stats.get("FlatMagicDamageMod", 0.0)),
            armor=float(raw_stats.get("FlatArmorMod", 0.0)),
            mr=float(raw_stats.get("FlatSpellBlockMod", 0.0)),
            health=float(raw_stats.get("FlatHPPoolMod", 0.0)),
            attack_speed=float(raw_stats.get("PercentAttackSpeedMod", 0.0)) * 100.0,
            crit_chance=float(raw_stats.get("FlatCritChanceMod", 0.0)) * 100.0,
            lifesteal=float(raw_stats.get("PercentLifeStealMod", 0.0)) * 100.0,
            omnivamp=extracted.get("omnivamp", 0.0),
            lethality=extracted.get("lethality", 0.0),
            armor_pen_pct=extracted.get("armor_pen_pct", 0.0),
            magic_pen_flat=extracted.get("magic_pen_flat", 0.0),
            magic_pen_pct=extracted.get("magic_pen_pct", 0.0),
            ability_haste=extracted.get("ability_haste", 0.0),
            tenacity=extracted.get("tenacity", 0.0),
            heal_shield_power=extracted.get("heal_shield_power", 0.0),
            move_speed=float(raw_stats.get("FlatMovementSpeedMod", 0.0)),
        )

    def _detect_counters(
        self,
        item_id: int,
        stats: ItemStats,
        clean_desc: str,
        plaintext: str,
        tags: list[str],
    ) -> list[CounterTag]:
        counters: list[CounterTag] = []
        text = f"{clean_desc} {plaintext}".lower()

        if (
            item_id in _KNOWN_HEALING_COUNTERS
            or "heridas graves" in text
            or "grievous wounds" in text
        ):
            counters.append("HEALING")

        if (
            item_id in _KNOWN_ANTI_TANK_ITEMS
            or stats.armor_pen_pct >= 15.0
            or stats.magic_pen_pct >= 15.0
            or "vida máxima del objetivo" in text
            or "vida maxima del objetivo" in text
            or "target's max health" in text
            or "penetración de armadura" in text
            or "penetracion de armadura" in text
            or "reduce la armadura" in text
            or (("penetración mágica" in text or "penetracion magica" in text) and "%" in text)
        ):
            counters.append("ANTI_TANK")

        if (
            stats.armor >= 20.0
            or "Armor" in tags
            or item_id in {3047, 3157, 3026, 6333, 3190, 3109, 3050}
        ):
            counters.append("VS_AD")

        if (
            stats.mr >= 20.0
            or "SpellBlock" in tags
            or item_id in {3111, 3156, 3155, 3102, 3091, 2504, 3190, 3222}
        ):
            counters.append("VS_AP")

        if (
            item_id in _KNOWN_TENACITY_ITEMS
            or stats.tenacity > 0.0
            or "tenacidad" in text
            or "tenacity" in text
            or "elimina todas las debilitaciones" in text
            or "control de masas" in text
            or "escudo de hechizos" in text
            or "spell shield" in text
        ):
            counters.append("TENACITY")

        return counters

    def _detect_item_archetypes(
        self,
        item_id: int,
        stats: ItemStats,
        tags: list[str],
        is_boots: bool,
        is_support_item: bool,
        gold_total: int,
    ) -> list[ArchetypeTag]:
        if item_id in _EXPLICIT_ITEM_ARCHETYPES:
            return list(_EXPLICIT_ITEM_ARCHETYPES[item_id])

        if is_boots:
            if stats.attack_speed > 0:
                return ["AD_CARRY", "AD_BRUISER"]
            if stats.magic_pen_flat > 0:
                return ["AP_MAGE", "AP_ASSASSIN"]
            return list(ALL_ARCHETYPES)

        result: list[ArchetypeTag] = []

        def add(arch: ArchetypeTag) -> None:
            if arch not in result:
                result.append(arch)

        has_ad = (
            stats.ad > 0
            or stats.lethality > 0
            or stats.crit_chance > 0
            or stats.attack_speed > 0
            or stats.armor_pen_pct > 0
            or stats.lifesteal > 0
        )
        has_ap = stats.ap > 0 or stats.magic_pen_pct > 0 or stats.magic_pen_flat > 0
        has_tank = stats.armor > 0 or stats.mr > 0 or stats.health >= 250

        if stats.heal_shield_power > 0 or (is_support_item and not has_ad):
            add("ENCHANTER_SUPPORT")
            if has_tank and not has_ap:
                add("TANK")
            if has_ap and stats.ap >= 55:
                add("AP_MAGE")
            return result

        if has_ap and not has_ad:
            add("AP_MAGE")
            add("AP_ASSASSIN")
            if gold_total <= 2600 or "ManaRegen" in tags or stats.ability_haste >= 15:
                add("ENCHANTER_SUPPORT")
            return result

        if has_ad and not has_ap:
            if stats.crit_chance > 0 or stats.attack_speed >= 25:
                add("AD_CARRY")
            if stats.lethality > 0:
                add("AD_ASSASSIN")
                add("AD_CARRY")
            if stats.health > 0 or stats.armor > 0 or stats.mr > 0 or stats.omnivamp > 0:
                add("AD_BRUISER")
                if stats.ad >= 25 and stats.health == 0:
                    add("AD_CARRY")
                    add("AD_ASSASSIN")
            if not result:
                add("AD_CARRY")
                add("AD_ASSASSIN")
                add("AD_BRUISER")
            return result

        if has_ad and has_ap:
            add("AD_CARRY")
            add("AP_MAGE")
            add("AP_ASSASSIN")
            return result

        if has_tank:
            add("TANK")
            if gold_total <= 2500 and (stats.armor > 0 or stats.mr > 0):
                add("ENCHANTER_SUPPORT")
            return result

        return list(ALL_ARCHETYPES)

    def _index_champions(self, raw_payload: dict[str, Any]) -> None:
        data: dict[str, Any] = raw_payload.get("data", {})
        champions: dict[str, ChampionInfo] = {}
        lookup: dict[str, ChampionInfo] = {}
        by_key: dict[int, ChampionInfo] = {}

        for champ_id, entry in data.items():
            info_block = entry.get("info", {})
            tags = list(entry.get("tags", []))
            attack = int(info_block.get("attack", 5))
            magic = int(info_block.get("magic", 5))
            defense = int(info_block.get("defense", 5))
            numeric_key = int(entry.get("key", 0)) if str(entry.get("key", "")).isdigit() else 0

            primary_arch, compatible_archs = classify_champion_archetypes(
                champ_id=str(champ_id),
                tags=tags,
                attack=attack,
                magic=magic,
                defense=defense,
            )
            comp_tags = classify_champion_comp_tags(
                champ_id=str(champ_id),
                tags=tags,
                attack=attack,
                magic=magic,
                defense=defense,
            )

            champ = ChampionInfo(
                id=str(champ_id),
                key=numeric_key,
                name=str(entry.get("name", champ_id)),
                tags=tags,
                attack=attack,
                magic=magic,
                defense=defense,
                primary_archetype=primary_arch,
                compatible_archetypes=compatible_archs,
                comp_tags=comp_tags,
                icon_url=self.get_champion_icon_url(str(champ_id)),
            )
            champions[champ.id] = champ
            lookup[_normalize_key(champ.id)] = champ
            lookup[_normalize_key(champ.name)] = champ
            if numeric_key > 0:
                by_key[numeric_key] = champ

        self.champions = champions
        self._champion_lookup = lookup
        self._champion_by_key = by_key

    def _index_runes(self, raw_trees: list[dict[str, Any]]) -> None:
        trees: dict[int, RuneNode] = {}
        runes: dict[int, RuneNode] = {}

        for tree in raw_trees:
            tree_id = int(tree.get("id", 0))
            tree_node = RuneNode(
                id=tree_id,
                name=str(tree.get("name", f"Tree {tree_id}")),
                icon_url=f"{DDRAGON_IMG_URL}/{tree.get('icon', '')}",
                tree_id=tree_id,
                slot_type="tree",
            )
            trees[tree_id] = tree_node

            slots = tree.get("slots", [])
            for slot_idx, slot in enumerate(slots):
                for rune in slot.get("runes", []):
                    rune_id = int(rune.get("id", 0))
                    runes[rune_id] = RuneNode(
                        id=rune_id,
                        name=str(rune.get("name", f"Rune {rune_id}")),
                        icon_url=f"{DDRAGON_IMG_URL}/{rune.get('icon', '')}",
                        tree_id=tree_id,
                        slot_type="keystone" if slot_idx == 0 else "rune",
                    )

        for shard_id, (label, icon_path) in STAT_SHARDS.items():
            runes[shard_id] = RuneNode(
                id=shard_id,
                name=label,
                icon_url=f"{DDRAGON_IMG_URL}/{icon_path}",
                tree_id=None,
                slot_type="shard",
            )

        self.rune_trees = trees
        self.runes = runes

    async def get_champion_spells(self, champ_id: str) -> dict[str, ChampionSpellInfo]:
        """Fetch and cache Q/W/E spell names and icons for a specific champion."""
        champ = self.get_champion(champ_id)
        canonical_id = champ.id if champ else champ_id.replace(" ", "")

        if canonical_id in self._spell_cache:
            return self._spell_cache[canonical_id]

        raw = await self._load_or_fetch_json(
            cache_filename=f"champ_{self.version}_{canonical_id}_{self.locale}.json",
            url=f"{DDRAGON_BASE_URL}/cdn/{self.version}/data/{self.locale}/champion/{canonical_id}.json",
        )
        spells_map: dict[str, ChampionSpellInfo] = {}
        if isinstance(raw, dict):
            champ_entry = raw.get("data", {}).get(canonical_id, {})
            raw_spells = champ_entry.get("spells", [])
            keys: tuple[str, str, str] = ("Q", "W", "E")
            for idx, key in enumerate(keys):
                if idx < len(raw_spells):
                    sp = raw_spells[idx]
                    sp_id = str(sp.get("id", f"{canonical_id}{key}"))
                    img_full = sp.get("image", {}).get("full", f"{sp_id}.png")
                    spells_map[key] = ChampionSpellInfo(
                        key=key,  # type: ignore[arg-type]
                        spell_id=sp_id,
                        name=str(sp.get("name", f"Habilidad {key}")),
                        icon_url=f"{DDRAGON_BASE_URL}/cdn/{self.version}/img/spell/{img_full}",
                    )

        if not spells_map:
            # Offline fallback spell labels
            for key in ("Q", "W", "E"):
                spells_map[key] = ChampionSpellInfo(
                    key=key,  # type: ignore[arg-type]
                    spell_id=f"{canonical_id}{key}",
                    name=f"Habilidad {key}",
                    icon_url=self.get_champion_icon_url(canonical_id),
                )

        self._spell_cache[canonical_id] = spells_map
        return spells_map

    def get_rune(self, rune_id: int, slot_type: str = "rune") -> RuneNode:
        found = self.runes.get(rune_id)
        if found:
            return found.model_copy(update={"slot_type": slot_type})
        return RuneNode(
            id=rune_id,
            name=f"Runa {rune_id}",
            icon_url=f"{DDRAGON_IMG_URL}/perk-images/StatMods/StatModsAdaptiveForceIcon.png",
            slot_type=slot_type,
        )

    def get_rune_tree(self, tree_id: int) -> RuneNode:
        found = self.rune_trees.get(tree_id)
        if found:
            return found
        return RuneNode(
            id=tree_id,
            name=f"Árbol {tree_id}",
            icon_url=f"{DDRAGON_IMG_URL}/perk-images/Styles/7201_Precision.png",
            tree_id=tree_id,
            slot_type="tree",
        )

    def get_starter_item(self, item_id: int, count: int = 1) -> StarterItemInfo:
        name, cost = self._raw_item_names.get(item_id, (f"Item {item_id}", 450))
        return StarterItemInfo(
            item_id=item_id,
            name=name,
            icon_url=self.get_item_icon_url(item_id),
            cost=cost,
            count=count,
        )

    def get_item(self, item_id: int) -> CatalogItem | None:
        return self.items.get(item_id)

    def get_champion(self, name_or_id: str) -> ChampionInfo | None:
        return self._champion_lookup.get(_normalize_key(name_or_id))

    def get_champion_by_key(self, champion_key: int) -> ChampionInfo | None:
        return self._champion_by_key.get(int(champion_key))

    def get_item_icon_url(self, item_id: int) -> str:
        return f"{DDRAGON_BASE_URL}/cdn/{self.version}/img/item/{item_id}.png"

    def get_champion_icon_url(self, champ_id: str) -> str:
        return f"{DDRAGON_BASE_URL}/cdn/{self.version}/img/champion/{champ_id}.png"

    def get_summoner_icon_url(self, spell_key: str) -> str:
        return f"{DDRAGON_BASE_URL}/cdn/{self.version}/img/spell/{spell_key}.png"

    def _load_builtin_fallback_runes(self) -> None:
        tree_specs = [
            (8000, "Precisión", "perk-images/Styles/7201_Precision.png"),
            (8100, "Dominación", "perk-images/Styles/7200_Domination.png"),
            (8200, "Brujería", "perk-images/Styles/7202_Sorcery.png"),
            (8300, "Inspiración", "perk-images/Styles/7203_Whimsy.png"),
            (8400, "Valor", "perk-images/Styles/7204_Resolve.png"),
        ]
        self.rune_trees = {
            tid: RuneNode(id=tid, name=name, icon_url=f"{DDRAGON_IMG_URL}/{icon}", tree_id=tid, slot_type="tree")
            for tid, name, icon in tree_specs
        }
        rune_specs = [
            # Keystones
            (8008, 8000, "Cadencia Letal", "perk-images/Styles/Precision/LethalTempo/LethalTempoTemp.png"),
            (8010, 8000, "Conquistador", "perk-images/Styles/Precision/Conqueror/Conqueror.png"),
            (8005, 8000, "Estrategia Ofensiva", "perk-images/Styles/Precision/PressTheAttack/PressTheAttack.png"),
            (8021, 8000, "Sobre la Marcha", "perk-images/Styles/Precision/FleetFootwork/FleetFootwork.png"),
            (8112, 8100, "Electrocutar", "perk-images/Styles/Domination/Electrocute/Electrocute.png"),
            (8128, 8100, "Cosecha Oscura", "perk-images/Styles/Domination/DarkHarvest/DarkHarvest.png"),
            (8214, 8200, "Invocación: Aery", "perk-images/Styles/Sorcery/SummonAery/SummonAery.png"),
            (8229, 8200, "Cometa Arcano", "perk-images/Styles/Sorcery/ArcaneComet/ArcaneComet.png"),
            (8437, 8400, "Aliento del Agónico", "perk-images/Styles/Resolve/GraspOfTheUndying/GraspOfTheUndying.png"),
            (8439, 8400, "Réplica", "perk-images/Styles/Resolve/VeteranAftershock/VeteranAftershock.png"),
            (8465, 8400, "Guardián", "perk-images/Styles/Resolve/Guardian/Guardian.png"),
            # Minor runes
            (8009, 8000, "Concentración Profunda", "perk-images/Styles/Precision/PresenceOfMind/PresenceOfMind.png"),
            (9111, 8000, "Triunfo", "perk-images/Styles/Precision/Triumph.png"),
            (9104, 8000, "Leyenda: Celeridad", "perk-images/Styles/Precision/LegendAlacrity/LegendAlacrity.png"),
            (9105, 8000, "Leyenda: Aceleración", "perk-images/Styles/Precision/LegendHaste/LegendHaste.png"),
            (9103, 8000, "Leyenda: Linaje", "perk-images/Styles/Precision/LegendBloodline/LegendBloodline.png"),
            (8014, 8000, "Golpe de Gracia", "perk-images/Styles/Precision/CoupDeGrace/CoupDeGrace.png"),
            (8017, 8000, "Corte", "perk-images/Styles/Precision/CutDown/CutDown.png"),
            (8299, 8000, "La Última Batalla", "perk-images/Styles/Sorcery/LastStand/LastStand.png"),
            (8126, 8100, "Golpe Bajo", "perk-images/Styles/Domination/CheapShot/CheapShot.png"),
            (8139, 8100, "Sabor a Sangre", "perk-images/Styles/Domination/TasteOfBlood/GreenTerror_TasteOfBlood.png"),
            (8143, 8100, "Impacto Súbito", "perk-images/Styles/Domination/SuddenImpact/SuddenImpact.png"),
            (8140, 8100, "Recuerdos Macabros", "perk-images/Styles/Domination/GrislyMementos/GrislyMementos.png"),
            (8135, 8100, "Cazador de Tesoros", "perk-images/Styles/Domination/TreasureHunter/TreasureHunter.png"),
            (8105, 8100, "Cazador Implacable", "perk-images/Styles/Domination/RelentlessHunter/RelentlessHunter.png"),
            (8106, 8100, "Cazador Definitivo", "perk-images/Styles/Domination/UltimateHunter/UltimateHunter.png"),
            (8224, 8200, "Arcanista Axiomático", "perk-images/Styles/Sorcery/AxiomArcanist/AxiomArcanist.png"),
            (8226, 8200, "Anillo de Flujo de Maná", "perk-images/Styles/Sorcery/ManaflowBand/ManaflowBand.png"),
            (8275, 8200, "Capa del Nimbo", "perk-images/Styles/Sorcery/NimbusCloak/6361.png"),
            (8210, 8200, "Trascendencia", "perk-images/Styles/Sorcery/Transcendence/Transcendence.png"),
            (8234, 8200, "Celeridad", "perk-images/Styles/Sorcery/Celerity/CelerityTemp.png"),
            (8233, 8200, "Concentración Absoluta", "perk-images/Styles/Sorcery/AbsoluteFocus/AbsoluteFocus.png"),
            (8236, 8200, "Tormenta Creciente", "perk-images/Styles/Sorcery/GatheringStorm/GatheringStorm.png"),
            (8237, 8200, "Quemadura", "perk-images/Styles/Sorcery/Scorch/Scorch.png"),
            (8446, 8400, "Demolición", "perk-images/Styles/Resolve/Demolish/Demolish.png"),
            (8463, 8400, "Fuente de Vida", "perk-images/Styles/Resolve/FontOfLife/FontOfLife.png"),
            (8444, 8400, "Segundo Aire", "perk-images/Styles/Resolve/SecondWind/SecondWind.png"),
            (8473, 8400, "Coraza Ósea", "perk-images/Styles/Resolve/BonePlating/BonePlating.png"),
            (8429, 8400, "Acondicionamiento", "perk-images/Styles/Resolve/Conditioning/Conditioning.png"),
            (8451, 8400, "Crecimiento Excesivo", "perk-images/Styles/Resolve/Overgrowth/Overgrowth.png"),
            (8453, 8400, "Revitalizar", "perk-images/Styles/Resolve/Revitalize/Revitalize.png"),
            (8242, 8400, "Inquebrantable", "perk-images/Styles/Sorcery/Unflinching/Unflinching.png"),
            (8304, 8300, "Calzado Mágico", "perk-images/Styles/Inspiration/MagicalFootwear/MagicalFootwear.png"),
            (8345, 8300, "Entrega de Galletas", "perk-images/Styles/Inspiration/BiscuitDelivery/BiscuitDelivery.png"),
            (8347, 8300, "Perspicacia Cósmica", "perk-images/Styles/Inspiration/CosmicInsight/CosmicInsight.png"),
        ]
        self.runes = {
            rid: RuneNode(
                id=rid,
                name=name,
                icon_url=f"{DDRAGON_IMG_URL}/{icon}",
                tree_id=tid,
                slot_type="keystone" if rid in {8008, 8010, 8005, 8021, 8112, 8128, 8214, 8229, 8437, 8439, 8465} else "rune",
            )
            for rid, tid, name, icon in rune_specs
        }
        for shard_id, (label, icon_path) in STAT_SHARDS.items():
            self.runes[shard_id] = RuneNode(
                id=shard_id,
                name=label,
                icon_url=f"{DDRAGON_IMG_URL}/{icon_path}",
                tree_id=None,
                slot_type="shard",
            )

    def _load_builtin_fallback_items(self) -> None:
        fallback_specs = [
            (3865, "Atlas Mundial", 400, [], [], 1, False, False, True, ["GoldPer"], ItemStats(health=30), []),
            (3870, "Tejesueños", 400, [3865], [], 2, False, False, True, ["GoldPer"], ItemStats(health=200), []),
            (1036, "Espada Larga", 350, [], [3123, 3035, 3155], 1, False, False, False, ["Damage"], ItemStats(ad=10), []),
            (1037, "Pico", 875, [], [3033, 3036, 3139, 3026], 1, False, False, False, ["Damage"], ItemStats(ad=25), []),
            (1038, "Espadón", 1300, [], [3026, 3031], 1, False, False, False, ["Damage"], ItemStats(ad=40), []),
            (1029, "Armadura de Tela", 300, [], [3076, 3047, 3026], 1, False, False, False, ["Armor"], ItemStats(armor=15), []),
            (1033, "Manto Anulamagia", 400, [], [3155, 3140, 3111], 1, False, False, False, ["SpellBlock"], ItemStats(mr=20), ["VS_AP"]),
            (1018, "Capa de Agilidad", 600, [], [3033, 3036], 1, False, False, False, ["CriticalStrike"], ItemStats(crit_chance=15), []),
            (1052, "Tomo Amplificador", 400, [], [3916, 4630, 3157], 1, False, False, False, ["SpellDamage"], ItemStats(ap=20), []),
            (1026, "Varita Explosiva", 850, [], [3135, 6653, 3102], 1, False, False, False, ["SpellDamage"], ItemStats(ap=45), []),
            (3123, "Llamado del Verdugo", 800, [1036], [3033, 6609], 2, False, False, False, ["Damage"], ItemStats(ad=15), ["HEALING"]),
            (3035, "Último Suspiro", 1450, [1036, 1036], [3033, 3036, 6694], 2, False, False, False, ["Damage", "ArmorPenetration"], ItemStats(ad=20, armor_pen_pct=18), ["ANTI_TANK"]),
            (3155, "Sorbechizos", 1300, [1036, 1033], [3156], 2, False, False, False, ["Damage", "SpellBlock"], ItemStats(ad=25, mr=25), ["VS_AP"]),
            (3140, "Fajín de Mercurio", 1300, [1033], [3139], 2, False, False, False, ["SpellBlock"], ItemStats(mr=30), ["VS_AP", "TENACITY"]),
            (3916, "Orbe del Olvido", 800, [1052], [3165], 2, False, False, True, ["SpellDamage"], ItemStats(ap=25), ["HEALING"]),
            (3076, "Chaleco de Zarzas", 800, [1029, 1029], [3075], 2, False, False, True, ["Armor"], ItemStats(armor=30), ["HEALING", "VS_AD"]),
            (4630, "Joya de la Plaga", 1100, [1052], [3135, 3137], 2, False, False, False, ["SpellDamage", "MagicPenetration"], ItemStats(ap=25, magic_pen_pct=13), ["ANTI_TANK"]),
            (3006, "Grebas de Berserker", 1100, [], [], 2, True, True, False, ["Boots", "AttackSpeed"], ItemStats(attack_speed=25, move_speed=45), []),
            (3020, "Botas de Hechicero", 1100, [], [], 2, True, True, False, ["Boots"], ItemStats(magic_pen_flat=12, move_speed=45), []),
            (3047, "Punteras de Acero Revestidas", 1200, [1029], [], 2, True, True, False, ["Boots", "Armor"], ItemStats(armor=25, move_speed=45), ["VS_AD"]),
            (3111, "Botas de Mercurio", 1300, [1033], [], 2, True, True, False, ["Boots", "SpellBlock", "Tenacity"], ItemStats(mr=20, tenacity=30, move_speed=45), ["VS_AP", "TENACITY"]),
            (3033, "Recordatorio Mortal", 3200, [3123, 3035, 1018], [], 3, False, True, False, ["Damage", "CriticalStrike", "ArmorPenetration"], ItemStats(ad=35, crit_chance=25, armor_pen_pct=30), ["HEALING", "ANTI_TANK"]),
            (3036, "Recuerdos de Lord Dominik", 3000, [3035, 1018], [], 3, False, True, False, ["Damage", "CriticalStrike", "ArmorPenetration"], ItemStats(ad=35, crit_chance=25, armor_pen_pct=35), ["ANTI_TANK"]),
            (3156, "Fauces de Malmortius", 3100, [3155, 1037], [], 3, False, True, False, ["Damage", "SpellBlock"], ItemStats(ad=60, mr=40, ability_haste=15), ["VS_AP"]),
            (3139, "Cimitarra Mercurial", 3200, [3140, 1037], [], 3, False, True, False, ["Damage", "SpellBlock", "LifeSteal"], ItemStats(ad=40, mr=40, lifesteal=10), ["VS_AP", "TENACITY"]),
            (3026, "Ángel Guardián", 3200, [1038, 1029], [], 3, False, True, False, ["Damage", "Armor"], ItemStats(ad=55, armor=45), ["VS_AD"]),
            (3091, "Al Filo de la Cordura", 2800, [1033], [], 3, False, True, False, ["AttackSpeed", "SpellBlock", "OnHit"], ItemStats(attack_speed=50, mr=45, tenacity=20), ["VS_AP", "TENACITY"]),
            (3153, "Espada del Rey Arruinado", 3200, [1037], [], 3, False, True, False, ["Damage", "AttackSpeed", "LifeSteal", "OnHit"], ItemStats(ad=40, attack_speed=25, lifesteal=10), ["ANTI_TANK"]),
            (6609, "Sierraespada Quimopunk", 3100, [3123], [], 3, False, True, False, ["Damage", "Health"], ItemStats(ad=45, health=450, ability_haste=15), ["HEALING"]),
            (3071, "Cuchilla Oscura", 3000, [1036], [], 3, False, True, False, ["Damage", "Health"], ItemStats(ad=40, health=400, ability_haste=20), ["ANTI_TANK"]),
            (6333, "Danza de la Muerte", 3300, [1037, 1029], [], 3, False, True, False, ["Damage", "Armor"], ItemStats(ad=60, armor=50, ability_haste=15), ["VS_AD"]),
            (3053, "Guantelete de Sterak", 3200, [1037], [], 3, False, True, False, ["Health", "Tenacity"], ItemStats(health=400, tenacity=20), ["TENACITY"]),
            (3165, "Morellonomicón", 2950, [3916], [], 3, False, True, True, ["SpellDamage", "Health"], ItemStats(ap=75, health=350, ability_haste=15), ["HEALING"]),
            (6653, "Tormento de Liandry", 3000, [1052], [], 3, False, True, False, ["SpellDamage", "Health"], ItemStats(ap=70, health=300), ["ANTI_TANK"]),
            (3135, "Báculo del Vacío", 3000, [4630, 1026], [], 3, False, True, False, ["SpellDamage", "MagicPenetration"], ItemStats(ap=95, magic_pen_pct=40), ["ANTI_TANK"]),
            (3137, "Flor de la Cripta", 2850, [4630], [], 3, False, True, False, ["SpellDamage", "MagicPenetration"], ItemStats(ap=60, magic_pen_pct=30, ability_haste=15), ["ANTI_TANK"]),
            (3157, "Reloj de Arena de Zhonya", 3250, [1029, 1052], [], 3, False, True, False, ["SpellDamage", "Armor"], ItemStats(ap=105, armor=50), ["VS_AD"]),
            (3102, "Velo de la Banshee", 3000, [1033, 1052], [], 3, False, True, False, ["SpellDamage", "SpellBlock"], ItemStats(ap=105, mr=40), ["VS_AP", "TENACITY"]),
            (3075, "Cota de Espinas", 2450, [3076], [], 3, False, True, False, ["Armor", "Health"], ItemStats(armor=75, health=150), ["HEALING", "VS_AD"]),
            (3143, "Presagio de Randuin", 2700, [1029], [], 3, False, True, False, ["Armor", "Health"], ItemStats(armor=75, health=350), ["VS_AD"]),
            (2504, "Rookern Kaénico", 2900, [1033], [], 3, False, True, False, ["SpellBlock", "Health"], ItemStats(mr=80, health=400), ["VS_AP"]),
            (3222, "Bendición de Mikael", 2300, [1033], [], 3, False, True, True, ["ManaRegen"], ItemStats(health=250, ability_haste=15, heal_shield_power=12), ["TENACITY", "VS_AP"]),
            (3190, "Medallón de los Solari", 2200, [1029, 1033], [], 3, False, True, True, ["Armor", "SpellBlock"], ItemStats(health=200, armor=25, mr=25, ability_haste=10), ["VS_AD", "VS_AP"]),
            (3109, "Promesa del Caballero", 2200, [1029], [], 3, False, True, True, ["Armor", "Health"], ItemStats(health=200, armor=40, ability_haste=10), ["VS_AD"]),
            (6672, "Matakrakens", 3100, [], [], 3, False, True, False, ["Damage", "AttackSpeed"], ItemStats(ad=45, attack_speed=40), []),
            (3115, "Diente de Nashor", 3000, [1026], [], 3, False, True, False, ["SpellDamage", "AttackSpeed"], ItemStats(ap=80, attack_speed=50, ability_haste=15), []),
            (6692, "Eclipse", 2900, [], [], 3, False, True, False, ["Damage"], ItemStats(ad=60, ability_haste=15), ["ANTI_TANK"]),
            (6610, "Cielo Desgarrado", 3100, [], [], 3, False, True, False, ["Damage", "Health"], ItemStats(ad=40, health=400, ability_haste=15), []),
            (6617, "Renovador de Piedra Lunar", 2200, [], [], 3, False, True, True, ["SpellDamage", "Health"], ItemStats(ap=25, health=200, ability_haste=20, heal_shield_power=10), []),
            (6655, "Compañero de Luden", 2850, [], [], 3, False, True, False, ["SpellDamage"], ItemStats(ap=100, ability_haste=10), []),
            (4645, "Llamasombría", 3200, [], [], 3, False, True, False, ["SpellDamage", "MagicPenetration"], ItemStats(ap=110, magic_pen_flat=15), []),
            (3142, "Espada Fantasma de Youmuu", 2800, [], [], 3, False, True, False, ["Damage"], ItemStats(ad=55, lethality=18), []),
            (3068, "Égida de Fuego Solar", 2700, [], [], 3, False, True, False, ["Armor", "Health"], ItemStats(armor=50, health=350, ability_haste=10), ["VS_AD"]),
            (3110, "Corazón de Hielo", 2500, [], [], 3, False, True, False, ["Armor"], ItemStats(armor=75, ability_haste=20), ["VS_AD"]),
            (3031, "Filo del Infinito", 3600, [1038, 1037, 1018], [], 3, False, True, False, ["Damage", "CriticalStrike"], ItemStats(ad=70, crit_chance=25), []),
        ]

        items: dict[int, CatalogItem] = {}
        for (
            item_id, name, gold, from_ids, into_ids, depth, is_boots, is_complete, is_support_item, tags, stats, counters,
        ) in fallback_specs:
            self._raw_item_names[item_id] = (name, gold)
            archetypes = self._detect_item_archetypes(
                item_id=item_id, stats=stats, tags=tags, is_boots=is_boots, is_support_item=is_support_item, gold_total=gold
            )
            items[item_id] = CatalogItem(
                id=item_id,
                name=name,
                gold_total=gold,
                gold_base=gold,
                purchasable=True,
                from_items=from_ids,
                into_items=into_ids,
                depth=depth,
                is_boots=is_boots,
                is_complete=is_complete,
                is_support_item=is_support_item,
                is_universal_defensive=item_id in _UNIVERSAL_DEFENSIVE_ITEM_IDS,
                tags=tags,
                stats=stats,
                counters=counters,
                archetypes=archetypes,
                icon_url=self.get_item_icon_url(item_id),
            )
        self.items = items

    def _load_builtin_fallback_champions(self) -> None:
        fallback_champs = [
            ("Jinx", 222, "Jinx", ["Marksman"], 9, 2, 4),
            ("Kaisa", 145, "Kai'Sa", ["Marksman", "Mage"], 8, 5, 5),
            ("Ezreal", 81, "Ezreal", ["Marksman", "Mage"], 7, 6, 2),
            ("Ashe", 22, "Ashe", ["Marksman", "Support"], 7, 2, 3),
            ("Xayah", 498, "Xayah", ["Marksman"], 10, 1, 6),
            ("Caitlyn", 51, "Caitlyn", ["Marksman"], 8, 2, 2),
            ("Lulu", 117, "Lulu", ["Support", "Mage"], 4, 7, 5),
            ("Janna", 40, "Janna", ["Support", "Mage"], 3, 7, 5),
            ("Braum", 201, "Braum", ["Support", "Tank"], 3, 4, 9),
            ("Aatrox", 266, "Aatrox", ["Fighter", "Tank"], 8, 3, 4),
            ("Soraka", 16, "Soraka", ["Support", "Mage"], 2, 7, 5),
            ("Syndra", 134, "Syndra", ["Mage"], 2, 9, 3),
            ("Orianna", 61, "Orianna", ["Mage", "Support"], 4, 9, 3),
            ("Lissandra", 127, "Lissandra", ["Mage"], 2, 8, 5),
            ("Galio", 3, "Galio", ["Tank", "Mage"], 1, 6, 10),
            ("Vex", 711, "Vex", ["Mage"], 0, 0, 0),
            ("Zed", 238, "Zed", ["Assassin"], 9, 2, 2),
            ("Malphite", 54, "Malphite", ["Tank", "Fighter"], 5, 7, 9),
            ("Ahri", 103, "Ahri", ["Mage", "Assassin"], 3, 8, 4),
            ("Darius", 122, "Darius", ["Fighter", "Tank"], 9, 1, 5),
            ("Leona", 89, "Leona", ["Tank", "Support"], 4, 3, 8),
            ("DrMundo", 36, "Dr. Mundo", ["Fighter", "Tank"], 5, 6, 7),
            ("Vladimir", 8, "Vladimir", ["Mage"], 2, 8, 6),
            ("Yasuo", 157, "Yasuo", ["Fighter", "Assassin"], 8, 4, 4),
            ("Lux", 99, "Lux", ["Mage", "Support"], 2, 9, 4),
            ("Morgana", 25, "Morgana", ["Mage", "Support"], 1, 8, 6),
            ("Ornn", 516, "Ornn", ["Tank", "Fighter"], 5, 3, 9),
            ("Shen", 98, "Shen", ["Tank"], 3, 3, 9),
            ("Nautilus", 111, "Nautilus", ["Tank", "Support"], 4, 6, 6),
            ("Amumu", 32, "Amumu", ["Tank", "Mage"], 2, 8, 6),
            ("Sejuani", 113, "Sejuani", ["Tank", "Fighter"], 5, 6, 7),
            ("Vi", 254, "Vi", ["Fighter", "Assassin"], 8, 3, 5),
            ("JarvanIV", 59, "Jarvan IV", ["Tank", "Fighter"], 6, 2, 8),
            ("Lillia", 876, "Lillia", ["Fighter", "Mage"], 0, 10, 2),
            ("LeeSin", 64, "Lee Sin", ["Fighter", "Assassin"], 8, 3, 5),
        ]
        for cid, key, name, tags, atk, mag, defense in fallback_champs:
            primary_arch, compat_archs = classify_champion_archetypes(cid, tags, atk, mag, defense)
            comp_tags = classify_champion_comp_tags(cid, tags, atk, mag, defense)
            champ = ChampionInfo(
                id=cid,
                key=key,
                name=name,
                tags=tags,
                attack=atk,
                magic=mag,
                defense=defense,
                primary_archetype=primary_arch,
                compatible_archetypes=compat_archs,
                comp_tags=comp_tags,
                icon_url=self.get_champion_icon_url(cid),
            )
            self.champions[cid] = champ
            self._champion_lookup[_normalize_key(cid)] = champ
            self._champion_lookup[_normalize_key(name)] = champ
            self._champion_by_key[key] = champ
