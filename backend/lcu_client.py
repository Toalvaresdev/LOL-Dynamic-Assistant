"""League Client Update (LCU) local API connector: Champ Select (Ban/Pick/Lock), Runes & Match History."""

from __future__ import annotations

import asyncio
import base64
import logging
import os
import re
import subprocess
import time
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx

from backend.ddragon import DDRAGON_BASE_URL, DataDragonService
from backend.models import (
    ChampionPoolEntry,
    ChampSelectMember,
    ChampSelectSessionData,
    LobbyHubData,
    RankedQueueSummary,
    RecentMatchItem,
    RecentMatchSummary,
)

logger = logging.getLogger("lol_assistant.lcu")

LCU_POLL_INTERVAL_SECONDS = 2.0
LOBBY_CACHE_TTL_SECONDS = 20.0
APP_RUNE_PAGE_PREFIX = "LoL Assistant"

DEFAULT_LOCKFILE_PATHS = [
    Path(r"C:\Riot Games\League of Legends\lockfile"),
    Path(r"D:\Riot Games\League of Legends\lockfile"),
    Path(r"E:\Riot Games\League of Legends\lockfile"),
    Path(r"C:\Program Files\Riot Games\League of Legends\lockfile"),
]

_PORT_RE = re.compile(r"--app-port=(\d+)")
_TOKEN_RE = re.compile(r"--remoting-auth-token=([\w-]+)")

_QUEUE_LABELS: dict[int, str] = {
    420: "Ranked Solo",
    440: "Ranked Flex",
    400: "Normal Draft",
    430: "Normal Blind",
    450: "ARAM",
    490: "Quickplay",
    1700: "Arena",
}


@dataclass(frozen=True)
class LCUCredentials:
    port: int
    password: str
    protocol: str = "https"

    @property
    def base_url(self) -> str:
        return f"{self.protocol}://127.0.0.1:{self.port}"

    @property
    def auth_header(self) -> str:
        token = base64.b64encode(f"riot:{self.password}".encode("utf-8")).decode("ascii")
        return f"Basic {token}"


