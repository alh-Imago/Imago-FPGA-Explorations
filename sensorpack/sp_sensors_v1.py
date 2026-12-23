# sp_sensors_v1.py (sensorpack): sensor models. A sensor makes COUNTS (integers, the sensor's own unit scale) for its channel ids, with a physical model underneath.
# Faults (list of dicts, times in ms): {'type':'dropout'|'stuck'|'offset'|'noise', 't0':..,'t1':..,'amount':..}: dropout = sends nothing, stuck = repeats the last value, offset = adds amount (physical units), noise = extra sigma.
# Honest scope: simple first-order models made here, not fitted to any real device.
import math, random
class Sensor:
    unit = ''; scales = (1,)
    def __init__(self, name, ids, proto, period_ms, seed=1, phase_ms=0, ber=0.0, faults=()):
        self.name, self.ids, self.proto, self.period, self.phase, self.ber = name, tuple(ids), proto, period_ms, phase_ms, ber
        assert len(self.ids) == len(self.scales); self.faults = list(faults); self.rnd = random.Random(seed); self.t_last = None; self.last = None; self.cmd = None
    def times(self, duration_ms): return range(self.phase, duration_ms, self.period)
    def _active(self, t, kind): return [f for f in self.faults if f['type'] == kind and f['t0'] <= t < f['t1']]
    def command(self, v): self.cmd = v
    def physical(self, t, dt, env): raise NotImplementedError
    def sample(self, t, env):
        dt = 0.0 if self.t_last is None else (t - self.t_last) / 1000.0; self.t_last = t
        if self._active(t, 'dropout'): self.physical(t, dt, env); return None
        ph = self.physical(t, dt, env)
        for f in self._active(t, 'offset'): ph = [p + f['amount'] for p in ph]
        sig = sum(f['amount'] for f in self._active(t, 'noise'))
        if sig: ph = [p + self.rnd.gauss(0, sig) for p in ph]
        counts = [int(round(p * sc)) for p, sc in zip(ph, self.scales)]
        if self._active(t, 'stuck') and self.last is not None: counts = list(self.last)
        self.last = counts; return counts
class Motor(Sensor):
    """motor speed: rpm follows the commanded speed with a time constant (tau_s), speed ripple noise, 0.1 rpm per count. command(rpm) sets the target."""
    unit = 'rpm'; scales = (10,)
    def __init__(self, *a, tau_s=2.0, target=1500.0, noise=3.0, **k): super().__init__(*a, **k); self.tau, self.target, self.noise, self.rpm = tau_s, target, noise, 0.0; self.cmd = None
    def physical(self, t, dt, env):
        tgt = self.target if self.cmd is None else self.cmd
        self.rpm += (tgt - self.rpm) * (1 - math.exp(-dt / self.tau)) if dt else 0.0; env['rpm'] = self.rpm
        return [self.rpm + self.rnd.gauss(0, self.noise)]
class Temperature(Sensor):
    """temperature: tends towards ambient (slow daily-style swing) plus heating proportional to motor speed (reads env['rpm']); 0.01 degC per count."""
    unit = 'degC'; scales = (100,)
    def __init__(self, *a, tau_s=60.0, ambient=20.0, swing=3.0, swing_period_s=600.0, heat_per_krpm=15.0, noise=0.05, **k):
        super().__init__(*a, **k); self.tau, self.amb, self.sw, self.swp, self.heat, self.noise, self.T = tau_s, ambient, swing, swing_period_s, heat_per_krpm, noise, ambient
    def physical(self, t, dt, env):
        tgt = self.amb + self.sw * math.sin(2 * math.pi * t / 1000.0 / self.swp) + self.heat * env.get('rpm', 0.0) / 1000.0
        self.T += (tgt - self.T) * (1 - math.exp(-dt / self.tau)) if dt else 0.0; env['temp'] = self.T
        return [self.T + self.rnd.gauss(0, self.noise)]
class Pressure(Sensor):
    """pressure: base plus a slow wave and a small push from motor speed; 0.1 kPa per count."""
    unit = 'kPa'; scales = (10,)
    def __init__(self, *a, base=101.3, wave=2.0, wave_period_s=45.0, per_krpm=1.5, noise=0.05, **k): super().__init__(*a, **k); self.base, self.wave, self.wp, self.pk, self.noise = base, wave, wave_period_s, per_krpm, noise
    def physical(self, t, dt, env): return [self.base + self.wave * math.sin(2 * math.pi * t / 1000.0 / self.wp) + self.pk * env.get('rpm', 0.0) / 1000.0 + self.rnd.gauss(0, self.noise)]
class Switch(Sensor):
    """digital input (a guard door, say): toggles with probability p_toggle at each sample; 1 count = state."""
    unit = 'state'; scales = (1,)
    def __init__(self, *a, p_toggle=0.02, **k): super().__init__(*a, **k); self.p, self.s = p_toggle, 0
    def physical(self, t, dt, env):
        if self.rnd.random() < self.p: self.s ^= 1
        return [float(self.s)]
class GPS(Sensor):
    """position, two channels (latitude, longitude), 1e-5 degree per count: a smooth wandering track (speed in m/s, heading wanders); start lat/lon in degrees."""
    unit = 'deg'; scales = (100000, 100000)
    def __init__(self, *a, lat=52.9500, lon=-1.1500, speed=6.0, turn=0.04, noise_m=2.0, **k):
        super().__init__(*a, **k); self.lat, self.lon, self.v, self.turn, self.nm, self.h = lat, lon, speed, turn, noise_m, self.rnd.uniform(0, 6.28)
    def physical(self, t, dt, env):
        self.h += self.rnd.gauss(0, self.turn) * math.sqrt(dt) if dt else 0.0
        self.lat += self.v * dt * math.cos(self.h) / 111320.0; self.lon += self.v * dt * math.sin(self.h) / (111320.0 * math.cos(math.radians(self.lat)))
        return [self.lat + self.rnd.gauss(0, self.nm) / 111320.0, self.lon + self.rnd.gauss(0, self.nm) / (111320.0 * math.cos(math.radians(self.lat)))]
class Replay(Sensor):
    """plays back recorded rows [(t_ms, [counts...])] (a recording of a run, or real data converted to counts); times come from the rows; faults still apply to the counts."""
    def __init__(self, name, ids, proto, rows, scales=None, **k):
        self.scales = tuple(scales) if scales else (1,) * len(ids); super().__init__(name, ids, proto, 1, **k); self.rows = list(rows); self.i = 0
    def times(self, duration_ms): return [t for t, _ in self.rows if t < duration_ms]
    def physical(self, t, dt, env):
        row = self.rows[self.i][1]; self.i += 1; return [c / sc for c, sc in zip(row, self.scales)]
KINDS = {c.__name__.lower(): c for c in (Motor, Temperature, Pressure, Switch, GPS)}
