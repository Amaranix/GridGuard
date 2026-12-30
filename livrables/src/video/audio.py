"""Bande son de la vidéo : musique instrumentale et bruitages, entièrement synthétisés (aucun droit d'auteur).

music(sections, length) : nappe + arpèges + basse + batterie légère, intensité réglée par section.
SFX : click, key, whoosh, pop, chime, ping, impact, riser.
mix(length, music, events) : place les bruitages aux instants donnés et masterise.
"""
import numpy as np
from scipy.signal import butter, oaconvolve, sosfilt

SR = 44100
BPM = 96
BEAT = 60 / BPM
BAR = 4 * BEAT
RNG = np.random.default_rng(7)


def mtof(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def t_(d):
    return np.arange(int(d * SR)) / SR


def hp(x, f, o=2):
    return sosfilt(butter(o, f, "highpass", fs=SR, output="sos"), x, axis=0)


def lp(x, f, o=2):
    return sosfilt(butter(o, f, "lowpass", fs=SR, output="sos"), x, axis=0)


def bp(x, lo, hi, o=2):
    return sosfilt(butter(o, [lo, hi], "bandpass", fs=SR, output="sos"), x, axis=0)


def add(buf, sig, at, gain=1.0, pan=0.0):
    """Ajoute un signal mono (ou stéréo) dans buf (stéréo) à l'instant at (s)."""
    i = int(at * SR)
    if i >= len(buf) or i + len(sig) <= 0:
        return
    if sig.ndim == 1:
        l, r = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
        sig = np.stack([sig * l * 1.414, sig * r * 1.414], axis=1)
    j0 = max(0, -i)
    n = min(len(sig) - j0, len(buf) - max(i, 0))
    buf[max(i, 0):max(i, 0) + n] += sig[j0:j0 + n] * gain


# ---------------------------------------------------------------- instruments
CHORDS = [  # vi - IV - I - V en fa majeur : Dm7, Bbmaj7, Fmaj7, Cadd9
    {"pad": [50, 57, 60, 65], "bass": 38, "arp": [69, 72, 74, 77]},
    {"pad": [46, 53, 57, 62], "bass": 34, "arp": [70, 74, 77, 81]},
    {"pad": [53, 60, 64, 69], "bass": 41, "arp": [69, 72, 76, 77]},
    {"pad": [48, 55, 62, 64], "bass": 36, "arp": [67, 72, 74, 76]},
]


def pad_note(f, d):
    t = t_(d)
    env = np.minimum(1, t / 0.9) * np.minimum(1, np.maximum(0, (d - t) / 1.1))
    s = np.zeros_like(t)
    for det in (-0.0018, 0.0, 0.0021):
        ph = RNG.uniform(0, 2 * np.pi)
        for k, a in enumerate((1, 0.42, 0.2, 0.09, 0.04), start=1):
            s += a * np.sin(2 * np.pi * f * (1 + det) * k * t + ph * k)
    trem = 1 + 0.06 * np.sin(2 * np.pi * 0.21 * t + RNG.uniform(0, 6))
    return s * env * trem / 5


def pluck(f, bright=1.0):
    d = 0.9
    t = t_(d)
    s = np.sin(2 * np.pi * f * t) * np.exp(-t / 0.32)
    s += 0.38 * bright * np.sin(4 * np.pi * f * t) * np.exp(-t / 0.14)
    s += 0.14 * bright * np.sin(6 * np.pi * f * t) * np.exp(-t / 0.08)
    return s * np.minimum(1, t / 0.004)


def bass_note(f, d):
    t = t_(d + 0.08)
    env = np.minimum(1, t / 0.008) * (0.75 + 0.25 * np.exp(-t / 0.15)) * np.clip((d + 0.08 - t) / 0.08, 0, 1)
    s = np.sin(2 * np.pi * f * t) + 0.22 * np.sin(4 * np.pi * f * t) + 0.08 * np.sin(6 * np.pi * f * t)
    return np.tanh(1.4 * s * env) * 0.8


def kick():
    t = t_(0.45)
    f = 46 + 95 * np.exp(-t / 0.035)
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.26)
    s += lp(RNG.standard_normal(len(t)), 3000) * np.exp(-t / 0.004) * 0.25
    return s


