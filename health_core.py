"""Flight health rules and alert logic. No GUI and no MAVLink here, so it is easy to test.
Mirrors HealthRules.h / FlightHealthMonitor.cc in the QGroundControl version."""
import math

UNKNOWN, OK, WARNING, CRITICAL = 0, 1, 2, 3
WORDS = ["NO DATA", "OK", "WARNING", "CRITICAL"]

BATT_WARN, BATT_CRIT = 30.0, 15.0
GPS_WARN_SATS, GPS_CRIT_SATS, GPS_FIX_3D = 8, 5, 3
GPS_STALE_S, HB_LATE_S, HB_LOST_S, RECOVERY_HOLD_S = 5.0, 2.2, 3.5, 5.0


def battery_level(pct, charge_state):
    by_pct = UNKNOWN
    if not math.isnan(pct):
        by_pct = CRITICAL if pct <= BATT_CRIT else WARNING if pct <= BATT_WARN else OK
    by_state = UNKNOWN
    if 3 <= charge_state <= 6:
        by_state = CRITICAL
    elif charge_state == 2:
        by_state = WARNING
    elif charge_state == 1:
        by_state = OK
    return max(by_pct, by_state)


def gps_level(fix_type, sats, age_s):
    if age_s > GPS_STALE_S or fix_type < GPS_FIX_3D or sats < GPS_CRIT_SATS:
        return CRITICAL
    return WARNING if sats < GPS_WARN_SATS else OK


def link_level(lost, hb_age_s):
    if lost:
        return CRITICAL
    return WARNING if hb_age_s > HB_LATE_S else OK


class AlertLatch:
    """True only when health gets worse than what was already alerted.
    Re-arms after the value stays better for RECOVERY_HOLD_S."""

    def __init__(self):
        self.alerted, self.peak, self.recovering, self.since = OK, OK, False, 0.0

    def update(self, level, now):
        if level == UNKNOWN:            # no data is not a recovery
            self.recovering = False
            return False
        if level > self.alerted:
            self.alerted, self.recovering = level, False
            return True
        if level == self.alerted:
            self.recovering = False
            return False
        if not self.recovering:
            self.recovering, self.since, self.peak = True, now, level
        self.peak = max(self.peak, level)
        if now - self.since >= RECOVERY_HOLD_S:
            self.alerted, self.recovering = self.peak, False
        return False


class HealthMonitor:
    KEYS = ("battery", "gps", "link")

    def __init__(self, now=0.0):
        self.reset(now)

    def reset(self, now):
        self.last_hb = self.last_gps = now
        self.pct, self.charge_state = math.nan, 0
        self.fix, self.sats, self.gps_seen = 0, 0, False
        self.was_lost = False
        self.latches = {k: AlertLatch() for k in self.KEYS}

    def feed(self, msg, now):
        t = msg.get_type()
        if t == "HEARTBEAT" and msg.type != 6 and msg.autopilot != 8:   # ignore GCS heartbeats
            self.last_hb = now
        elif t == "GPS_RAW_INT":
            self.last_gps, self.gps_seen = now, True
            self.fix = msg.fix_type
            self.sats = 0 if msg.satellites_visible == 255 else msg.satellites_visible
        elif t == "BATTERY_STATUS" and msg.id == 0:
            self.pct = math.nan if msg.battery_remaining < 0 else float(msg.battery_remaining)
            self.charge_state = msg.charge_state
        elif t == "SYS_STATUS" and math.isnan(self.pct) and msg.battery_remaining >= 0:
            self.pct = float(msg.battery_remaining)

    def evaluate(self, now):
        """Returns (items, alerts). items[key] = (level, text); alerts = [(key, level, message)]"""
        hb_age = now - self.last_hb
        lost = hb_age > HB_LOST_S
        if self.was_lost and not lost:          # grace period after the link comes back
            self.last_gps = now
        self.was_lost = lost

        items = {}
        lvl = link_level(lost, hb_age)
        items["link"] = (lvl, "Lost" if lvl == CRITICAL else "Delayed" if lvl == WARNING else "Connected")

        if lost:
            items["battery"] = (UNKNOWN, "--")
            items["gps"] = (UNKNOWN, "--")
        else:
            bl = battery_level(self.pct, self.charge_state)
            if not math.isnan(self.pct):
                btxt = f"{round(self.pct)}%"
            else:
                btxt = "--" if bl == UNKNOWN else "OK" if bl == OK else "Low"
            items["battery"] = (bl, btxt)

            if not self.gps_seen:
                items["gps"] = (UNKNOWN, "--")
            else:
                age = now - self.last_gps
                gl = gps_level(self.fix, self.sats, age)
                txt = "No data" if age > GPS_STALE_S else f"No fix ({self.sats} sats)" if self.fix < GPS_FIX_3D else f"{self.sats} sats"
                items["gps"] = (gl, txt)

        names = {"battery": "Battery", "gps": "GPS", "link": "Link"}
        alerts = []
        for k in self.KEYS:
            level, text = items[k]
            if self.latches[k].update(level, now):
                alerts.append((k, level, f"{names[k]} {WORDS[level]}: {text}"))
        return items, alerts
