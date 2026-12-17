"""FastAPI local server: Unified Pre-Game (LCU) + Live In-Game + Groq Tactical Coach API."""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from backend.ddragon import DataDragonService, _normalize_key
from backend.paths import get_frontend_dist_dir
from backend.draft_recommender import DraftRecommender
from backend.lcu_client import LCUClient
from backend.meta_builds import MetaBuildProvider, build_full_roadmap
from backend.mock_data import (
    build_mock_champ_select_session,
    build_mock_lobby_hub,
    build_mock_snapshot,
)
from backend.models import (
    ApplyRunesRequest,
    LiveTelemetry,
    ObjectiveTimer,
    RecommendationResponse,
)
from backend.recommender import DynamicRecommender, detect_player_archetype, has_support_quest_item
from backend.riot_client import RiotLiveClient
from backend.tactical_coach import TacticalCoach

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
# Silence noisy httpx polling INFO logs (e.g. normal 404 when outside Champ Select)
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
logger = logging.getLogger("lol_assistant.api")

STARTER_PHASE_SECONDS = 90.0

ddragon_service = DataDragonService()
riot_client = RiotLiveClient(ddragon=ddragon_service, poll_interval=2.5)
lcu_client = LCUClient(ddragon=ddragon_service, poll_interval=2.0)
meta_build_provider = MetaBuildProvider(ddragon=ddragon_service)
recommender = DynamicRecommender(ddragon=ddragon_service)
draft_recommender = DraftRecommender(ddragon=ddragon_service)
tactical_coach = TacticalCoach()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Sync Data Dragon (items, champions, runes) and start Live Client + LCU pollers."""
    await ddragon_service.sync()
    if tactical_coach.is_enabled:
        await tactical_coach.resolve_available_model()
    await riot_client.start()
    await lcu_client.start()
    try:
        yield
    finally:
        await lcu_client.stop()
        await riot_client.stop()


app = FastAPI(
    title="LoL Dynamic Build Assistant API",
    description="Real-time Pre-Game Draft (LCU), Live In-Game Build Engine, and Groq Tactical Coach.",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://tauri.localhost",
        "https://tauri.localhost",
        "tauri://localhost",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _compute_live_telemetry(snapshot, build_roadmap, is_support_role: bool) -> LiveTelemetry | None:
    """Compute Blitz-style Vanguard-safe live overlays: Objective Timers & Alerts, Item Gold Diff, CS/min & Skill/Ward tips."""
    if not snapshot.active_player:
        return None

    gt = float(snapshot.game_time or 0.0)
    events = getattr(snapshot, "events", []) or []

    ally_names = {
        p.summoner_name.strip().lower()
        for p in (snapshot.allies or [])
        if p.summoner_name
    }
    if snapshot.active_player.summoner_name:
        ally_names.add(snapshot.active_player.summoner_name.strip().lower())
    enemy_names = {
        p.summoner_name.strip().lower()
        for p in (snapshot.enemies or [])
        if p.summoner_name
    }

    last_dragon = None
    ally_dragons = 0
    enemy_dragons = 0
    last_baron = None
    herald_killed = False
    grub_kills = 0

    for ev in events:
        if not isinstance(ev, dict):
            continue
        ename = str(ev.get("EventName", ""))
        etime = float(ev.get("EventTime", 0.0) or 0.0)
        killer = str(ev.get("KillerName", "") or "").strip().lower()
        if ename == "DragonKill":
            last_dragon = max(last_dragon or 0.0, etime)
            if killer and killer in enemy_names:
                enemy_dragons += 1
            elif killer and killer in ally_names:
                ally_dragons += 1
            else:
                # Fallback when KillerName doesn't match RiotID format
                ally_dragons += 1
        elif ename == "BaronKill":
            last_baron = max(last_baron or 0.0, etime)
        elif ename == "HeraldKill":
            herald_killed = True
        elif ename == "HordeKill":
            grub_kills += 1

    soul_claimed = ally_dragons >= 4 or enemy_dragons >= 4
    soul_point = (not soul_claimed) and (ally_dragons == 3 or enemy_dragons == 3)

    objectives: list[ObjectiveTimer] = []
    if snapshot.game_mode in {"CLASSIC", "SWIFTPLAY"}:
        # Dragon: first spawn 300s (5:00), respawns 300s (360s Elder after Soul claimed)
        dragon_spawn = (
            (last_dragon + (360.0 if soul_claimed else 300.0))
            if last_dragon is not None
            else 300.0
        )
        d_rem = max(0, int(round(dragon_spawn - gt)))
        d_name = "Anciano" if soul_claimed else ("Alma Dragón" if soul_point else "Dragón")
        d_status = "UP" if d_rem == 0 else ("SOON" if d_rem <= 60 else "COUNTDOWN")
        d_alert = (
            f"¡{d_name} disponible ahora! Agrupa y controla el río."
            if d_status == "UP"
            else (f"¡{d_name} sale en {d_rem}s! Resetea y prepara visión en bot/río." if d_status == "SOON" else "")
        )
        objectives.append(
            ObjectiveTimer(
                key="DRAGON",
                name=d_name,
                seconds_until_spawn=d_rem,
                status=d_status,
                alert_message=d_alert,
            )
        )

        # Voidgrubs (Larvas del Vacío): spawn at 8:00 (480s), despawn at 14:45 (885s) if <3 killed
        if grub_kills < 3 and gt < 885.0:
            g_rem = max(0, int(round(480.0 - gt)))
            g_status = "UP" if g_rem == 0 else ("SOON" if g_rem <= 60 else "COUNTDOWN")
            g_alert = (
                "¡Larvas del Vacío disponibles! Prioridad en top/mid."
                if g_status == "UP"
                else (f"¡Larvas salen en {g_rem}s! Empuja oleada de mid/top." if g_status == "SOON" else "")
            )
            objectives.append(
                ObjectiveTimer(
                    key="GRUBS",
                    name="Larvas",
                    seconds_until_spawn=g_rem,
                    status=g_status,
                    alert_message=g_alert,
                )
            )

        # Herald: spawns at 15:00 (900s) until 19:55 (1195s) if alive
        if not herald_killed and 660.0 <= gt < 1195.0:
            h_rem = max(0, int(round(900.0 - gt)))
            h_status = "UP" if h_rem == 0 else ("SOON" if h_rem <= 60 else "COUNTDOWN")
            h_alert = (
                "¡Heraldo disponible! Úsalo para abrir torre de mid."
                if h_status == "UP"
                else (f"¡Heraldo sale en {h_rem}s! Controla visión superior." if h_status == "SOON" else "")
            )
            objectives.append(
                ObjectiveTimer(
                    key="HERALD",
                    name="Heraldo",
                    seconds_until_spawn=h_rem,
                    status=h_status,
                    alert_message=h_alert,
                )
            )

        # Baron Nashor (Season 2026): spawns at 20:00 (1200s) / respawns 360s after kill
        if gt >= 900.0 or last_baron is not None:
            baron_spawn = (last_baron + 360.0) if last_baron is not None else 1200.0
            b_rem = max(0, int(round(baron_spawn - gt)))
            b_status = "UP" if b_rem == 0 else ("SOON" if b_rem <= 60 else "COUNTDOWN")
            b_alert = (
                "¡Barón Nashor vivo! Mantén visión en el foso y evita facechecks."
                if b_status == "UP"
                else (f"¡Barón sale en {b_rem}s! Compra Pink y limpia la jungla superior." if b_status == "SOON" else "")
            )
            objectives.append(
                ObjectiveTimer(
                    key="BARON",
                    name="Barón",
                    seconds_until_spawn=b_rem,
                    status=b_status,
                    alert_message=b_alert,
                )
            )

    # Pick the single most urgent objective alert (prefer SOON countdown <= 60s, then Baron/Elder UP)
    urgent_soon = [o for o in objectives if o.status == "SOON" and o.alert_message]
    urgent_up = [o for o in objectives if o.status == "UP" and o.alert_message]
    urgent_soon.sort(key=lambda o: o.seconds_until_spawn)
    objective_alert = ""
    if urgent_soon:
        objective_alert = urgent_soon[0].alert_message
    elif urgent_up:
        # Prioritize Baron / Dragon UP
        priority_order = {"BARON": 0, "DRAGON": 1, "HERALD": 2, "GRUBS": 3}
        urgent_up.sort(key=lambda o: priority_order.get(o.key, 9))
        objective_alert = urgent_up[0].alert_message

    # Team Item Value Difference (exact gold value of equipped items for Allies vs Enemies)
    def sum_items_gold(players) -> int:
        total = 0
        for p in players:
            for it in p.items:
                cat = ddragon_service.get_item(it.item_id)
                total += (cat.gold_total if cat else it.price) * max(1, it.count)
        return total

    ally_gold = sum_items_gold(snapshot.allies) if snapshot.allies else sum(
        (cat.gold_total if (cat := ddragon_service.get_item(it.item_id)) else it.price)
        for it in snapshot.active_player.inventory
    )
    enemy_gold = sum_items_gold(snapshot.enemies)
    gold_diff = ally_gold - enemy_gold

    # Live CS/min Benchmarking
    minutes = max(1.0, gt / 60.0)
    cs_per_min = round(snapshot.active_player.scores.creep_score / minutes, 1) if gt >= 90.0 else 0.0
    cs_target = 1.5 if is_support_role else 7.0
    cs_diff = round(cs_per_min - cs_target, 1) if gt >= 90.0 else 0.0

    # Next Skill to level up based on active_player.level & skill_order.levels_1_to_18
    next_key = None
    next_name = ""
    next_icon = ""
    if build_roadmap and build_roadmap.skill_order and build_roadmap.skill_order.levels_1_to_18:
        lvl_idx = max(0, min(17, snapshot.active_player.level - 1))
        next_key = build_roadmap.skill_order.levels_1_to_18[lvl_idx]
        matched_sp = next((s for s in build_roadmap.skill_order.spells if s.key == next_key), None)
        if matched_sp:
            next_name = matched_sp.name
            next_icon = matched_sp.icon_url
        elif next_key == "R":
            next_name = "Definitiva (R)"

    # Trinket reminder (Lv.9+ still holding basic Yellow Trinket 3340)
    trinket_reminder = ""
    if snapshot.active_player.level >= 9 and 3340 in snapshot.my_inventory_ids:
        if is_support_role:
            trinket_reminder = "Cambia a Lente del Oráculo (Rojo) para limpiar visión"
        elif snapshot.active_player.champion_archetype == "AD_CARRY":
            trinket_reminder = "Nivel 9+: considera Alteración de Visión Lejana (Azul)"
        elif snapshot.active_player.champion_archetype in {"AD_ASSASSIN", "AP_ASSASSIN"}:
            trinket_reminder = "Nivel 9+: Lente del Oráculo para flanquear sin visión"

    # Phase-based Ward Placement Guidance
    if gt < 840.0:
        ward_tip = "Ward clave: arbusto del río o entrada de picuchillos enemigos para evitar ganks."
    elif any(o.key == "BARON" and o.seconds_until_spawn <= 90 for o in objectives):
        ward_tip = "Preparando Barón: Pink en foso de Barón + ward profunda en la jungla rival superior."
    elif any(o.key == "DRAGON" and o.seconds_until_spawn <= 90 for o in objectives):
        ward_tip = "Preparando Dragón: Pink en el pixel del río + ward en la entrada rival de bot."
    else:
        ward_tip = "Mid/Late: coloca visión en los cruces centrales de la jungla antes de empujar."

    return LiveTelemetry(
        objectives=objectives,
        ally_dragons=ally_dragons,
        enemy_dragons=enemy_dragons,
        objective_alert=objective_alert,
        ally_item_gold=ally_gold,
        enemy_item_gold=enemy_gold,
        item_gold_diff=gold_diff,
        cs_per_min=cs_per_min,
        cs_target=cs_target,
        cs_diff=cs_diff,
        next_skill_key=next_key,
        next_skill_name=next_name,
        next_skill_icon=next_icon,
        trinket_reminder=trinket_reminder,
        ward_tip=ward_tip,
    )


def _detect_live_lane_opponent(snapshot, role_hint: str | None) -> str | None:
    """Identify the direct 1v1 lane opponent from Live Client Data positions."""
    if not snapshot.active_player or not snapshot.enemies:
        return None

    pos_map = {
        "top": "TOP",
        "jungle": "JUNGLE",
        "middle": "MIDDLE",
        "mid": "MIDDLE",
        "bottom": "BOTTOM",
        "adc": "BOTTOM",
        "utility": "UTILITY",
        "support": "UTILITY",
    }
    target_pos = pos_map.get((role_hint or "").strip().lower(), "")
    if not target_pos and snapshot.allies:
        me = next(
            (
                p
                for p in snapshot.allies
                if p.champion_id == snapshot.active_player.champion_id
                or p.summoner_name == snapshot.active_player.summoner_name
            ),
            None,
        )
        if me and me.position:
            target_pos = me.position.upper()

    if target_pos:
        rival = next((e for e in snapshot.enemies if (e.position or "").upper() == target_pos), None)
        if rival:
            return rival.champion_id or rival.champion_name

    # Fallback by archetype when positions are absent (e.g. Blind/Quickplay)
    arch = snapshot.active_player.champion_archetype
    fallback_pos = (
        "UTILITY"
        if snapshot.active_player.is_support_role
        else ("BOTTOM" if arch == "AD_CARRY" else ("MIDDLE" if arch in {"AP_MAGE", "AP_ASSASSIN", "AD_ASSASSIN"} else "TOP"))
    )
    rival = next((e for e in snapshot.enemies if (e.position or "").upper() == fallback_pos), None)
    return (rival.champion_id or rival.champion_name) if rival else None


def _attach_meta_stats_to_runes(rune_options, m_plan) -> None:
    """Attach real Emerald+ Winrate % & Matches count from MetaBuildPlan to the primary rune option."""
    if not rune_options or not m_plan or m_plan.win_rate is None:
        return
    # Attach to the primary recommended rune page (slot 0)
    rune_options[0].win_rate = m_plan.win_rate
    rune_options[0].matches_count = m_plan.matches_count
    rune_options[0].rank_tier = m_plan.rank_tier


async def _build_matchup_guide_for_pair(
    my_champion_id: str,
    opponent_id: str | None,
    role: str,
    archetype: str,
    m_plan,
):
    if not opponent_id:
        return None
    my_info = ddragon_service.get_champion(my_champion_id)
    opp_info = ddragon_service.get_champion(opponent_id)
    if not my_info or not opp_info:
        return None
    return await tactical_coach.get_matchup_guide(
        my_champion=my_info.name,
        my_champion_icon_url=my_info.icon_url,
        opponent_champion=opp_info.name,
        opponent_icon_url=opp_info.icon_url,
        role=role,
        my_archetype=archetype,
        opponent_tags=list(opp_info.tags),
        matchup_adjustments=list(m_plan.matchup_adjustments) if m_plan else [],
        win_rate=m_plan.win_rate if m_plan else None,
        matches_count=m_plan.matches_count if m_plan else None,
    )


async def _resolve_meta_build_for_snapshot(snapshot):
    if not snapshot.active_player:
        return None
    champ_data = ddragon_service.get_champion(snapshot.active_player.champion_name)
    owned_cat = [
        cat
        for iid in snapshot.my_inventory_ids
        if (cat := ddragon_service.get_item(iid)) is not None
    ]
    arch = detect_player_archetype(snapshot.active_player, owned_cat, champ_data)
    is_supp = has_support_quest_item(snapshot.active_player, owned_cat)
    snapshot.active_player.champion_archetype = arch
    snapshot.active_player.is_support_role = is_supp
    # Try to read assigned role from LCU session (or last known role from Champ Select)
    lcu_sess = lcu_client.get_latest_session()
    role_hint = (lcu_sess.assigned_position if lcu_sess else None) or lcu_client.last_assigned_position
    lane_opp_id = _detect_live_lane_opponent(snapshot, role_hint)
    return await meta_build_provider.get_meta_build(
        champion_id=snapshot.active_player.champion_id or snapshot.active_player.champion_name,
        archetype=arch,
        role=role_hint,
        is_support=is_supp,
        opponent_id=lane_opp_id,
    )


async def _build_live_response() -> RecommendationResponse:
    # Priority 1: Active match on Live Client Data API (127.0.0.1:2999)
    snapshot = riot_client.get_latest_snapshot()
    if snapshot.status == "in_game" and snapshot.active_player is not None:
        meta_build = await _resolve_meta_build_for_snapshot(snapshot)
        (
            threat_profile,
            enriched_enemies,
            recommendations,
            detected_archetype,
            is_support_role,
            match_analysis,
        ) = recommender.evaluate(snapshot, meta_build=meta_build)
        tactical_tip = await tactical_coach.get_tactical_tip(
            active_player=snapshot.active_player,
            enemies=enriched_enemies,
            recommendations=recommendations,
            game_time=snapshot.game_time,
            match_analysis=match_analysis,
        )

        # Always compute Full Build Roadmap (Core + Completed 6 + Situational + Skill 1-18) for the active champion
        role_guess = "utility" if is_support_role else (
            "bottom" if detected_archetype == "AD_CARRY" else "middle"
        )
        starter_plan_full = await draft_recommender.build_starter_plan(
            champion_id=snapshot.active_player.champion_id or snapshot.active_player.champion_name,
            archetype=detected_archetype or "AD_CARRY",
            role=role_guess,
            enemy_names=[e.champion_name for e in enriched_enemies],
        )
        build_roadmap = (
            await build_full_roadmap(
                ddragon=ddragon_service,
                plan=meta_build,
                starting_items=starter_plan_full.items,
            )
            if meta_build
            else None
        )

        # Min 0:00 - 1:30: highlight Starter Items (500g) + Level 1 Skill card
        show_starter = snapshot.game_time <= STARTER_PHASE_SECONDS
        starter_plan = starter_plan_full if show_starter else None
        live_telemetry = _compute_live_telemetry(snapshot, build_roadmap, is_support_role)
        matchup_guide = (
            await _build_matchup_guide_for_pair(
                my_champion_id=snapshot.active_player.champion_id or snapshot.active_player.champion_name,
                opponent_id=meta_build.opponent_id if meta_build else None,
                role=role_guess,
                archetype=detected_archetype or "AD_CARRY",
                m_plan=meta_build,
            )
            if snapshot.game_time < 1320.0
            else None
        )

        return RecommendationResponse(
            phase="IN_GAME",
            status="in_game",
            patch_version=ddragon_service.version,
            game_time=snapshot.game_time,
            game_mode=snapshot.game_mode,
            detected_archetype=detected_archetype,
            is_support_role=is_support_role,
            active_player=snapshot.active_player,
            enemies=enriched_enemies,
            threat_profile=threat_profile,
            match_analysis=match_analysis,
            recommendations=recommendations,
            tactical_tip=tactical_tip,
            starter_plan=starter_plan,
            build_roadmap=build_roadmap,
            matchup_guide=matchup_guide,
            live_telemetry=live_telemetry,
            show_starter_phase=show_starter,
        )

    # Priority 2: Active Champ Select session on LCU API (BAN -> PICK -> LOCKED)
    session = lcu_client.get_latest_session()
    if session is not None:
        cached_hub = await lcu_client.fetch_lobby_hub()
        fav_picks = cached_hub.champion_pool if cached_hub else []

        riot_pages = None
        locked_roadmap = None
        m_plan = None
        lane_opp_member = next(
            (m for m in session.their_team if m.champion_id > 0 and m.assigned_position == session.assigned_position),
            None,
        ) or next((m for m in session.their_team if m.champion_id > 0), None)
        lane_opp_name = lane_opp_member.champion_name if lane_opp_member else None

        if session.my_champion_locked and session.my_champion_id > 0:
            riot_pages = await lcu_client.fetch_recommended_runes(
                champion_id=session.my_champion_id,
                position=session.assigned_position,
            )
            champ_info = ddragon_service.get_champion_by_key(session.my_champion_id)
            if champ_info:
                arch = champ_info.primary_archetype
                is_supp = session.assigned_position == "utility"
                m_plan = await meta_build_provider.get_meta_build(
                    champion_id=champ_info.id,
                    archetype=arch,
                    role=session.assigned_position,
                    is_support=is_supp,
                    opponent_id=lane_opp_name,
                )
                s_plan = await draft_recommender.build_starter_plan(
                    champion_id=champ_info.id,
                    archetype=arch,
                    role=session.assigned_position,
                    enemy_names=[m.champion_name for m in session.their_team if m.champion_name],
                )
                locked_roadmap = await build_full_roadmap(
                    ddragon=ddragon_service,
                    plan=m_plan,
                    starting_items=s_plan.items,
                )

        draft_data = await draft_recommender.evaluate_champ_select(
            session,
            riot_recommended_pages=riot_pages,
            favorite_picks=fav_picks,
            build_roadmap=locked_roadmap,
        )
        if draft_data.substate == "LOCKED":
            _attach_meta_stats_to_runes(draft_data.rune_options, m_plan)
            if draft_data.rune_options:
                draft_data.rune_page = draft_data.rune_options[0]
            if lane_opp_name and session.my_champion_id > 0:
                champ_info = ddragon_service.get_champion_by_key(session.my_champion_id)
                if champ_info:
                    draft_data.matchup_guide = await _build_matchup_guide_for_pair(
                        my_champion_id=champ_info.id,
                        opponent_id=lane_opp_name,
                        role=session.assigned_position,
                        archetype=champ_info.primary_archetype,
                        m_plan=m_plan,
                    )
        if draft_data.substate == "LOCKED":
            phase = "CHAMP_SELECT_LOCKED"
        elif draft_data.substate == "BAN":
            phase = "CHAMP_SELECT_BAN"
        else:
            phase = "CHAMP_SELECT_PICK"
        return RecommendationResponse(
            phase=phase,
            status="champ_select",
            patch_version=ddragon_service.version,
            draft=draft_data,
        )

    # Priority 3: Idle Lobby Hub (if League Client is open, return Match History, Ranked & AI Post-Game Diagnosis!)
    lobby_hub = await lcu_client.fetch_lobby_hub()
    if lobby_hub is not None:
        lobby_hub.role_suggestions = draft_recommender.build_lobby_role_suggestions()
        if lobby_hub.recent_matches:
            diag, focus = await tactical_coach.analyze_last_match(lobby_hub.recent_matches[0])
            lobby_hub.last_match_diagnosis = diag
            lobby_hub.last_match_focus = focus

    return RecommendationResponse(
        phase="IDLE",
        status="waiting_for_game",
        patch_version=ddragon_service.version,
        lobby=lobby_hub,
        message="Esperando Selección de Campeones (LCU) o partida activa en https://127.0.0.1:2999...",
    )


@app.get("/api/health")
async def health_check() -> dict[str, object]:
    """Return service health, synced Data Dragon patch, Groq status, and client connection."""
    snapshot = riot_client.get_latest_snapshot()
    session = lcu_client.get_latest_session()
    if snapshot.status == "in_game":
        phase = "IN_GAME"
    elif session is not None:
        phase = "CHAMP_SELECT_LOCKED" if session.my_champion_locked else "CHAMP_SELECT_PICK"
    else:
        phase = "IDLE"

    return {
        "status": "ok",
        "phase": phase,
        "patch_version": ddragon_service.version,
        "catalog_items": len(ddragon_service.items),
        "catalog_champions": len(ddragon_service.champions),
        "catalog_runes": len(ddragon_service.runes),
        "riot_client_status": snapshot.status,
        "lcu_connected": lcu_client.credentials is not None,
        "groq_enabled": tactical_coach.is_enabled,
    }


@app.get("/api/live-recommendations", response_model=RecommendationResponse)
async def get_live_recommendations() -> RecommendationResponse:
    """Unified state machine endpoint: IDLE -> CHAMP_SELECT_PICK -> CHAMP_SELECT_LOCKED -> IN_GAME."""
    return await _build_live_response()


@app.get("/api/mock-recommendations", response_model=RecommendationResponse)
async def get_mock_recommendations(
    scenario: str = Query(
        default="jinx_vs_heal",
        description="Escenario: jinx_vs_heal | kaisa_ap_hybrid | lulu_support | ahri_vs_tanks | darius_vs_ap_cc",
    ),
    gold: float | None = Query(
        default=None,
        ge=0,
        le=20000,
        description="Oro simulado opcional",
    ),
    game_time: float | None = Query(
        default=None,
        ge=0,
        le=5400,
        description="Tiempo simulado en segundos (<= 90s activa tarjeta Min 0:00)",
    ),
) -> RecommendationResponse:
    """Return realistic simulated in-game match recommendations + cached Groq tactical tip."""
    snapshot = build_mock_snapshot(
        ddragon=ddragon_service,
        scenario=scenario,
        gold_override=gold,
    )
    if game_time is not None:
        snapshot.game_time = float(game_time)

    meta_build = await _resolve_meta_build_for_snapshot(snapshot)
    (
        threat_profile,
        enriched_enemies,
        recommendations,
        detected_archetype,
        is_support_role,
        match_analysis,
    ) = recommender.evaluate(snapshot, meta_build=meta_build)
    tactical_tip = await tactical_coach.get_tactical_tip(
        active_player=snapshot.active_player,
        enemies=enriched_enemies,
        recommendations=recommendations,
        game_time=snapshot.game_time,
        match_analysis=match_analysis,
    )

    show_starter = snapshot.game_time <= STARTER_PHASE_SECONDS
    starter_plan = None
    build_roadmap = None
    if snapshot.active_player:
        role_guess = "utility" if is_support_role else (
            "bottom" if detected_archetype == "AD_CARRY" else "middle"
        )
        starter_plan_full = await draft_recommender.build_starter_plan(
            champion_id=snapshot.active_player.champion_id or snapshot.active_player.champion_name,
            archetype=detected_archetype or "AD_CARRY",
            role=role_guess,
            enemy_names=[e.champion_name for e in enriched_enemies],
        )
        if show_starter:
            starter_plan = starter_plan_full
        if meta_build:
            build_roadmap = await build_full_roadmap(
                ddragon=ddragon_service,
                plan=meta_build,
                starting_items=starter_plan_full.items,
            )

    live_telemetry = _compute_live_telemetry(snapshot, build_roadmap, is_support_role)
    matchup_guide = (
        await _build_matchup_guide_for_pair(
            my_champion_id=snapshot.active_player.champion_id or snapshot.active_player.champion_name,
            opponent_id=meta_build.opponent_id if meta_build else None,
            role=role_guess,
            archetype=detected_archetype or "AD_CARRY",
            m_plan=meta_build,
        )
        if snapshot.active_player
        else None
    )

    return RecommendationResponse(
        phase="IN_GAME",
        status="mock",
        patch_version=ddragon_service.version,
        game_time=snapshot.game_time,
        game_mode=snapshot.game_mode,
        detected_archetype=detected_archetype,
        is_support_role=is_support_role,
        active_player=snapshot.active_player,
        enemies=enriched_enemies,
        threat_profile=threat_profile,
        match_analysis=match_analysis,
        recommendations=recommendations,
        tactical_tip=tactical_tip,
        starter_plan=starter_plan,
        build_roadmap=build_roadmap,
        matchup_guide=matchup_guide,
        live_telemetry=live_telemetry,
        show_starter_phase=show_starter,
        scenario=scenario,
    )


@app.get("/api/mock-champ-select", response_model=RecommendationResponse)
async def get_mock_champ_select(
    substate: str = Query(
        default="pick",
        description="ban (CHAMP_SELECT_BAN) | pick (CHAMP_SELECT_PICK) | locked (CHAMP_SELECT_LOCKED)",
    ),
    role: str = Query(
        default="middle",
        description="top | jungle | middle | bottom | utility",
    ),
    champion: str = Query(
        default="Galio",
        description="Campeón preseleccionado (ban) o bloqueado (locked)",
    ),
) -> RecommendationResponse:
    """Simulate Pre-Game Champ Select (Ban, Pick with Counters/Favorites, and Locked Full Build)."""
    session = build_mock_champ_select_session(
        ddragon=ddragon_service,
        substate=substate.lower(),
        role=role.lower(),
        champion_name=champion,
    )
    mock_hub = build_mock_lobby_hub(ddragon_service)
    locked_roadmap = None
    m_plan = None
    lane_opp_member = next(
        (m for m in session.their_team if m.champion_id > 0 and m.assigned_position == role.lower()),
        None,
    ) or next((m for m in session.their_team if m.champion_id > 0), None)
    lane_opp_name = lane_opp_member.champion_name if lane_opp_member else None

    if substate.lower() == "locked":
        c_info = ddragon_service.get_champion(champion)
        if c_info:
            m_plan = await meta_build_provider.get_meta_build(
                champion_id=c_info.id,
                archetype=c_info.primary_archetype,
                role=role.lower(),
                is_support=(role.lower() == "utility"),
                opponent_id=lane_opp_name,
            )
            s_plan = await draft_recommender.build_starter_plan(
                champion_id=c_info.id,
                archetype=c_info.primary_archetype,
                role=role.lower(),
                enemy_names=[m.champion_name for m in session.their_team if m.champion_name],
            )
            locked_roadmap = await build_full_roadmap(
                ddragon=ddragon_service,
                plan=m_plan,
                starting_items=s_plan.items,
            )

    draft_data = await draft_recommender.evaluate_champ_select(
        session,
        favorite_picks=mock_hub.champion_pool,
        build_roadmap=locked_roadmap,
    )
    if draft_data.substate == "LOCKED":
        _attach_meta_stats_to_runes(draft_data.rune_options, m_plan)
        if draft_data.rune_options:
            draft_data.rune_page = draft_data.rune_options[0]
        c_info = ddragon_service.get_champion(champion)
        if c_info and lane_opp_name:
            draft_data.matchup_guide = await _build_matchup_guide_for_pair(
                my_champion_id=c_info.id,
                opponent_id=lane_opp_name,
                role=role.lower(),
                archetype=c_info.primary_archetype,
                m_plan=m_plan,
            )
    if draft_data.substate == "LOCKED":
        phase = "CHAMP_SELECT_LOCKED"
    elif draft_data.substate == "BAN":
        phase = "CHAMP_SELECT_BAN"
    else:
        phase = "CHAMP_SELECT_PICK"

    return RecommendationResponse(
        phase=phase,
        status="mock",
        patch_version=ddragon_service.version,
        draft=draft_data,
        scenario=f"champ_select_{substate}_{role}",
    )


@app.get("/api/champions")
async def list_all_champions() -> list[dict[str, object]]:
    """Return sorted list of all 173 champions for the Matchup & Build Explorer dropdowns."""
    champs = sorted(ddragon_service.champions.values(), key=lambda c: c.name)
    return [
        {
            "id": c.id,
            "key": c.key,
            "name": c.name,
            "icon_url": c.icon_url,
            "archetype": c.primary_archetype,
        }
        for c in champs
    ]


@app.get("/api/champion-build")
async def explore_champion_build(
    champion: str = Query(default="Galio", description="Campeón a consultar (ej. Galio, Neeko, Naafiri)"),
    role: str = Query(default="middle", description="top | jungle | middle | bottom | utility"),
    vs: str = Query(default="", description="Enemigo de línea opcional (ej. Malzahar) para counters y runas reactivas"),
) -> dict[str, object]:
    """Blitz-style interactive Champion Build & Matchup Counter explorer for all 173 champions."""
    champ = ddragon_service.get_champion(champion)
    if champ is None:
        return {"ok": False, "error": f"Campeón '{champion}' no encontrado"}

    role_norm = (role or "middle").lower()
    enemy_list = [vs] if vs.strip() else []
    is_supp = role_norm == "utility"

    # Resolve live Emerald+ meta build + matchup-reactive adjustments (e.g. Ahri vs Sylas)
    vs_clean = vs.strip()
    m_plan = await meta_build_provider.get_meta_build(
        champion_id=champ.id,
        archetype=champ.primary_archetype,
        role=role_norm,
        is_support=is_supp,
        opponent_id=vs_clean or None,
    )
    starter_plan = await draft_recommender.build_starter_plan(
        champion_id=champ.id,
        archetype=champ.primary_archetype,
        role=role_norm,
        enemy_names=enemy_list,
    )
    roadmap = await build_full_roadmap(
        ddragon=ddragon_service,
        plan=m_plan,
        starting_items=starter_plan.items,
    )

    # Reactive runes (2-3 selectable playstyle pages from Riot LCU + meta alternatives + Emerald+ WR%)
    riot_pages = await lcu_client.fetch_recommended_runes(champion_id=champ.key, position=role_norm)
    rune_options = draft_recommender.build_rune_options(
        champion_id=champ.id,
        champion_name=champ.name,
        archetype=champ.primary_archetype,
        enemy_names=enemy_list,
        riot_recommended_pages=riot_pages,
    )
    _attach_meta_stats_to_runes(rune_options, m_plan)
    rune_page = rune_options[0] if rune_options else None
    spells, spell_note = draft_recommender.recommend_summoner_spells(
        role=role_norm,
        archetype=champ.primary_archetype,
        enemy_names=enemy_list,
    )

    # 1v1 Matchup Tactical Guide ("Cómo jugarle a Sylas") when an opponent is selected
    matchup_guide = (
        await _build_matchup_guide_for_pair(
            my_champion_id=champ.id,
            opponent_id=vs_clean,
            role=role_norm,
            archetype=champ.primary_archetype,
            m_plan=m_plan,
        )
        if vs_clean
        else None
    )

    # Matchup counters against `vs` (if provided) or against `champion` itself
    hub = await lcu_client.fetch_lobby_hub()
    fav_keys = {_normalize_key(f.champion_id) for f in (hub.champion_pool if hub else [])}
    counter_target = vs_clean or champ.name
    counters = draft_recommender.build_matchup_counters(
        enemy_champion_name=counter_target,
        role=role_norm,
        favorite_keys=fav_keys,
    )

    return {
        "ok": True,
        "patch_version": ddragon_service.version,
        "champion": champ.model_dump(),
        "role": role_norm,
        "vs": vs_clean,
        "build_roadmap": roadmap.model_dump(),
        "matchup_guide": matchup_guide.model_dump() if matchup_guide else None,
        "rune_page": rune_page.model_dump() if rune_page else None,
        "rune_options": [r.model_dump() for r in rune_options],
        "summoner_spells": [s.model_dump() for s in spells],
        "summoner_note": spell_note,
        "counter_target": counter_target,
        "matchup_counters": [c.model_dump() for c in counters],
    }


@app.get("/api/mock-lobby", response_model=RecommendationResponse)
async def get_mock_lobby() -> RecommendationResponse:
    """Simulate the Blitz-style Lobby Hub (Match History, Post-Game AI Diagnosis & Pick Suggestions)."""
    hub = build_mock_lobby_hub(ddragon_service)
    hub.role_suggestions = draft_recommender.build_lobby_role_suggestions()
    if hub.recent_matches:
        diag, focus = await tactical_coach.analyze_last_match(hub.recent_matches[0])
        hub.last_match_diagnosis = diag
        hub.last_match_focus = focus

    return RecommendationResponse(
        phase="IDLE",
        status="mock",
        patch_version=ddragon_service.version,
        lobby=hub,
        scenario="mock_lobby_hub",
    )


class SettingsUpdateRequest(BaseModel):
    groq_api_key: str = ""


@app.get("/api/settings")
async def get_app_settings() -> dict[str, object]:
    """Return non-secret status of optional Groq AI configuration."""
    return {
        "ok": True,
        **tactical_coach.get_status(),
    }


@app.post("/api/settings")
async def update_app_settings(request: SettingsUpdateRequest) -> dict[str, object]:
    """Save or clear optional Groq API Key locally and hot-reload the AI Coach without restart."""
    status = await tactical_coach.reconfigure(request.groq_api_key)
    return {
        "ok": True,
        "message": (
            f"Coach IA activado ({status['active_model']})"
            if status["groq_enabled"]
            else "Modo determinístico activado (sin clave Groq)"
        ),
        **status,
    }


@app.post("/api/apply-runes")
async def apply_runes_to_client(request: ApplyRunesRequest) -> dict[str, object]:
    """Import recommended reactive rune page directly into the League Client (1-click)."""
    return await lcu_client.apply_rune_page(request.model_dump())


@app.websocket("/ws/live")
async def websocket_live_feed(websocket: WebSocket) -> None:
    """Optional WebSocket feed pushing unified live phase state every 2.5 seconds."""
    await websocket.accept()
    try:
        while True:
            payload = (await _build_live_response()).model_dump(mode="json")
            await websocket.send_json(payload)
            await asyncio.sleep(2.5)
    except WebSocketDisconnect:
        logger.debug("WebSocket client disconnected.")
    except Exception as exc:
        logger.debug("WebSocket closed with error: %s", exc)


# Serve pre-built Web Dashboard (frontend/dist) at http://127.0.0.1:8000 when running standalone (.exe)
_FRONTEND_DIST = get_frontend_dist_dir()
if _FRONTEND_DIST is not None:
    _ASSETS_DIR = _FRONTEND_DIST / "assets"
    if _ASSETS_DIR.is_dir():
        app.mount("/assets", StaticFiles(directory=str(_ASSETS_DIR)), name="frontend-assets")

    @app.get("/", include_in_schema=False)
    async def serve_spa_root():
        return FileResponse(str(_FRONTEND_DIST / "index.html"))

    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_spa_fallback(full_path: str):
        if full_path.startswith("api/") or full_path.startswith("ws/"):
            raise HTTPException(status_code=404, detail="Not found")
        candidate = _FRONTEND_DIST / full_path
        if candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(_FRONTEND_DIST / "index.html"))
