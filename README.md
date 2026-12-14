# Flight Health Strip - Python prototype

> **Note from the author (please read first):** I am new to Qt/QML and did not have a Linux environment set up,
> so I could not complete building QGroundControl from source or run the feature inside QGC in time.
> This is the best I could deliver: a working Python prototype of the same design, tested with a fake vehicle
> that sends MAVLink over UDP. It has **not** been tested against ArduPilot/PX4 SITL, and it is **not** the
> QGC (Qt/QML + C++) implementation the task asked for.
> I used an AI assistant (Claude) to help write and debug this code. I can walk through the design and logic,
> and I am keen to learn QML and port this into QGC.

Prototype of the QGroundControl Flight Health Strip design: battery %, GPS satellites and link status,
colour-coded OK / Warning / Critical, with alert banners that never duplicate.
This is a stand-alone prototype of the same logic as the QGC (Qt/QML + C++) version, not a replacement for it.

## Files
- `health_core.py`: thresholds, alert latch and monitor (no GUI, no MAVLink).
- `health_strip.py`: Tkinter window; reads MAVLink on UDP 14550.
- `fake_vehicle.py`: fake vehicle for testing without SITL.
- `test_core.py`: logic test with a simulated clock.

## Run
    pip install pymavlink pillow
    python test_core.py
    python health_strip.py            # then, in another terminal:
    python fake_vehicle.py            # type: batt 25 | batt 10 | sats 7 | gps off | gps on | link off | link on
With ArduPilot SITL, run `sim_vehicle.py -v ArduCopter --console --map` and the strip receives its output on 14550.

## Rules
| Item | Warning | Critical |
|---|---|---|
| Battery | <= 30 % or charge state LOW | <= 15 % or charge state CRITICAL |
| GPS | < 8 satellites | < 5 satellites, no 3D fix, or no data for 5 s |
| Link | heartbeat older than 2.2 s | heartbeat older than 3.5 s |

Banners clear themselves 5 s after that item recovers. An alert fires only when an item gets worse than its last alerted level. It re-arms after 5 s of improvement.
Missing data does not count as recovery. After the link returns, stale-data timers restart (grace period).

AI assistance: Claude (an AI assistant) was used to help write and debug this code.
Designed and Developed by Subhamoy Paul ([7he-Lychnobit3-CyborG](https://github.com/7he-Lychnobit3-CyborG) ~ GitHub)
