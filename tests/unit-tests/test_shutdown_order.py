"""Fable FS-11: at the service stop the watchdog stops first.

systemd can stop hostapd and dnsmasq at the same time as Wi-Lab (and does, without
KillMode=mixed). The watchdog must not restore an access point that the shutdown
is about to remove, so it gets the stop before the discovery and the requests end.
"""

def test_the_watchdog_stops_before_discovery_and_the_networks(monkeypatch, context):
    seen: dict[str, bool] = {}
    stopping = context.manager.watchdog.stopping

    def discovery_stop() -> None:
        seen["discovery"] = stopping.is_set()

    def shutdown_all() -> None:
        seen["shutdown"] = stopping.is_set()

    monkeypatch.setattr(context.discovery, "stop", discovery_stop)
    monkeypatch.setattr(context.manager, "shutdown_all", shutdown_all)
    context.stop()
    assert seen == {"discovery": True, "shutdown": True}
