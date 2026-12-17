"""Universal Live Meta Build Provider for all 173 League champions with per-patch disk caching.

Combines:
  1. On-demand live patch meta fetching (cached once per patch per champion+role in backend/cache/meta_{patch}/).
  2. Curated Season 2026 core build paths across all 5 roles.
  3. Data Dragon validated archetype fallbacks (guaranteed 100% coverage offline or online).
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
from pathlib import Path
from typing import Any, Literal

import httpx
from pydantic import BaseModel, Field

from backend.ddragon import (
    FEATS_TIER3_BOOTS_IDS,
    SUPPORT_QUEST_ITEM_IDS,
    UPGRADED_BOOTS_IDS,
    DataDragonService,
    _normalize_key,
)
from backend.models import (
    ArchetypeTag,
    BuildItemNode,
    FullBuildRoadmap,
    SkillOrderPlan,
    StarterItemInfo,
)
from backend.paths import get_cache_dir

logger = logging.getLogger("lol_assistant.meta_builds")

_UGG_ROLE_SLUG: dict[str, str] = {
    "top": "top",
    "jungle": "jungle",
    "middle": "mid",
    "mid": "mid",
    "bottom": "adc",
    "adc": "adc",
    "utility": "support",
    "support": "support",
}

_DDRAGON_ITEM_IMG_RE = re.compile(r"/img/item/(\d{4})\.png")
_UGG_SLUG_SPECIAL: dict[str, str] = {
    "monkeyking": "wukong",
    "wukong": "wukong",
    "renata": "renata",
    "nunu": "nunu",
    "chogath": "chogath",
    "khazix": "khazix",
    "velkoz": "velkoz",
    "kaisa": "kaisa",
    "kogmaw": "kogmaw",
    "reksai": "reksai",
    "belveth": "belveth",
    "ksante": "ksante",
    "drmundo": "drmundo",
    "leesin": "leesin",
    "masteryi": "masteryi",
    "missfortune": "missfortune",
    "twistedfate": "twistedfate",
    "tahmkench": "tahmkench",
    "xinzhao": "xinzhao",
    "jarvaniv": "jarvaniv",
    "aurelionsol": "aurelionsol",
}

# Curated Season 2026 (Patch 16.24 / 26.24) full core paths: (core_items[1..3], boots, situational)
CURATED_META_BUILDS: dict[str, tuple[list[int], list[int], list[int]]] = {
    # AD Assassins
    "naafiri": ([6699, 6692, 6694], [3158, 3111, 3047], [3814, 3026, 6609, 3156, 6333]),
    "zed": ([6699, 6692, 6694], [3158, 3111, 3047], [3814, 3142, 3026, 3156, 6609]),
    "talon": ([3142, 6699, 6694], [3158, 3009, 3111], [3814, 6692, 3026, 3156, 6609]),
    "qiyana": ([3142, 6699, 6694], [3158, 3111, 3047], [3814, 6697, 3026, 3156]),
    "khazix": ([3142, 6699, 6694], [3158, 3047, 3111], [3814, 6697, 3026, 3156]),
    "rengar": ([6698, 3142, 6694], [3158, 3047, 3111], [3814, 3036, 3026, 3156]),
    "pyke": ([3142, 3179, 3814], [3009, 3158, 3111], [3026, 3156, 6699]),
    # Mid / Mage Supports / AP Mages & Assassins
    "neeko": ([3152, 3157, 4645], [3158, 3020], [3165, 3135, 3102, 3089, 3118]),
    "annie": ([3118, 3152, 4645], [3020, 3158], [3157, 3135, 3089, 3165, 3102]),
    "ahri": ([3118, 4629, 3157], [3020, 3158], [3089, 3135, 3102, 3165, 6655]),
    "syndra": ([6655, 4645, 3089], [3020, 3158], [3157, 3135, 3102, 3165]),
    "lux": ([3118, 4645, 3089], [3020, 3158], [3157, 3135, 3165, 3102]),
    "orianna": ([6655, 3003, 3089], [3020, 3158], [3157, 3135, 3102, 6653]),
    "hwei": ([2503, 6653, 3089], [3020, 3158], [3157, 3135, 3165, 3003]),
    "viktor": ([2503, 6653, 3089], [3020, 3158], [3157, 3135, 3102, 3100]),
    "cassiopeia": ([3003, 6653, 3116], [], [3157, 3135, 3102, 3089]),
    "malzahar": ([2503, 6653, 3116], [3020, 3158], [3157, 3135, 3165, 3102]),
    "lissandra": ([3118, 3157, 4645], [3020, 3158], [3089, 3135, 3102, 3165]),
    "vex": ([3118, 4645, 3157], [3020, 3158], [3089, 3135, 3102, 3165]),
    "fizz": ([3100, 3157, 3089], [3020, 3158], [4645, 3135, 3102]),
    "ekko": ([3100, 3115, 3089], [3020, 3111], [3157, 3135, 4645, 3102]),
    "katarina": ([3115, 3100, 3157], [3020, 3111], [4645, 3089, 3135]),
    "vladimir": ([4629, 4633, 3089], [3158, 3020], [3157, 3135, 3152]),
    "sylas": ([3152, 3100, 3157], [3158, 3020], [3089, 3135, 4645, 3102]),
    "galio": ([3152, 2504, 3157], [3111, 3047], [3075, 3110, 6653, 3102]),
    "rumble": ([6653, 4645, 3157], [3020, 3047], [3135, 3089, 3165]),
    "brand": ([6653, 3116, 3157], [3020, 3158], [3165, 3135, 2503]),
    "zyra": ([6653, 3116, 3157], [3020, 3158], [3165, 3135, 2503]),
    "morgana": ([6653, 3157, 3165], [3158, 3020], [3116, 3102, 3135]),
    # ADCs / Marksmen
    "jinx": ([3032, 3031, 3085], [3006], [3036, 3033, 3026, 3072, 3139]),
    "kaisa": ([6672, 3124, 3115], [3006], [3157, 3036, 3033, 3026, 3302]),
    "caitlyn": ([6676, 3031, 3094], [3006], [3036, 3033, 3026, 3072]),
    "jhin": ([6676, 3031, 3094], [3009], [3036, 3033, 3026, 3139]),
    "lucian": ([3508, 3031, 6675], [3158, 3006], [3036, 3033, 3026, 3156]),
    "draven": ([3072, 6676, 3031], [3006], [3036, 3033, 3026, 3139]),
    "ezreal": ([3078, 3004, 6694], [3158], [3156, 3026, 3033, 3139]),
    "corki": ([3078, 3508, 3031], [3006, 3020], [3036, 3033, 3026, 3156]),
    "vayne": ([3153, 3124, 3302], [3006], [3091, 3026, 3139, 3143]),
    "kogmaw": ([3153, 3124, 3085], [3006], [3302, 3091, 3026, 3143]),
    "xayah": ([3508, 6675, 3031], [3006], [3036, 3033, 3026, 3139]),
    "ashe": ([6672, 3032, 3031], [3006], [3036, 3033, 3091, 3026]),
    "missfortune": ([3072, 6676, 3031], [3006, 3009], [3036, 3033, 3026]),
    # Top / Jungle Fighters & Bruisers
    "darius": ([6631, 3053, 3742], [3047, 3111], [6333, 3071, 3156, 3143, 6609]),
    "aatrox": ([6692, 6610, 3053], [3047, 3111], [6333, 3071, 3156, 6609, 3065]),
    "camille": ([3078, 3074, 3053], [3047, 3111], [6333, 3156, 3026, 6609]),
    "leesin": ([6692, 6610, 3071], [3047, 3111], [6333, 3053, 3156, 3026]),
    "jarvaniv": ([6692, 6610, 3071], [3047, 3111], [6333, 3053, 3156, 3026]),
    "nocturne": ([6631, 3073, 3071], [3047, 3111], [6333, 3053, 3156, 3026]),
    "viego": ([6672, 3078, 6610], [3047, 3111], [6333, 3053, 3156, 3026]),
    "pantheon": ([6692, 6610, 3071], [3047, 3111], [6333, 3053, 3156, 3814]),
    "vi": ([6610, 3071, 3053], [3047, 3111], [6333, 3156, 3026]),
    "jax": ([3078, 6610, 3157], [3047, 3111], [3053, 6333, 3156, 3153]),
    "garen": ([6631, 3046, 3742], [3006, 3009], [3053, 3071, 4401]),
    "sett": ([6631, 3071, 3053], [3047, 3111], [3748, 6333, 3742]),
    # Tanks & Supports
    "ornn": ([3068, 2504, 3075], [3047, 3111], [3110, 3143, 6665, 3065]),
    "malphite": ([3068, 3075, 2504], [3047, 3111], [3110, 3143, 6665]),
    "ksante": ([6662, 2504, 3075], [3047, 3111], [6665, 3143, 3110]),
    "amumu": ([6653, 3068, 3075], [3047, 3111], [2504, 3110, 3143, 3157]),
    "leona": ([3190, 3050, 3109], [3047, 3111], [3075, 3110, 2504]),
    "nautilus": ([3190, 3050, 3109], [3009, 3047, 3111], [3075, 3110, 2504]),
    "thresh": ([3190, 3109, 3050], [3009, 3158], [3075, 3110, 3222]),
    "alistar": ([3190, 3050, 3109], [3009, 3111], [3075, 3110]),
    "braum": ([3190, 3109, 3050], [3047, 3111], [3075, 3110]),
    "lulu": ([6617, 3504, 3107], [3158], [3222, 6616, 3190, 3165]),
    "soraka": ([6617, 3107, 3222], [3158], [6616, 3504, 3190, 3165]),
    "janna": ([6617, 3107, 2065], [3009, 3158], [3222, 3504, 3190]),
    "milio": ([6620, 6617, 3504], [3158], [3107, 3222, 6616]),
}

ARCHETYPE_FALLBACK_BUILDS: dict[ArchetypeTag, tuple[list[int], list[int], list[int]]] = {
    "AD_ASSASSIN": ([6699, 6692, 6694], [3158, 3111, 3047], [3814, 3142, 3026, 3156, 6609]),
    "AD_CARRY": ([6672, 3031, 3036], [3006], [3033, 3026, 3072, 3139, 3156]),
    "AD_BRUISER": ([6692, 6610, 3071], [3047, 3111], [3053, 6333, 3156, 6609, 3026]),
    "AP_MAGE": ([6655, 4645, 3157], [3020, 3158], [3135, 3089, 3165, 3102, 6653]),
    "AP_ASSASSIN": ([3118, 4645, 3157], [3020, 3158], [3089, 3135, 3102, 3152]),
    "TANK": ([3068, 2504, 3075], [3047, 3111], [3110, 3143, 6665, 3065]),
    "ENCHANTER_SUPPORT": ([6617, 3107, 3222], [3158], [3504, 6616, 3190, 3165]),
}


class MetaBuildPlan(BaseModel):
    champion_id: str
    role: str
    patch: str
    opponent_id: str | None = None
    core_items: list[int] = Field(default_factory=list)
    boots: list[int] = Field(default_factory=list)
    situational_items: list[int] = Field(default_factory=list)
    matchup_adjustments: list[str] = Field(default_factory=list)
    win_rate: float | None = None
    matches_count: int | None = None
    rank_tier: str = "Esmeralda+"
    live_primary_tree: int | None = None
    live_sub_tree: int | None = None
    live_rune_ids: list[int] = Field(default_factory=list)
    live_skill_order: list[Literal["Q", "W", "E"]] = Field(default_factory=list)
    source: str = "curated"  # live_meta | curated | archetype


# Champion trait lookups for matchup-reactive build tuning (all 173 champions supported via Data Dragon fallback)
_HEAVY_HEAL_OPPONENTS = {
    "sylas", "aatrox", "vladimir", "warwick", "briar", "soraka", "yuumi", "mundo",
    "drmundo", "swain", "irelia", "fiora", "zac", "redkayn", "kayn", "sona", "nami",
    "milio", "olaf", "illaoi", "volibear", "maokai", "trundle", "senna", "naafiri",
}
_HEAVY_CC_OPPONENTS = {
    "malzahar", "lissandra", "twistedfate", "leona", "nautilus", "morgana", "lux",
    "amumu", "sejuani", "annie", "vex", "ahri", "syndra", "neeko", "ashe", "varus",
    "skarner", "vi", "maokai", "rammus", "thresh", "braum", "pantheon", "galio",
}
_AD_ASSASSIN_OPPONENTS = {
    "zed", "talon", "qiyana", "naafiri", "khazix", "rengar", "pyke", "yasuo", "yone",
    "irelia", "pantheon", "akshan", "tristana", "jayce", "riven",
}
_AP_BURST_OPPONENTS = {
    "sylas", "leblanc", "fizz", "ekko", "katarina", "akali", "syndra", "annie",
    "vex", "ahri", "lux", "neeko", "aurora", "diana", "lissandra", "veigar", "zoe",
    "viktor", "orianna", "hwei", "brand", "rumble",
}

_SSR_DATA_RE = re.compile(r"window\.__SSR_DATA__\s*=\s*(\{.*?\})\s*;?\s*</script>", re.DOTALL)
_WINRATE_HTML_RE = re.compile(r"(\d{2}\.\d{1,2})%\s*(?:Win\s*Rate|WR)", re.IGNORECASE)
_MATCHES_HTML_RE = re.compile(r"([\d,]{3,8})\s*(?:Matches|Games)", re.IGNORECASE)
_RUNE_TREES_VALID = {8000, 8100, 8200, 8300, 8400}


class MetaBuildProvider:
    """Resolves and caches real patch Core + Situational + Matchup builds for all 173 champions."""

    def __init__(self, ddragon: DataDragonService, cache_dir: Path | None = None) -> None:
        self.ddragon = ddragon
        self.cache_dir = cache_dir or (get_cache_dir() / "meta_builds")
        self._mem_cache: dict[tuple[str, str, str], MetaBuildPlan] = {}
        self._locks: dict[tuple[str, str, str], asyncio.Lock] = {}

    def _canonical_role(self, role: str | None, archetype: ArchetypeTag, is_support: bool) -> str:
        raw = (role or "").strip().lower()
        if raw in _UGG_ROLE_SLUG:
            return _UGG_ROLE_SLUG[raw]
        if is_support or archetype == "ENCHANTER_SUPPORT":
            return "support"
        if archetype == "AD_CARRY":
            return "adc"
        if archetype in {"AP_MAGE", "AP_ASSASSIN", "AD_ASSASSIN"}:
            return "mid"
        return "top"

    def _champion_slug(self, champion_id: str) -> str:
        norm = _normalize_key(champion_id)
        return _UGG_SLUG_SPECIAL.get(norm, norm)

    async def get_meta_build(
        self,
        champion_id: str,
        archetype: ArchetypeTag,
        role: str | None = None,
        is_support: bool = False,
        opponent_id: str | None = None,
    ) -> MetaBuildPlan:
        """Return cached or freshly fetched MetaBuildPlan for ANY (champion, role, optional opponent)."""
        champ_info = self.ddragon.get_champion(champion_id)
        canonical_champ = champ_info.id if champ_info else champion_id.replace(" ", "")
        opp_info = self.ddragon.get_champion(opponent_id) if opponent_id else None
        canonical_opp = opp_info.id if opp_info else (opponent_id.replace(" ", "") if opponent_id else "")
        role_slug = self._canonical_role(role, archetype, is_support)
        patch = self.ddragon.version
        cache_key = (canonical_champ, role_slug, canonical_opp)

        if cache_key in self._mem_cache:
            return self._mem_cache[cache_key]

        lock = self._locks.setdefault(cache_key, asyncio.Lock())
        async with lock:
            if cache_key in self._mem_cache:
                return self._mem_cache[cache_key]

            # 1. Check disk cache for current patch (including matchup key if opponent provided)
            disk_plan = self._load_disk_cache(patch, canonical_champ, role_slug, canonical_opp)
            if disk_plan is not None:
                self._mem_cache[cache_key] = disk_plan
                return disk_plan

            # 2. Try live Emerald+ public meta page fetch (graceful 2.8s timeout, non-blocking fallback)
            live_plan = await self._fetch_live_meta_build(
                patch, canonical_champ, role_slug, opponent_id=canonical_opp or None
            )
            if live_plan is not None:
                tuned = self._apply_matchup_item_tuning(live_plan, archetype, canonical_opp or None)
                self._save_disk_cache(tuned)
                self._mem_cache[cache_key] = tuned
                return tuned

            # 3. Curated Season 2026 / Data Dragon validated Archetype fallback + Matchup tuning
            fallback_plan = self._build_fallback_plan(patch, canonical_champ, role_slug, archetype)
            tuned_fallback = self._apply_matchup_item_tuning(fallback_plan, archetype, canonical_opp or None)
            self._mem_cache[cache_key] = tuned_fallback
            return tuned_fallback

    def _cache_path(self, patch: str, champ_id: str, role_slug: str, opponent_id: str = "") -> Path:
        safe_patch = re.sub(r"[^0-9A-Za-z._-]", "_", patch)
        suffix = f"_vs_{opponent_id.lower()}" if opponent_id else ""
        return self.cache_dir / safe_patch / f"{champ_id.lower()}_{role_slug}{suffix}.json"

    def _load_disk_cache(
        self, patch: str, champ_id: str, role_slug: str, opponent_id: str = ""
    ) -> MetaBuildPlan | None:
        path = self._cache_path(patch, champ_id, role_slug, opponent_id)
        if not path.exists():
            return None
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            plan = MetaBuildPlan.model_validate(raw)
            if plan.core_items:
                return plan
        except Exception:
            return None
        return None

    def _save_disk_cache(self, plan: MetaBuildPlan) -> None:
        path = self._cache_path(plan.patch, plan.champion_id, plan.role, plan.opponent_id or "")
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(plan.model_dump_json(indent=2), encoding="utf-8")
        except Exception as exc:
            logger.debug("Could not persist meta build cache %s: %s", path, exc)

    async def _fetch_live_meta_build(
        self,
        patch: str,
        champ_id: str,
        role_slug: str,
        opponent_id: str | None = None,
    ) -> MetaBuildPlan | None:
        """Fetch live Emerald+ patch stats (WR%, matches, runes, items) from public SSR HTML."""
        slug = self._champion_slug(champ_id)
        url = f"https://u.gg/lol/champions/{slug}/build/{role_slug}"
        if opponent_id:
            opp_slug = self._champion_slug(opponent_id)
            url = f"{url}?opp={opp_slug}"

        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml",
            "Accept-Language": "en-US,en;q=0.9",
        }
        try:
            async with httpx.AsyncClient(timeout=2.8, follow_redirects=True) as client:
                resp = await client.get(url, headers=headers)
                if resp.status_code != 200:
                    return None
                html = resp.text
                if not html or "captcha" in html.lower() or "cf-turnstile" in html.lower():
                    return None

                # First attempt rich __SSR_DATA__ JSON extraction (gives real WR%, matches, runes & items)
                ssr_plan = self._parse_ssr_json_from_html(patch, champ_id, role_slug, opponent_id, html)
                if ssr_plan is not None:
                    return ssr_plan

                return self._parse_items_from_html(patch, champ_id, role_slug, opponent_id, html)
        except Exception as exc:
            logger.debug("Live meta fetch skipped for %s (%s): %s", champ_id, role_slug, exc)
            return None

    def _parse_ssr_json_from_html(
        self,
        patch: str,
        champ_id: str,
        role_slug: str,
        opponent_id: str | None,
        html: str,
    ) -> MetaBuildPlan | None:
        """Extract Emerald+ WR%, matches, runes and core items from embedded window.__SSR_DATA__."""
        match = _SSR_DATA_RE.search(html)
        if not match:
            return None
        try:
            ssr = json.loads(match.group(1))
        except Exception:
            return None

        if not isinstance(ssr, dict):
            return None

        # Walk SSR JSON looking for overview stats blocks (wins/matches, perks, rec_core_items/items)
        best_wr: float | None = None
        best_matches: int | None = None
        found_core: list[int] = []
        found_boots: list[int] = []
        found_sit: list[int] = []
        found_primary_tree: int | None = None
        found_sub_tree: int | None = None
        found_runes: list[int] = []
        found_skill_order: list[Literal["Q", "W", "E"]] = []

        def _valid_item_list(raw_list: Any) -> list[int]:
            out: list[int] = []
            if not isinstance(raw_list, list):
                return out
            for x in raw_list:
                iid = x.get("id") if isinstance(x, dict) else x
                try:
                    val = int(iid)
                except (TypeError, ValueError):
                    continue
                if val in SUPPORT_QUEST_ITEM_IDS or val in FEATS_TIER3_BOOTS_IDS:
                    continue
                cat = self.ddragon.get_item(val)
                if cat and cat.is_complete and val not in out:
                    out.append(val)
            return out

        def _walk(node: Any, depth: int = 0) -> None:
            nonlocal best_wr, best_matches, found_primary_tree, found_sub_tree
            if depth > 7:
                return
            if isinstance(node, dict):
                # 1. Detect (wins, matches) pair for Emerald+ overview
                wins = node.get("wins")
                matches = node.get("matches")
                if isinstance(wins, int) and isinstance(matches, int) and matches >= 50 and wins <= matches:
                    if best_matches is None or matches > best_matches:
                        best_matches = matches
                        best_wr = round((wins / matches) * 100.0, 1)

                # 2. Detect perk / rune block
                p_style = node.get("primary_style") or node.get("primaryStyle") or node.get("primary_tree")
                s_style = node.get("sub_style") or node.get("subStyle") or node.get("secondary_tree")
                perks = node.get("perks") or node.get("active_perks")
                if (
                    not found_runes
                    and isinstance(p_style, int)
                    and p_style in _RUNE_TREES_VALID
                    and isinstance(s_style, int)
                    and s_style in _RUNE_TREES_VALID
                    and isinstance(perks, list)
                    and len(perks) >= 6
                ):
                    clean_perks = [int(p) for p in perks if isinstance(p, int) and p in self.ddragon.runes]
                    if len(clean_perks) >= 6:
                        found_primary_tree = p_style
                        found_sub_tree = s_style
                        found_runes.extend(clean_perks[:9])

                # 3. Detect core / boots / situational item lists
                for core_k in ("rec_core_items", "core_items", "items"):
                    if not found_core and core_k in node:
                        cand = _valid_item_list(node.get(core_k))
                        if len(cand) >= 2:
                            for iid in cand:
                                cat = self.ddragon.get_item(iid)
                                if cat and (cat.is_boots or iid in UPGRADED_BOOTS_IDS):
                                    if iid not in found_boots:
                                        found_boots.append(iid)
                                elif len(found_core) < 3:
                                    found_core.append(iid)
                                elif len(found_sit) < 6:
                                    found_sit.append(iid)

                # 4. Detect skill priority string e.g. ["Q","W","E"] or "QWE"
                if not found_skill_order:
                    sk = node.get("rec_skill_priority") or node.get("skill_order") or node.get("max_order")
                    if isinstance(sk, list) and len(sk) == 3 and all(s in {"Q", "W", "E"} for s in sk):
                        found_skill_order.extend(sk)

                for v in node.values():
                    if isinstance(v, (dict, list)):
                        _walk(v, depth + 1)
            elif isinstance(node, list):
                for item in node[:20]:
                    if isinstance(item, (dict, list)):
                        _walk(item, depth + 1)

        _walk(ssr)

        # Also check plain HTML winrate/matches regex if SSR schema varied
        if best_wr is None:
            m_wr = _WINRATE_HTML_RE.search(html)
            if m_wr:
                try:
                    best_wr = round(float(m_wr.group(1)), 1)
                except ValueError:
                    pass
        if best_matches is None:
            m_mt = _MATCHES_HTML_RE.search(html)
            if m_mt:
                try:
                    best_matches = int(m_mt.group(1).replace(",", ""))
                except ValueError:
                    pass

        # If SSR gave stats/runes but items came via img tags, merge them cleanly
        if len(found_core) < 2:
            img_plan = self._parse_items_from_html(patch, champ_id, role_slug, opponent_id, html)
            if img_plan is not None:
                found_core = img_plan.core_items
                found_boots = found_boots or img_plan.boots
                found_sit = found_sit or img_plan.situational_items

        if len(found_core) < 2 and best_wr is None:
            return None

        # If we got real WR%/Matches/Runes but not items, keep curated core items enriched with real WR%!
        if len(found_core) < 2:
            norm = _normalize_key(champ_id)
            if norm in CURATED_META_BUILDS:
                c_core, c_boots, c_sit = CURATED_META_BUILDS[norm]
                found_core = [iid for iid in c_core if self.ddragon.get_item(iid) is not None]
                found_boots = [iid for iid in c_boots if self.ddragon.get_item(iid) is not None]
                found_sit = [iid for iid in c_sit if self.ddragon.get_item(iid) is not None]
            else:
                return None

        logger.info(
            "Loaded live Emerald+ %s stats for %s (%s%s): WR=%s%% matches=%s core=%s",
            patch,
            champ_id,
            role_slug,
            f" vs {opponent_id}" if opponent_id else "",
            best_wr,
            best_matches,
            found_core,
        )
        return MetaBuildPlan(
            champion_id=champ_id,
            role=role_slug,
            patch=patch,
            opponent_id=opponent_id,
            core_items=found_core[:3],
            boots=found_boots[:2],
            situational_items=found_sit[:6],
            win_rate=best_wr,
            matches_count=best_matches,
            rank_tier="Esmeralda+",
            live_primary_tree=found_primary_tree,
            live_sub_tree=found_sub_tree,
            live_rune_ids=found_runes,
            live_skill_order=found_skill_order,
            source="live_meta",
        )

    def _parse_items_from_html(
        self,
        patch: str,
        champ_id: str,
        role_slug: str,
        opponent_id: str | None,
        html: str,
    ) -> MetaBuildPlan | None:
        """Extract ordered Data Dragon item IDs from public SSR HTML and classify into Core, Boots, Situational."""
        matches = _DDRAGON_ITEM_IMG_RE.findall(html)
        if not matches:
            return None

        core_items: list[int] = []
        boots: list[int] = []
        situational: list[int] = []
        seen: set[int] = set()

        for raw_id in matches:
            iid = int(raw_id)
            if iid in seen or iid in SUPPORT_QUEST_ITEM_IDS or iid in FEATS_TIER3_BOOTS_IDS:
                continue
            cat = self.ddragon.get_item(iid)
            if not cat or not cat.is_complete:
                continue
            seen.add(iid)

            if cat.is_boots or iid in UPGRADED_BOOTS_IDS:
                if len(boots) < 2:
                    boots.append(iid)
            elif len(core_items) < 3:
                core_items.append(iid)
            elif len(situational) < 6:
                situational.append(iid)

        if len(core_items) < 2:
            return None

        best_wr: float | None = None
        best_matches: int | None = None
        m_wr = _WINRATE_HTML_RE.search(html)
        if m_wr:
            try:
                best_wr = round(float(m_wr.group(1)), 1)
            except ValueError:
                pass
        m_mt = _MATCHES_HTML_RE.search(html)
        if m_mt:
            try:
                best_matches = int(m_mt.group(1).replace(",", ""))
            except ValueError:
                pass

        return MetaBuildPlan(
            champion_id=champ_id,
            role=role_slug,
            patch=patch,
            opponent_id=opponent_id,
            core_items=core_items,
            boots=boots,
            situational_items=situational,
            win_rate=best_wr,
            matches_count=best_matches,
            rank_tier="Esmeralda+",
            source="live_meta",
        )

    def _apply_matchup_item_tuning(
        self,
        plan: MetaBuildPlan,
        archetype: ArchetypeTag,
        opponent_id: str | None,
    ) -> MetaBuildPlan:
        """Adapt boots & situational item priority specifically against the direct 1v1 lane opponent."""
        if not opponent_id:
            return plan

        opp_info = self.ddragon.get_champion(opponent_id)
        opp_name = opp_info.name if opp_info else opponent_id
        opp_norm = _normalize_key(opp_info.id if opp_info else opponent_id)
        opp_tags = set(opp_info.tags) if opp_info else set()

        sit = list(plan.situational_items)
        boots = list(plan.boots)
        adjustments: list[str] = []

        def promote_item(iid: int) -> None:
            if self.ddragon.get_item(iid) is None:
                return
            if iid in sit:
                sit.remove(iid)
            sit.insert(0, iid)

        def promote_boot(iid: int) -> None:
            if self.ddragon.get_item(iid) is None:
                return
            if iid in boots:
                boots.remove(iid)
            boots.insert(0, iid)

        is_healer = opp_norm in _HEAVY_HEAL_OPPONENTS
        is_cc = opp_norm in _HEAVY_CC_OPPONENTS
        is_ad_assassin = opp_norm in _AD_ASSASSIN_OPPONENTS or (
            "Assassin" in opp_tags and (opp_info.attack if opp_info else 0) >= 7
        )
        is_ap_burst = opp_norm in _AP_BURST_OPPONENTS or (
            opp_info is not None and opp_info.magic >= 7 and opp_info.attack <= 5
        )
        is_tank = "Tank" in opp_tags or (opp_info is not None and opp_info.defense >= 8)

        # 1. Anti-heal priority against high-sustain lane opponents (Sylas, Aatrox, Vladimir, Warwick, Soraka...)
        if is_healer:
            if archetype in {"AP_MAGE", "AP_ASSASSIN", "ENCHANTER_SUPPORT"}:
                promote_item(3165)  # Morellonomicón (Orbe del Olvido 800g temprano)
                adjustments.append(
                    f"Contra {opp_name}: compra Orbe del Olvido (800g) tras tu 1er componente para cortar su curación."
                )
            elif archetype == "AD_CARRY":
                promote_item(3033)  # Recordatorio Mortal (Verdugo 800g)
                adjustments.append(
                    f"Contra {opp_name}: considera Llamado del Verdugo (800g) temprano y evoluciona a Recordatorio Mortal."
                )
            elif archetype in {"AD_ASSASSIN", "AD_BRUISER"}:
                promote_item(6609)  # Sierraespada Quimopunk
                adjustments.append(
                    f"Contra {opp_name}: Llamado del Verdugo (800g) reduce su sustain en trades largos."
                )
            elif archetype == "TANK":
                promote_item(3075)  # Cota de Espinas (Chaleco de Zarzas 800g)
                adjustments.append(
                    f"Contra {opp_name}: Chaleco de Zarzas (800g) castiga su curación en cuerpo a cuerpo."
                )

        # 2. Defensive counter against AD Assassin / Burst in lane
        if is_ad_assassin:
            if archetype in {"AP_MAGE", "AP_ASSASSIN"}:
                promote_item(3157)  # Reloj de Arena de Zhonya
                adjustments.append(
                    f"Contra {opp_name}: prioriza Brazalete de la Buscadora / Zhonya para sobrevivir su all-in."
                )
            elif archetype in {"AD_BRUISER", "TANK"}:
                promote_boot(3047)  # Punteras de Acero Revestidas
                promote_item(6333 if archetype == "AD_BRUISER" else 3110)
                adjustments.append(
                    f"Contra {opp_name}: Punteras de Acero Revestidas reducen drásticamente su burst físico."
                )
            elif archetype == "AD_CARRY":
                promote_item(3026)  # Ángel Guardián

        # 3. Defensive MR / Spellshield against AP Burst & Pick CC (Sylas, Syndra, Malzahar, Lissandra...)
        if is_ap_burst or is_cc:
            if archetype in {"AP_MAGE", "AP_ASSASSIN"}:
                promote_item(3102)  # Velo de la Banshee
                if is_cc:
                    adjustments.append(
                        f"Contra {opp_name}: Velo de la Banshee bloquea su herramienta clave de engage/CC."
                    )
                elif not is_healer:
                    adjustments.append(
                        f"Contra {opp_name}: Velo de la Banshee o Botas de Mercurio mitigan su combo mágico."
                    )
            elif archetype in {"AD_ASSASSIN", "AD_BRUISER", "AD_CARRY"}:
                if is_cc and archetype == "AD_CARRY":
                    promote_item(3139)  # Cimitarra Mercurial (Fajín)
                    adjustments.append(
                        f"Contra {opp_name}: Fajín de Mercurio (1300g) evita morir en su CC definitivo."
                    )
                else:
                    promote_item(3156)  # Fauces de Malmortius
                    if archetype in {"AD_BRUISER", "AD_ASSASSIN"}:
                        promote_boot(3111)  # Botas de Mercurio
                    adjustments.append(
                        f"Contra {opp_name}: Sorbechizos / Malmortius te da escudo mágico contra su burst."
                    )
            elif archetype == "TANK":
                promote_item(2504)  # Resplandor Vacuo / Kaenic Rookern
                promote_boot(3111)
                adjustments.append(
                    f"Contra {opp_name}: prioriza Resistencia Mágica y Botas de Mercurio en línea."
                )

        # 4. Anti-tank penetration against heavy tanks
        if is_tank:
            if archetype in {"AP_MAGE", "AP_ASSASSIN"}:
                promote_item(6653)  # Tormento de Liandry
                promote_item(3135)  # Báculo del Vacío
                adjustments.append(
                    f"Contra {opp_name}: Liandry + Penetración Mágica % derriten su vida y resistencia."
                )
            elif archetype == "AD_CARRY":
                promote_item(3036)  # Recuerdos de Lord Dominik
                adjustments.append(
                    f"Contra {opp_name}: Recuerdos de Lord Dominik de 3er ítem para atravesar su armadura."
                )
            elif archetype in {"AD_BRUISER", "AD_ASSASSIN"}:
                promote_item(3071 if archetype == "AD_BRUISER" else 6694)
                adjustments.append(
                    f"Contra {opp_name}: prioriza Cuchilla Oscura / Serylda para romper su armadura."
                )

        return plan.model_copy(
            update={
                "opponent_id": opp_info.id if opp_info else opponent_id,
                "boots": boots[:2],
                "situational_items": sit[:7],
                "matchup_adjustments": adjustments[:3],
            }
        )

    def _build_fallback_plan(
        self,
        patch: str,
        champ_id: str,
        role_slug: str,
        archetype: ArchetypeTag,
    ) -> MetaBuildPlan:
        norm = _normalize_key(champ_id)
        if norm in CURATED_META_BUILDS:
            core, boots, sit = CURATED_META_BUILDS[norm]
            source = "curated"
        else:
            core, boots, sit = ARCHETYPE_FALLBACK_BUILDS[archetype]
            source = "archetype"

        # Validate every ID against the live synced Data Dragon catalog
        valid_core = [iid for iid in core if self.ddragon.get_item(iid) is not None]
        valid_boots = [iid for iid in boots if self.ddragon.get_item(iid) is not None]
        valid_sit = [iid for iid in sit if self.ddragon.get_item(iid) is not None]

        return MetaBuildPlan(
            champion_id=champ_id,
            role=role_slug,
            patch=patch,
            core_items=valid_core,
            boots=valid_boots,
            situational_items=valid_sit,
            source=source,
        )


# Curated Ability Max Order (1st > 2nd > 3rd) for iconic champions across all 5 roles
SKILL_MAX_ORDER: dict[str, tuple[Literal["Q", "W", "E"], Literal["Q", "W", "E"], Literal["Q", "W", "E"]]] = {
    "galio": ("Q", "W", "E"),
    "annie": ("Q", "W", "E"),
    "neeko": ("Q", "E", "W"),
    "naafiri": ("Q", "E", "W"),
    "ahri": ("Q", "W", "E"),
    "syndra": ("Q", "E", "W"),
    "lux": ("E", "Q", "W"),
    "orianna": ("Q", "W", "E"),
    "hwei": ("Q", "E", "W"),
    "malzahar": ("E", "Q", "W"),
    "lissandra": ("Q", "W", "E"),
    "vex": ("Q", "E", "W"),
    "fizz": ("E", "W", "Q"),
    "ekko": ("Q", "E", "W"),
    "katarina": ("Q", "E", "W"),
    "talon": ("W", "Q", "E"),
    "zed": ("Q", "E", "W"),
    "yasuo": ("Q", "E", "W"),
    "yone": ("Q", "E", "W"),
    "twistedfate": ("Q", "W", "E"),
    "jinx": ("Q", "W", "E"),
    "kaisa": ("Q", "E", "W"),
    "caitlyn": ("Q", "W", "E"),
    "ezreal": ("Q", "E", "W"),
    "jhin": ("Q", "W", "E"),
    "lucian": ("Q", "E", "W"),
    "corki": ("Q", "E", "W"),
    "darius": ("Q", "E", "W"),
    "aatrox": ("Q", "E", "W"),
    "ornn": ("W", "Q", "E"),
    "malphite": ("Q", "E", "W"),
    "camille": ("Q", "E", "W"),
    "amumu": ("E", "Q", "W"),
    "leesin": ("Q", "W", "E"),
    "jarvaniv": ("Q", "E", "W"),
    "vi": ("Q", "E", "W"),
    "lulu": ("E", "W", "Q"),
    "janna": ("W", "E", "Q"),
    "soraka": ("W", "Q", "E"),
    "leona": ("W", "E", "Q"),
    "nautilus": ("Q", "W", "E"),
    "thresh": ("Q", "E", "W"),
    "braum": ("Q", "E", "W"),
    "morgana": ("W", "Q", "E"),
    "brand": ("W", "E", "Q"),
}


def build_levels_1_to_18(
    first: Literal["Q", "W", "E"],
    second: Literal["Q", "W", "E"],
    third: Literal["Q", "W", "E"],
) -> list[Literal["Q", "W", "E", "R"]]:
    """Generate a standard League 1-18 skill point progression for a given max order."""
    return [
        first,   # 1
        second,  # 2
        third,   # 3
        first,   # 4
        first,   # 5
        "R",     # 6
        first,   # 7
        second,  # 8
        first,   # 9 (max 1st)
        second,  # 10
        "R",     # 11
        second,  # 12
        second,  # 13 (max 2nd)
        third,   # 14
        third,   # 15
        "R",     # 16
        third,   # 17
        third,   # 18 (max 3rd)
    ]


async def build_full_roadmap(
    ddragon: DataDragonService,
    plan: MetaBuildPlan,
    starting_items: list[StarterItemInfo] | None = None,
) -> FullBuildRoadmap:
    """Convert a MetaBuildPlan into a Blitz-style FullBuildRoadmap (Build Order, 6 Completed, Situational, Skills 1-18)."""
    champ = ddragon.get_champion(plan.champion_id)
    champ_id = champ.id if champ else plan.champion_id
    champ_name = champ.name if champ else plan.champion_id
    champ_icon = champ.icon_url if champ else ddragon.get_champion_icon_url(champ_id)

    def to_node(iid: int) -> BuildItemNode | None:
        cat = ddragon.get_item(iid)
        if not cat:
            return None
        return BuildItemNode(
            item_id=cat.id,
            name=cat.name,
            icon_url=cat.icon_url,
            cost=cat.gold_total,
            counters=list(cat.counters),
        )

    # 1. Completed 6-item build roadmap: Core 1 -> Boots -> Core 2 -> Core 3 -> Sit 1 -> Sit 2
    completed_ids: list[int] = []
    if plan.core_items:
        completed_ids.append(plan.core_items[0])
    if plan.boots:
        completed_ids.append(plan.boots[0])
    for cid in plan.core_items[1:3]:
        if cid not in completed_ids:
            completed_ids.append(cid)
    for sid in plan.situational_items:
        if len(completed_ids) >= 6:
            break
        if sid not in completed_ids:
            completed_ids.append(sid)

    completed_nodes = [n for iid in completed_ids if (n := to_node(iid)) is not None]

    # 2. Build Order (components of Core 1 -> Core 1 -> Boots -> components of Core 2 -> Core 2)
    order_nodes: list[BuildItemNode] = []
    if plan.core_items:
        c1 = ddragon.get_item(plan.core_items[0])
        if c1:
            for comp_id in c1.from_items[:2]:
                if (cn := to_node(comp_id)) is not None:
                    order_nodes.append(cn)
            if (c1n := to_node(c1.id)) is not None:
                order_nodes.append(c1n)
    if plan.boots:
        if (bn := to_node(plan.boots[0])) is not None:
            order_nodes.append(bn)
    if len(plan.core_items) >= 2:
        c2 = ddragon.get_item(plan.core_items[1])
        if c2:
            for comp_id in c2.from_items[:2]:
                if (cn := to_node(comp_id)) is not None:
                    order_nodes.append(cn)
            if (c2n := to_node(c2.id)) is not None:
                order_nodes.append(c2n)

    # 3. Situational pool (unique items beyond the core 3)
    core_set = set(plan.core_items[:3]) | set(plan.boots[:1])
    sit_ids = [sid for sid in plan.situational_items if sid not in core_set]
    # Add extra boots option if available
    for b_alt in plan.boots[1:]:
        if b_alt not in sit_ids and b_alt not in core_set:
            sit_ids.append(b_alt)
    situational_nodes = [n for iid in sit_ids[:7] if (n := to_node(iid)) is not None]

    # 4. Ability Max Order (prefer live patch order if extracted, else curated)
    norm = _normalize_key(champ_id)
    if len(plan.live_skill_order) == 3:
        first, second, third = plan.live_skill_order[0], plan.live_skill_order[1], plan.live_skill_order[2]
    else:
        first, second, third = SKILL_MAX_ORDER.get(norm, ("Q", "W", "E"))
    spells_map = await ddragon.get_champion_spells(champ_id)
    ordered_spells = [spells_map[k] for k in (first, second, third) if k in spells_map]
    skill_order = SkillOrderPlan(
        max_order=[first, second, third],
        spells=ordered_spells,
        levels_1_to_18=build_levels_1_to_18(first, second, third),
    )

    opp_info = ddragon.get_champion(plan.opponent_id) if plan.opponent_id else None
    opp_name = opp_info.name if opp_info else (plan.opponent_id or "")

    return FullBuildRoadmap(
        champion_id=champ_id,
        champion_name=champ_name,
        champion_icon_url=champ_icon,
        role=plan.role,
        source=plan.source,
        win_rate=plan.win_rate,
        matches_count=plan.matches_count,
        rank_tier=plan.rank_tier,
        opponent_name=opp_name,
        matchup_adjustments=list(plan.matchup_adjustments),
        starting_items=starting_items or [],
        build_order=order_nodes[:9],
        completed_items=completed_nodes[:6],
        situational_items=situational_nodes,
        skill_order=skill_order,
    )
