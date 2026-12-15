#!/usr/bin/env python3
"""fit_hand_helper.py -- refit the numbers of the learned hand helper (Separate Hands, choice 5; v22ze-369).

Development tool only.  Needs numpy and scikit-learn (the program itself needs neither).  Reads the HANNDS files
(github.com/cemfi/hannds, MIT licence: the files stay where they are; nothing from them is copied into this repository).

    python3 tools/fit_hand_helper.py --data ~/hannds-data/data-hannds [--trials 20]

For every piece it joins the Rechts/Links tracks, runs the program's own default Separate Hands (first separator, then Follow the
hands), turns each note into the 30 numbers of gui._hl_features, and fits a logistic regression to the person's hand.  It prints
the Monte Carlo check (fit on a random half of the pieces, score on the other half: the current default against the helper
before the per-chord limits) and then the four constants to paste into gui.py (_HL_MEAN, _HL_SCALE, _HL_W, _HL_B).
"""
import argparse, collections, contextlib, glob, io, os, random, sys


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--trials", type=int, default=20)
    ap.add_argument("--seed", type=int, default=5)
    a = ap.parse_args()
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    sys.path.insert(0, here)
    os.environ.setdefault("MIDI_STUDIO_NO_SOUND", "1")
    import mido
    import numpy as np
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        import gui
    X, Y, P = {}, {}, {}
    files = sorted(glob.glob(os.path.join(os.path.expanduser(a.data), "*.mid")))
    for f in files:
        mf = mido.MidiFile(f)
        notes = []
        for tr in mf.tracks:
            name = next((m.name for m in tr if m.type == "track_name"), "").lower()
            hand = 0 if name.startswith(("rechts", "right")) else 1 if name.startswith(("links", "left")) else None
            if hand is None:
                continue
            t, on = 0, {}
            for m in tr:
                t += m.time
                if m.type == "note_on" and m.velocity > 0:
                    on.setdefault((m.channel, m.note), []).append((t, m.velocity))
                elif m.type in ("note_off", "note_on"):
                    st = on.get((m.channel, m.note))
                    if st:
                        t0, v = st.pop(0)
                        notes.append((t0, m.note, max(1, t - t0), v, hand))
        if not notes:
            continue
        song = gui.Song()
        song.ticks_per_beat = mf.ticks_per_beat
        trk = gui.Track(name="Piano", channel=0, program=0)
        for (t0, p, d, v, _h) in sorted(notes):
            trk.notes.append(gui.MidiNote(tick=t0, pitch=p, duration=d, velocity=v))
        song.tracks = [trk]
        params = {"quantize_strength": 0, "detect_tempo": False, "detect_timesig": False, "preserve_hands": False,
                  "correct_pedal_durations": False, "max_span": 12, "max_notes_per_hand": 5, "auto_move": False}
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            res = song.rationalize_keep_audio(params=params)
            ri, li = gui._hand_tracks(res)
            if ri is not None and li is not None:
                gui._hand_follow_apply(res, ri, li)
        got = collections.defaultdict(list)
        for hi, rt in enumerate(res.tracks[:2]):
            for n in rt.notes:
                got[(n.tick, n.pitch)].append(hi)
        rows = []
        for (t0, p, d, v, h) in sorted(notes):
            g = got.get((t0, p), [])
            rows.append((t0, p, d, g.pop(0) if g else -1, h))
        feats, _f, _l = gui._hl_features([(r[0], r[1], r[2], r[3]) for r in rows], mf.ticks_per_beat)
        b = os.path.basename(f)
        X[b], Y[b], P[b] = np.array(feats), np.array([r[4] for r in rows]), np.array([r[3] for r in rows])
    names = sorted(X)
    print("%d pieces, %d notes" % (len(names), sum(len(Y[b]) for b in names)))
    rng = random.Random(a.seed)
    res = []
    for _ in range(a.trials):
        ids = list(range(len(names)))
        rng.shuffle(ids)
        h = len(ids) // 2
        Xa = np.vstack([X[names[i]] for i in ids[:h]])
        ya = np.concatenate([Y[names[i]] for i in ids[:h]])
        sc = StandardScaler().fit(Xa)
        m = LogisticRegression(max_iter=400).fit(sc.transform(Xa), ya)
        Xt = np.vstack([X[names[i]] for i in ids[h:]])
        yt = np.concatenate([Y[names[i]] for i in ids[h:]])
        pt = np.concatenate([P[names[i]] for i in ids[h:]])
        res.append((100 * (pt == yt).mean(), 100 * (m.predict(sc.transform(Xt)) == yt).mean()))
    r = np.array(res)
    g = r[:, 1] - r[:, 0]
    print("Monte Carlo, %d random halves: default %.2f%%  helper %.2f%%  gain %+.2f (sd %.2f, worst %+.2f)"
          % (a.trials, r[:, 0].mean(), r[:, 1].mean(), g.mean(), g.std(), g.min()))
    Xall = np.vstack([X[b] for b in names])
    yall = np.concatenate([Y[b] for b in names])
    sc = StandardScaler().fit(Xall)
    m = LogisticRegression(max_iter=1000).fit(sc.transform(Xall), yall)
    fmt = lambda v: "[" + ", ".join("%.6g" % x for x in v) + "]"
    print("_HL_MEAN = %s\n_HL_SCALE = %s\n_HL_W = %s\n_HL_B = %.6g" % (fmt(sc.mean_), fmt(sc.scale_), fmt(m.coef_[0]), m.intercept_[0]))


main()
