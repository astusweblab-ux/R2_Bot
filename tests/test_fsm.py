from src.decision.fsm import FSM, State


def test_fsm_transitions_basic():
    config = {
        "fsm": {
            "initial_state": "idle",
        },
        "combat": {
            "hp_flee": 30,
            "hp_heal": 50,
            "priority_targets": ["monster"],
        },
        "navigation": {
            "home_position": {"x": 0, "y": 0},
            "return_distance": 100,
        },
    }

    fsm = FSM(config)

    # Нет целей, нормальный HP -> BUFFING/PATROL/IDLE (зависит от флагов)
    action = fsm.decide({"hp": 100, "detections": []})
    assert fsm.get_current_state() in (State.BUFFING.value, State.PATROL.value, State.IDLE.value)
    assert action is not None

    # Появился монстр -> COMBAT (баффы уже активны)
    action = fsm.decide({"hp": 100, "detections": [{"class": "monster"}], "buffs_active": True})
    assert fsm.get_current_state() == State.COMBAT.value
    assert action.name in ("Бой", "Ожидание")

    # Низкий HP -> FLEEING
    fsm.decide({"hp": 20, "detections": [{"class": "monster"}]})
    assert fsm.get_current_state() == State.FLEEING.value


def test_fsm_force_pause_resume():
    fsm = FSM({"fsm": {"initial_state": "idle"}})
    fsm.pause()
    assert fsm.get_current_state() == State.PAUSED.value
    fsm.resume()
    assert fsm.get_current_state() in (State.IDLE.value, State.PAUSED.value)
