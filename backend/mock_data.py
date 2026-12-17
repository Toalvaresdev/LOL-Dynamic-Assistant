"""Realistic mock match scenarios for testing without launching League of Legends."""

from __future__ import annotations

from backend.ddragon import DDRAGON_BASE_URL, DataDragonService
from backend.riot_client import build_enemy_summoner_spell
from backend.models import (
    ActivePlayerData,
    ActivePlayerStats,
    ChampionPoolEntry,
    ChampSelectMember,
    ChampSelectSessionData,
    EnemyPlayerData,
    LiveGameSnapshot,
    LobbyHubData,
    PlayerItem,
    PlayerScores,
    RankedQueueSummary,
    RecentMatchItem,
    RecentMatchSummary,
)


def _make_item(ddragon: DataDragonService, item_id: int) -> PlayerItem:
    cat = ddragon.get_item(item_id)
    return PlayerItem(
        item_id=item_id,
        name=cat.name if cat else f"Item {item_id}",
        icon_url=cat.icon_url if cat else ddragon.get_item_icon_url(item_id),
        price=cat.gold_total if cat else 0,
        count=1,
    )


_MOCK_SPELLS_BY_POS: dict[str, tuple[str, str]] = {
    "TOP": ("SummonerFlash", "SummonerTeleport"),
    "JUNGLE": ("SummonerFlash", "SummonerSmite"),
    "MIDDLE": ("SummonerFlash", "SummonerDot"),
    "BOTTOM": ("SummonerFlash", "SummonerBarrier"),
    "UTILITY": ("SummonerFlash", "SummonerExhaust"),
}


def _make_enemy(
    ddragon: DataDragonService,
    summoner: str,
    champ_name: str,
    position: str,
    level: int,
    k: int,
    d: int,
    a: int,
    cs: int,
    item_ids: list[int],
    spells: tuple[str, str] | None = None,
    has_inspiration: bool = False,
    game_time: float = 1164.0,
) -> EnemyPlayerData:
    champ = ddragon.get_champion(champ_name)
    champ_id = champ.id if champ else champ_name.replace(" ", "")
    spell_pair = spells or _MOCK_SPELLS_BY_POS.get(position.upper(), ("SummonerFlash", "SummonerDot"))
    has_ionian = any(iid in {3158, 3171} for iid in item_ids)
    enemy_spells = [
        build_enemy_summoner_spell(
            ddragon=ddragon,
            raw_spell=sp,
            game_time=game_time,
            has_ionian_boots=has_ionian,
            has_inspiration_tree=has_inspiration,
        )
        for sp in spell_pair
    ]
    return EnemyPlayerData(
        summoner_name=summoner,
        champion_name=champ.name if champ else champ_name,
        champion_id=champ_id,
        champion_icon_url=champ.icon_url if champ else ddragon.get_champion_icon_url(champ_id),
        position=position,
        level=level,
        is_dead=False,
        scores=PlayerScores(kills=k, deaths=d, assists=a, creep_score=cs),
        items=[_make_item(ddragon, iid) for iid in item_ids],
        summoner_spells=enemy_spells,
    )


def build_mock_snapshot(
    ddragon: DataDragonService,
    scenario: str = "jinx_vs_heal",
    gold_override: float | None = None,
) -> LiveGameSnapshot:
    """Create a realistic LiveGameSnapshot for Simulation Mode."""
    if scenario == "kaisa_ap_hybrid":
        return _scenario_kaisa_ap_hybrid(ddragon, gold_override)
    if scenario == "lulu_support":
        return _scenario_lulu_support(ddragon, gold_override)
    if scenario == "ahri_vs_tanks":
        return _scenario_ahri_vs_tanks(ddragon, gold_override)
    if scenario == "darius_vs_ap_cc":
        return _scenario_darius_vs_ap_cc(ddragon, gold_override)
    return _scenario_jinx_vs_heal(ddragon, gold_override)