def clap():
    t = t_(0.35)
    n = bp(RNG.standard_normal(len(t)), 900, 5200)
    env = np.exp(-t / 0.11)
    for k in (0.0, 0.011, 0.022):
        env += 0.6 * np.exp(-np.maximum(0, t - k) / 0.006) * (t >= k)
    return n * env * 0.35


def hat(open_=False):
    t = t_(0.25 if open_ else 0.07)
    return hp(RNG.standard_normal(len(t)), 7500, 4) * np.exp(-t / (0.09 if open_ else 0.022)) * 0.5


def reverb_ir(decay=2.4):
    t = t_(decay)
    ir = RNG.standard_normal((len(t), 2)) * np.exp(-t / (decay / 5.5))[:, None]
    ir = lp(ir, 6500)
    ir[: int(0.018 * SR)] = 0
    return ir / np.sqrt((ir ** 2).sum(axis=0))


def smooth_gain(length, points):
    """points : [(t, valeur)] ; interpolation linéaire, constante hors bornes."""
    t = np.arange(length) / SR
    ts, vs = zip(*points)
    return np.interp(t, ts, vs)


def music(sections, length):
    """sections : [(début_s, intensité)] avec intensité 0 (nappe), 1 (+ basse, charleston), 2 (complet), -1 (fin)."""
    n = int(length * SR)
    pad = np.zeros((n, 2))
    arp = np.zeros((n, 2))
    bas = np.zeros((n, 2))
    drm = np.zeros((n, 2))
    send = np.zeros((n, 2))
    kicks = []

    def level(t):
        lv = sections[0][1]
        for s, v in sections:
            if t >= s:
                lv = v
        return lv

    nbars = int(length / BAR) + 1
    for b in range(nbars):
        t0 = b * BAR
        if t0 >= length:
            break
        ch = CHORDS[b % 4]
        lv = level(t0)
        ending = lv == -1
        # nappe : accord tenu, recouvrement d'une mesure à l'autre
        for m in ch["pad"]:
            add(pad, pad_note(mtof(m), BAR + 1.2), t0, 0.18, pan=RNG.uniform(-0.4, 0.4))
        # arpèges en croches, motif montant-descendant
        if not ending or b * BAR < length - 6:
            bright = 0.55 if lv <= 0 else 1.0
            pattern = [0, 1, 2, 3, 2, 1, 2, 3] if b % 2 == 0 else [0, 2, 1, 3, 2, 3, 1, 2]
            for i, k in enumerate(pattern):
                vel = (0.9 if i % 2 == 0 else 0.7) * RNG.uniform(0.85, 1.05)
                add(arp, pluck(mtof(ch["arp"][k]), bright), t0 + i * BEAT / 2, 0.11 * vel, pan=(-0.35 if i % 2 else 0.35))
        if lv >= 1 and not ending:
            for beat, d in ((0, 0.9), (1.5, 0.4), (2, 0.9), (3.5, 0.4)):
                add(bas, bass_note(mtof(ch["bass"]), d * BEAT), t0 + beat * BEAT, 0.30)
            for i in range(8):
                add(drm, hat(open_=(i == 7 and b % 4 == 3)), t0 + i * BEAT / 2, (0.09 if i % 2 else 0.05) * RNG.uniform(0.8, 1.1), pan=0.25)
        if lv >= 2 and not ending:
            for beat in (0, 2):
                add(drm, kick(), t0 + beat * BEAT, 0.42)
                kicks.append(t0 + beat * BEAT)
            if b % 4 == 3:
                add(drm, kick(), t0 + 3.5 * BEAT, 0.28)
                kicks.append(t0 + 3.5 * BEAT)
            for beat in (1, 3):
                c = clap()
                add(drm, lp(c, 6000), t0 + beat * BEAT, 0.34)
                add(send, c, t0 + beat * BEAT, 0.35)
            for i in range(16):
                if i % 4 == 2:
                    add(drm, hat(), t0 + i * BEAT / 4, 0.035, pan=-0.3)

    # retour de délai sur les arpèges (croche pointée, ping-pong)
    dly = int(0.75 * BEAT * SR)
    echo = np.zeros_like(arp)
    src = arp.copy()
    for k in range(1, 5):
        sh = np.zeros_like(arp)
        sh[dly * k:] = src[: n - dly * k] * (0.33 ** k)
        echo += sh[:, ::-1] if k % 2 else sh
    arp = arp + lp(echo, 4500) * 0.8
    send += pad * 0.6 + arp * 0.5

    # compression déclenchée par la grosse caisse (pompage léger)
    duck = np.ones(n)
    tt = np.arange(n) / SR
    for k in kicks:
        i = int(k * SR)
        j = min(n, i + int(0.35 * SR))
        duck[i:j] = np.minimum(duck[i:j], 1 - 0.32 * np.exp(-(tt[i:j] - k) / 0.13))
    duck = duck[:, None]

    wet = np.stack([oaconvolve(send[:, c], reverb_ir()[:, c])[:n] for c in range(2)], axis=1)
    mix = (pad * 1.0 + arp * 0.9 + bas) * duck + drm + wet * 0.30

    # automation : montée d'entrée, fondu de fin
    g = smooth_gain(n, [(0, 0.0), (2.5, 1.0), (length - 7, 1.0), (length - 0.3, 0.0)])
    mix = hp(mix, 30) * g[:, None]
    return mix / (np.abs(mix).max() + 1e-9) * 0.9


