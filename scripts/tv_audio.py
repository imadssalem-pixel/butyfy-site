"""Our own music bed and sound effects for Butyfy TV Shop (synthesised here, so no music licence is needed).

music(seconds, path): bright 112 bpm loop, I-V-vi-IV in C, soft pad + plucked arpeggio + light kick/hi-hat.
effects(seconds, cues, path): cues = [(time, "whoosh"|"tick"|"ding")].
"""
import wave

import numpy as np

SR = 44100


def _save(x, path):
    x = np.clip(x, -1, 1)
    st = (np.stack([x, x], axis=1) * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(st.tobytes())


def _env(n, a=0.01, r=0.3):
    t = np.arange(n) / SR
    return np.minimum(1, t / a) * np.exp(-t / r)


def music(seconds, path, bpm=112):
    n = int(seconds * SR)
    out = np.zeros(n)
    beat = 60 / bpm
    bar = 4 * beat
    chords = [[60, 64, 67], [55, 59, 62], [57, 60, 64], [53, 57, 60]]  # C G Am F
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)
    t_all = np.arange(n) / SR
    for b in range(int(seconds / bar) + 1):
        ch = chords[b % 4]
        s0, s1 = int(b * bar * SR), min(n, int((b + 1) * bar * SR))
        if s0 >= n:
            break
        tt = t_all[s0:s1] - b * bar
        pad = sum(np.sin(2 * np.pi * hz(m) * tt) + 0.3 * np.sin(4 * np.pi * hz(m) * tt) for m in ch) / 6
        out[s0:s1] += 0.16 * pad * np.minimum(1, tt / 0.3) * np.minimum(1, (bar - tt) / 0.2)
        out[s0:s1] += 0.12 * np.sin(2 * np.pi * hz(ch[0] - 24) * tt) * (0.6 + 0.4 * np.cos(2 * np.pi * tt / beat))  # bass
        for k in range(8):  # arpeggio, 8th notes
            m = ch[k % 3] + (12 if k >= 4 else 0)
            a = s0 + int(k * beat / 2 * SR)
            ln = min(int(0.35 * SR), n - a)
            if ln <= 0:
                continue
            tk = np.arange(ln) / SR
            out[a:a + ln] += 0.09 * np.sin(2 * np.pi * hz(m + 12) * tk) * _env(ln, 0.005, 0.12)
    rng = np.random.default_rng(1)
    for q in range(int(seconds / (beat / 2))):  # kick on beats, hat on 8ths
        a = int(q * beat / 2 * SR)
        if a >= n:
            break
        ln = min(int(0.2 * SR), n - a)
        tk = np.arange(ln) / SR
        if q % 2 == 0:
            out[a:a + ln] += 0.28 * np.sin(2 * np.pi * (50 + 90 * np.exp(-tk * 30)) * tk) * _env(ln, 0.002, 0.08)
        hl = min(int(0.04 * SR), n - a)
        out[a:a + hl] += 0.04 * rng.standard_normal(hl) * _env(hl, 0.001, 0.012)
    fade = np.minimum(1, np.minimum(t_all / 0.5, (seconds - t_all) / 1.0))
    _save(out * fade, path)


def effects(seconds, cues, path):
    n = int(seconds * SR)
    out = np.zeros(n)
    rng = np.random.default_rng(2)
    for at, kind in cues:
        a = int(at * SR)
        if a >= n:
            continue
        if kind == "whoosh":
            ln = min(int(0.6 * SR), n - a)
            noise = rng.standard_normal(ln)
            sm = np.convolve(noise, np.ones(30) / 30, mode="same")  # soft, airy
            tk = np.arange(ln) / SR
            out[a:a + ln] += 0.5 * sm * np.sin(np.pi * tk / 0.6) ** 2
        elif kind == "tick":
            ln = min(int(0.15 * SR), n - a)
            tk = np.arange(ln) / SR
            out[a:a + ln] += 0.12 * np.sin(2 * np.pi * 1800 * tk) * _env(ln, 0.001, 0.03)
        elif kind == "ding":
            ln = min(int(1.2 * SR), n - a)
            tk = np.arange(ln) / SR
            out[a:a + ln] += 0.25 * (np.sin(2 * np.pi * 1318.5 * tk) + 0.5 * np.sin(2 * np.pi * 1975.5 * tk)) * _env(ln, 0.002, 0.35)
    _save(out, path)