def _scenario_jinx_vs_heal(
    ddragon: DataDragonService,
    gold_override: float | None = None,
) -> LiveGameSnapshot:
    """Default prompt scenario: Jinx (1,350g) vs fed Aatrox, Soraka, Syndra, Zed, Malphite."""
    jinx = ddragon.get_champion("Jinx")
    my_item_ids = [6672, 3006, 1036]  # Matakrakens, Grebas de Berserker, Espada Larga
    current_gold = 1350.0 if gold_override is None else max(0.0, float(gold_override))

    active_player = ActivePlayerData(
        summoner_name="TomasADC",
        champion_name=jinx.name if jinx else "Jinx",
        champion_id=jinx.id if jinx else "Jinx",
        champion_icon_url=jinx.icon_url if jinx else ddragon.get_champion_icon_url("Jinx"),
        level=11,
        current_gold=current_gold,
        team="ORDER",
        scores=PlayerScores(kills=3, deaths=2, assists=4, creep_score=156),
        stats=ActivePlayerStats(
            attack_damage=168.0,
            ability_power=0.0,
            armor=64.0,
            magic_resist=42.0,
            max_health=1580.0,
            attack_speed=1.42,
            crit_chance=25.0,
            lifesteal=0.0,
        ),
        inventory=[_make_item(ddragon, iid) for iid in my_item_ids],
    )

    enemies = [
        _make_enemy(ddragon, "DarkinLord", "Aatrox", "TOP", 12, 5, 1, 2, 164, [6692, 6610, 3047], ("SummonerFlash", "SummonerTeleport")),
        _make_enemy(ddragon, "StarHealer", "Soraka", "UTILITY", 10, 0, 1, 7, 28, [6617, 3158], ("SummonerFlash", "SummonerHeal"), has_inspiration=True),
        _make_enemy(ddragon, "OrbBurst", "Syndra", "MIDDLE", 12, 4, 2, 3, 171, [6655, 4645], ("SummonerFlash", "SummonerDot"), has_inspiration=True),
        _make_enemy(ddragon, "ShadowBlade", "Zed", "JUNGLE", 11, 3, 2, 1, 138, [3142, 1036], ("SummonerFlash", "SummonerSmite")),
        _make_enemy(ddragon, "RockSolid", "Malphite", "BOTTOM", 11, 1, 2, 6, 132, [3068, 3110], ("SummonerFlash", "SummonerTeleport")),
    ]

    mock_events = [
        {"EventName": "DragonKill", "EventTime": 420.0, "KillerName": "TomasADC"},
        {"EventName": "DragonKill", "EventTime": 904.0, "KillerName": "ShadowBlade"},
        {"EventName": "HeraldKill", "EventTime": 980.0, "KillerName": "TomasADC"},
    ]

    return LiveGameSnapshot(
        status="mock",
        game_time=1164.0,
        game_mode="CLASSIC",
        active_player=active_player,
        enemies=enemies,
        allies=[],
        my_inventory_ids=my_item_ids,
        events=mock_events,
    )