# ---------------------------------------------------------------- bruitages
def sfx_click():
    t = t_(0.05)
    s = hp(RNG.standard_normal(len(t)), 2500) * np.exp(-t / 0.0035) * 0.9
    s += np.sin(2 * np.pi * 3100 * t) * np.exp(-t / 0.004) * 0.5
    s += np.sin(2 * np.pi * 170 * t) * np.exp(-t / 0.012) * 0.6
    return s


def sfx_key():
    t = t_(0.03)
    f = RNG.uniform(2400, 3600)
    return (hp(RNG.standard_normal(len(t)), 3000) * np.exp(-t / 0.0025) * 0.6 + np.sin(2 * np.pi * f * t) * np.exp(-t / 0.003) * 0.3)


def sfx_whoosh(d=0.7, up=True, lo=350, hi=4200):
    n = int(d * SR)
    out = np.zeros(n)
    noise = RNG.standard_normal(n + 4096)
    win = 2048
    hop = 512
    w = np.hanning(win)
    for i in range(0, n - win, hop):
        k = i / max(1, n - win)
        k = k if up else 1 - k
        fc = lo * (hi / lo) ** k
        seg = bp(noise[i:i + win + 512], max(60, fc * 0.6), min(SR / 2 - 100, fc * 1.6))[512:]
        out[i:i + win] += seg * w
    tt = np.linspace(0, 1, n)
    env = np.sin(np.pi * np.clip(tt / 0.62, 0, 1) / 2) ** 2 * np.clip((1 - tt) / 0.38, 0, 1) ** 1.5
    s = out * env
    pan = np.linspace(-0.6, 0.6, n) if up else np.linspace(0.6, -0.6, n)
    st = np.stack([s * np.cos((pan + 1) * np.pi / 4), s * np.sin((pan + 1) * np.pi / 4)], axis=1) * 1.414
    return st / (np.abs(st).max() + 1e-9)


