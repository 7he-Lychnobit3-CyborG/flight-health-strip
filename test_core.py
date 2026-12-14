import math
from types import SimpleNamespace as N
from health_core import *

def msg(t, **k): return N(get_type=lambda: t, **k)
hb = lambda: msg("HEARTBEAT", type=2, autopilot=3)
gps = lambda fix, sats: msg("GPS_RAW_INT", fix_type=fix, satellites_visible=sats)
bat = lambda pct, st: msg("BATTERY_STATUS", id=0, battery_remaining=pct, charge_state=st)

m, now, log = HealthMonitor(0), 0.0, []
def run(secs, h=True, g=(3, 10), b=(100, 1)):
    global now
    for _ in range(int(secs * 2)):
        now += 0.5
        if h:
            m.feed(hb(), now)
            if g: m.feed(gps(*g), now)
            m.feed(bat(*b), now)
        items, alerts = m.evaluate(now)
        log.extend(alerts)
    return items

run(3);                                  assert not log
i = run(3, b=(28, 2));                   assert i["battery"][0] == WARNING and len(log) == 1
run(5, b=(28, 2));                       assert len(log) == 1, "no duplicate"
run(3, b=(12, 3));                       assert len(log) == 2
run(6, b=(100, 1));                      assert len(log) == 2          # recovery is quiet
run(3, g=(3, 7));                        assert len(log) == 3
run(3, g=(1, 0));                        assert len(log) == 4
run(6, h=False);                         assert len(log) == 6 and log[-1][0] == "link"   # link: warning then critical
i = run(1.5, g=(3, 10));                 assert len(log) == 6, f"false alert on recovery: {log[6:]}"
assert i["gps"][0] == OK and i["link"][0] == OK
run(6, g=(3, 10))                         # GPS stays good long enough to re-arm
run(8, g=(1, 0));                        assert len(log) == 7 and log[-1][0] == "gps"
print("ALL PASSED"); [print(" ", a[2]) for a in log]