def _scenario_kaisa_ap_hybrid(
    ddragon: DataDragonService,
    gold_override: float | None = None,
) -> LiveGameSnapshot:
    """Hybrid scenario: Kai'Sa building AP (Nashor's + Blasting Wand) -> shifts dynamically to AP_MAGE."""
    kaisa = ddragon.get_champion("Kai'Sa")
    my_item_ids = [3115, 3020, 1026]  # Diente de Nashor, Botas de Hechicero, Varita Explosiva
    current_gold = 1250.0 if gold_override is None else max(0.0, float(gold_override))

    active_player = ActivePlayerData(
        summoner_name="VoidHybrid",
        champion_name=kaisa.name if kaisa else "Kai'Sa",
        champion_id=kaisa.id if kaisa else "Kaisa",
        champion_icon_url=kaisa.icon_url if kaisa else ddragon.get_champion_icon_url("Kaisa"),
        level=12,
        current_gold=current_gold,
        team="ORDER",
        scores=PlayerScores(kills=5, deaths=1, assists=3, creep_score=168),
        stats=ActivePlayerStats(
            attack_damage=92.0,
            ability_power=145.0,
            armor=60.0,
            magic_resist=42.0,
            max_health=1590.0,
            attack_speed=1.48,
            crit_chance=0.0,
            lifesteal=0.0,
        ),
        inventory=[_make_item(ddragon, iid) for iid in my_item_ids],
    )

    enemies = [
        _make_enemy(ddragon, "DarkinLord", "Aatrox", "TOP", 12, 5, 1, 2, 164, [6692, 6610, 3047]),
        _make_enemy(ddragon, "StarHealer", "Soraka", "UTILITY", 10, 0, 1, 7, 28, [6617]),
        _make_enemy(ddragon, "ForgeGod", "Ornn", "JUNGLE", 12, 2, 1, 5, 140, [3068, 2504]),
        _make_enemy(ddragon, "ShadowBlade", "Zed", "MIDDLE", 12, 4, 2, 2, 155, [3142]),
        _make_enemy(ddragon, "SniperBot", "Caitlyn", "BOTTOM", 11, 2, 3, 2, 150, [6672]),
    ]

    return LiveGameSnapshot(
        status="mock",
        game_time=1210.0,
        game_mode="CLASSIC",
        active_player=active_player,
        enemies=enemies,
        allies=[],
        my_inventory_ids=my_item_ids,
    )


def _scenario_lulu_support(
    ddragon: DataDragonService,
    gold_override: float | None = None,
) -> LiveGameSnapshot:
    """Support scenario: Lulu holding Atlas Mundial (3865) -> ENCHANTER_SUPPORT with cheap utility priority."""
    lulu = ddragon.get_champion("Lulu")
    my_item_ids = [3865, 6617, 1052]  # Atlas Mundial, Renovador de Piedra Lunar, Tomo Amplificador
    current_gold = 950.0 if gold_override is None else max(0.0, float(gold_override))

    active_player = ActivePlayerData(
        summoner_name="PixSupp",
        champion_name=lulu.name if lulu else "Lulu",
        champion_id=lulu.id if lulu else "Lulu",
        champion_icon_url=lulu.icon_url if lulu else ddragon.get_champion_icon_url("Lulu"),
        level=9,
        current_gold=current_gold,
        team="ORDER",
        scores=PlayerScores(kills=0, deaths=2, assists=11, creep_score=24),
        stats=ActivePlayerStats(
            attack_damage=62.0,
            ability_power=65.0,
            armor=54.0,
            magic_resist=40.0,
            max_health=1320.0,
            attack_speed=0.75,
            crit_chance=0.0,
            lifesteal=0.0,
        ),
        inventory=[_make_item(ddragon, iid) for iid in my_item_ids],
    )

    enemies = [
        _make_enemy(ddragon, "DarkinLord", "Aatrox", "TOP", 11, 4, 1, 2, 152, [6692, 6610]),
        _make_enemy(ddragon, "StarHealer", "Soraka", "UTILITY", 9, 0, 1, 8, 22, [6617]),
        _make_enemy(ddragon, "OrbBurst", "Syndra", "MIDDLE", 11, 5, 1, 3, 165, [6655, 4645]),
        _make_enemy(ddragon, "AnchorHook", "Nautilus", "JUNGLE", 10, 1, 2, 7, 110, [3068]),
        _make_enemy(ddragon, "WindWall", "Yasuo", "BOTTOM", 10, 2, 2, 2, 148, [3153]),
    ]

    return LiveGameSnapshot(
        status="mock",
        game_time=1080.0,
        game_mode="CLASSIC",
        active_player=active_player,
        enemies=enemies,
        allies=[],
        my_inventory_ids=my_item_ids,
    )


