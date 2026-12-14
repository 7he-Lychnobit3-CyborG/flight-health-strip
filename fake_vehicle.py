"""Fake vehicle for testing without SITL. Type: batt 25 | sats 7 | gps off|on | link off|on | quit"""
import os; os.environ["MAVLINK20"] = "1"   # needed for the BATTERY_STATUS charge_state extension field
import sys, threading, time
from pymavlink import mavutil

port = int(sys.argv[1]) if len(sys.argv) > 1 else 14550
c = mavutil.mavlink_connection(f"udpout:127.0.0.1:{port}", source_system=1, source_component=1)
s = {"batt": 100, "sats": 10, "gps": True, "link": True}

def commands():
    for line in sys.stdin:
        p = line.split()
        if not p: continue
        if p[0] == "quit": import os; os._exit(0)
        if p[0] == "batt": s["batt"] = int(p[1])
        elif p[0] == "sats": s["sats"] = int(p[1])
        elif p[0] in ("gps", "link"): s[p[0]] = p[1] == "on"
threading.Thread(target=commands, daemon=True).start()

while True:
    if s["link"]:
        c.mav.heartbeat_send(mavutil.mavlink.MAV_TYPE_QUADROTOR, mavutil.mavlink.MAV_AUTOPILOT_ARDUPILOTMEGA, 0, 0, 4)
        if s["gps"]:
            c.mav.gps_raw_int_send(0, 3 if s["sats"] >= 5 else 1, 0, 0, 0, 0, 0, 0, 0, s["sats"])
        st = 1 if s["batt"] > 30 else 2 if s["batt"] > 15 else 3
        c.mav.battery_status_send(0, 0, 0, 32767, [4000] + [65535] * 9, -1, -1, -1, s["batt"], charge_state=st)
    time.sleep(1)
