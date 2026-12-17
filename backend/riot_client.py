"""Background reader for Riot's official Live Client Data API (127.0.0.1:2999)."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import httpx

from backend.ddragon import DataDragonService
from backend.models import (
    ActivePlayerData,
    ActivePlayerStats,
    EnemyPlayerData,
    EnemySummonerSpell,
    LiveGameSnapshot,
    PlayerItem,
    PlayerScores,
)

logger = logging.getLogger("lol_assistant.riot_client")

RIOT_LIVE_API_URL = "https://127.0.0.1:2999/liveclientdata/allgamedata"
POLL_INTERVAL_SECONDS = 2.5

# Ionian Boots of Lucidity (3158) + Crimson Lucidity Feats upgrade (3171) -> +10 Summoner Spell Haste
_IONIAN_BOOTS_IDS = {3158, 3171}

# Canonical Summoner Spell metadata: (key, short_label, es_name, base_cooldown_sec)
_SUMMONER_SPELLS_META: dict[str, tuple[str, str, str, int]] = {
    "SummonerFlash": ("SummonerFlash", "F", "Destello", 300),
    "SummonerTeleport": ("SummonerTeleport", "TP", "Teleportar", 360),
    "SummonerDot": ("SummonerDot", "IGN", "Prender", 180),
    "SummonerExhaust": ("SummonerExhaust", "EXH", "Extenuar", 240),
    "SummonerHeal": ("SummonerHeal", "HEAL", "Curación", 240),
    "SummonerBarrier": ("SummonerBarrier", "BAR", "Barrera", 180),
    "SummonerHaste": ("SummonerHaste", "GH", "Fantasmal", 240),
    "SummonerBoost": ("SummonerBoost", "CLN", "Limpiar", 240),
    "SummonerSmite": ("SummonerSmite", "SM", "Castigo", 90),
    "SummonerSnowball": ("SummonerSnowball", "MK", "Marca", 80),
}


def resolve_summoner_spell_meta(raw_spell: dict[str, Any] | str) -> tuple[str, str, str, int]:
    """Identify a Summoner Spell from Live Client Data rawDisplayName/displayName or canonical key."""
    if isinstance(raw_spell, str):
        if raw_spell in _SUMMONER_SPELLS_META:
            return _SUMMONER_SPELLS_META[raw_spell]
        haystack = raw_spell.lower()
    else:
        raw_disp = str(raw_spell.get("rawDisplayName", "") or "")
        disp = str(raw_spell.get("displayName", "") or "")
        haystack = f"{raw_disp} {disp}".lower()

    # Check canonical Riot raw identifiers first (language-independent)
    if "summonerflash" in haystack or "destello" in haystack or "flash" in haystack:
        return _SUMMONER_SPELLS_META["SummonerFlash"]
    if "teleport" in haystack or "teletransport" in haystack or "unleashedteleport" in haystack:
        return _SUMMONER_SPELLS_META["SummonerTeleport"]
    if "summonerdot" in haystack or "prender" in haystack or "ignite" in haystack:
        return _SUMMONER_SPELLS_META["SummonerDot"]
    if "summonerexhaust" in haystack or "extenua" in haystack or "exhaust" in haystack:
        return _SUMMONER_SPELLS_META["SummonerExhaust"]
    if "summonerheal" in haystack or "curaci" in haystack or "curar" in haystack or "heal" in haystack:
        return _SUMMONER_SPELLS_META["SummonerHeal"]
    if "summonerbarrier" in haystack or "barrera" in haystack or "barrier" in haystack:
        return _SUMMONER_SPELLS_META["SummonerBarrier"]
    if "summonerhaste" in haystack or "fantasmal" in haystack or "ghost" in haystack:
        return _SUMMONER_SPELLS_META["SummonerHaste"]
    if "summonerboost" in haystack or "limpiar" in haystack or "cleanse" in haystack:
        return _SUMMONER_SPELLS_META["SummonerBoost"]
    if "smite" in haystack or "castigo" in haystack:
        return _SUMMONER_SPELLS_META["SummonerSmite"]
    if "snowball" in haystack or "marca" in haystack or "mark" in haystack:
        return _SUMMONER_SPELLS_META["SummonerSnowball"]

    return _SUMMONER_SPELLS_META["SummonerFlash"]


def build_enemy_summoner_spell(
    ddragon: DataDragonService,
    raw_spell: dict[str, Any] | str,
    game_time: float = 0.0,
    has_ionian_boots: bool = False,
    has_inspiration_tree: bool = False,
) -> EnemySummonerSpell:
    """Create an EnemySummonerSpell with official icon and Haste-adjusted real cooldown."""
    key, short_label, es_name, base_cd = resolve_summoner_spell_meta(raw_spell)

    # Unleashed Teleport drops from 360s to 240s after 10:00 (600s)
    if key == "SummonerTeleport" and game_time >= 600.0:
        base_cd = 240

    # Riot Summoner Spell Haste formula: effective_cd = base_cd * 100 / (100 + haste)
    # Ionian Boots = +10 (confirmed by live items); Inspiration tree = +18 (Cosmic Insight hint)
    haste = (10 if has_ionian_boots else 0) + (18 if has_inspiration_tree else 0)
    effective_cd = max(15, int(round(base_cd * (100.0 / (100.0 + haste)))))

    return EnemySummonerSpell(
        key=key,
        short_label=short_label,
        name=es_name,
        icon_url=ddragon.get_summoner_icon_url(key),
        base_cooldown=base_cd,
        effective_cooldown=effective_cd,
        haste_bonus=haste,
        has_ionian_boots=has_ionian_boots,
        has_inspiration_tree=has_inspiration_tree,
    )


def _extract_player_identifiers(entry: dict[str, Any]) -> set[str]:
    """Collect normalized name identifiers across both legacy summonerName and Riot ID fields."""
    keys = ("riotId", "riotIdGameName", "summonerName")
    result: set[str] = set()
    for key in keys:
        val = entry.get(key)
        if isinstance(val, str) and val.strip():
            cleaned = val.strip().lower()
            result.add(cleaned)
            if "#" in cleaned:
                result.add(cleaned.split("#", 1)[0])
    return result


def _display_name(entry: dict[str, Any]) -> str:
    for key in ("riotIdGameName", "summonerName", "riotId"):
        val = entry.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return "Invocador"


class RiotLiveClient:
    """Polls League of Legends Live Client Data API every 2.5s in the background."""

    def __init__(
        self,
        ddragon: DataDragonService,
        endpoint_url: str = RIOT_LIVE_API_URL,
        poll_interval: float = POLL_INTERVAL_SECONDS,
    ) -> None:
        self.ddragon = ddragon
        self.endpoint_url = endpoint_url
        self.poll_interval = poll_interval
        self.latest_snapshot: LiveGameSnapshot = LiveGameSnapshot(status="waiting_for_game")
        self._task: asyncio.Task[None] | None = None
        self._stop_event = asyncio.Event()
        self._client: httpx.AsyncClient | None = None
        self._connected_once = False

    async def start(self) -> None:
        """Start the background polling loop."""
        if self._task and not self._task.done():
            return
        self._stop_event.clear()
        self._client = httpx.AsyncClient(verify=False, timeout=2.0)
        self._task = asyncio.create_task(self._poll_loop(), name="riot-live-client-poller")
        logger.info(
            "Riot Live Client poller started (interval=%.1fs, url=%s)",
            self.poll_interval,
            self.endpoint_url,
        )

    async def stop(self) -> None:
        """Stop the background polling loop cleanly."""
        self._stop_event.set()
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
        if self._client:
            await self._client.aclose()
            self._client = None
        logger.info("Riot Live Client poller stopped.")

    def get_latest_snapshot(self) -> LiveGameSnapshot:
        """Return the latest polled snapshot without blocking the request."""
        return self.latest_snapshot

    async def _poll_loop(self) -> None:
        while not self._stop_event.is_set():
            self.latest_snapshot = await self.poll_once()
            try:
                await asyncio.wait_for(self._stop_event.wait(), timeout=self.poll_interval)
            except asyncio.TimeoutError:
                continue

    async def poll_once(self) -> LiveGameSnapshot:
        """Perform a single non-crashing read against 127.0.0.1:2999."""
        client = self._client
        own_client = False
        if client is None:
            client = httpx.AsyncClient(verify=False, timeout=2.0)
            own_client = True

        try:
            response = await client.get(self.endpoint_url)
            if response.status_code != 200:
                self._log_disconnect_if_needed()
                return LiveGameSnapshot(status="waiting_for_game")

            payload = response.json()
            if not isinstance(payload, dict) or "activePlayer" not in payload or "allPlayers" not in payload:
                self._log_disconnect_if_needed()
                return LiveGameSnapshot(status="waiting_for_game")

            if not self._connected_once:
                logger.info("Connected to active League of Legends match!")
                self._connected_once = True

            return self.parse_allgamedata(payload)

        except (httpx.ConnectError, httpx.TimeoutException, httpx.HTTPError, ValueError):
            self._log_disconnect_if_needed()
            return LiveGameSnapshot(status="waiting_for_game")
        except Exception as exc:
            logger.debug("Unexpected error polling Riot Live Client API: %s", exc)
            return LiveGameSnapshot(status="waiting_for_game")
        finally:
            if own_client:
                await client.aclose()

    def _log_disconnect_if_needed(self) -> None:
        if self._connected_once:
            logger.info("League of Legends match ended or client disconnected; waiting for next game.")
            self._connected_once = False

    def parse_allgamedata(self, payload: dict[str, Any]) -> LiveGameSnapshot:
        """Transform Riot `allgamedata` JSON into a structured LiveGameSnapshot."""
        active_raw: dict[str, Any] = payload.get("activePlayer", {})
        all_players: list[dict[str, Any]] = payload.get("allPlayers", [])
        game_data: dict[str, Any] = payload.get("gameData", {})

        active_ids = _extract_player_identifiers(active_raw)
        matched_player: dict[str, Any] | None = None

        for player in all_players:
            player_ids = _extract_player_identifiers(player)
            if active_ids & player_ids:
                matched_player = player
                break

        # Fallback to first player if spectator mode or missing identifier match
        if matched_player is None and all_players:
            matched_player = all_players[0]

        my_team = str(matched_player.get("team", "ORDER")) if matched_player else "ORDER"
        my_champ_name = str(matched_player.get("championName", "Desconocido")) if matched_player else "Desconocido"
        champ_info = self.ddragon.get_champion(my_champ_name)

        my_items = self._parse_items(matched_player.get("items", []) if matched_player else [])
        my_inventory_ids = [item.item_id for item in my_items for _ in range(max(1, item.count))]

        raw_stats = active_raw.get("championStats", {})
        active_stats = ActivePlayerStats(
            attack_damage=float(raw_stats.get("attackDamage", 0.0)),
            ability_power=float(raw_stats.get("abilityPower", 0.0)),
            armor=float(raw_stats.get("armor", 0.0)),
            magic_resist=float(raw_stats.get("magicResist", 0.0)),
            max_health=float(raw_stats.get("maxHealth", 0.0)),
            attack_speed=float(raw_stats.get("attackSpeed", 0.0)),
            crit_chance=float(raw_stats.get("critChance", 0.0)),
            lifesteal=float(raw_stats.get("lifeSteal", 0.0)),
        )

        my_scores_raw = matched_player.get("scores", {}) if matched_player else {}
        active_player = ActivePlayerData(
            summoner_name=_display_name(active_raw),
            champion_name=champ_info.name if champ_info else my_champ_name,
            champion_id=champ_info.id if champ_info else my_champ_name.replace(" ", ""),
            champion_icon_url=(
                champ_info.icon_url
                if champ_info
                else self.ddragon.get_champion_icon_url(my_champ_name.replace(" ", ""))
            ),
            level=int(active_raw.get("level", matched_player.get("level", 1) if matched_player else 1)),
            current_gold=round(float(active_raw.get("currentGold", 0.0)), 1),
            team=my_team,
            scores=PlayerScores(
                kills=int(my_scores_raw.get("kills", 0)),
                deaths=int(my_scores_raw.get("deaths", 0)),
                assists=int(my_scores_raw.get("assists", 0)),
                creep_score=int(my_scores_raw.get("creepScore", 0)),
            ),
            stats=active_stats,
            inventory=my_items,
        )

        enemies: list[EnemyPlayerData] = []
        allies: list[EnemyPlayerData] = []
        game_time = float(game_data.get("gameTime", 0.0))

        for player in all_players:
            p_team = str(player.get("team", ""))
            p_champ_name = str(player.get("championName", "Desconocido"))
            p_champ_info = self.ddragon.get_champion(p_champ_name)
            p_scores = player.get("scores", {})
            p_items = self._parse_items(player.get("items", []))
            p_spells = self._parse_summoner_spells(player, p_items, game_time)
            parsed = EnemyPlayerData(
                summoner_name=_display_name(player),
                champion_name=p_champ_info.name if p_champ_info else p_champ_name,
                champion_id=p_champ_info.id if p_champ_info else p_champ_name.replace(" ", ""),
                champion_icon_url=(
                    p_champ_info.icon_url
                    if p_champ_info
                    else self.ddragon.get_champion_icon_url(p_champ_name.replace(" ", ""))
                ),
                position=str(player.get("position", "")),
                level=int(player.get("level", 1)),
                is_dead=bool(player.get("isDead", False)),
                scores=PlayerScores(
                    kills=int(p_scores.get("kills", 0)),
                    deaths=int(p_scores.get("deaths", 0)),
                    assists=int(p_scores.get("assists", 0)),
                    creep_score=int(p_scores.get("creepScore", 0)),
                ),
                items=p_items,
                summoner_spells=p_spells,
            )
            if p_team and p_team != my_team:
                enemies.append(parsed)
            else:
                allies.append(parsed)

        raw_events = (payload.get("events") or {}).get("Events", [])
        if not isinstance(raw_events, list):
            raw_events = []

        return LiveGameSnapshot(
            status="in_game",
            game_time=game_time,
            game_mode=str(game_data.get("gameMode", "CLASSIC")),
            active_player=active_player,
            enemies=enemies,
            allies=allies,
            my_inventory_ids=my_inventory_ids,
            events=raw_events,
        )

    def _parse_summoner_spells(
        self,
        player: dict[str, Any],
        parsed_items: list[PlayerItem],
        game_time: float,
    ) -> list[EnemySummonerSpell]:
        raw_block = player.get("summonerSpells") or {}
        if not isinstance(raw_block, dict):
            return []

        has_ionian = any(it.item_id in _IONIAN_BOOTS_IDS for it in parsed_items)

        # Detect Inspiration rune tree from Live Client Data (often carries Cosmic Insight +18 Haste)
        runes_block = player.get("runes") or {}
        has_inspiration = False
        if isinstance(runes_block, dict):
            for tree_key in ("primaryRuneTree", "secondaryRuneTree"):
                tree = runes_block.get(tree_key) or {}
                if isinstance(tree, dict):
                    tid = tree.get("id")
                    tname = str(tree.get("displayName", "") or tree.get("rawDisplayName", "")).lower()
                    if tid == 8300 or "inspiraci" in tname or "inspiration" in tname:
                        has_inspiration = True
                        break

        spells: list[EnemySummonerSpell] = []
        for slot in ("summonerSpellOne", "summonerSpellTwo"):
            raw_sp = raw_block.get(slot)
            if isinstance(raw_sp, dict) and (raw_sp.get("displayName") or raw_sp.get("rawDisplayName")):
                spells.append(
                    build_enemy_summoner_spell(
                        ddragon=self.ddragon,
                        raw_spell=raw_sp,
                        game_time=game_time,
                        has_ionian_boots=has_ionian,
                        has_inspiration_tree=has_inspiration,
                    )
                )
        return spells

    def _parse_items(self, raw_items: list[dict[str, Any]]) -> list[PlayerItem]:
        parsed: list[PlayerItem] = []
        for entry in raw_items:
            raw_id = entry.get("itemID")
            if raw_id is None:
                continue
            try:
                item_id = int(raw_id)
            except (TypeError, ValueError):
                continue
            if item_id <= 0:
                continue

            catalog_item = self.ddragon.get_item(item_id)
            parsed.append(
                PlayerItem(
                    item_id=item_id,
                    name=catalog_item.name if catalog_item else str(entry.get("displayName", f"Item {item_id}")),
                    icon_url=catalog_item.icon_url if catalog_item else self.ddragon.get_item_icon_url(item_id),
                    price=catalog_item.gold_total if catalog_item else int(entry.get("price", 0)),
                    count=max(1, int(entry.get("count", 1))),
                )
            )
        return parsed