def _scenario_ahri_vs_tanks(
    ddragon: DataDragonService,
    gold_override: float | None = None,
) -> LiveGameSnapshot:
    """AP Mage scenario: Ahri (2,150g) vs Ornn, Dr. Mundo, Leona, Yasuo, Vladimir."""
    ahri = ddragon.get_champion("Ahri")
    my_item_ids = [6655, 3020, 1052]
    current_gold = 2150.0 if gold_override is None else max(0.0, float(gold_override))

    active_player = ActivePlayerData(
        summoner_name="FoxMid",
        champion_name=ahri.name if ahri else "Ahri",
        champion_id=ahri.id if ahri else "Ahri",
        champion_icon_url=ahri.icon_url if ahri else ddragon.get_champion_icon_url("Ahri"),
        level=12,
        current_gold=current_gold,
        team="ORDER",
        scores=PlayerScores(kills=4, deaths=1, assists=5, creep_score=174),
        stats=ActivePlayerStats(
            attack_damage=78.0,
            ability_power=165.0,
            armor=58.0,
            magic_resist=44.0,
            max_health=1620.0,
            attack_speed=0.84,
            crit_chance=0.0,
            lifesteal=0.0,
        ),
        inventory=[_make_item(ddragon, iid) for iid in my_item_ids],
    )

    enemies = [
        _make_enemy(ddragon, "ForgeGod", "Ornn", "TOP", 13, 2, 1, 6, 158, [3068, 2504]),
        _make_enemy(ddragon, "CleaverDoc", "Dr. Mundo", "JUNGLE", 12, 4, 1, 4, 149, [3083, 3075]),
        _make_enemy(ddragon, "BloodLord", "Vladimir", "MIDDLE", 12, 5, 2, 2, 168, [4633, 3020]),
        _make_enemy(ddragon, "WindWall", "Yasuo", "BOTTOM", 11, 2, 3, 2, 145, [3153, 3006]),
        _make_enemy(ddragon, "SolarStun", "Leona", "UTILITY", 10, 0, 2, 9, 32, [3110]),
    ]

    return LiveGameSnapshot(
        status="mock",
        game_time=1310.0,
        game_mode="CLASSIC",
        active_player=active_player,
        enemies=enemies,
        allies=[],
        my_inventory_ids=my_item_ids,
    )


def _scenario_darius_vs_ap_cc(
    ddragon: DataDragonService,
    gold_override: float | None = None,
) -> LiveGameSnapshot:
    """Bruiser scenario: Darius (1,650g) vs Syndra, Lux, Nautilus, Amumu, Caitlyn."""
    darius = ddragon.get_champion("Darius")
    my_item_ids = [3071, 1001, 1033]
    current_gold = 1650.0 if gold_override is None else max(0.0, float(gold_override))

    active_player = ActivePlayerData(
        summoner_name="NoxusTop",
        champion_name=darius.name if darius else "Darius",
        champion_id=darius.id if darius else "Darius",
        champion_icon_url=darius.icon_url if darius else ddragon.get_champion_icon_url("Darius"),
        level=12,
        current_gold=current_gold,
        team="ORDER",
        scores=PlayerScores(kills=4, deaths=2, assists=2, creep_score=162),
        stats=ActivePlayerStats(
            attack_damage=172.0,
            ability_power=0.0,
            armor=82.0,
            magic_resist=68.0,
            max_health=2240.0,
            attack_speed=0.92,
            crit_chance=0.0,
            lifesteal=0.0,
        ),
        inventory=[_make_item(ddragon, iid) for iid in my_item_ids],
    )

    enemies = [
        _make_enemy(ddragon, "MummyCC", "Amumu", "JUNGLE", 11, 2, 2, 8, 128, [3068, 6653]),
        _make_enemy(ddragon, "DarkSphere", "Syndra", "MIDDLE", 13, 6, 1, 4, 178, [6655, 4645]),
        _make_enemy(ddragon, "LightLaser", "Lux", "TOP", 12, 4, 2, 5, 152, [6655, 3020]),
        _make_enemy(ddragon, "AnchorHook", "Nautilus", "UTILITY", 10, 1, 2, 10, 34, [3110]),
        _make_enemy(ddragon, "SniperBot", "Caitlyn", "BOTTOM", 11, 2, 3, 4, 160, [6672, 3006]),
    ]

    return LiveGameSnapshot(
        status="mock",
        game_time=1225.0,
        game_mode="CLASSIC",
        active_player=active_player,
        enemies=enemies,
        allies=[],
        my_inventory_ids=my_item_ids,
    )


