"""Makes the channel's own sounds and the music beds under the show, from nothing but arithmetic. The opening theme is the one thing that isn't made here.
   python tools/sound.py            needs numpy, scipy and ffmpeg"""
import os, subprocess, sys, tempfile, wave
import numpy as np
from scipy.signal import butter, lfilter, fftconvolve
SR = 44100; OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'studio', 'assets', 'sfx'); R = np.random.default_rng(1974); T = lambda d: np.arange(int(d * SR)) / SR; N = lambda d: R.standard_normal(int(d * SR))
def flt(x, f, k='low', o=2): b, a = butter(o, np.array(f) / (SR / 2), k); return lfilter(b, a, x)
def add(b, at, s, g=1.):
    i = int(at * SR); n = min(len(s), len(b) - i)
    if n > 0: b[i:i + n] += s[:n] * g
def fade(x, a=.004, r=.03): n, m = int(a * SR), int(r * SR); x = x.copy(); x[:n] *= np.linspace(0, 1, n); x[-m:] *= np.linspace(1, 0, m); return x
IR = [flt(R.standard_normal(int(2.4 * SR)) * np.exp(-T(2.4) * 2.6), [180, 5200], 'band') for _ in 'LR']; IR = [i / np.sqrt(np.sum(i ** 2)) for i in IR]
def room(x, wet=.35): return np.stack([x * (1 - wet * .5) + wet * fftconvolve(x, i)[:len(x)] for i in IR], 1)
def save(n, x, peak=.8, q='112k'):
    x = x if x.ndim == 2 else np.stack([x, x], 1); x = x / np.abs(x).max() * peak
    with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as t: p = t.name
    with wave.open(p, 'wb') as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((x * 32767).astype('<i2').tobytes())
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', p, '-b:a', q, os.path.join(OUT, n + '.mp3')], check=True); os.remove(p)
hz = lambda m: 440 * 2 ** ((m - 69) / 12)
def brass(f, d, v=1.):
    """A short brass stab: a bright wave that opens and closes."""
    t = T(d); vib = 1 + .0015 * np.sin(2 * np.pi * 5.2 * t); e = np.minimum(1, t / .025) * np.exp(-t * 1.6); return sum(np.sin(2 * np.pi * f * k * t * vib + k) / k * np.exp(-k * (.12 + .5 * np.exp(-t * 22) + t * .25)) for k in range(1, 12)) * e * v
def kick(d=.4): t = T(d); return np.sin(2 * np.pi * (46 * t + 9 * (1 - np.exp(-t * 34)))) * np.exp(-t * 9) + flt(N(d), 3000) * np.exp(-t * 200) * .5
def snare(d=.3): t = T(d); return np.sin(2 * np.pi * 190 * t) * np.exp(-t * 26) * .6 + flt(N(d), [900, 9000], 'band') * np.exp(-t * 17)
def hat(d=.06): return flt(N(d), 7000, 'high') * np.exp(-T(d) * 80)
def sweep(d, lo, hi, p=1.):
    t = T(d); w = np.zeros(len(t)); n = N(d)
    for a in range(0, len(t), 1024): k = a / len(t); q = np.sin(np.pi * k) ** p; seg = flt(n[max(0, a - 2048):a + 1024], [lo * (1 + 6 * q), hi * (1 + 5 * q)], 'band')[-min(1024, len(t) - a):]; w[a:a + len(seg)] = seg
    return w * np.sin(np.pi * t / d) ** 2
def crowd(d, swell):
    """Thousands of people, none of them real."""
    t = T(d); b = sum(flt(N(d), [c * .8, c * 1.25], 'band') * g * (.75 + .25 * np.sin(2 * np.pi * r * t + c)) for c, g, r in ((260, 1., .9), (520, 1.2, 1.3), (900, 1., .7), (1500, .5, 1.7), (2600, .22, 2.3))); return b * swell(t)
