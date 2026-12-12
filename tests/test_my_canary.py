from lab.canary import StickyRouter


def test_sticky_assignment_across_percent_increase():
    router = StickyRouter(salt="test-salt")
    router.set_percent(5)
    # Find a session_id that lands in stable at 5% (bucket >= 5) and would be canary at 50% (bucket < 50)
    sid = next(f"sess-{i}" for i in range(1000) if 5 <= router.bucket(f"sess-{i}") < 50)
    assert router.assign(sid) == "stable"
    router.set_percent(50)
    assert router.assign(sid) == "stable"


def test_abort_keeps_existing_canary_and_routes_new_to_stable():
    router = StickyRouter(salt="test-salt")
    router.set_percent(50)
    canary_sid = next(f"sess-{i}" for i in range(1000) if router.bucket(f"sess-{i}") < 50)
    assert router.assign(canary_sid) == "canary"

    draining = router.abort()
    assert draining == [canary_sid]
    assert router.canary_percent == 0
    assert router.assign(canary_sid) == "canary"

    new_sid = next(f"new-{i}" for i in range(1000) if router.bucket(f"new-{i}") < 50)
    assert router.assign(new_sid) == "stable"