def build_mock_champ_select_session(
    ddragon: DataDragonService,
    substate: str = "pick",
    role: str = "middle",
    champion_name: str = "Ahri",
) -> ChampSelectSessionData:
    """Create realistic Champ Select sessions for testing PICK and LOCKED pre-game phases."""
    role_norm = (role or "middle").lower()

    def member(cell_id: int, champ_ref: str, pos: str, is_local: bool = False) -> ChampSelectMember:
        if not champ_ref:
            return ChampSelectMember(
                cell_id=cell_id,
                champion_id=0,
                champion_name="",
                champion_icon_url="",
                assigned_position=pos,
                is_local_player=is_local,
            )
        info = ddragon.get_champion(champ_ref)
        return ChampSelectMember(
            cell_id=cell_id,
            champion_id=info.key if info else 0,
            champion_name=info.name if info else champ_ref,
            champion_icon_url=info.icon_url if info else "",
            assigned_position=pos,
            is_local_player=is_local,
        )

    # Allies are AD-heavy (Darius + Vi + Jinx) so the Draft Engine spots missing AP / peel cleanly!
    ally_defaults = {
        "top": "Darius",
        "jungle": "Vi",
        "middle": "Ahri",
        "bottom": "Jinx",
        "utility": "Braum",
    }
    my_locked_champ = champion_name if substate == "locked" else ""
    if substate == "locked" and not champion_name:
        my_locked_champ = ally_defaults.get(role_norm, "Ahri")

    my_team: list[ChampSelectMember] = []
    for idx, pos in enumerate(["top", "jungle", "middle", "bottom", "utility"]):
        is_local = pos == role_norm
        champ_ref = my_locked_champ if is_local else ally_defaults[pos]
        my_team.append(member(idx, champ_ref, pos, is_local=is_local))

    their_team = [
        member(5, "Aatrox", "top"),
        member(6, "Amumu", "jungle"),
        member(7, "Zed", "middle"),
        member(8, "Caitlyn", "bottom"),
        member(9, "Leona", "utility"),
    ]

    local_member = next((m for m in my_team if m.is_local_player), my_team[0])
    hover_name = champion_name if substate == "ban" else ""
    hover_info = ddragon.get_champion(hover_name) if hover_name else None
    return ChampSelectSessionData(
        assigned_position=role_norm,
        my_champion_id=local_member.champion_id,
        my_champion_locked=(substate == "locked" and local_member.champion_id > 0),
        is_ban_phase=(substate == "ban"),
        my_pick_intent_id=hover_info.key if hover_info else local_member.champion_id,
        my_pick_intent_name=hover_info.name if hover_info else local_member.champion_name,
        ally_hover_names=["Darius", "Jinx"],
        my_champion_name=local_member.champion_name,
        my_champion_icon_url=local_member.champion_icon_url,
        my_team=my_team,
        their_team=their_team if substate != "ban" else [],
        bans=["Yasuo", "Yuumi"] if substate == "ban" else ["Yasuo", "Yuumi", "Draven", "Malphite"],
    )


