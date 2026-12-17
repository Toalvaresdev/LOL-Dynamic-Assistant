"""Weighted 3-step Dynamic Build Recommendation Engine with Hybrid Archetype Detection."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from backend.ddragon import (
    SUPPORT_QUEST_ITEM_IDS,
    UPGRADED_BOOTS_IDS,
    DataDragonService,
    _normalize_key,
)
from backend.meta_builds import MetaBuildPlan
from backend.models import (
    ActivePlayerData,
    ArchetypeTag,
    CatalogItem,
    ChampionInfo,
    CounterTag,
    EnemyMatchupBrief,
    EnemyPlayerData,
    LiveGameSnapshot,
    MatchAnalysis,
    OwnedComponentInfo,
    RecommendedItem,
    ThreatProfile,
)

# Base champion threat profiles: (ad, ap, healing, tank, cc) on a 0..10 scale.
CHAMPION_THREAT_BASE: dict[str, tuple[float, float, float, float, float]] = {
    # Drain fighters / high healing
    "aatrox": (8.5, 0.5, 9.2, 5.5, 5.5),
    "briar": (8.2, 0.5, 8.8, 5.0, 6.0),
    "warwick": (6.5, 3.0, 9.0, 6.0, 6.5),
    "drmundo": (4.5, 3.5, 9.2, 9.0, 2.0),
    "vladimir": (0.5, 8.8, 9.0, 4.5, 1.5),
    "sylas": (1.0, 8.5, 8.2, 4.0, 5.5),
    "swain": (0.5, 7.8, 8.5, 6.0, 6.0),
    "darius": (8.5, 0.5, 7.0, 6.5, 4.5),
    "illaoi": (8.5, 0.5, 8.0, 6.5, 1.5),
    "fiora": (8.8, 0.5, 7.5, 3.5, 3.0),
    "zac": (1.0, 5.5, 8.0, 8.5, 8.5),
    "maokai": (1.0, 5.5, 7.5, 8.5, 8.8),
    "volibear": (6.0, 4.5, 7.5, 7.5, 5.5),
    "kayn": (8.2, 0.5, 7.5, 4.5, 4.5),
    "olaf": (8.5, 0.5, 7.8, 5.5, 2.5),
    "trundle": (8.0, 0.5, 7.2, 6.5, 3.5),
    "irelia": (7.5, 2.5, 7.0, 4.0, 4.5),
    "yone": (8.0, 2.5, 5.5, 3.0, 6.0),
    "yasuo": (8.5, 0.5, 5.5, 2.5, 5.0),
    "samira": (8.8, 0.5, 6.5, 2.0, 2.0),
    # Enchanters / healers
    "soraka": (0.5, 3.5, 9.8, 1.5, 5.0),
    "yuumi": (0.5, 3.5, 9.0, 1.0, 3.0),
    "sona": (0.5, 4.5, 8.5, 1.0, 5.5),
    "nami": (0.5, 4.5, 8.0, 1.5, 7.5),
    "milio": (0.5, 3.5, 8.2, 1.5, 4.5),
    "seraphine": (0.5, 6.5, 7.2, 1.5, 7.0),
    "senna": (7.5, 1.0, 6.5, 1.5, 4.5),
    "taric": (2.0, 2.0, 7.5, 7.0, 6.5),
    # Heavy tanks & CC vanguard
    "malphite": (2.0, 6.5, 1.0, 9.5, 8.0),
    "ornn": (3.0, 4.5, 1.0, 9.8, 8.5),
    "sion": (4.5, 2.5, 1.5, 9.5, 7.5),
    "chogath": (2.5, 6.0, 4.5, 9.5, 6.5),
    "rammus": (2.0, 4.5, 1.0, 9.8, 7.5),
    "sejuani": (2.0, 5.0, 1.0, 9.0, 9.2),
    "leona": (1.5, 3.5, 1.0, 8.5, 9.8),
    "nautilus": (1.5, 4.0, 1.0, 8.5, 9.8),
    "amumu": (1.5, 6.0, 1.0, 8.5, 9.5),
    "alistar": (1.5, 3.0, 4.0, 8.8, 9.0),
    "ksante": (6.5, 0.5, 3.5, 9.2, 7.0),
    "tahmkench": (2.0, 5.0, 6.0, 9.2, 7.0),
    "shen": (3.5, 3.5, 1.0, 8.5, 6.5),
    "skarner": (4.5, 2.5, 1.5, 9.0, 8.8),
    "poppy": (4.5, 1.0, 1.5, 8.5, 7.5),
    "braum": (1.5, 2.5, 1.0, 8.5, 8.0),
    "thresh": (2.0, 3.5, 1.0, 6.5, 8.8),
    "blitzcrank": (2.0, 4.5, 1.0, 6.5, 8.5),
    "galio": (1.0, 6.5, 1.0, 7.8, 8.5),
    # High CC / burst mages
    "syndra": (0.5, 9.2, 0.5, 1.5, 7.2),
    "lissandra": (0.5, 8.0, 2.5, 3.0, 9.5),
    "morgana": (0.5, 7.0, 3.5, 2.0, 9.2),
    "malzahar": (0.5, 8.2, 0.5, 2.0, 9.2),
    "lux": (0.5, 8.8, 0.5, 1.5, 7.0),
    "veigar": (0.5, 9.5, 0.5, 2.0, 8.0),
    "annie": (0.5, 8.8, 0.5, 2.0, 8.2),
    "ahri": (0.5, 8.5, 3.0, 2.0, 6.8),
    "orianna": (0.5, 8.8, 0.5, 2.0, 6.5),
    "viktor": (0.5, 9.0, 0.5, 2.0, 5.5),
    "brand": (0.5, 9.2, 0.5, 2.0, 5.0),
    "zyra": (0.5, 8.2, 0.5, 1.5, 7.2),
    "katarina": (2.5, 9.0, 2.5, 1.5, 0.5),
    "akali": (2.0, 9.0, 1.5, 2.0, 1.5),
    "leblanc": (0.5, 9.0, 0.5, 1.5, 5.5),
    "fizz": (1.0, 9.0, 0.5, 2.0, 5.0),
    "evelynn": (0.5, 9.2, 3.0, 1.5, 6.0),
    "diana": (1.0, 8.8, 1.5, 4.0, 5.5),
    "mordekaiser": (1.0, 8.0, 4.5, 7.5, 5.5),
    "gwen": (1.5, 8.5, 5.5, 4.5, 1.5),
    "karthus": (0.5, 9.5, 0.5, 1.5, 2.0),
    # AD Assassins / Carries / Bruisers
    "zed": (9.5, 0.5, 1.0, 1.5, 1.5),
    "naafiri": (9.2, 0.5, 2.5, 2.5, 1.5),
    "talon": (9.2, 0.5, 1.5, 1.5, 1.0),
    "qiyana": (9.0, 0.5, 1.0, 1.5, 6.5),
    "khazix": (9.2, 0.5, 2.5, 1.5, 1.5),
    "rengar": (9.2, 0.5, 4.5, 2.5, 4.0),
    "corki": (9.0, 1.8, 1.0, 1.5, 1.0),  # Post-rework AD / True Damage Marksman
    "smolder": (8.5, 2.5, 1.5, 1.5, 1.5),
    "jinx": (9.2, 0.5, 1.5, 1.0, 4.0),
    "caitlyn": (9.0, 0.5, 1.5, 1.0, 4.5),
    "draven": (9.5, 0.5, 4.0, 1.0, 2.5),
    "jhin": (9.0, 0.5, 1.5, 1.0, 5.5),
    "vayne": (9.0, 0.5, 3.0, 2.0, 4.0),
    "lucian": (9.0, 1.0, 1.5, 1.5, 0.5),
    "ezreal": (7.8, 3.0, 1.0, 1.5, 0.5),
    "kaisa": (7.5, 4.0, 1.5, 1.5, 0.5),
    "tristana": (9.0, 1.0, 1.5, 1.5, 3.0),
    "missfortune": (9.2, 1.0, 1.5, 1.0, 2.0),
    "sivir": (9.0, 0.5, 1.0, 1.0, 0.5),
    "xayah": (9.0, 0.5, 1.5, 1.5, 5.0),
    "zeri": (8.5, 2.0, 1.5, 1.5, 1.0),
    "ashe": (8.2, 1.0, 1.5, 1.5, 8.2),
    "varus": (7.5, 3.5, 1.0, 1.5, 7.5),
    "masteryi": (9.2, 0.5, 4.0, 2.0, 0.5),
    "viego": (8.8, 0.5, 5.5, 3.5, 4.5),
    "graves": (9.0, 0.5, 3.0, 4.0, 2.5),
    "nocturne": (8.8, 0.5, 3.0, 3.5, 6.0),
    "ambessa": (9.0, 0.5, 4.5, 5.0, 4.5),
    "riven": (8.8, 0.5, 3.5, 4.5, 6.0),
    "garen": (8.2, 0.5, 4.0, 6.5, 3.5),
    "sett": (8.2, 0.5, 3.5, 6.8, 6.0),
    "camille": (8.5, 0.5, 3.0, 4.5, 5.5),
    "jax": (7.5, 3.0, 2.5, 5.5, 6.0),
    "renekton": (8.5, 0.5, 5.5, 5.5, 6.5),
    "pantheon": (8.5, 0.5, 1.0, 4.0, 7.0),
    "vi": (8.0, 0.5, 1.0, 5.0, 8.0),
    "jarvaniv": (7.5, 0.5, 1.0, 6.0, 7.5),
    "leesin": (8.2, 0.5, 3.5, 4.5, 5.5),
}

_ENEMY_HEALING_ITEMS = {6610, 3072, 3153, 6617, 4633, 3065, 3074, 6333, 3083, 3161, 6620}
_ENEMY_CC_ITEMS = {3116, 6662, 6694, 3022}

_HIGH_VALUE_COMPONENTS = {
    3123,  # Llamado del Verdugo
    3035,  # Último Suspiro
    3155,  # Sorbechizos
    3140,  # Fajín de Mercurio
    3916,  # Orbe del Olvido
    3076,  # Chaleco de Zarzas
    4630,  # Joya de la Plaga
    4632,  # Barrera Frondosa
    2421,  # Brazalete de la Buscadora
    3082,  # Malla del Guardián
    3211,  # Hábito del Espectro
    1057,  # Capa de Negatrones
}

_SUPPORT_QUEST_NAME_HINTS = (
    "atlas mundial",
    "mapamundi",
    "world atlas",
    "brújula rúnica",
    "runic compass",
    "recompensa de mundos",
    "bounty of worlds",
    "oposición celestial",
    "celestial opposition",
    "tejesueños",
    "dream maker",
    "canción de sangre",
    "bloodsong",
    "trineo del solsticio",
    "solstice sleigh",
    "espina dimensional",
    "zaz'zak",
)

_TRUE_ENCHANTER_CHAMPIONS = {
    "lulu", "soraka", "janna", "nami", "sona", "yuumi", "milio", "karma",
    "renata", "seraphine", "ivern", "taric", "bard",
}

_COUNTER_LABELS_ES: dict[CounterTag, str] = {
    "HEALING": "Anti-Curación",
    "ANTI_TANK": "Anti-Tanque",
    "VS_AD": "Defensa AD",
    "VS_AP": "Defensa AP",
    "TENACITY": "Tenacidad / Limpieza",
}

_SHORT_PREFIX_ES: dict[CounterTag, str] = {
    "HEALING": "Cura",
    "ANTI_TANK": "Tanques",
    "VS_AD": "Daño AD",
    "VS_AP": "Daño AP",
    "TENACITY": "CC",
}

# Core 1st-item power spikes per champion (ordered by priority) so Early Game NEVER recommends Thornmail/Boots #1
CORE_FIRST_ITEMS_BY_CHAMPION: dict[str, list[int]] = {
    # AD Assassins
    "naafiri": [6699, 6692, 3142, 6697],  # Cicloespada Voltaica, Eclipse, Youmuu, Hubris
    "zed": [6699, 3142, 6692, 6697],
    "talon": [3142, 6699, 6697, 6692],
    "qiyana": [3142, 6697, 6699, 6692],
    "khazix": [3142, 6697, 6699, 6692],
    "rengar": [6698, 3142, 6697, 6692],
    "pyke": [3142, 6699, 3179, 3814],
    # Marksmen / ADC
    "jinx": [3032, 6672, 6676, 3031],
    "kaisa": [6672, 3087, 3124, 3115],
    "caitlyn": [6676, 3032, 3031, 6672],
    "jhin": [3142, 6676, 3031, 3094],
    "lucian": [3508, 6672, 3031, 6675],
    "draven": [3072, 6676, 3031, 3508],
    "ezreal": [3078, 3004, 3508],
    "corki": [3078, 3508, 3031, 6676],
    "kogmaw": [3153, 3124, 6672, 3302],
    "vayne": [3153, 3124, 6672, 3302],
    "xayah": [3508, 3032, 6675, 3031],
    "ashe": [6672, 3032, 3153, 3078],
    # Top / Jungle Bruisers & Fighters
    "darius": [6631, 3078, 3071, 3053],
    "aatrox": [6692, 6610, 3071, 3161],
    "camille": [3078, 3074, 6610, 3053],
    "leesin": [6692, 6610, 3071, 3026],
    "jarvaniv": [6692, 6610, 3071, 3053],
    "nocturne": [6631, 3073, 6692, 3071],
    "viego": [6672, 3153, 3078, 6610],
    "pantheon": [6692, 6610, 3071, 3142],
    "vi": [6610, 3078, 3071, 3053],
    "jax": [3078, 6610, 3153, 3157],
    "garen": [6631, 3046, 3742, 3071],
    "sett": [6631, 3071, 3053, 3748],
    # Mid / AP Mages & AP Assassins
    "annie": [3118, 3152, 4645, 3157],  # Malignidad, Cinturón Cohete Hextech, Llamasombría, Zhonya
    "neeko": [3152, 3157, 4645, 3118],  # Cinturón Cohete Hextech, Zhonya, Llamasombría, Malignidad
    "ahri": [3118, 6655, 2503, 6653],
    "syndra": [6655, 2503, 4645, 3118],
    "lux": [3118, 6655, 4645, 2503],
    "orianna": [6655, 2503, 3003, 6653],
    "hwei": [2503, 6655, 3003, 6653],
    "viktor": [2503, 6655, 3100, 6653],
    "cassiopeia": [3003, 6653, 3116, 2503],
    "rumble": [6653, 4645, 3157, 4633],
    "fizz": [3100, 3157, 4645, 6655],
    "ekko": [3100, 3152, 3115, 4645],
    "katarina": [3115, 3100, 4645, 3157],
    "vladimir": [4629, 4633, 3152, 3089],
    "lissandra": [3118, 6655, 3157, 4645],
    "galio": [3152, 3002, 2504, 3157],
    "malzahar": [2503, 6653, 3116, 3157],
    # Tanks & Supports
    "ornn": [3068, 2504, 3084, 3110],
    "malphite": [3068, 3110, 2504, 6655],
    "ksante": [6662, 2504, 3075, 6665],
    "amumu": [6653, 3068, 3075, 3110],
    "leona": [3190, 3050, 3109, 3075],
    "nautilus": [3190, 3050, 3109, 3075],
    "thresh": [3190, 3109, 3050, 3107],
    "alistar": [3190, 3050, 3109, 3075],
    "braum": [3190, 3109, 3050, 3075],
    "lulu": [6617, 2065, 3504, 3107],
    "soraka": [6617, 3107, 6616, 3222],
    "janna": [6617, 3107, 2065, 3222],
    "milio": [6620, 6617, 3504, 3107],
}

CORE_FIRST_ITEMS_BY_ARCHETYPE: dict[ArchetypeTag, list[int]] = {
    "AD_ASSASSIN": [6699, 3142, 6692, 6697],
    "AD_CARRY": [6672, 3032, 6676, 3031],
    "AD_BRUISER": [6692, 6631, 3078, 6610, 3071],
    "AP_MAGE": [6655, 2503, 3118, 6653],
    "AP_ASSASSIN": [3118, 6655, 3152, 4645],
    "TANK": [3068, 2504, 3084, 3110],
    "ENCHANTER_SUPPORT": [6617, 3190, 2065, 3107],
}


def has_support_quest_item(
    active_player: ActivePlayerData,
    owned_items: list[CatalogItem],
) -> bool:
    """Detect whether the player holds World Atlas (Atlas Mundial) or any of its evolutions."""
    for item in owned_items:
        if item.id in SUPPORT_QUEST_ITEM_IDS:
            return True
        lower_name = item.name.lower()
        if any(hint in lower_name for hint in _SUPPORT_QUEST_NAME_HINTS):
            return True

    for inv_item in active_player.inventory:
        if inv_item.item_id in SUPPORT_QUEST_ITEM_IDS:
            return True
        lower_name = inv_item.name.lower()
        if any(hint in lower_name for hint in _SUPPORT_QUEST_NAME_HINTS):
            return True
    return False


def detect_player_archetype(
    active_player: ActivePlayerData,
    owned_items: list[CatalogItem],
    champion_data: ChampionInfo | None,
) -> ArchetypeTag:
    """Hybrid real-time player archetype detector.

    Combines:
      a) Base champion profile from Data Dragon (`tags` + `info`).
      b) Live item/component analysis (dynamically shifts hybrids like Kai'Sa, Ezreal,
         Udyr, Shyvana, or Volibear to AP_MAGE or AD_CARRY/AD_BRUISER based on purchases).
      c) Support detection via Atlas Mundial (3865) and its evolutions.
    """
    base_primary: ArchetypeTag = (
        champion_data.primary_archetype if champion_data else "AD_CARRY"
    )
    champ_tags = set(champion_data.tags) if champion_data else set()

    # Aggregate live stat investments from owned items/components
    item_ap = 0.0
    item_ad = 0.0
    item_crit_as = 0.0
    item_tank = 0.0
    item_support_heal = 0.0

    for item in owned_items:
        if item.id in SUPPORT_QUEST_ITEM_IDS:
            continue
        s = item.stats
        item_ap += s.ap + s.magic_pen_flat * 2.5 + s.magic_pen_pct * 1.5
        item_ad += s.ad + s.lethality * 2.2 + s.armor_pen_pct * 1.2
        item_crit_as += s.crit_chance * 1.2 + s.attack_speed * 0.8
        item_tank += s.armor * 1.3 + s.mr * 1.3 + (s.health / 10.0)
        item_support_heal += s.heal_shield_power * 4.0

    # Combine with live stats snapshot as tie-breaker if item catalog missed a custom item
    live_ap = max(item_ap, active_player.stats.ability_power)
    effective_ad_power = item_ad + item_crit_as * 0.45

    # (c) Support detection via World Atlas / Mapamundi / Zaz'Zak / evolutions:
    # Distinguish Tank Support, Mage Support (Neeko/Lux/Brand/Zyra/Xerath), AD Support (Pyke/Senna), and True Enchanters!
    if has_support_quest_item(active_player, owned_items):
        champ_norm = _normalize_key(champion_data.id if champion_data else active_player.champion_name)
        primary_tag = champion_data.tags[0] if (champion_data and champion_data.tags) else ""
        if "Tank" in champ_tags or (item_tank >= 55.0 and item_ap < 50.0 and item_support_heal == 0.0):
            return "TANK"
        if base_primary in {"AD_ASSASSIN", "AD_CARRY"}:
            return base_primary
        if champ_norm in _TRUE_ENCHANTER_CHAMPIONS or primary_tag == "Support" or item_support_heal >= 16.0:
            return "ENCHANTER_SUPPORT"
        if primary_tag == "Mage" or base_primary in {"AP_MAGE", "AP_ASSASSIN"}:
            return "AP_MAGE"
        return "ENCHANTER_SUPPORT"

    # (b) Live purchase analysis — dynamically adapts hybrids & off-meta builds
    has_meaningful_ap = item_ap >= 40.0 or (live_ap >= 75.0 and item_ad < 25.0)
    has_meaningful_ad = effective_ad_power >= 25.0
    has_meaningful_tank = item_tank >= 70.0

    # Strong AP commitment shifts hybrids (Kai'Sa, Ezreal, Shyvana, Volibear, Udyr, etc.) to AP
    if has_meaningful_ap and item_ap > effective_ad_power * 1.15:
        if item_support_heal >= 24.0 or (base_primary == "ENCHANTER_SUPPORT" and item_ap < 120.0):
            return "ENCHANTER_SUPPORT"
        if "Assassin" in champ_tags or base_primary == "AP_ASSASSIN":
            return "AP_ASSASSIN"
        return "AP_MAGE"

    # Strong AD commitment locks hybrids into AD_CARRY vs AD_ASSASSIN vs AD_BRUISER
    if has_meaningful_ad and effective_ad_power >= item_ap * 1.1:
        has_lethality = any(it.stats.lethality > 0 for it in owned_items)
        if base_primary == "AD_ASSASSIN" or (has_lethality and "Marksman" not in champ_tags):
            return "AD_ASSASSIN"
        if item_tank >= 65.0 and ("Fighter" in champ_tags or "Tank" in champ_tags):
            return "AD_BRUISER"
        if "Marksman" in champ_tags or item_crit_as >= 25.0 or base_primary == "AD_CARRY":
            return "AD_CARRY"
        return "AD_BRUISER"

    # Pure tank scaling shift (e.g., Udyr/Volibear/Shyvana building full Tank)
    if has_meaningful_tank and item_ap < 40.0 and item_ad < 30.0:
        return "TANK"

    # (a) Default to Data Dragon base champion classification
    return base_primary


@dataclass
class _CandidateEval:
    item: CatalogItem
    effective_cost: int
    gold_needed: int
    owned_components: list[OwnedComponentInfo]
    is_component: bool
    builds_into: CatalogItem | None
    raw_score: float
    primary_counter: CounterTag
    matched_counters: list[CounterTag]
    is_core_first: bool = False
    core_reason: str | None = None
    core_short_reason: str | None = None
    reason_override: str | None = None
    short_reason_override: str | None = None


class DynamicRecommender:
    """3-step Scoring Engine producing real-time Top 3 counter-item recommendations."""

    def __init__(self, ddragon: DataDragonService) -> None:
        self.ddragon = ddragon

    def evaluate(
        self,
        snapshot: LiveGameSnapshot,
        meta_build: MetaBuildPlan | None = None,
    ) -> tuple[
        ThreatProfile,
        list[EnemyPlayerData],
        list[RecommendedItem],
        ArchetypeTag | None,
        bool,
        MatchAnalysis | None,
    ]:
        """Run full pipeline: Archetype -> ThreatProfile -> Global Match Analysis -> Top 3."""
        if not snapshot.active_player:
            empty_threat = ThreatProfile(
                ad_threat=0.0,
                ap_threat=0.0,
                healing_threat=0.0,
                tank_threat=0.0,
                cc_threat=0.0,
                dominant_threat="NINGUNA",
            )
            return empty_threat, [], [], None, False, None

        champion_data = self.ddragon.get_champion(snapshot.active_player.champion_name)
        owned_catalog_items = [
            cat
            for iid in snapshot.my_inventory_ids
            if (cat := self.ddragon.get_item(iid)) is not None
        ]

        detected_archetype = detect_player_archetype(
            active_player=snapshot.active_player,
            owned_items=owned_catalog_items,
            champion_data=champion_data,
        )
        is_support_role = has_support_quest_item(snapshot.active_player, owned_catalog_items)

        snapshot.active_player.champion_archetype = detected_archetype
        snapshot.active_player.is_support_role = is_support_role

        # STEP 1: Compute Enemy ThreatProfile
        threat_profile, enriched_enemies, contributors = self._compute_threat_profile(snapshot.enemies)

        # STEP 1.5: Global Match Analysis (Early / Mid / Late Game, Strong Against vs Danger From)
        match_analysis = self._analyze_match_state(
            snapshot=snapshot,
            enriched_enemies=enriched_enemies,
            threat_profile=threat_profile,
        )

        # STEP 2 & 3: Strict archetype filtering + Meta Core Backbone + Mid/Late-game adaptation + Top 3
        recommendations = self.recommend_items(
            active_player=snapshot.active_player,
            inventory_ids=snapshot.my_inventory_ids,
            owned_catalog_items=owned_catalog_items,
            detected_archetype=detected_archetype,
            is_support_role=is_support_role,
            game_time=snapshot.game_time,
            threat_profile=threat_profile,
            contributors=contributors,
            match_analysis=match_analysis,
            meta_build=meta_build,
        )

        return (
            threat_profile,
            enriched_enemies,
            recommendations,
            detected_archetype,
            is_support_role,
            match_analysis,
        )

    # ------------------------------------------------------------------
    # STEP 1: ENEMY THREAT VECTOR
    # ------------------------------------------------------------------
    def _compute_threat_profile(
        self,
        enemies: list[EnemyPlayerData],
    ) -> tuple[ThreatProfile, list[EnemyPlayerData], dict[CounterTag, list[tuple[EnemyPlayerData, float]]]]:
        totals = {"ad": 0.0, "ap": 0.0, "healing": 0.0, "tank": 0.0, "cc": 0.0}
        contributors: dict[CounterTag, list[tuple[EnemyPlayerData, float]]] = {
            "VS_AD": [],
            "VS_AP": [],
            "HEALING": [],
            "ANTI_TANK": [],
            "TENACITY": [],
        }

        enriched: list[EnemyPlayerData] = []
        for enemy in enemies:
            kills = enemy.scores.kills
            deaths = enemy.scores.deaths
            raw_feed = 1.0 + (kills - deaths) * 0.15
            feed_factor = round(max(0.55, min(2.25, raw_feed)), 2)

            base_ad, base_ap, base_heal, base_tank, base_cc = self._get_champion_base_threats(enemy.champion_name)

            item_ad = 0.0
            item_ap = 0.0
            item_heal = 0.0
            item_tank = 0.0
            item_cc = 0.0

            for eq in enemy.items:
                cat = self.ddragon.get_item(eq.item_id)
                if not cat:
                    continue
                s = cat.stats
                item_ad += (s.ad / 32.0) + (s.lethality / 12.0) + (s.crit_chance / 35.0) + (s.attack_speed / 55.0)
                item_ap += (s.ap / 50.0) + (s.magic_pen_flat / 12.0) + (s.magic_pen_pct / 22.0)
                item_heal += (s.lifesteal / 7.0) + (s.omnivamp / 5.5) + (s.heal_shield_power / 6.0)
                if eq.item_id in _ENEMY_HEALING_ITEMS:
                    item_heal += 1.6
                item_tank += (s.health / 320.0) + (s.armor / 40.0) + (s.mr / 40.0)
                if eq.item_id in _ENEMY_CC_ITEMS:
                    item_cc += 1.0
                elif base_cc >= 5.0 and s.ability_haste > 0:
                    item_cc += s.ability_haste / 45.0

            # Adapt enemy base AD/AP dynamically to what they are ACTUALLY building in this match
            # (e.g. AD Corki, AD Kai'Sa, AD Ezreal shouldn't inflate AP threat; AP Shyvana shouldn't inflate AD threat)
            adj_base_ad = base_ad
            adj_base_ap = base_ap
            if item_ad >= 2.0 and item_ap < 0.5 and base_ap < 7.0:
                adj_base_ap *= 0.35
            elif item_ap >= 2.0 and item_ad < 0.5 and base_ad < 7.0:
                adj_base_ad *= 0.35

            cc_scale = 0.55 + 0.45 * feed_factor
            c_ad = (adj_base_ad + item_ad) * feed_factor
            c_ap = (adj_base_ap + item_ap) * feed_factor
            c_heal = (base_heal + item_heal) * (0.35 + 0.65 * feed_factor)
            c_tank = (base_tank + item_tank) * (0.45 + 0.55 * feed_factor)
            c_cc = (base_cc + item_cc) * cc_scale

            totals["ad"] += c_ad
            totals["ap"] += c_ap
            totals["healing"] += c_heal
            totals["tank"] += c_tank
            totals["cc"] += c_cc

            per_enemy_max = max(c_ad, c_ap, c_heal, c_tank, c_cc)
            per_enemy_score = round(min(10.0, (per_enemy_max / 13.5) * 10.0), 1)

            tag_scores = [
                ("AD", c_ad),
                ("AP", c_ap),
                ("Curación", c_heal),
                ("Tanque", c_tank),
                ("CC", c_cc),
            ]
            tag_scores.sort(key=lambda pair: pair[1], reverse=True)
            primary_tags = [label for label, val in tag_scores[:2] if val >= 5.5]

            updated_enemy = enemy.model_copy(
                update={
                    "feed_factor": feed_factor,
                    "threat_score": per_enemy_score,
                    "primary_threats": primary_tags,
                }
            )
            enriched.append(updated_enemy)

            contributors["VS_AD"].append((updated_enemy, c_ad))
            contributors["VS_AP"].append((updated_enemy, c_ap))
            contributors["HEALING"].append((updated_enemy, c_heal))
            contributors["ANTI_TANK"].append((updated_enemy, c_tank))
            contributors["TENACITY"].append((updated_enemy, c_cc))

        for key in contributors:
            contributors[key].sort(key=lambda pair: pair[1], reverse=True)

        ad_norm = self._normalize_score(totals["ad"], ceiling=52.0)
        ap_norm = self._normalize_score(totals["ap"], ceiling=46.0)
        heal_norm = self._normalize_score(totals["healing"], ceiling=38.0)
        tank_norm = self._normalize_score(totals["tank"], ceiling=48.0)
        cc_norm = self._normalize_score(totals["cc"], ceiling=46.0)

        dominant_map = [
            ("Curaciones", heal_norm),
            ("Daño AD", ad_norm),
            ("Daño AP", ap_norm),
            ("Tanques", tank_norm),
            ("Control de Masas", cc_norm),
        ]
        dominant_map.sort(key=lambda x: x[1], reverse=True)
        dominant_threat = dominant_map[0][0] if dominant_map[0][1] > 0 else "Equilibrado"

        profile = ThreatProfile(
            ad_threat=ad_norm,
            ap_threat=ap_norm,
            healing_threat=heal_norm,
            tank_threat=tank_norm,
            cc_threat=cc_norm,
            dominant_threat=dominant_threat,
        )

        enriched.sort(key=lambda e: e.threat_score, reverse=True)
        return profile, enriched, contributors

    def _get_champion_base_threats(self, champion_name: str) -> tuple[float, float, float, float, float]:
        key = _normalize_key(champion_name)
        if key in CHAMPION_THREAT_BASE:
            return CHAMPION_THREAT_BASE[key]

        info = self.ddragon.get_champion(champion_name)
        if not info:
            return (4.5, 4.5, 2.0, 4.0, 4.0)

        tags = set(info.tags)
        ad = float(info.attack) * 0.9
        ap = float(info.magic) * 0.9
        tank = float(info.defense) * 0.95
        heal = 1.5
        cc = 3.5

        if "Marksman" in tags:
            ad = max(ad, 8.2)
            tank = min(tank, 2.5)
        if "Assassin" in tags:
            if info.magic > info.attack:
                ap = max(ap, 8.5)
            else:
                ad = max(ad, 8.5)
            tank = min(tank, 2.5)
        if "Mage" in tags:
            ap = max(ap, 8.0)
            cc = max(cc, 5.5)
        if "Tank" in tags:
            tank = max(tank, 8.2)
            cc = max(cc, 7.2)
        if "Fighter" in tags:
            ad = max(ad, 7.0)
            heal = max(heal, 4.0)
            tank = max(tank, 5.0)
        if "Support" in tags:
            heal = max(heal, 5.5)
            cc = max(cc, 6.5)

        return (min(10.0, ad), min(10.0, ap), min(10.0, heal), min(10.0, tank), min(10.0, cc))

    @staticmethod
    def _normalize_score(raw_total: float, ceiling: float) -> float:
        if raw_total <= 0.0:
            return 0.0
        scaled = (raw_total / ceiling) * 10.0
        return round(min(10.0, max(0.0, scaled)), 1)

    # ------------------------------------------------------------------
    # STEP 1.5: GLOBAL MATCH ANALYSIS (EARLY / MID / LATE GAME)
    # ------------------------------------------------------------------
    def _player_power_rating(self, level: int, kills: int, deaths: int, assists: int, item_ids: list[int]) -> float:
        item_gold = sum(
            (cat.gold_total if (cat := self.ddragon.get_item(iid)) else 0)
            for iid in item_ids
        )
        return (
            level * 2.2
            + kills * 2.4
            + assists * 0.85
            - deaths * 1.5
            + (item_gold / 600.0)
        )

    def _analyze_match_state(
        self,
        snapshot: LiveGameSnapshot,
        enriched_enemies: list[EnemyPlayerData],
        threat_profile: ThreatProfile,
    ) -> MatchAnalysis:
        game_minutes = snapshot.game_time / 60.0
        if game_minutes >= 25.0 or (snapshot.active_player and snapshot.active_player.level >= 15):
            stage = "LATE_GAME"
            stage_label = "Late Game (25m+)"
        elif game_minutes >= 14.0 or (snapshot.active_player and snapshot.active_player.level >= 10):
            stage = "MID_GAME"
            stage_label = "Mid Game (14-25m)"
        else:
            stage = "EARLY"
            stage_label = "Early Game (<14m)"

        me = snapshot.active_player
        assert me is not None
        my_power = self._player_power_rating(
            level=me.level,
            kills=me.scores.kills,
            deaths=me.scores.deaths,
            assists=me.scores.assists,
            item_ids=snapshot.my_inventory_ids,
        )

        # Team power comparison (uses full allies list when available in live LoL API)
        allies = snapshot.allies
        if allies:
            ally_kills = sum(a.scores.kills for a in allies)
            ally_power = sum(
                self._player_power_rating(
                    a.level, a.scores.kills, a.scores.deaths, a.scores.assists, [it.item_id for it in a.items]
                )
                for a in allies
            )
            other_allies = [
                a for a in allies if a.champion_name.lower() != me.champion_name.lower()
            ]
            if other_allies:
                best_ally = max(
                    other_allies,
                    key=lambda a: self._player_power_rating(
                        a.level, a.scores.kills, a.scores.deaths, a.scores.assists, [it.item_id for it in a.items]
                    ),
                )
                strongest_ally = f"{best_ally.champion_name} ({best_ally.scores.kills}/{best_ally.scores.deaths})"
            else:
                strongest_ally = f"{me.champion_name} ({me.scores.kills}/{me.scores.deaths})"
        else:
            ally_kills = me.scores.kills
            ally_power = my_power * max(1, len(enriched_enemies))
            strongest_ally = f"{me.champion_name} ({me.scores.kills}/{me.scores.deaths})"

        enemy_kills = sum(e.scores.kills for e in enriched_enemies)
        enemy_power_list: list[tuple[EnemyPlayerData, float]] = []
        enemy_total_power = 0.0
        for e in enriched_enemies:
            ep = self._player_power_rating(
                e.level, e.scores.kills, e.scores.deaths, e.scores.assists, [it.item_id for it in e.items]
            )
            enemy_total_power += ep
            enemy_power_list.append((e, ep))

        power_diff = round(ally_power - enemy_total_power, 1)
        if power_diff >= 8.0 or (ally_kills - enemy_kills) >= 5:
            team_state = "VENTAJA"
        elif power_diff <= -8.0 or (enemy_kills - ally_kills) >= 5:
            team_state = "REMONTADA"
        else:
            team_state = "PAREJO"

        # Compare my champion power vs each enemy -> Strong Against (favorable targets) & Danger From (biggest threats)
        sorted_by_weakness = sorted(enemy_power_list, key=lambda pair: pair[1])
        sorted_by_strength = sorted(enemy_power_list, key=lambda pair: pair[1], reverse=True)

        strong_against: list[EnemyMatchupBrief] = []
        for enemy, ep in sorted_by_weakness:
            if len(strong_against) >= 2:
                break
            gap = my_power - ep
            if gap >= 2.0 or enemy.scores.deaths >= enemy.scores.kills + 2:
                reason = (
                    f"Por detrás (-{max(1, me.level - enemy.level)} niv)"
                    if me.level > enemy.level
                    else "Objetivo vulnerable en peleas"
                )
                strong_against.append(
                    EnemyMatchupBrief(
                        champion_name=enemy.champion_name,
                        champion_icon_url=enemy.champion_icon_url,
                        kda=f"{enemy.scores.kills}/{enemy.scores.deaths}/{enemy.scores.assists}",
                        reason=reason,
                    )
                )

        danger_from: list[EnemyMatchupBrief] = []
        for enemy, ep in sorted_by_strength:
            if len(danger_from) >= 2:
                break
            if enemy.feed_factor >= 1.15 or ep >= my_power - 1.5:
                tags_txt = "/".join(enemy.primary_threats[:2]) if enemy.primary_threats else "Carry"
                danger_from.append(
                    EnemyMatchupBrief(
                        champion_name=enemy.champion_name,
                        champion_icon_url=enemy.champion_icon_url,
                        kda=f"{enemy.scores.kills}/{enemy.scores.deaths}/{enemy.scores.assists}",
                        reason=f"Amenaza {tags_txt} · x{enemy.feed_factor:.2f}",
                    )
                )

        # Strategic build focus & win condition for Mid/Late Game
        top_danger_names = " y ".join(d.champion_name for d in danger_from[:2]) or "su carry"
        top_target_names = " / ".join(s.champion_name for s in strong_against[:2]) or "su backline"

        if stage == "LATE_GAME":
            if team_state == "VENTAJA":
                build_focus = "Protege tu ventaja con ítem defensivo-ofensivo + penetración %"
                win_condition = f"Cierra objetivos forzando peleas sobre {top_target_names} sin regalar bounty a {top_danger_names}."
            else:
                build_focus = "Prioriza penetración % y supervivencia para ganar la pelea decisiva"
                win_condition = f"Juega agrupado alrededor de {strongest_ally} y neutraliza primero a {top_danger_names}."
        elif stage == "MID_GAME":
            if team_state == "VENTAJA":
                build_focus = "Snowball seguro: asegura anti-burst/defensa para no entregar racha"
                win_condition = f"Presiona objetivos aprovechando superioridad sobre {top_target_names}; vigila a {top_danger_names}."
            elif team_state == "REMONTADA":
                build_focus = "Compra contramedida directa (anti-cura/penetración) para frenar al enemigo feed"
                win_condition = f"Evita peleas 5v5 frontales; busca picks sobre {top_target_names} y frena el snowball de {top_danger_names}."
            else:
                build_focus = f"Contrarresta la amenaza dominante ({threat_profile.dominant_threat}) para inclinar las peleas"
                win_condition = f"Partida pareja: castiga a {top_target_names} y respeta los tiempos de {top_danger_names}."
        else:
            build_focus = "Componentes eficientes en línea para ganar el primer pico de poder"
            win_condition = f"Controla oleadas y vigila rotaciones de {top_danger_names}."

        return MatchAnalysis(
            game_stage=stage,  # type: ignore[arg-type]
            game_stage_label=stage_label,
            team_state=team_state,  # type: ignore[arg-type]
            ally_kills=ally_kills,
            enemy_kills=enemy_kills,
            power_diff=power_diff,
            strong_against=strong_against,
            danger_from=danger_from,
            strongest_ally=strongest_ally,
            build_focus=build_focus,
            win_condition=win_condition,
        )

    # ------------------------------------------------------------------
    # STEP 2 & 3: STRICT ARCHETYPE FILTERING, EFFECTIVE GOLD & TOP 3
    # ------------------------------------------------------------------
    def _is_item_allowed_for_archetype(
        self,
        item: CatalogItem,
        detected_archetype: ArchetypeTag,
        is_late_game: bool,
        threat_profile: ThreatProfile,
    ) -> tuple[bool, float]:
        """Strict archetype gatekeeper.

        Returns `(allowed, fit_multiplier)`.
        Discards any item whose `item.archetypes` does not include `detected_archetype`,
        except universal situational defensive items (Zhonya's / Guardian Angel) in late game.
        """
        if detected_archetype in item.archetypes:
            # Slight extra boost if this item is specialized rather than generic
            specificity = 1.28 if len(item.archetypes) <= 2 else 1.12
            return True, specificity

        # Situational universal defensive exception in late game (Zhonya's 3157 / Guardian Angel 3026)
        if item.is_universal_defensive and is_late_game:
            high_burst_threat = max(threat_profile.ad_threat, threat_profile.ap_threat) >= 7.0
            if high_burst_threat:
                return True, 0.88

        return False, 0.0

    def recommend_items(
        self,
        active_player: ActivePlayerData,
        inventory_ids: list[int],
        owned_catalog_items: list[CatalogItem],
        detected_archetype: ArchetypeTag,
        is_support_role: bool,
        game_time: float,
        threat_profile: ThreatProfile,
        contributors: dict[CounterTag, list[tuple[EnemyPlayerData, float]]],
        match_analysis: MatchAnalysis | None = None,
        meta_build: MetaBuildPlan | None = None,
    ) -> list[RecommendedItem]:
        """Score strictly compatible counter items & components and return Top 3."""
        current_gold = int(active_player.current_gold)
        owned_set = set(inventory_ids)
        completed_owned_count = sum(
            1 for item in owned_catalog_items if item.is_complete and not item.is_boots
        )
        is_late_game = (
            active_player.level >= 13
            or game_time >= 1380.0
            or completed_owned_count >= 2
        )

        has_tier2_boots = bool(owned_set & UPGRADED_BOOTS_IDS) or any(
            item.is_boots and item.depth >= 2 for item in owned_catalog_items
        )
        already_has_grievous = any(
            "HEALING" in item.counters for item in owned_catalog_items
        )

        threat_weights: dict[CounterTag, float] = {
            "HEALING": threat_profile.healing_threat,
            "ANTI_TANK": threat_profile.tank_threat,
            "VS_AD": threat_profile.ad_threat,
            "VS_AP": threat_profile.ap_threat,
            "TENACITY": threat_profile.cc_threat,
        }

        complete_evals: list[_CandidateEval] = []
        component_evals: dict[int, _CandidateEval] = {}

        # Universal Meta Core Backbone (1st, 2nd & 3rd core items from live meta / curated / archetype)
        is_first_item_phase = completed_owned_count == 0
        champ_key = _normalize_key(active_player.champion_id or active_player.champion_name)
        if meta_build and meta_build.core_items:
            core_ids = list(meta_build.core_items)
            meta_boots_ids = list(meta_build.boots)
            meta_situational_set = set(meta_build.situational_items)
        else:
            core_ids = list(
                CORE_FIRST_ITEMS_BY_CHAMPION.get(champ_key)
                or CORE_FIRST_ITEMS_BY_ARCHETYPE.get(detected_archetype, [])
            )
            meta_boots_ids = []
            meta_situational_set = set()

        remaining_core_ids = [cid for cid in core_ids if cid not in owned_set]
        injected_core_ids: set[int] = set()

        # Inject unowned Core items for Early (0 items) AND Mid Game (1-2 items) so every champion
        # keeps their real Core synergy path (e.g. Neeko Rocketbelt -> Zhonya -> Shadowflame)
        if completed_owned_count <= 2 and remaining_core_ids:
            max_core_inject = 3 if is_first_item_phase else 2
            for core_rank, core_id in enumerate(remaining_core_ids[:max_core_inject]):
                core_item = self.ddragon.get_item(core_id)
                if not core_item or core_item.id in owned_set:
                    continue
                eff_cost, owned_comps = self._calculate_effective_cost(core_item, inventory_ids)
                gold_needed = max(0, eff_cost - current_gold)

                if is_first_item_phase:
                    base_core_score = 76.0 - core_rank * 7.0
                else:
                    # Mid-game Core #2/#3: strong backbone, but urgent threats (Healing/Tanks >= 6.8) can overtake #1!
                    base_core_score = 59.0 - core_rank * 6.5

                # Extra synergy if the core item ALSO counters an active match threat (e.g. Zhonya vs AD, Liandry vs Tanks)
                for tag in core_item.counters:
                    if threat_weights.get(tag, 0.0) >= 5.5:
                        base_core_score += threat_weights[tag] * 1.4

                if eff_cost <= current_gold:
                    base_core_score += 18.0
                elif eff_cost <= current_gold + 150:
                    base_core_score += 9.0
                if owned_comps:
                    base_core_score += min(11.0, len(owned_comps) * 5.0)

                slot_num = completed_owned_count + core_rank + 1
                if core_rank == 0:
                    core_reason = (
                        f"Ítem núcleo #{slot_num} meta para {active_player.champion_name} · "
                        f"Máxima sinergia con tu kit"
                    )
                    core_short = f"Core #{slot_num}: {active_player.champion_name}"
                else:
                    core_reason = f"Siguiente ítem núcleo para {active_player.champion_name}"
                    core_short = f"Core #{slot_num}"

                injected_core_ids.add(core_item.id)
                complete_evals.append(
                    _CandidateEval(
                        item=core_item,
                        effective_cost=eff_cost,
                        gold_needed=gold_needed,
                        owned_components=owned_comps,
                        is_component=False,
                        builds_into=None,
                        raw_score=base_core_score,
                        primary_counter=core_item.counters[0] if core_item.counters else "ANTI_TANK",
                        matched_counters=list(core_item.counters),
                        is_core_first=True,
                        core_reason=core_reason,
                        core_short_reason=core_short,
                    )
                )

                # Affordable Tier 1/2 component for the next Core Item when recalling with >= 350g
                if core_rank == 0 and eff_cost > current_gold and current_gold >= 350 and core_item.from_items:
                    for comp in self._collect_recipe_components(core_item):
                        if comp.id in owned_set or comp.gold_total < 350:
                            continue
                        comp_eff, comp_owned = self._calculate_effective_cost(comp, inventory_ids)
                        if comp_eff > current_gold + 150:
                            continue
                        comp_score = (69.0 if is_first_item_phase else 54.0) + (
                            12.0 if comp_eff <= current_gold else 4.0
                        ) + (comp.gold_total / 250.0)
                        existing = component_evals.get(comp.id)
                        if existing is None or comp_score > existing.raw_score:
                            component_evals[comp.id] = _CandidateEval(
                                item=comp,
                                effective_cost=comp_eff,
                                gold_needed=max(0, comp_eff - current_gold),
                                owned_components=comp_owned,
                                is_component=True,
                                builds_into=core_item,
                                raw_score=comp_score,
                                primary_counter=comp.counters[0] if comp.counters else "ANTI_TANK",
                                matched_counters=list(comp.counters),
                                is_core_first=True,
                                core_reason=f"Componente clave de {core_item.name} para tu pico de poder",
                                core_short_reason=f"Camino a {core_item.name}",
                            )

        # Include champion's real meta boots (e.g. Ionian on Neeko Support, Sorcerer's on Annie) if not yet upgraded
        if (not has_tier2_boots) and (not is_first_item_phase or current_gold >= 900) and meta_boots_ids:
            boot_id = meta_boots_ids[0]
            boot_item = self.ddragon.get_item(boot_id)
            if boot_item and boot_item.id not in owned_set:
                boot_eff, boot_owned = self._calculate_effective_cost(boot_item, inventory_ids)
                boot_score = 48.0 + (12.0 if boot_eff <= current_gold else 0.0)
                if is_first_item_phase:
                    boot_score *= 0.85
                injected_core_ids.add(boot_item.id)
                complete_evals.append(
                    _CandidateEval(
                        item=boot_item,
                        effective_cost=boot_eff,
                        gold_needed=max(0, boot_eff - current_gold),
                        owned_components=boot_owned,
                        is_component=False,
                        builds_into=None,
                        raw_score=boot_score,
                        primary_counter=boot_item.counters[0] if boot_item.counters else "TENACITY",
                        matched_counters=list(boot_item.counters),
                        is_core_first=True,
                        core_reason=f"Botas meta óptimas para {active_player.champion_name}",
                        core_short_reason="Botas núcleo",
                    )
                )

        for item in self.ddragon.items.values():
            if not item.counters:
                continue
            if not item.is_complete:
                continue
            if item.id in owned_set or item.id in injected_core_ids:
                continue
            if item.is_boots and has_tier2_boots:
                continue

            allowed, fit_mult = self._is_item_allowed_for_archetype(
                item=item,
                detected_archetype=detected_archetype,
                is_late_game=is_late_game,
                threat_profile=threat_profile,
            )
            if not allowed:
                continue

            effective_cost, owned_components = self._calculate_effective_cost(item, inventory_ids)
            gold_needed = max(0, effective_cost - current_gold)

            score, primary_counter, matched = self._compute_item_score(
                item=item,
                threat_weights=threat_weights,
                fit_multiplier=fit_mult,
                is_support_role=is_support_role,
                effective_cost=effective_cost,
                current_gold=current_gold,
                owned_components_count=len(owned_components),
                is_component=False,
                already_has_grievous=already_has_grievous,
                match_analysis=match_analysis,
                active_player=active_player,
            )

            # Boost reactive counter items that ALSO belong to this champion's real meta situational pool!
            is_lane_matchup_priority = False
            if item.id in meta_situational_set:
                score += 8.0
                # Extra laning-phase priority for the top matchup-tuned counter item against direct lane rival
                if (
                    meta_build
                    and meta_build.opponent_id
                    and game_time < 960.0
                    and item.id in meta_build.situational_items[:2]
                ):
                    score += 10.0
                    is_lane_matchup_priority = True

            # During 1st-item phase, avoid recommending defensive boots/items ahead of the champion's 1st Core Item
            if is_first_item_phase:
                score *= 0.72 if item.is_boots else 0.78

            opp_label = meta_build.opponent_id if (meta_build and meta_build.opponent_id) else ""
            lane_reason_override = None
            lane_short_override = None
            if is_lane_matchup_priority and opp_label:
                opp_info = self.ddragon.get_champion(opp_label)
                opp_display = opp_info.name if opp_info else opp_label
                lane_reason_override = f"Reactivo 1v1 vs {opp_display}: contrarresta a tu rival directo de línea"
                lane_short_override = f"Counter 1v1 vs {opp_display}"

            eval_entry = _CandidateEval(
                item=item,
                effective_cost=effective_cost,
                gold_needed=gold_needed,
                owned_components=owned_components,
                is_component=False,
                builds_into=None,
                raw_score=score,
                primary_counter=primary_counter,
                matched_counters=matched,
                reason_override=lane_reason_override,
                short_reason_override=lane_short_override,
            )
            complete_evals.append(eval_entry)

            # Evaluate affordable Tier 1/2 components (budget + 150g) when Tier 3 is out of reach
            if effective_cost > current_gold and item.from_items:
                for comp in self._collect_recipe_components(item):
                    if comp.id in owned_set:
                        continue
                    if comp.is_boots and has_tier2_boots:
                        continue
                    if not comp.counters and comp.id not in _HIGH_VALUE_COMPONENTS:
                        continue

                    comp_allowed, comp_fit = self._is_item_allowed_for_archetype(
                        item=comp,
                        detected_archetype=detected_archetype,
                        is_late_game=is_late_game,
                        threat_profile=threat_profile,
                    )
                    if not comp_allowed:
                        continue

                    comp_eff_cost, comp_owned = self._calculate_effective_cost(comp, inventory_ids)
                    if comp_eff_cost > current_gold + 150:
                        continue

                    comp_score, comp_primary, comp_matched = self._compute_item_score(
                        item=comp,
                        threat_weights=threat_weights,
                        fit_multiplier=max(fit_mult, comp_fit),
                        is_support_role=is_support_role,
                        effective_cost=comp_eff_cost,
                        current_gold=current_gold,
                        owned_components_count=len(comp_owned),
                        is_component=True,
                        already_has_grievous=already_has_grievous,
                        parent_score_hint=score,
                        match_analysis=match_analysis,
                        active_player=active_player,
                    )

                    comp_reason_override = None
                    comp_short_override = None
                    if (
                        is_lane_matchup_priority
                        and opp_label
                        and comp.id in {3916, 3123, 3076, 3155, 3140, 2420, 3191}
                        and (not already_has_grievous or "HEALING" not in comp.counters)
                    ):
                        # Affordable 1v1 early counter component (e.g. Orbe del Olvido 800g vs Sylas!)
                        comp_score += 13.0
                        opp_info = self.ddragon.get_champion(opp_label)
                        opp_display = opp_info.name if opp_info else opp_label
                        comp_reason_override = (
                            f"Matchup 1v1 vs {opp_display}: {comp.name} temprano corta su ventaja en línea"
                        )
                        comp_short_override = f"1v1 vs {opp_display} ({comp.name})"

                    existing = component_evals.get(comp.id)
                    if existing is None or comp_score > existing.raw_score:
                        component_evals[comp.id] = _CandidateEval(
                            item=comp,
                            effective_cost=comp_eff_cost,
                            gold_needed=max(0, comp_eff_cost - current_gold),
                            owned_components=comp_owned,
                            is_component=True,
                            builds_into=item,
                            raw_score=comp_score,
                            primary_counter=comp_primary,
                            matched_counters=comp_matched,
                            reason_override=comp_reason_override,
                            short_reason_override=comp_short_override,
                        )

        all_candidates = complete_evals + list(component_evals.values())
        all_candidates.sort(key=lambda c: c.raw_score, reverse=True)

        selected: list[_CandidateEval] = []
        primary_counter_counts: Counter[CounterTag] = Counter()
        used_ids: set[int] = set()

        for cand in all_candidates:
            if len(selected) >= 3:
                break
            if cand.item.id in used_ids:
                continue
            if any(
                (s.is_component and s.builds_into and s.builds_into.id == cand.item.id)
                or (cand.is_component and cand.builds_into and cand.builds_into.id == s.item.id)
                for s in selected
            ):
                if not (cand.gold_needed == 0 and len(selected) == 0):
                    continue
            if primary_counter_counts[cand.primary_counter] >= 2 and len(all_candidates) > 5:
                continue

            selected.append(cand)
            used_ids.add(cand.item.id)
            primary_counter_counts[cand.primary_counter] += 1

        if len(selected) < 3:
            for cand in all_candidates:
                if len(selected) >= 3:
                    break
                if cand.item.id not in used_ids:
                    selected.append(cand)
                    used_ids.add(cand.item.id)

        max_raw = max((c.raw_score for c in selected), default=1.0)
        scale_ref = max(max_raw, 42.0)

        results: list[RecommendedItem] = []
        for idx, cand in enumerate(selected, start=1):
            can_buy = cand.effective_cost <= current_gold
            status = "COMPRAR AHORA" if can_buy else f"AHORRAR {cand.gold_needed} ORO"
            priority = round(min(99.0, max(35.0, (cand.raw_score / scale_ref) * 96.0)), 1)
            if cand.is_core_first and cand.core_reason:
                reason = cand.core_reason
                short_reason = cand.core_short_reason or "Core #1"
            elif cand.reason_override:
                reason = cand.reason_override
                short_reason = cand.short_reason_override or "Counter 1v1"
            else:
                reason, short_reason = self._build_dynamic_reasons(cand, threat_profile, contributors)

            results.append(
                RecommendedItem(
                    rank=idx,
                    item_id=cand.item.id,
                    name=cand.item.name,
                    icon_url=cand.item.icon_url,
                    total_cost=cand.item.gold_total,
                    effective_cost=cand.effective_cost,
                    gold_needed=cand.gold_needed,
                    status=status,
                    can_buy_now=can_buy,
                    is_component=cand.is_component,
                    builds_into=cand.builds_into.name if cand.builds_into else None,
                    builds_into_id=cand.builds_into.id if cand.builds_into else None,
                    owned_components=cand.owned_components,
                    priority_score=priority,
                    counters=cand.matched_counters or cand.item.counters,
                    archetypes=cand.item.archetypes,
                    reason=reason,
                    short_reason=short_reason,
                )
            )

        return results

    def _calculate_effective_cost(
        self,
        target_item: CatalogItem,
        inventory_ids: list[int],
    ) -> tuple[int, list[OwnedComponentInfo]]:
        owned_pool = Counter(inventory_ids)
        matched: list[OwnedComponentInfo] = []

        def consume_components(item: CatalogItem) -> int:
            discount = 0
            for comp_id in item.from_items:
                comp = self.ddragon.get_item(comp_id)
                if not comp:
                    continue
                if owned_pool[comp_id] > 0:
                    owned_pool[comp_id] -= 1
                    discount += comp.gold_total
                    matched.append(
                        OwnedComponentInfo(
                            item_id=comp.id,
                            name=comp.name,
                            icon_url=comp.icon_url,
                            gold_value=comp.gold_total,
                        )
                    )
                elif comp.from_items:
                    discount += consume_components(comp)
            return discount

        total_discount = consume_components(target_item)
        effective_cost = max(0, target_item.gold_total - total_discount)
        return effective_cost, matched

    def _collect_recipe_components(self, item: CatalogItem) -> list[CatalogItem]:
        visited: set[int] = set()
        result: list[CatalogItem] = []

        def walk(curr: CatalogItem) -> None:
            for comp_id in curr.from_items:
                if comp_id in visited:
                    continue
                visited.add(comp_id)
                comp = self.ddragon.get_item(comp_id)
                if comp:
                    result.append(comp)
                    if comp.from_items:
                        walk(comp)

        walk(item)
        return result

    def _compute_item_score(
        self,
        item: CatalogItem,
        threat_weights: dict[CounterTag, float],
        fit_multiplier: float,
        is_support_role: bool,
        effective_cost: int,
        current_gold: int,
        owned_components_count: int,
        is_component: bool,
        already_has_grievous: bool,
        parent_score_hint: float = 0.0,
        match_analysis: MatchAnalysis | None = None,
        active_player: ActivePlayerData | None = None,
    ) -> tuple[float, CounterTag, list[CounterTag]]:
        counter_pairs = [(c, threat_weights[c]) for c in item.counters]
        counter_pairs.sort(key=lambda pair: pair[1], reverse=True)

        primary_counter = counter_pairs[0][0]
        matched_counters = [c for c, val in counter_pairs if val >= 4.0] or [primary_counter]

        affinity = 0.0
        for idx, (tag, threat_val) in enumerate(counter_pairs):
            multiplier = 1.0 if idx == 0 else 0.52
            weight = threat_val * multiplier

            if tag == "HEALING":
                if already_has_grievous and is_component:
                    weight *= 0.25
                elif threat_val >= 6.5:
                    weight *= 1.45
                elif threat_val >= 5.0:
                    weight *= 1.2
            elif tag == "ANTI_TANK" and threat_val >= 6.0:
                weight *= 1.3
            elif tag == "TENACITY" and threat_val >= 6.5:
                weight *= 1.2
            elif tag in {"VS_AD", "VS_AP"} and threat_val >= 6.5:
                weight *= 1.18

            affinity += weight

        score = affinity * 2.75 * fit_multiplier

        # Support economy preference: boost cheap utility / tank support items, penalize expensive carry items
        if is_support_role:
            if item.is_support_item or item.gold_total <= 2400:
                score += 11.0
            elif item.gold_total >= 3000:
                score -= 9.0

        high_matched = [c for c, val in counter_pairs if val >= 5.5]
        if len(high_matched) >= 2:
            score += 6.5

        if is_component:
            if item.id in _HIGH_VALUE_COMPONENTS:
                score += 5.5
            else:
                score *= 0.82
            score += min(4.5, parent_score_hint * 0.08)

        if effective_cost <= current_gold:
            score += 18.0 if not is_component else 15.5
        elif effective_cost <= current_gold + 150:
            score += 9.5
        elif effective_cost <= current_gold + 600:
            score += 4.0
        else:
            gold_gap = effective_cost - current_gold
            score -= min(10.0, gold_gap / 320.0)

        if not is_component and owned_components_count > 0:
            score += min(9.0, owned_components_count * 4.5)

        # Mid / Late Game macro adaptation
        if match_analysis is not None:
            # Late game: % armor/magic penetration scales massively as base resistances rise
            if match_analysis.game_stage == "LATE_GAME" and "ANTI_TANK" in item.counters:
                score += 6.5
            # Ahead with bounty in Mid/Late: protect lead with offensive-defensive items (GA, Death's Dance, Maw, Zhonya, Sterak, Banshee)
            has_bounty = active_player is not None and (active_player.scores.kills - active_player.scores.deaths) >= 2
            if (
                match_analysis.game_stage in {"MID_GAME", "LATE_GAME"}
                and (match_analysis.team_state == "VENTAJA" or has_bounty)
                and item.id in {3026, 6333, 3156, 3157, 3102, 3053, 3139, 3814}
            ):
                score += 5.5

        return round(score, 2), primary_counter, matched_counters

    def _build_dynamic_reasons(
        self,
        cand: _CandidateEval,
        threat: ThreatProfile,
        contributors: dict[CounterTag, list[tuple[EnemyPlayerData, float]]],
    ) -> tuple[str, str]:
        primary = cand.primary_counter
        top_enemies = [e for e, val in contributors.get(primary, []) if val >= 6.8][:2]
        if not top_enemies:
            top_enemies = [e for e, val in contributors.get(primary, []) if val >= 4.0][:1]
        if not top_enemies:
            top_enemies = [e for e, _ in contributors.get(primary, [])[:1]]

        enemy_str = " + ".join(
            f"{e.champion_name} ({e.scores.kills}/{e.scores.deaths})"
            for e in top_enemies
        )
        short_enemies = "+".join(e.champion_name for e in top_enemies[:2])

        prefix_map: dict[CounterTag, str] = {
            "HEALING": "Alta curación enemiga" if threat.healing_threat >= 6.5 else "Curación enemiga relevante",
            "ANTI_TANK": "Tanques/armadura enemigos" if threat.tank_threat >= 6.0 else "Penetración contra línea frontal",
            "VS_AD": "Alto daño físico (AD)" if threat.ad_threat >= 6.5 else "Mitigación contra daño AD",
            "VS_AP": "Alto daño mágico (AP)" if threat.ap_threat >= 6.5 else "Resistencia contra burst AP",
            "TENACITY": "Alto control de masas (CC)" if threat.cc_threat >= 6.5 else "Limpieza / Tenacidad contra CC",
        }

        reason = f"{prefix_map[primary]}: {enemy_str}" if enemy_str else prefix_map[primary]
        short_reason = (
            f"{_SHORT_PREFIX_ES[primary]}: {short_enemies}"
            if short_enemies
            else _COUNTER_LABELS_ES[primary]
        )

        secondary = [c for c in cand.matched_counters if c != primary]
        if secondary:
            sec_label = _COUNTER_LABELS_ES[secondary[0]]
            reason += f" · También aporta {sec_label}"
        elif cand.is_component and cand.builds_into:
            reason += f" · Camino a {cand.builds_into.name}"

        return reason, short_reason