def loop(M, n): M[:len(M) - n] += M[n:]; return M[:n]
def main():
    os.makedirs(OUT, exist_ok=True)
    w = np.zeros(int(1.5 * SR)); add(w, 0, kick(), 1.1); add(w, 0, snare(), .5)
    for m in (50, 57, 62, 66, 69): add(w, .0, fade(brass(hz(m), .28), .003, .08), .30)
    for m in (50, 57, 62, 66, 74): add(w, .18, fade(brass(hz(m), 1.1), .003, .3), .32)
    add(w, .18, kick(), 1.); save('sting', room(w, .3), .75)
    save('whoosh', room(sweep(.8, 180, 900), .25), .6); t = T(.12); save('tick', room(fade(np.sin(2 * np.pi * 1900 * t) * np.exp(-t * 60) + .5 * np.sin(2 * np.pi * 2850 * t) * np.exp(-t * 80), .001, .03), .2), .5)
    t = T(.9); p = 2 * np.pi * np.cumsum(2850 + 130 * np.sin(2 * np.pi * 38 * t)) / SR; save('whistle', room(fade((np.sin(p) + .25 * np.sin(2 * p) + .25 * flt(N(.9), [2300, 3600], 'band')) * (np.exp(-np.abs(t - .42) ** 4 * 30)), .01, .12), .3), .45)
    save('crowd', room(fade(crowd(5, lambda t: .35 + .65 * np.exp(-((t - 1.6) / 1.1) ** 2)), .5, 1.4), .3), .6); save('goal', room(fade(crowd(4.2, lambda t: np.minimum(1, .12 + t / .22) * np.exp(-t * .55)), .02, 1.2), .35), .85)
    save('groan', room(fade(crowd(2.4, lambda t: np.sin(np.pi * np.clip(t / 2.4, 0, 1)) ** .8) * .7 + sum(np.sin(2 * np.pi * np.cumsum((f * (1.12 - .22 * T(2.4) / 2.4))) / SR + i) for i, f in enumerate((130, 147, 165, 196))) * .02 * np.sin(np.pi * T(2.4) / 2.4), .2, .6), .35), .6)
    b = np.zeros(int(2.4 * SR))
    for at in (0, .42, .84): t = T(1.5); add(b, at, sum(np.sin(2 * np.pi * 620 * r * t) * g * np.exp(-t * k) for r, g, k in ((1, 1, 3), (2.4, .7, 5), (3.9, .5, 8), (5.6, .3, 12))), .8)
    save('bell', room(fade(b, .001, .4), .3), .6); t = T(1.1); save('buzzer', room(fade(flt(np.sign(np.sin(2 * np.pi * 185 * t)) + np.sign(np.sin(2 * np.pi * 233 * t)), 2600), .005, .06), .25), .5)
    c = np.zeros(int(.5 * SR))
    for at, g in ((.02, 1.), (.055, .6), (.10, .25)): t = T(.12); add(c, at, (flt(N(.12), [700, 5200], 'band') * np.exp(-t * 130) * 3 + np.sin(2 * np.pi * 240 * t) * np.exp(-t * 70) * .5), g)
    save('click', room(c, .14), .85); a = np.zeros(int(1.4 * SR))
    for i, m in enumerate((81, 86, 81, 86)): t = T(.16); add(a, i * .13, fade(np.sin(2 * np.pi * hz(m) * t) + .3 * np.sin(4 * np.pi * hz(m) * t), .004, .03), .6)
    add(a, .55, fade(brass(hz(62), .7), .004, .2), .6); add(a, .55, kick(), .9); save('alert', room(a, .25), .65)
    k = np.zeros(int(3.2 * SR)); add(k, 0, fade(flt(N(2.6), [300, 2600], 'band') * (.4 + .6 * np.abs(np.sin(2 * np.pi * 3.1 * T(2.6)))), .3, .5), .5)
    for at in (2.2, 2.45, 2.6): add(k, at, flt(N(.2), [120, 900], 'band') * np.exp(-T(.2) * 26), 2.)
    save('coffee', room(k, .15), .5); d = 20; b = np.stack([flt(N(d), 170) * .5 + flt(N(d), [200, 1200], 'band') * .035 for _ in 'LR'], 1); x = int(1.5 * SR); r = np.linspace(0, 1, x)[:, None]; b[:x] = b[:x] * r + b[-x:] * (1 - r); save('room', b[:-x], .5, '96k')
    # the bed: a brisk sports-desk groove. Muted plucks, round bass, light kit. It stays out of his way
    bpm = 108; q = 60 / bpm; bars = 8; L = bars * 4 * q; M = np.zeros((int((L + 2) * SR), 2)); CH = [(38, [62, 65, 69, 72]), (38, [62, 65, 69, 74]), (34, [58, 62, 65, 69]), (36, [60, 64, 67, 72]), (38, [62, 65, 69, 72]), (41, [60, 65, 69, 72]), (31, [58, 62, 67, 70]), (33, [57, 61, 64, 69])]
    def lay(at, s, g, pan=0.): i = int(at * SR); n = min(len(s), len(M) - i); M[i:i + n, 0] += s[:n] * g * (1 - pan) / 1.4; M[i:i + n, 1] += s[:n] * g * (1 + pan) / 1.4
    def pluck(f): t = T(.5); return fade(sum(np.sin(2 * np.pi * f * k * t) / k * np.exp(-t * (7 + 5 * k)) for k in range(1, 7)), .002, .05)
    for b_, (root, ns) in enumerate(CH):
        o = b_ * 4 * q
        for i, (at, n) in enumerate(((0, 0), (.75, 2), (1.5, 3), (2, 1), (2.75, 2), (3.5, 3))): lay(o + at * q, pluck(hz(ns[n] + (12 if i % 3 == 2 else 0))), .15, (-.45, .45)[i % 2])
        for at, m, dd in ((0, root, .9), (1.5, root, .4), (2, root + 12, .35), (2.5, root, .8), (3.5, root + 7, .4)): t = T(dd * q); lay(o + at * q, fade(np.sin(2 * np.pi * hz(m) * t) + .35 * np.sin(4 * np.pi * hz(m) * t), .006, .05) * np.exp(-t * 1.2), .33)
        for e in (0, 2.5): lay(o + e * q, kick(), .30)
        for e in (1, 3): lay(o + e * q, snare(.2), .10, .1)
        for e in range(16): lay(o + e * q / 4, hat(), .030 if e % 4 else .05, -.25)
        if b_ % 4 == 3:
            for n in ns[:3]: lay(o + 3 * q, fade(brass(hz(n), .5), .01, .15), .05, .2)
    wet = np.stack([fftconvolve(M.mean(1), i)[:len(M)] for i in IR], 1); save('bed', loop(M + wet * .18, int(L * SR)), .6, '128k')
    # urgent: for breaking news
    L = 8 * q * 2; M = np.zeros((int((L + 2) * SR), 2))
    for e in range(int(L / (q / 2))): t = T(.22); f = hz(50 if e % 8 < 6 else 53); lay(e * q / 2, fade(np.sin(2 * np.pi * f * t) + .5 * np.sin(4 * np.pi * f * t) + .25 * np.sin(6 * np.pi * f * t), .004, .05) * np.exp(-t * 7), .4 if e % 4 == 0 else .25, .2 * (-1) ** e)
    for e in range(int(L / q)): lay(e * q, kick(), .25); lay(e * q + q / 2, hat(), .05)
    save('pulse', loop(M, int(L * SR)), .6, '112k')
    # soft: for the old stories
    d = 32; t = T(d); P = np.zeros((len(t), 2))
    for i, ns in enumerate(((50, 57, 62, 66), (47, 54, 62, 66), (43, 55, 59, 62), (45, 52, 57, 64))):
        s0 = i * 8
        for c_ in (0, 1):
            e = np.clip(np.minimum((t - s0 + 2) / 3, (s0 + 10 - t) / 3), 0, 1); e = np.maximum(e, np.clip(np.minimum((t - s0 - d + 2) / 3, 1), 0, 1)) if i == 0 else e
            for n in ns: f = round(hz(n) * d + c_) / d; P[:, c_] += e * (np.sin(2 * np.pi * f * t + n) + .25 * np.sin(4 * np.pi * f * t)) * (110 / f) ** .4
    save('soft', P, .5, '112k'); print(sorted(os.listdir(OUT)))
if __name__ == '__main__': main()