def sfx_pop():
    t = t_(0.12)
    f = 650 + 650 * np.exp(-t / 0.025)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.04) * np.minimum(1, t / 0.002)


def bell(f, d=1.2, tau=0.5):
    t = t_(d)
    return (np.sin(2 * np.pi * f * t) * np.exp(-t / tau) + 0.4 * np.sin(2 * np.pi * f * 2.76 * t) * np.exp(-t / (tau / 3))
            + 0.15 * np.sin(2 * np.pi * f * 5.4 * t) * np.exp(-t / (tau / 6))) * np.minimum(1, t / 0.002)


def sfx_chime():
    a, b = bell(1318.5, 1.3, 0.45), bell(1975.5, 1.3, 0.5)
    out = np.zeros(len(a) + int(0.09 * SR))
    out[: len(a)] += a
    out[int(0.09 * SR):] += b * 0.9
    return out


def sfx_ping():
    return bell(880, 1.4, 0.6) + 0.5 * bell(1320, 1.4, 0.4)


def sfx_impact():
    t = t_(1.6)
    s = np.sin(2 * np.pi * np.cumsum(42 + 40 * np.exp(-t / 0.08)) / SR) * np.exp(-t / 0.55)
    s += lp(RNG.standard_normal(len(t)), 1800) * np.exp(-t / 0.05) * 0.5
    ir = reverb_ir(2.0)[:, 0]
    return s + oaconvolve(s, ir)[: len(s)] * 0.25


def sfx_riser(d=2.0):
    n = int(d * SR)
    tt = np.linspace(0, 1, n)
    noise = RNG.standard_normal(n)
    s = np.zeros(n)
    win, hop = 4096, 1024
    w = np.hanning(win)
    for i in range(0, n - win, hop):
        fc = 300 * (6000 / 300) ** (i / n)
        s[i:i + win] += bp(noise[i:i + win], fc * 0.5, min(20000, fc * 1.5)) * w
    return s * tt ** 2.2


BANK = {}


def bank():
    if not BANK:
        BANK.update(click=sfx_click(), key=None, whoosh=sfx_whoosh(), whoosh_soft=sfx_whoosh(0.45, True, 500, 3000),
                    whoosh_down=sfx_whoosh(0.7, False), pop=sfx_pop(), chime=sfx_chime(), ping=sfx_ping(),
                    impact=sfx_impact(), riser=sfx_riser(2.0))
    return BANK


GAINS = {"click": 0.38, "key": 0.16, "whoosh": 0.26, "whoosh_soft": 0.12, "whoosh_down": 0.22, "pop": 0.16,
         "chime": 0.20, "ping": 0.16, "impact": 0.55, "riser": 0.18}


def mix(length, mus, events, music_gain=0.42):
    """events : [(t, nom)]. Renvoie un tableau stéréo float32 normalisé."""
    b = bank()
    n = int(length * SR)
    out = np.zeros((n, 2))
    out[: len(mus)] += mus[:n] * music_gain
    for t, name in events:
        sig = sfx_key() if name == "key" else b[name]
        add(out, sig, t, GAINS[name], pan=0.0)
    peak = np.abs(out).max()
    out = np.tanh(out / max(peak, 1e-9) * 1.15) * 0.89  # limiteur doux, crête ≈ -1 dB
    return out.astype(np.float32)


if __name__ == "__main__":  # auto-test : 40 s de musique et quelques bruitages
    import wave
    L = 40
    m = music([(0, 0), (10, 1), (20, 2), (34, -1)], L)
    ev = [(1.0, "impact"), (5, "click"), (6, "pop"), (7, "chime"), (8, "whoosh"), (9, "ping")] + [(12 + i * 0.12, "key") for i in range(6)]
    a = mix(L, m, ev)
    assert a.shape == (L * SR, 2) and np.abs(a).max() <= 0.9
    with wave.open("audio_test.wav", "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((a * 32767).astype(np.int16).tobytes())
    print("audio_test.wav ok")