def build_mock_lobby_hub(ddragon: DataDragonService) -> LobbyHubData:
    """Create a realistic Blitz-style Lobby Hub with match history and diagnostics."""
    def mitem(iid: int) -> RecentMatchItem:
        cat = ddragon.get_item(iid)
        raw_name = ddragon._raw_item_names.get(iid, (f"Item {iid}", 0))[0]
        return RecentMatchItem(
            item_id=iid,
            name=cat.name if cat else raw_name,
            icon_url=ddragon.get_item_icon_url(iid),
        )

    def mchamp(cid: str) -> tuple[str, str, str]:
        info = ddragon.get_champion(cid)
        if info:
            return info.id, info.name, info.icon_url
        return cid, cid, ddragon.get_champion_icon_url(cid)

    n_id, n_name, n_icon = mchamp("Naafiri")
    t_id, t_name, t_icon = mchamp("Talon")
    a_id, a_name, a_icon = mchamp("Ahri")

    matches = [
        RecentMatchSummary(
            game_id=9001,
            win=False,
            queue_name="Ranked Solo",
            duration_seconds=1616,
            champion_id=n_id,
            champion_name=n_name,
            champion_icon_url=n_icon,
            kills=8,
            deaths=4,
            assists=4,
            kda_ratio=3.0,
            cs=198,
            cs_per_min=7.4,
            gold_earned=12710,
            gold_per_min=472,
            vision_score=14,
            damage_dealt=26400,
            first_blood=True,
            items=[mitem(6699), mitem(6692), mitem(3111), mitem(6694)],
            strengths=["Primera Sangre", "Alto Impacto (3.0 KDA)", "Gran Farmeo (7.4 CS/m)"],
            issues=["Visión baja (14 pts)"],
        ),
        RecentMatchSummary(
            game_id=9002,
            win=False,
            queue_name="Ranked Solo",
            duration_seconds=2247,
            champion_id=n_id,
            champion_name=n_name,
            champion_icon_url=n_icon,
            kills=8,
            deaths=6,
            assists=22,
            kda_ratio=5.0,
            cs=223,
            cs_per_min=6.0,
            gold_earned=14680,
            gold_per_min=392,
            vision_score=19,
            damage_dealt=34100,
            first_blood=False,
            items=[mitem(6692), mitem(3071), mitem(3156), mitem(3047)],
            strengths=["Alto Impacto (5.0 KDA)"],
            issues=["Partida larga sin cerrar ventaja", "Visión baja (19 pts)"],
        ),
        RecentMatchSummary(
            game_id=9003,
            win=True,
            queue_name="Ranked Solo",
            duration_seconds=1710,
            champion_id=a_id,
            champion_name=a_name,
            champion_icon_url=a_icon,
            kills=9,
            deaths=2,
            assists=8,
            kda_ratio=8.5,
            cs=204,
            cs_per_min=7.2,
            gold_earned=13100,
            gold_per_min=460,
            vision_score=28,
            damage_dealt=28900,
            first_blood=False,
            items=[mitem(6655), mitem(3020), mitem(3157), mitem(3135)],
            strengths=["Alto Impacto (8.5 KDA)", "Gran Farmeo (7.2 CS/m)", "Buena Visión"],
            issues=[],
        ),
        RecentMatchSummary(
            game_id=9004,
            win=False,
            queue_name="Ranked Solo",
            duration_seconds=955,
            champion_id=t_id,
            champion_name=t_name,
            champion_icon_url=t_icon,
            kills=2,
            deaths=3,
            assists=0,
            kda_ratio=0.67,
            cs=105,
            cs_per_min=6.6,
            gold_earned=5330,
            gold_per_min=335,
            vision_score=8,
            damage_dealt=6400,
            first_blood=False,
            items=[mitem(3142), mitem(3111)],
            strengths=[],
            issues=["Poca participación en peleas"],
        ),
    ]

    pool = [
        ChampionPoolEntry(champion_id=n_id, champion_name=n_name, champion_icon_url=n_icon, games=2, wins=0, winrate=0.0, avg_kda=4.0),
        ChampionPoolEntry(champion_id=a_id, champion_name=a_name, champion_icon_url=a_icon, games=1, wins=1, winrate=100.0, avg_kda=8.5),
        ChampionPoolEntry(champion_id=t_id, champion_name=t_name, champion_icon_url=t_icon, games=1, wins=0, winrate=0.0, avg_kda=0.67),
    ]

    return LobbyHubData(
        connected_to_client=True,
        summoner_name="Torry#0237",
        summoner_level=197,
        profile_icon_url=f"{DDRAGON_BASE_URL}/cdn/{ddragon.version}/img/profileicon/29.png",
        ranked_solo=RankedQueueSummary(
            queue_label="Ranked Solo",
            tier="PLATINUM",
            division="II",
            lp=57,
            wins=54,
            losses=62,
            winrate=46.6,
        ),
        recent_matches=matches,
        champion_pool=pool,
    )