class LCUClient:
    """Discovers local League Client credentials, reads Champ Select, Match History, Ranked & writes Runes."""

    def __init__(
        self,
        ddragon: DataDragonService,
        poll_interval: float = LCU_POLL_INTERVAL_SECONDS,
    ) -> None:
        self.ddragon = ddragon
        self.poll_interval = poll_interval
        self.credentials: LCUCredentials | None = None
        self.latest_session: ChampSelectSessionData | None = None
        self.gameflow_phase: str = "None"
        self.last_assigned_position: str | None = None
        self._lobby_cache: LobbyHubData | None = None
        self._lobby_cache_ts: float = 0.0
        self._recommended_runes_cache: dict[tuple[int, str], list[dict[str, Any]]] = {}
        self._task: asyncio.Task[None] | None = None
        self._stop_event = asyncio.Event()
        self._last_process_probe: float = 0.0

    async def start(self) -> None:
        if self._task and not self._task.done():
            return
        self._stop_event.clear()
        self._task = asyncio.create_task(self._poll_loop(), name="lcu-champ-select-poller")
        logger.info("LCU Champ Select poller started (interval=%.1fs).", self.poll_interval)

    async def stop(self) -> None:
        self._stop_event.set()
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None

    def get_latest_session(self) -> ChampSelectSessionData | None:
        return self.latest_session

    async def _poll_loop(self) -> None:
        while not self._stop_event.is_set():
            self.latest_session = await self.poll_champ_select_once()
            try:
                await asyncio.wait_for(self._stop_event.wait(), timeout=self.poll_interval)
            except asyncio.TimeoutError:
                continue

    def discover_credentials(self, allow_process_scan: bool = True) -> LCUCredentials | None:
        """Locate League Client port & auth token via lockfile or LeagueClientUx.exe args."""
        candidates: list[Path] = []
        env_path = os.getenv("RIOT_LOCKFILE_PATH")
        if env_path:
            candidates.append(Path(env_path))
        candidates.extend(DEFAULT_LOCKFILE_PATHS)

        for path in candidates:
            if path.exists():
                try:
                    raw = path.read_text(encoding="utf-8").strip()
                    parts = raw.split(":")
                    if len(parts) >= 5:
                        return LCUCredentials(
                            port=int(parts[2]),
                            password=parts[3],
                            protocol=parts[4] or "https",
                        )
                except Exception as exc:
                    logger.debug("Could not parse lockfile %s: %s", path, exc)

        if allow_process_scan and os.name == "nt":
            now = time.monotonic()
            if (now - self._last_process_probe) >= 10.0:
                self._last_process_probe = now
                return self._probe_windows_process()
        return None

    def _probe_windows_process(self) -> LCUCredentials | None:
        try:
            cmd = [
                "powershell",
                "-NoProfile",
                "-Command",
                "(Get-CimInstance Win32_Process -Filter \"Name='LeagueClientUx.exe'\" | Select-Object -First 1 -ExpandProperty CommandLine)",
            ]
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=2.5,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            cmdline = (proc.stdout or "").strip()
            if not cmdline:
                return None
            port_match = _PORT_RE.search(cmdline)
            token_match = _TOKEN_RE.search(cmdline)
            if port_match and token_match:
                return LCUCredentials(
                    port=int(port_match.group(1)),
                    password=token_match.group(1),
                    protocol="https",
                )
        except Exception as exc:
            logger.debug("Windows process scan for LeagueClientUx.exe skipped: %s", exc)
        return None

    # ------------------------------------------------------------------
    # CHAMP SELECT SESSION (BAN / PICK / LOCKED) + GAMEFLOW PHASE GUARD
    # ------------------------------------------------------------------
    async def poll_champ_select_once(self) -> ChampSelectSessionData | None:
        creds = self.discover_credentials(allow_process_scan=True)
        self.credentials = creds
        if creds is None:
            self.gameflow_phase = "None"
            return None

        try:
            async with httpx.AsyncClient(verify=False, timeout=2.0) as client:
                headers = {"Authorization": creds.auth_header}

                # Check authoritative Riot Gameflow phase FIRST!
                # After a match ends (WaitingForStats / PreEndOfGame / EndOfGame / Lobby / None),
                # /lol-champ-select/v1/session can still return stale HTTP 200 data from the previous game.
                prev_phase = self.gameflow_phase
                gf_resp = await client.get(
                    f"{creds.base_url}/lol-gameflow/v1/gameflow-phase",
                    headers=headers,
                )
                if gf_resp.status_code == 200:
                    raw_gf = gf_resp.json()
                    if isinstance(raw_gf, str) and raw_gf.strip():
                        self.gameflow_phase = raw_gf.strip()

                # When transitioning out of an active match (or leaving post-game screen into Lobby),
                # force-refresh match history so the freshly finished game appears immediately!
                in_match_phases = {"InProgress", "GameStart", "Reconnect"}
                post_game_phases = {"WaitingForStats", "PreEndOfGame", "EndOfGame", "Lobby", "None"}
                if (prev_phase in in_match_phases and self.gameflow_phase in post_game_phases) or (
                    prev_phase in {"WaitingForStats", "PreEndOfGame", "EndOfGame"}
                    and self.gameflow_phase in {"Lobby", "None"}
                ):
                    self._lobby_cache_ts = 0.0
                    logger.info(
                        "LCU gameflow transitioned %s -> %s; refreshing Lobby History.",
                        prev_phase,
                        self.gameflow_phase,
                    )

                # Only expose Champ Select during actual ChampSelect (and brief GameStart loading screen)
                if self.gameflow_phase not in {"ChampSelect", "GameStart"}:
                    return None

                resp = await client.get(
                    f"{creds.base_url}/lol-champ-select/v1/session",
                    headers=headers,
                )
                if resp.status_code != 200:
                    return None
                payload = resp.json()
                if not isinstance(payload, dict):
                    return None
                parsed = self.parse_champ_select_session(payload)
                if parsed.assigned_position:
                    self.last_assigned_position = parsed.assigned_position
                return parsed
        except (httpx.ConnectError, httpx.TimeoutException, httpx.HTTPError, ValueError):
            self.credentials = None
            self.gameflow_phase = "None"
            return None
        except Exception as exc:
            logger.debug("Unexpected LCU Champ Select error: %s", exc)
            return None

    def parse_champ_select_session(self, payload: dict[str, Any]) -> ChampSelectSessionData:
        local_cell_id = int(payload.get("localPlayerCellId", -1))
        my_team_raw: list[dict[str, Any]] = payload.get("myTeam", [])
        their_team_raw: list[dict[str, Any]] = payload.get("theirTeam", [])
        actions_groups: list[list[dict[str, Any]]] = payload.get("actions", [])

        banned_ids: list[int] = []
        has_local_pick_action = False
        local_pick_completed = False
        is_ban_phase = False

        for group in actions_groups:
            if not isinstance(group, list):
                continue
            for action in group:
                atype = action.get("type")
                actor = int(action.get("actorCellId", -1))
                completed = bool(action.get("completed", False))
                in_progress = bool(action.get("isInProgress", False))

                if atype == "ban":
                    if completed:
                        cid = int(action.get("championId", 0) or 0)
                        if cid > 0:
                            banned_ids.append(cid)
                    elif in_progress and actor == local_cell_id:
                        is_ban_phase = True
                elif atype == "pick" and actor == local_cell_id:
                    has_local_pick_action = True
                    if completed:
                        local_pick_completed = True

        # Also check timer phase (e.g., PLANNING before bans or active BAN_PICK with incomplete local ban)
        timer_phase = str((payload.get("timer") or {}).get("phase", "")).upper()
        if not is_ban_phase and timer_phase == "BAN_PICK":
            for group in actions_groups:
                if not isinstance(group, list):
                    continue
                for action in group:
                    if (
                        action.get("type") == "ban"
                        and int(action.get("actorCellId", -1)) == local_cell_id
                        and not action.get("completed")
                        and action.get("isInProgress")
                    ):
                        is_ban_phase = True

        bans_obj = payload.get("bans", {})
        if isinstance(bans_obj, dict):
            for key in ("myTeamBans", "theirTeamBans"):
                for cid in bans_obj.get(key, []) or []:
                    if int(cid or 0) > 0:
                        banned_ids.append(int(cid))

        my_team: list[ChampSelectMember] = []
        assigned_position = "middle"
        my_champion_id = 0
        my_champion_name = ""
        my_champion_icon = ""
        my_pick_intent_id = 0
        my_pick_intent_name = ""
        ally_hover_names: list[str] = []

        for entry in my_team_raw:
            cell_id = int(entry.get("cellId", -1))
            champ_id = int(entry.get("championId", 0) or 0)
            intent_id = int(entry.get("championPickIntent", 0) or 0)
            pos = str(entry.get("assignedPosition", "") or "").lower()
            is_local = cell_id == local_cell_id

            champ_info = self.ddragon.get_champion_by_key(champ_id) if champ_id > 0 else None
            intent_info = self.ddragon.get_champion_by_key(intent_id) if intent_id > 0 else None

            if not is_local and intent_info:
                ally_hover_names.append(intent_info.name)
            if not is_local and champ_info and champ_info.name not in ally_hover_names:
                ally_hover_names.append(champ_info.name)

            member = ChampSelectMember(
                cell_id=cell_id,
                champion_id=champ_id,
                champion_name=champ_info.name if champ_info else "",
                champion_icon_url=champ_info.icon_url if champ_info else "",
                assigned_position=pos,
                is_local_player=is_local,
            )
            my_team.append(member)

            if is_local:
                assigned_position = pos or "middle"
                my_champion_id = champ_id
                my_champion_name = champ_info.name if champ_info else ""
                my_champion_icon = champ_info.icon_url if champ_info else ""
                my_pick_intent_id = intent_id or champ_id
                my_pick_intent_name = (
                    intent_info.name if intent_info else (champ_info.name if champ_info else "")
                )

        their_team: list[ChampSelectMember] = []
        for entry in their_team_raw:
            champ_id = int(entry.get("championId", 0) or 0)
            champ_info = self.ddragon.get_champion_by_key(champ_id) if champ_id > 0 else None
            their_team.append(
                ChampSelectMember(
                    cell_id=int(entry.get("cellId", -1)),
                    champion_id=champ_id,
                    champion_name=champ_info.name if champ_info else "",
                    champion_icon_url=champ_info.icon_url if champ_info else "",
                    assigned_position=str(entry.get("assignedPosition", "") or "").lower(),
                    is_local_player=False,
                )
            )

        ban_names: list[str] = []
        seen_bans: set[int] = set()
        for cid in banned_ids:
            if cid in seen_bans:
                continue
            seen_bans.add(cid)
            info = self.ddragon.get_champion_by_key(cid)
            if info:
                ban_names.append(info.name)

        is_locked = my_champion_id > 0 and (local_pick_completed or not has_local_pick_action)

        return ChampSelectSessionData(
            assigned_position=assigned_position,
            my_champion_id=my_champion_id,
            my_champion_locked=is_locked,
            is_ban_phase=is_ban_phase and not is_locked,
            my_pick_intent_id=my_pick_intent_id,
            my_pick_intent_name=my_pick_intent_name,
            ally_hover_names=ally_hover_names,
            my_champion_name=my_champion_name,
            my_champion_icon_url=my_champion_icon,
            my_team=my_team,
            their_team=their_team,
            bans=ban_names,
        )

    # ------------------------------------------------------------------
    # LOBBY HUB: SUMMONER PROFILE, RANKED STATS & RECENT MATCH HISTORY
    # ------------------------------------------------------------------
    async def fetch_lobby_hub(self, force_refresh: bool = False) -> LobbyHubData | None:
        """Read current summoner profile, Ranked Solo stats, and last 8 matches directly from LCU."""
        now = time.monotonic()
        if (
            not force_refresh
            and self._lobby_cache is not None
            and (now - self._lobby_cache_ts) < LOBBY_CACHE_TTL_SECONDS
        ):
            return self._lobby_cache

        creds = self.credentials or self.discover_credentials(allow_process_scan=True)
        self.credentials = creds
        if creds is None:
            self._lobby_cache = None
            return None

        headers = {"Authorization": creds.auth_header}
        try:
            async with httpx.AsyncClient(verify=False, timeout=3.5) as client:
                summ_resp, rank_resp, hist_resp = await asyncio.gather(
                    client.get(f"{creds.base_url}/lol-summoner/v1/current-summoner", headers=headers),
                    client.get(f"{creds.base_url}/lol-ranked/v1/current-ranked-stats", headers=headers),
                    client.get(
                        f"{creds.base_url}/lol-match-history/v1/products/lol/current-summoner/matches?begIndex=0&endIndex=8",
                        headers=headers,
                    ),
                    return_exceptions=True,
                )

                if isinstance(summ_resp, Exception) or summ_resp.status_code != 200:
                    return self._lobby_cache

                summ = summ_resp.json()
                game_name = summ.get("gameName") or summ.get("displayName") or "Invocador"
                tag_line = summ.get("tagLine")
                full_name = f"{game_name}#{tag_line}" if tag_line else str(game_name)
                icon_id = int(summ.get("profileIconId", 29) or 29)
                summ_level = int(summ.get("summonerLevel", 1) or 1)
                profile_icon_url = f"{DDRAGON_BASE_URL}/cdn/{self.ddragon.version}/img/profileicon/{icon_id}.png"

                # Parse Ranked Solo/Duo
                ranked_solo: RankedQueueSummary | None = None
                if not isinstance(rank_resp, Exception) and rank_resp.status_code == 200:
                    rank_json = rank_resp.json()
                    qmap = rank_json.get("queueMap", {}) if isinstance(rank_json, dict) else {}
                    solo = qmap.get("RANKED_SOLO_5x5") or {}
                    tier = str(solo.get("tier") or "UNRANKED").upper()
                    division = str(solo.get("division") or "")
                    lp = int(solo.get("leaguePoints", 0) or 0)
                    wins = int(solo.get("wins", 0) or 0)
                    losses = int(solo.get("losses", 0) or 0)
                    total_games = wins + losses
                    wr = round((wins / total_games) * 100.0, 1) if total_games > 0 else 0.0
                    ranked_solo = RankedQueueSummary(
                        queue_label="Ranked Solo",
                        tier=tier,
                        division="" if division in {"NA", "NONE"} else division,
                        lp=lp,
                        wins=wins,
                        losses=losses,
                        winrate=wr,
                    )

                # Parse Match History (last 8 games)
                recent_matches: list[RecentMatchSummary] = []
                if not isinstance(hist_resp, Exception) and hist_resp.status_code == 200:
                    hist_json = hist_resp.json()
                    games_obj = hist_json.get("games", {}) if isinstance(hist_json, dict) else {}
                    raw_games = games_obj.get("games", []) if isinstance(games_obj, dict) else []
                    for g in raw_games[:8]:
                        parsed = self._parse_match_history_entry(g)
                        if parsed:
                            recent_matches.append(parsed)

                champion_pool = self._build_champion_pool(recent_matches)

                hub = LobbyHubData(
                    connected_to_client=True,
                    summoner_name=full_name,
                    summoner_level=summ_level,
                    profile_icon_url=profile_icon_url,
                    ranked_solo=ranked_solo,
                    recent_matches=recent_matches,
                    champion_pool=champion_pool,
                )
                self._lobby_cache = hub
                self._lobby_cache_ts = now
                return hub
        except Exception as exc:
            logger.debug("Could not fetch LCU lobby hub data: %s", exc)
            return self._lobby_cache

    def _parse_match_history_entry(self, raw_game: dict[str, Any]) -> RecentMatchSummary | None:
        participants = raw_game.get("participants", [])
        if not participants:
            return None
        p = participants[0]
        stats = p.get("stats", {}) or {}

        game_id = int(raw_game.get("gameId", 0) or 0)
        duration = max(60, int(raw_game.get("gameDuration", 0) or 0))
        duration_min = duration / 60.0
        queue_id = int(raw_game.get("queueId", 0) or 0)
        queue_name = _QUEUE_LABELS.get(queue_id, str(raw_game.get("gameMode", "Partida")))

        champ_key = int(p.get("championId", 0) or 0)
        champ_info = self.ddragon.get_champion_by_key(champ_key)
        champ_id = champ_info.id if champ_info else str(champ_key)
        champ_name = champ_info.name if champ_info else f"Campeón {champ_key}"
        champ_icon = champ_info.icon_url if champ_info else self.ddragon.get_champion_icon_url(champ_id)

        kills = int(stats.get("kills", 0) or 0)
        deaths = int(stats.get("deaths", 0) or 0)
        assists = int(stats.get("assists", 0) or 0)
        kda_ratio = round((kills + assists) / max(1, deaths), 2)

        cs = int(stats.get("totalMinionsKilled", 0) or 0) + int(stats.get("neutralMinionsKilled", 0) or 0)
        cs_per_min = round(cs / duration_min, 1)
        gold_earned = int(stats.get("goldEarned", 0) or 0)
        gpm = int(round(gold_earned / duration_min))
        vision = int(stats.get("visionScore", 0) or 0)
        damage = int(stats.get("totalDamageDealtToChampions", 0) or 0)
        win = bool(stats.get("win", False))
        first_blood = bool(stats.get("firstBloodKill", False))

        items: list[RecentMatchItem] = []
        for slot in range(6):
            iid = int(stats.get(f"item{slot}", 0) or 0)
            if iid <= 0:
                continue
            cat = self.ddragon.get_item(iid)
            raw_name = self.ddragon._raw_item_names.get(iid, (f"Item {iid}", 0))[0]
            items.append(
                RecentMatchItem(
                    item_id=iid,
                    name=cat.name if cat else raw_name,
                    icon_url=self.ddragon.get_item_icon_url(iid),
                )
            )

        strengths, issues = self._diagnose_match_performance(
            win=win,
            kills=kills,
            deaths=deaths,
            assists=assists,
            kda_ratio=kda_ratio,
            cs_per_min=cs_per_min,
            gpm=gpm,
            vision=vision,
            duration_min=duration_min,
            first_blood=first_blood,
            queue_name=queue_name,
        )

        return RecentMatchSummary(
            game_id=game_id,
            win=win,
            queue_name=queue_name,
            duration_seconds=duration,
            champion_id=champ_id,
            champion_name=champ_name,
            champion_icon_url=champ_icon,
            kills=kills,
            deaths=deaths,
            assists=assists,
            kda_ratio=kda_ratio,
            cs=cs,
            cs_per_min=cs_per_min,
            gold_earned=gold_earned,
            gold_per_min=gpm,
            vision_score=vision,
            damage_dealt=damage,
            first_blood=first_blood,
            items=items,
            strengths=strengths,
            issues=issues,
        )

    @staticmethod
    def _diagnose_match_performance(
        win: bool,
        kills: int,
        deaths: int,
        assists: int,
        kda_ratio: float,
        cs_per_min: float,
        gpm: int,
        vision: int,
        duration_min: float,
        first_blood: bool,
        queue_name: str,
    ) -> tuple[list[str], list[str]]:
        strengths: list[str] = []
        issues: list[str] = []

        if first_blood:
            strengths.append("Primera Sangre")
        if kda_ratio >= 3.0:
            strengths.append(f"Alto Impacto ({kda_ratio:.1f} KDA)")
        if queue_name != "ARAM" and cs_per_min >= 7.0:
            strengths.append(f"Gran Farmeo ({cs_per_min} CS/m)")
        if gpm >= 440:
            strengths.append(f"Buen Oro ({gpm} GPM)")
        if queue_name != "ARAM" and duration_min >= 15 and (vision / duration_min) >= 0.9:
            strengths.append("Buena Visión")

        if deaths >= 6 and (deaths / max(1.0, duration_min)) >= 0.2:
            issues.append(f"Demasiadas muertes ({deaths})")
        if queue_name != "ARAM" and duration_min >= 12 and cs_per_min < 5.5 and cs_per_min > 2.0:
            issues.append(f"Farmeo bajo ({cs_per_min} CS/m)")
        if queue_name != "ARAM" and duration_min >= 18 and (vision / duration_min) < 0.55:
            issues.append(f"Visión baja ({vision} pts)")
        if not win and duration_min >= 32 and kda_ratio >= 2.5:
            issues.append("Partida larga sin cerrar ventaja")
        if not win and kills + assists <= 5 and duration_min >= 18:
            issues.append("Poca participación en peleas")

        return strengths[:3], issues[:3]

    @staticmethod
    def _build_champion_pool(matches: list[RecentMatchSummary]) -> list[ChampionPoolEntry]:
        grouped: dict[str, list[RecentMatchSummary]] = defaultdict(list)
        for m in matches:
            grouped[m.champion_id].append(m)

        pool: list[ChampionPoolEntry] = []
        for cid, mlist in grouped.items():
            games = len(mlist)
            wins = sum(1 for m in mlist if m.win)
            wr = round((wins / games) * 100.0, 1)
            avg_kda = round(sum(m.kda_ratio for m in mlist) / games, 2)
            pool.append(
                ChampionPoolEntry(
                    champion_id=cid,
                    champion_name=mlist[0].champion_name,
                    champion_icon_url=mlist[0].champion_icon_url,
                    games=games,
                    wins=wins,
                    winrate=wr,
                    avg_kda=avg_kda,
                )
            )
        pool.sort(key=lambda e: (e.games, e.winrate), reverse=True)
        return pool[:5]

    # ------------------------------------------------------------------
    # 1-CLICK RUNE PAGE IMPORT
    # ------------------------------------------------------------------
    async def apply_rune_page(self, rune_data: dict[str, Any]) -> dict[str, Any]:
        creds = self.credentials or self.discover_credentials(allow_process_scan=True)
        if creds is None:
            return {
                "ok": False,
                "imported": False,
                "message": "Cliente de League of Legends no detectado. Abre el cliente para importar runas.",
            }

        headers = {
            "Authorization": creds.auth_header,
            "Content-Type": "application/json",
        }
        page_name = str(rune_data.get("page_name") or f"{APP_RUNE_PAGE_PREFIX}: Auto")

        try:
            async with httpx.AsyncClient(verify=False, timeout=4.0) as client:
                pages_resp = await client.get(f"{creds.base_url}/lol-perks/v1/pages", headers=headers)
                if pages_resp.status_code != 200:
                    return {
                        "ok": False,
                        "imported": False,
                        "message": f"No se pudieron leer las páginas de runas (HTTP {pages_resp.status_code}).",
                    }

                pages = pages_resp.json()
                deletable_pages = [p for p in pages if p.get("isDeletable")]

                existing_app_pages = [
                    p
                    for p in deletable_pages
                    if str(p.get("name", "")).startswith(APP_RUNE_PAGE_PREFIX)
                ]
                for old_page in existing_app_pages:
                    await client.delete(
                        f"{creds.base_url}/lol-perks/v1/pages/{old_page['id']}",
                        headers=headers,
                    )

                body = {
                    "name": page_name,
                    "primaryStyleId": int(rune_data["primary_style_id"]),
                    "subStyleId": int(rune_data["sub_style_id"]),
                    "selectedPerkIds": [int(pid) for pid in rune_data["selected_perk_ids"]],
                    "current": True,
                }
                create_resp = await client.post(
                    f"{creds.base_url}/lol-perks/v1/pages",
                    headers=headers,
                    json=body,
                )

                if create_resp.status_code in (400, 409, 500) and deletable_pages and not existing_app_pages:
                    fallback_id = deletable_pages[-1]["id"]
                    await client.delete(f"{creds.base_url}/lol-perks/v1/pages/{fallback_id}", headers=headers)
                    create_resp = await client.post(
                        f"{creds.base_url}/lol-perks/v1/pages",
                        headers=headers,
                        json=body,
                    )

                if create_resp.status_code in (200, 201):
                    return {
                        "ok": True,
                        "imported": True,
                        "page_name": page_name,
                        "message": f"Runas '{page_name}' importadas y activadas en tu cliente.",
                    }

                return {
                    "ok": False,
                    "imported": False,
                    "message": f"El cliente rechazó la página de runas (HTTP {create_resp.status_code}).",
                }

        except Exception as exc:
            logger.warning("Error importing rune page via LCU: %s", exc)
            return {
                "ok": False,
                "imported": False,
                "message": "Error de conexión con el cliente de LoL al importar runas.",
            }


    async def fetch_recommended_runes(
        self,
        champion_id: int,
        position: str = "MIDDLE",
        map_id: int = 11,
    ) -> list[dict[str, Any]]:
        """Fetch Riot's official live-patch recommended rune pages for ANY champion & role from LCU."""
        if champion_id <= 0:
            return []
        pos_upper = (position or "MIDDLE").upper()
        if pos_upper not in {"TOP", "JUNGLE", "MIDDLE", "BOTTOM", "UTILITY"}:
            pos_upper = "MIDDLE"

        cache_key = (champion_id, pos_upper)
        if cache_key in self._recommended_runes_cache:
            return self._recommended_runes_cache[cache_key]

        creds = self.credentials or self.discover_credentials(allow_process_scan=True)
        self.credentials = creds
        if creds is None:
            return []

        url = (
            f"{creds.base_url}/lol-perks/v1/recommended-pages/"
            f"champion/{champion_id}/position/{pos_upper}/map/{map_id}"
        )
        try:
            async with httpx.AsyncClient(verify=False, timeout=2.5) as client:
                resp = await client.get(url, headers={"Authorization": creds.auth_header})
                if resp.status_code == 200:
                    data = resp.json()
                    if isinstance(data, list) and data:
                        self._recommended_runes_cache[cache_key] = data
                        return data
        except Exception as exc:
            logger.debug("LCU recommended rune pages unavailable for (%d, %s): %s", champion_id, pos_upper, exc)
        return []
