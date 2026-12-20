# Maintaining MIDI Studio

For whoever opens this code next (including its author, a year from now). It says where things are, how the
pieces connect, and which rules must not be broken. It describes build 22ze-340 (0.4.3-dev, after release 0.4.2). Line numbers
drift with every patch, so find things by name: `grep -n "def _auto_correct_run" gui.py`.

If this file and the code disagree, the code is right; please fix this file.

## 1. The rules that matter most

These come from what the program promises its users. Break one and a user's music is damaged.

1. **Repair tools change the written score only.** The original sound is kept. Anything that changes how the
   piece *sounds* must be optional and off by default.
2. **Strikes per bar must not change** after any action the user did not choose. Remove Short Rests changes
   note lengths only.
3. **Undo restores.** Every tool that changes the song pushes an action on the undo stack (section 5).
4. **Be honest about what is untested.** The User Guide and the About text say plainly what has and has not
   been checked (Mac, MidiSoft Studio, hand and finger suggestions can be impossible).
5. **Fingering Numbers are on/off only** and start Off for every file that is loaded (`_load_file_inner`).
6. **Hand separation, Easy to Play and Fingering are suggestions.** They are worked out from the notes alone
   and can give hands or fingers that cannot be played. The text is in `_EXPERT_CHECK` and in the guide.

## 2. Repository map

| Path | What it is |
|---|---|
| `main.py` | Entry point. Shows "Starting..." window, then imports `gui` (slow: loads the sounds). |
| `gui.py` | **The program.** About 24,000 lines: data model, score drawing, playback transport, all dialogs. |
| `midi_io.py` | Chooses and starts the sound output (FluidSynth or a MIDI port); MIDI input dispatch. |
| `audio_backend.py` | The single place all output goes through (`send`, volume, shutdown). |
| `app_resources.py` | Finds files shipped inside the app: bundled FluidSynth library and soundfont. |
| `sys_platform.py` | Version numbers, settings file, update check, soundfont search. |
| `theory.py` | Constants: instrument names, note names, key signatures. |
| `tests/` | Unit tests (`python3 -m unittest discover -s tests`). |
| `docs/` | `USER_GUIDE.md`, the PDF built from it, `LINUX_FROM_SOURCE.md`, `dev/build_user_guide.py`, this file. |
| `packaging/{linux,windows,macos}` | Build scripts for the downloads. |
| `.github/workflows/` | `tests`, `lint`, `windows`, `linux`, `macos`, `release`. |

Per-user files the program writes: `~/.midistudio_settings.json` (settings), `~/.midi_studio_load_seconds`
(whether to show the Starting window), `~/.midistudio_logs/` (problem-report logs, can be switched off).

## 3. How the modules connect

```mermaid
flowchart TD
    main[main.py] --> gui[gui.py]
    gui --> theory[theory.py]
    gui --> sysp[sys_platform.py]
    gui --> midiio[midi_io.py]
    midiio --> backend[audio_backend.py]
    midiio --> appres[app_resources.py]
    backend --> fs[FluidSynth + soundfont]
    backend --> port[MIDI output port]
    tests[tests/] --> gui
```

Start-up, in order:

```mermaid
sequenceDiagram
    participant M as main.py
    participant G as gui.py
    participant IO as midi_io.py
    M->>M: small "Starting..." window (hidden if last start was under 3 s)
    M->>G: import gui
    G->>IO: import midi_io (starts the synthesizer, loads soundfont)
    M->>G: MidisoftStudio(root)
    G->>G: build menus, toolbar, score view, transport
    M->>G: SplashScreen, then after 6 s the daily update check
```

## 4. Where things are in gui.py

Order in the file (top to bottom). Use `grep -n "^class \|^def " gui.py` for the live list.

| Area | Names to look for |
|---|---|
| Window tidy and logging helpers | `_tidy_work_window*`, `_tlog*`, `_wrap_messagebox` |
| Custom menus | `TkPopupMenu`, `TkMenuBar` (menu items accept `tooltip=`) |
| LilyPond finding and names | `_find_lilypond`, `_ly_*` |
| MusicXML repair after python-ly | `_fix_musicxml_*`, `_add_musicxml_velocity` |
| Staff and key helpers | `pitch_to_staff`, `detect_key_signature`, `_find_split_pitch_for_track` |
| Suggestions (marks, soft notes) | `_suggest_marks`, `_soft_notes`, `_auto_dynamic_marks` |
| `remove_short_rests` | the Remove Short Rests engine; uses `_strike_slots` to guard strike counts |
| **Data model** | `MidiNote`, `MidiEvent`, `Track`, `Song` (see section 5) |
| `Transport` | the playback thread (section 6) |
| Views | `PianoRollView`, `MidiListView`, `TracksView`, `MixerView`, `QuantizeDlg` |
| `ScoreView` | the score canvas: `_draw_inner`, `_draw_system`, `_draw_chords`, `_draw_beams`, click handling |
| Fingering | `_fing_step_cost`, `_fing_sequence`, `_hand_tracks_for_fingers`, `_fingering_cached` |
| Undo actions | `RationalizationAction`, `NoteEditAction`, `ThinAction`, `TimeScaleAction`, `CalibrationAction`, `SongSwapAction` |
| `MidisoftStudio` | the application object: menus (`_build_menu`), load/save, every tool's dialog and `_..._run` |

Tools and where their code starts (all methods of `MidisoftStudio` unless noted):

| Menu item | Start here |
|---|---|
| Auto-Correct Score | `_auto_correct_score` then `_auto_correct_run` |
| Separate Hands / Fix Chords | `_ask_separate_hands_options` then `_separate_hands` |
| Remove Short Rests | `_remove_short_rests_dialog` then `_remove_short_rests_apply` (engine `remove_short_rests`) |
| Easy to Play | `_easy_play` |
| Fingering Numbers | `_fingering_dialog`, mode in `self._finger_mode` and `_FINGER_MODE_LY` |
| Suggest Marks / Soft Notes | `_suggest_marks_dialog`, `_soft_notes_dialog` |
| Compare with Original | `_show_compare` (uses `self._pristine_song`) |
| Listening speed | `_set_listening_speed` |
| Where do I find... | `_where_dialog` (list of label, keywords, guide anchor) |
| Open User Guide | `_open_user_guide(anchor)` |
| About | `_about` |

## 5. The data model and Undo

```mermaid
flowchart LR
    f[MIDI file] -->|Song.from_mid| s[self.song]
    s --> p[self._pristine_song<br/>copy of the file as loaded]
    s -->|tool runs| s2[changed song]
    s2 --> u[undo stack: an action object]
    u -->|Undo| s
```

- `Song` holds `tracks`; each `Track` holds `notes` (`MidiNote`: tick, pitch, duration, velocity).
- The **sound** is the notes' own ticks and velocities. The **written score** is what `to_ly()` and the
  `ScoreView` draw from. Repair tools are built to change the second without the first
  (`rationalize_keep_audio`).
- `self._pristine_song` is a deep copy made when a file is loaded. Compare with Original uses it.
- `self._undo_stack` / `self._redo_stack` hold action objects. `_undo` is one long chain of `isinstance`
  tests, one per action class. **Adding a tool that changes the song means adding an action class and a branch
  in both `_undo` and `_redo`** (a missing redo branch once made Redo do nothing, fixed in 266c).
- Auto-Correct runs several repairs under one undo step so one Undo puts everything back.
- Fingering and hand results are cached by `id(note)` in `_fingering_cached`; reset when the song changes.

## 6. Playing, drawing, exporting

**Playing.** `Transport` runs a thread (`_run_body`) that walks the song by time (tempo map included) and calls
`_send(msg)`, which goes to `midi_io` and then `audio_backend`. Listening speed changes the clock only, not
the song.

**Drawing the score.** `ScoreView._draw` redraws everything: staves per system, then chords, beams, rests,
ties, dynamics, pedal. Because it redraws all, a tool should change the song, then call
`app._refresh_views()`.

**Printing and exporting.**

```mermaid
flowchart LR
    song[Song] -->|to_ly| ly[LilyPond text]
    ly -->|lilypond| pdf[PDF / print]
    ly -->|python-ly + _fix_musicxml_*| xml[MusicXML]
    song -->|to_mid| mid[MIDI file]
```

MusicXML does not come from a writer of our own: it is python-ly fed our LilyPond text, then corrected by the
`_fix_musicxml_*` functions (ties, chords, octave shifts, velocity). If MuseScore shows wrong notes, look at
those first. The MusicXML export has been tested with MuseScore only.

## 7. Tests and CI

- `python3 -m unittest discover -s tests` expects `OK (skipped=4)` (some tests need a display or sound).
- `tests.yml` runs on Ubuntu (real check) plus macOS and Windows (advisory). `lint.yml` (black, isort, flake8,
  pylint) is **advisory**: its steps are `continue-on-error`, so a red lint step does not mean the build is bad.
- The tests import `gui` itself, so they test the classes the program really uses. Where `gui` cannot be
  imported (no display, no sound libraries) they skip instead of failing.

## 8. Releasing

1. Work on a patch, test twice on a fresh copy and run the unit tests (section 10).
2. Set `APP_RELEASE` in `sys_platform.py` to the release number (no "-dev"); commit and push; wait for Tests
   to be green.
3. Run `release_tag.sh vX.Y.Z` (kept outside this repo, in the maintainer's `GITHUB-CONTROLS` folder). It
   is a dry run until you add `--go`. It checks the build status, then pushes the tag.
4. The tag starts `release.yml`, which builds Windows, Linux and Mac and creates the release page.
   `publish` needs Windows and Linux to succeed; a failed Mac build does not hold the release back.
5. Check the page: every download, the PDF, the notes text.
6. After a release set `APP_RELEASE` back to `X.Y.Z-dev`.
   Before step 2, rebuild the PDF (`python3 docs/dev/build_user_guide.py`) so its subtitle and footer carry the release number.

Lessons from 0.4.0:

- A workflow called by `release.yml` that asks for `contents: write` needs the caller to allow it, even if
  that job is skipped on tags. Otherwise the whole release workflow is "invalid" and nothing starts.
- In the notes heredoc in `release.yml`, backticks run as shell commands. Do not use them there.
- Windows builds are not code-signed, so Windows shows "unknown publisher". Mac needs a one-time approval.

## 9. History: removed code

Until build 22ze-268 the repository also held `synth.py` and `export.py`, older copies of classes now living in
`gui.py` that the program never imported (so edits to them did nothing, and the tests were testing them rather
than the real `Song`). Build 22ze-269 removed them, with seven functions nothing called (`spacer_seq`,
`Transport._s2t`, `ScoreView._draw_note`, `ScoreView._apply_duration_to_selection`, `_thin_two_hand_tracks`,
`MidisoftStudio._song_settings`, `SongSettingsDlg`). If you find an old note that mentions them, it is out of
date. To see them: `git checkout v0.4.0 -- synth.py export.py`.

## 10. Patching, and the User Guide

The maintainer's patch routine (one small script per change):

- Put the script in `archive/patches/` and run it from the repo root: `python3 archive/patches/patch_NAME.py`.
  That folder is in `.gitignore`, so scripts are kept on the maintainer's disk and are not committed; the repo root
  and `patches/` hold none. It replaces exact text and checks each replacement is found
  exactly the stated number of times; otherwise it prints `REFUSED` and changes nothing.
- It is safe to run twice ("Already applied. Nothing changed."), keeps CRLF line ends, runs `py_compile` and
  bumps `APP_VERSION` and `APP_TIMESTAMP` in `sys_platform.py`.
- Test on a fresh copy twice, then run the unit tests. Commit named files only (`git add <files>`, never
  `git add .`).
- Send the guide PDF as `MIDI-Studio-User-Guide-vNNN.pdf` (the number is the build) and copy it over
  `docs/MIDI-Studio-User-Guide.pdf` when applying, so downloads never collide. `build_user_guide.py` stamps the
  subtitle and page footer from `sys_platform.py` (APP_RELEASE and the build number).

**User Guide.** Source is `docs/USER_GUIDE.md`; `docs/dev/build_user_guide.py` makes the PDF (needs pandoc and
Playwright). `_where_dialog` in `gui.py` and the guide's Index point at guide headings by anchor. **If you
rename a heading, update `_where_dialog` and the Index, or "Where do I find..." will open the wrong page.**
`tests/test_guide_anchors.py` checks this, and checks that the guide keeps its big sections. Build 329 once replaced
the whole guide with an old copy and nobody noticed for nine builds: before a patch writes `docs/USER_GUIDE.md`,
start from the guide in the repository (`git show HEAD:docs/USER_GUIDE.md`), never from a copy kept somewhere else,
and after it, compare line counts (`git diff --stat`). Rebuild the PDF with `docs/dev/build_user_guide.py`.

## 11. Adding a feature: checklist

1. Which menu? Add it in `_build_menu` (with a `tooltip=` if it is a suggestion).
2. Does it change the song? Add an action class and the `_undo` / `_redo` branches (section 5).
3. Does it change the sound? Then it must be optional and off by default (rule 1).
4. Does it change strikes per bar? It must not (rule 2); the existing tools show how `_strike_slots` is used.
5. Add a line to `_where_dialog`, a section and Index entry to the User Guide, rebuild the PDF.
6. Add a test, preferably one that imports `gui`.

## 12. Plan

### 0.4.1 (in progress)

Done: repository tidy (269-271); new fingering search from published cost rules plus textbook scale and chord shapes
(272, 273); release notes wording and User Guide fingering text (274); Afterword in the User Guide (275, 276);
copyright note in the User Guide (279); faster Score window for long pieces (280); two quick notes close together
(trills) drawn as separate notes in the Score and in print (281); an Intel Mac test build added to the Mac workflow
(282, not yet tested on a real Mac); Separate Hands sorts keyboard instruments only and asks which one when the
file has several (283); a Help button and the F1 key in 15 of the program's windows, opening the User Guide at the
right section, with a note saying where it opened, and lowering always-on-top windows so the browser can come in
front (284 to 287); scale fingering by the textbook rule, octave pairs get no finger numbers, Playing >
Octave Lines (two hands)… splits fast octave runs into the two hands as a suggestion (289 to 292); a one-track
file now says it is only drawn on two staves, with a red Caution button on the Score (293); the User Guide and its
PDF carry the build number (293); Octave Lines finds runs followed at once by a bass note, honours a Score selection
and offers runs of four or more pairs (292, 295, 299); Fix File > Quantize grid names fixed (they were off by a factor
of four) and notes snapped onto a barline keep their length (296); two quick notes in one sixteenth slot are drawn as two
(297); tablet notes (298); release preparation (300).

Decided: the hand-separation prototype (event search, physical limits and continuity only) scored 90.3 per cent
against 88.6 per cent for the current code on the development half of the PIG pieces. The gain is too small to risk
Auto-Correct, so the current hand separation stays the default in 0.4.1. A repeated-draw (bootstrap) test of the 75
development pieces put the prototype ahead by 1.8 points (sd 0.9) in nearly every draw. It will be built later as an
optional method (see below).
Tried and not shipped: tempo-aware fingering (distance over time as an extra cost). Five variants on the development
half scored 63.5 per cent at best against 63.4 per cent for the shipped scale rule, and the printed fingering looked
worse. Not built.
Ideas tried and dropped: reusing the earlier fingering for repeated figures (pianists vary about as often as the
program does); splitting repeated chords between the hands (changes the printed staves; not wanted).

To do:
- DONE 2026-12-06: the held-out even half of PIG was run once, on build 22ze-346, and reported to Dr. Nakamura (sent 2026-12-07).
  Even half (75 pieces, 154 files): fingering with PIG's own hands 66.0 per cent general match rate (67.7 pooled, 68.4 high);
  hands separated by the program first, then fingered, 53.2 per cent, with 92.6 per cent of notes in PIG's hand. Odd half on
  the same build: 63.8, 66.9 and 53.5 per cent, hand agreement 93.8. Never run the even half again, and never quote these
  figures for a later build. PIG is no longer used for tuning or as a scoreboard (decided 2026-12-07). Reported as variants:
  tempo-aware (5), reuse of fingering for repeated figures, repeated-chord test (own ideas, none adopted); adopted: 342, 343,
  and numbering octave pairs 1 and 5 (346); one hand-separation prototype (90.3 against 88.6 per cent, not adopted); HANNDS 12.
  Changes since the development half was last used (before the run): the key-aware
  scale fix (342, from textbook charts, written without looking at any PIG result); the thumb on two neighbouring keys of
  one colour in wide and six-note chords (343, from the timbreandorchestration.org Keyboard introduction and Spanswick,
  Piano Professional 49, written without looking at any PIG result; its weight thumb_two=3.0 is a judgement, not fitted).
- Fingering: the twelve major scales are fingered as the textbooks teach, two octaves, both hands, both directions
  (v22ze-342, `_SCALE_THUMBS` in `_fp_search`: a run that is a whole major scale starting or ending on its tonic; the
  finger on the very top or bottom note varies between books and is left to the general rules). Not covered: minor
  scales, and runs that start and end off the tonic; they follow the general rules and nobody has checked them against a
  textbook. The 342 table came from scale charts, not from PIG.
- Fingering: a chord of 3-6 notes whose two thumb-side keys are neighbours of one colour may give the thumb both (1, 1; v22ze-343,
  `_fp_thumb_pair`, weight `thumb_two`). A six-note strike is numbered only when that pair exists; seven or more still get
  no numbers. Separate Hands and Fix Chords still count six notes as too many for one hand (their limit is five). Source:
  timbreandorchestration.org Keyboard introduction; Spanswick, Piano Professional 49 (2018). Not from PIG. Idea from the Revolutionary Etude: a figure repeated in a sequence should take the same fingering (the
  composer writes 4/1 patterns); an earlier chord-repeat test showed no PIG gain, so test on the Etude first.
- Separate Hands (v22ze-344): `_FC_OPTS["hands"]` now starts at 1, follow the hands everywhere (`_hand_follow`, a Kalman filter
  on each hand's position; idea from HANNDS, github.com/cemfi/hannds, MIT, Copyright (c) 2017 cemfi). Measured on HANNDS (122 piano
  MIDI files, a "Rechts" and a "Links" track each; the data stays outside the repository, in ~/hannds-data): the same hand as the
  human marking on the odd-numbered files (61 pieces, 167,610 notes): pitch and reach 85.8 per cent, follow everywhere 93.0,
  follow where it looks wrong about 88. Split of the odd half by a seeded shuffle (seed 20261205): set A 31 pieces (86.6 -> 93.7),
  set B 30 pieces (84.6 -> 91.9); the spread by chance is about 1 point. Two variants tried (modes 1 and 2). The even-numbered files
  are untouched: run them once, when Separate Hands is frozen (`bash ~/midi-studio-tools/hannds_run.sh even`). The follow code dates
  from v22ze-251 and may have been looked at against HANNDS then, so set B is not a fully clean check. The scorer and the
  run script live outside the repository. Known weak case: a made-up piece with a climbing left-hand pattern scored slightly
  worse with follow than without. Auto-Correct Score still uses only the "where it looks wrong" step. Next: study the remaining
  errors (about 6 per cent on set A).
- Separate Hands choice 3 (v22ze-345, `_hand_reach_apply`): follow, then keep each hand within the stretch. HANNDS (stretch 12): mistakes
  6,289 -> 5,985 on set A (4.8 per cent removed), 5,475 -> 5,150 on set B (5.9 per cent; 95 per cent range over pieces 2.3-7.4 and 2.7-11.5);
  at stretch 15 about 3.5 per cent. It made one real piece (a hand-corrected Liszt Ave Maria arrangement) worse: 34 -> 56 mistakes at
  stretch 15, because many left-hand sweeps wider than a hand are what the player wants. Plain follow ignores the stretch setting (the
  same output at 12 and 15). Variants tried on HANNDS so far: 10 (follow modes 1 and 2; reach in four settings; reach with the other
  hand busy at 12 and 15; a stranded-note rule (only 1.2 and 0.1 per cent, about half of its HANNDS moves wrong); an octave-together
  rule that made things much worse because people often split an octave between the hands). The even-numbered files are untouched.
- v22ze-346 `_fingering(..., octaves=True)`: octave pairs numbered 1 and 5 (right: thumb low, little finger high; left: the reverse).
  Off by default, so the score is unchanged. The PIG development half showed octave pairs are 6.3 per cent of all notes and were the
  whole of the 'no number' gap; annotators wrote 1 and 5 on 81.5 per cent of 1,563 pairs (4 for 5 most of the rest, about the same on
  white and black keys, so no colour rule). Variants 11 and 12 on HANNDS (the chord-together rule, alone and after the reach rule: mistakes
  6,593 and 6,278 on set A against 6,289 for plain follow) did not help and are not in the text of 345 above; the HANNDS tally is 12. The PIG tally is in the DONE note under To do.
- Check why Separate Hands put three stray notes in the right hand of the Revolutionary Etude (Octave Lines may
  already cover it).
- Undecided: a notation-only option that draws each note at the beat and keeps the real sounding length underneath, for
  performance files (a staccato note draws as a 1/32 now). Rationalize with keep-sound may already do this; check first.
- After Quantize at 1/16 about 16 per cent of starts in a performance file (chet1012) stay off the grid, because a note
  that would land on another note's slot keeps its time. Changing that rule risks splitting chords between the hands.
- Development builds: `windows.yml` and `linux.yml` each end with a `publish-dev` job that updates the rolling `dev-build`
  pre-release (public, marked untested) on every good push to main, as `macos.yml` does for `mac-test`. Link for testers:
  https://github.com/winthrom/midi-studio/releases/tag/dev-build . Not run on tags. The callers in `release.yml` allow
  `contents: write` for it; remove that line only together with the jobs.
- macOS 3.12 test job: GitHub's hosted runner was not acquired (infrastructure, not a test failure). Re-run later;
  the 3.11 and the Linux and Windows jobs passed.
- Signed Windows build (SignPath, no reply yet); Mac tests (Apple Silicon, Intel); MuseScore 4 and Braille (OSMD) checks.
- App tests by hand: start-up, About, load and score, playback, Listening speed, Auto-Correct and Undo, Where do I find, window resize.
- Help button with the browser closed (it should start the browser and show the guide), and on Windows and macOS;
  tested so far only on Linux with KDE, browser already running.
- Someone with legal training to read the copyright note in the User Guide (section 12).
- Known: floating the Score out froze one Linux machine (KDE on Wayland, with graphics-buffer errors that appear
  without the program too). Not reproduced, not filed. Leaving the Score docked avoids it.

PIG rules (agreed with Dr. Nakamura's permission): evaluation only, non-profit. Use it to choose between published
methods and as a scoreboard; never fit weights to it or copy the annotators' choices into rules; every rule names a
public source in a code comment; the data never enters the repository, tests, program or release; cite Nakamura,
Saito and Yoshii, "Statistical Learning and Estimation of Piano Fingering", Information Sciences 517 (2020), wherever
a PIG result is quoted. Odd-numbered pieces are for development, even-numbered are the untouched test half.

### Lyrics (agreed 2026-11-29; all four stages go into 0.4.2)

Stage 1 DONE (v22ze-328): read, show and keep. `theory.find_lyrics` reads lyric events (FF 05) or karaoke `.kar` text
events (a text event starting "@K"), from the track with the most; `\r`, `\n`, a leading `/` or `\` start a line,
`_` is a space inside one syllable, a lone "`" is a hold marker (not shown); the encoding is UTF-8, then Windows-1252,
then Shift-JIS when it reads as Japanese, then Windows-1252 (a later menu may let the person choose). Limits: 20,000 events, 200 characters each (just-under and
just-over tests in tests/test_lyrics_read.py); the events themselves are never trimmed. Lyrics live in `Song.lyrics`
(a read-only view); the file's own events stay in the tracks' event lists and are saved back as they were. Events
on a tempo track (track 0 without notes) or in a type 0 file are kept in `Song._orphan_events` and written to the
tempo track on save. Test files for this stage are the program's own small files; third-party karaoke files were
used by the maintainer privately and are not in the repository.
Stage 2 DONE (v22ze-329): `LyricsView` (View > Lyrics (karaoke)), text size Small/Large/Huge in the setting
`lyrics_text_size`; line rules in `theory.karaoke_lines` (36 characters, cut between words). The window polls
the position every 30 ms and redraws only when the line, syllable, size or window changes.
Levels (v22ze-331): `Track.volume` = the loudest level; `theory.volume_reference` is read from the unchanged
events, so playback and `to_mid` scale each controller 7 by volume/reference. `Transport._control_timeline`
chases and sends 7, 11, pitch bend and bend range (RPN 0,0); `_reset_controls` puts 11, bend and range back.
Not played: pan, reverb, chorus, modulation, mid-song instrument changes (also lost on save, open).
Background slider (v22ze-332): `MidisoftStudio._set_background(percent)` keeps `(level before, level now)` in
`Track.volume_before_forward`; a track whose volume differs from `level now` was moved by hand and is rebased.
`gui.background_percent(song)` reads `song.background_pct` (not saved).  The Mixer pane moves its sliders with
`sync_levels` and never rebuilds while one is in use.
Caution light (v22ze-333): `_track_is_grand` (also used by `_is_one_keyboard_track`) skips channel 9 and the
singing line; a track the person set to Grand is still grand.  Same rule as `keyboard_choices`.
Screen ties (v22ze-335): `ScoreView._draw_ties` is geometric, so a note ending exactly at the barline with the same
pitch starting the next bar used to be tied.  The render-only split of a note running over the barline now marks its
pieces (`_tie_next`, `_tie_in`); a tie is drawn only for those or for notes marked tie_predecessor/tie_continuation.
Instrument changes (v22ze-336): `Track.program` is the OPENING instrument (was: the last); every program_change stays
in `Track.events`.  `theory.program_changes/program_at`.  `to_mid` writes the tick-0 program only when the events have
none at tick 0, and sorts a program change before a note at the same tick.  `Transport._run_body` sends the instrument
in force at the start and each later change; `_reset_programs` restores the opening one after playback.
`_set_track_program` (Mixer) drops all changes.  Tools that build new tracks from one (hand split, merge) still keep
only the opening instrument -- known.
Editing lyrics (v22ze-337): `LyricsEditor` (window) -> `theory.parse_lyric_text` / `fit_lyrics` (text -> syllables on the
chosen track's `track_onsets`) -> `gui._apply_lyrics` (drops the old word events from every track and the conductor
events, writes new `lyrics` events as `_orphan_events` in UTF-8 carried as Latin-1 text, sets `lyric_voice` on the
chosen track) -> `LyricsAction` on the undo stack (`_lyrics_snapshot` / `_lyrics_restore`).  A karaoke file's words
(text events) are only removed from the track the words were read from; the new words are `lyrics` events, which win
on reading.  `lyric_text_for_notes` is the inverse of parse + fit (holds show as `_`).
The singing line (v22ze-330): `theory.find_voice_track` picks the track whose note starts match the syllables
(name hints help; maintainer's judgment); `_voice_first` moves it to `song.tracks[0]` on load, sets
`lyric_voice` and one staff. The reorder is real (saved with the file) because render order must equal track
order for clicking and editing.
Singing voice (decided 2026-11-30): deferred until the lyrics stages are proven. `theory.VOICE` (`VoiceStub`)
does nothing; `Transport.play` calls `start(song, tick)`, the end of `Transport._run` calls `stop()` (playback
thread), and `export_for_singing` raises NotImplementedError. No menu item until a voice exists. Idea to test
first: whether OpenUTAU takes our words and melody; do not build a voice recorder (RecStar and OREMO exist).
Stage 3 DONE (v22ze-334): `Song.to_ly` writes `\\new Voice` plus `\\new Lyrics \\lyricsto` for the `lyric_voice` track.
`build_measure_str.piece_ticks` says where each written note starts; `theory.collect_onsets` turns that and the bar text
into the note starts LilyPond counts (a note tied from the one before takes no syllable of its own);
`theory.place_syllables` gives each syllable the nearest start within a quarter beat; `lyricmode_text` writes the words
(`_` for a note with none, `--` inside a word).  MusicXML does NOT use the LilyPond words (python-ly drops quoted
words and misplaces skips): `to_ly(lyrics=False, lyrics_plan=[...])` returns where the words go and
`_add_musicxml_lyrics` writes `<lyric>` by note position.  If the bars cannot be matched to the notes the words are
skipped and the console says so.  Stage 4 (typing and editing lyrics, Undo, follow-the-notes) is still to do.
Lyrics move with the notes only in stage 4: until then a tool that changes note times does not move the words.

### 0.4.2 (planned): security and the fixes it needs

0.4.1 is tagged. 0.4.2 is the security work and any fixes it requires (decided 2026-11-19), plus steps 1 to 3 of the piano
roll plan below (decided 2026-11-21). Fixes to a patch are numbered with letters (312a, 312b ...). Remaining security work
(about 3 or 4 patches): how `midi_io.py` starts TiMidity, file-path handling, the problem-report zip, broken MIDI files.
Decided 2026-11-29: 0.4.2 ALSO includes the clef, octave-mark and arrow-key work (patches 324 to 326) and all four lyric
stages: (1) read, show and keep lyric events and .kar files, (2) a karaoke window with syllable highlight, (3) lyrics in
print, LilyPond and MusicXML, (4) typing and editing lyrics. Transpose for singers comes after (not yet scheduled).

1. **Security hardening** (first pass done 2026-11-18, code search plus reading the network and program-launch places; no
   dedicated audit yet). Found clean: no eval, exec, pickle or shell strings; programs are started with argument lists;
   no untrusted XML is read (only the program's own MusicXML is parsed); TLS checking is never turned off; zip unpacking
   uses Python's own extractor. To do:
   - DONE (v22ze-308): the Windows LilyPond download (fixed GitLab address, `_LY_DL_URL`) is checked against a pinned
     SHA-256 (`_LY_PINS`, keyed by the exact address) before anything is unpacked or run; a mismatch or an address with no
     entry is refused. The hash was computed by the maintainer on 2026-11-20 on a Linux machine (a file he downloaded
     himself; it cannot be fetched from the build container). NOT YET TRIED on Windows: run "Download and set it up for
     me" once on a real Windows machine and confirm it passes. Updating LilyPond later means a new address AND a new line
     in `_LY_PINS`, in the same commit.
   - DONE (v22ze-312): the update check opens the address from GitHub's answer only if it starts with
     `https://github.com/winthrom/midi-studio/` (`sys_platform.safe_release_url`, checked when the answer is read and
     again before the browser is opened); anything else becomes the project's releases page.
   - DONE (v22ze-312): MuseScore is looked up with `shutil.which` and started by its full path (`_musescore_paths`). On
     Windows and macOS MuseScore is usually not on the search path, so the person still gets the "open it yourself"
     instructions there; looking in the usual install folders is a possible later improvement.
   - DONE (v22ze-314): damaged MIDI files. 4,505 deliberately damaged files (truncated, corrupted bytes, lying chunk
     lengths, absurd timing values, 33 hand-made cases such as a 5-byte delta time, tempo 0, division 0, 200,000 notes
     at once) went through `Song.from_mid` and the quick checks that follow a load: no hangs, no runaway recursion; every
     failure was an ordinary exception (which the Open command already shows in a message box). One real problem: a
     header claiming to be gigantic (a 14-byte file saying "4 GB") made the MIDI library reserve that much memory.
     Now refused up front (a real header is 6 bytes), and every reading problem shows one plain sentence plus a short
     detail. NOT covered: the Score drawing, Separate Hands and Quantize on strange-but-valid files (tempo 0, division 1,
     many notes): a second, deeper round could feed those through the tools.
   - TiMidity start reviewed (v22ze-319): runs the full path found once (refused when relative or in a folder anyone can
     write to), with the AppImage's library settings removed, and is stopped at exit when this program started it.
     The settings are fixed strings; no user text reaches the command.
   - Open path done (v22ze-321: size limit = the smaller of 50 MB and free memory / 60; nothing is read or closed when a file is
     refused).  Export done (v22ze-322): every save goes through a temporary file and one replace; save names are checked;
     external programs get the clean environment; Print cleans up after itself.  LilyPond text injection was tested with
     LilyPond 2.24.3 and does not work against our output; LilyPond's own safe mode no longer exists (removed in 2.23.12), so
     the escaping in to_ly() is the only defence and is covered by tests/test_export_safety.py.  There is no file drag-in.
   - Problem-report zip done (v22ze-327): the window lists exactly what goes in (the zip is written from that same list,
     `sys_platform.build_report_plan` / `write_report_zip`, and a test checks they match); home folder, user name and
     computer name are replaced; piece file names become file-1.mid ...; the temporary copy is always deleted; the original
     goes in as piece-original.mid; limits: note 20,000 characters, logs 2 MiB each (newest part), 20 logs, pieces 10 MiB.
     Names are replaced only where recognised (known extensions, the user's own names); MIDI contents are not altered.
   - Still to do: one table of every input limit (text boxes, counts) with just-under and just-over tests; an optional
     deeper fuzz round (Score drawing, Separate Hands and Quantize on strange-but-valid files).
   - On GitHub (maintainer, free for a public repository): switch on Dependabot alerts and CodeQL in Settings > Code security.
2. **Help with the browser closed, Linux (FIXED, v22ze-304/305, tested 2026-11-20 on two Kubuntu machines, one with snap
   Firefox).** Cause: the AppImage mounts itself under /tmp, and a snap browser cannot see that /tmp. The guide is now copied
   to ~/Documents/MIDI-Studio and a notice (shown first, then the guide opens) says so. Also fixed in 0.4.2: the
   "LilyPond Not Found" dialog on Linux and Mac now leads with the install command for the person's own system (306), and
   the Separate Hands "which instrument?" dialog had no Continue button, hidden under its button row (307; affected every
   platform since v283). Original report: On a downloaded Linux copy on Kubuntu, asking
   for the User Guide with the browser closed opened the browser, which then said there was no User Guide file in the
   temporary folder. On EndeavourOS the guide opened in a new window without trouble. Find out what differs (how the
   guide is copied to the temporary folder and how the browser is started) and fix it here. Still untested: Windows
   and macOS with the browser closed.

### 0.4.3 (planned): the command line and the rest

Decided 2026-11-21: 0.4.3 starts with steps 4 to 7 of the piano roll plan (finger numbers, reach check, stylised hand,
fingering editing on the roll with the companion file); feature 1 below (Editing fingering) is the same work as step 7.
Then the command-line mode, the Braille and tactile notes below, and the feature list after them (agreed order). Which
release carries the command line is not yet decided.

1. **Command-line mode, so a blind person can use the repairs** (accessibility). The program cannot be used with a screen
   reader today: the Score is drawn on a Tkinter canvas, so a screen reader sees no notes, and Tk's own screen-reader support
   is weak (Windows partial, Linux almost none, macOS partial; not measured here). MusicXML already gives Braille via a
   converter, but not the program's tools. Design: `midistudio check song.mid` (plain-sentence summary), `fix` (the same
   repairs as the menus, each named on the command line, suggestions off unless named; writes a new file, never changes
   the original; prints what changed in words), `read --measures 5-8` (speakable text: hand, note, length, finger),
   `export` (MusicXML; BRF music braille if a converter is found), `listen` last. Rules: every message is words, never colour or
   symbols alone; long option names and a `--help` page; no questions and no windows; exit codes say whether it worked.
   Work: pull each repair step out of the menu methods (which also open dialogs) into plain functions that the menus and the
   command line both call (this also helps the tests); a second small console `.exe` on Windows (the main one has no
   terminal); first slice `check`, `read`, `fix`, `export`. Test with one blind user and a real screen reader before
   calling it accessible. Do not design for a tactile display until a blind musician who owns one asks (see below).
2. Braille music file: look into MusicXML to music braille (BRF), for example whether MuseScore can write it, and check it on
   a real device. The NLS Braille eReader (HumanWare and Zoomax models, free to eligible US patrons through NLS) reads BRF,
   PEF, TXT, HTML, DOCX, DAISY text and PDF from an SD card or USB drive and works as a display for NVDA, JAWS and
   VoiceOver (Android over Bluetooth not supported; Linux Orca not stated). NLS BARD offers no braille music, so a BRF music
   file would fill a real gap. Whether personal files can be read from the SD card or USB is not stated outright by NLS:
   test on a real device. No Braille tester yet.
3. Tactile graphics displays (pin grids: APH/Orbit Graphiti 60 x 40, HumanWare Monarch about 96 x 40 at about 15,000
   dollars, Dot Pad X 30 x 10 cells at about 6,000 dollars): none mentions music notation. A grid this size shows a few
   measures at a time. Blue sky; waiting for a user who owns one. Nothing is to be sent to Orbit.

### Feature order for 0.4.3 and later (agreed; editing fingering is first)

1. **Editing fingering** (before lyrics: teachers will want it). Click a note, give it a finger 1 to 5; the search
   re-runs around the forced finger so the neighbours adapt. Undo covers each edit. Open question: edits live in a
   small companion file next to the MIDI file (a MIDI file has no place for fingering). The User Guide, which now
   says fingering cannot be edited, must change.
2. **Lyrics, karaoke style.** Read the lyric text events already in a file and show each syllable under its note, one
   syllable per note, with held notes for a melisma. The current syllable lights up under the red line during
   playback. Typing lyrics by hand comes later. Display only; the sound is untouched. A sung voice is not planned.
3. **Chord names.** Optional, Off by default, for songs and lead sheets, not classical works. Found from the notes by a
   published method with the lowest note giving slash chords. A suggestion: carries the "check it" note.
4. **Guitar chord boxes with capo.** Fret diagrams (strings, dots, open and muted marks, fret number) drawn from a table
   of standard shapes, with the chord name. The capo is a setting; with a capo the box shows the shape played and the
   name can show the sound. Shown on the Score, in print, in LilyPond and in MusicXML. Off by default. Needs chord names first.
5. Later and optional: staff tablature (a string and fret for every note), and a suggested capo position.

6. **Optional alternative hand method.** A choice in the Separate Hands window: the current method (default) or the
   event search (physical limits and continuity only, no fitted weights). The stretch and notes-per-hand settings apply
   to both. Arpeggio groups and held notes (already in the program) are checkboxes for the alternative; each is kept
   only if it earns its place when scored on the development pieces. Undo restores the previous split.
7. Blue sky: contributed fingerings, if the program becomes popular. Needs consent and an open licence, no automatic
   upload (the person sends the companion file), edits marked as unchecked until reviewed, and a separate decision
   on any use beyond a scoreboard or examples for an expert to review.
   Idea 2026-12-07: allow re-fingering only on pre-1930 works, and put the changes in the problem-report zip (a checkbox,
   off by default, with the text file readable before it is emailed): piece title typed by the person, bar and beat,
   pitch, the program's finger, the person's finger, and the build number. Changes only: no audio, no copy of the file.
   Notes: users are mostly students, so agreement among several people on one passage means more than one change;
   a few dozen reports show patterns, not a score; say on the dialog what is collected and why; a recent piece's MIDI
   file may be someone else's copyright, hence pre-1930. Needs item 1 (editing fingering) first.
8. Blue sky: tablets (not planned; thinking only, 2026-11).
   - The program is a desktop Python and Tkinter program (`mido`, `python-rtmidi`, `pyfluidsynth`). It does not install on
     iPadOS or Android as it is. Samsung DeX is only an Android desktop mode (Android apps in windows on a TV or monitor);
     it does not run desktop programs, and Samsung's Linux on DeX is gone.
   - Today: remote desktop to a computer; or show exported PDF / MusicXML on the tablet.
   - Android quick test: Pydroid 3 runs Tkinter. Expect the window, the Score drawing and the repair, Separate Hands and
     fingering code to work, and `python-rtmidi` (live MIDI) and `pyfluidsynth` (sound) to fail to install. A small "no sound,
     no live MIDI" start-up mode would let the program open without them (also useful on a Linux box with no synthesizer).
     Touch use (right-click, drag-select) and the desktop window assumptions would still be rough. Termux with an X11
     add-on is possible but a real project; not for teachers.
   - Android sound: the FluidSynth MIDI Synthesizer app for Android tablets plays MIDI through SoundFont files with low
     latency and can connect to MIDI devices. A tablet version could hand its MIDI to that app instead of bundling its own
     synthesizer. Not tested; check its licence and how another app sends it MIDI before relying on it.
   - iPad: no Tkinter route (Pythonista and Pyto have their own interface kits). Remote desktop, a cloud desktop, or a real
     app. If it is ever done, a web app (logic ported or run with Pyodide, browser audio, Score redrawn in SVG) would reach iPad,
     Android, Chromebooks and desktops from one build with nothing to install. The core (MIDI reading, repair, hands, fingering,
     export) is plain Python and could be reused; the Score drawing, dialogs, sound and file handling would be new work.
   - Not before 0.4.1, fingering editing and lyrics.

### Piano roll plan (agreed 2026-11-21; steps 1 to 3 are in 0.4.2, steps 4 to 7 in 0.4.3)

**Update 2026-11-24 (v22ze-317):** the older roll (one track, click to add and right-click to delete, no Undo) is
removed. Steps 1 and 2 are therefore finished: the rolls are view-only and show both hands in colour (315 vertical,
316 horizontal, turned a quarter turn: keyboard at the left, low notes at the top). Fingering editing on the roll stays in
step 7.

What the roll does today (read from the code 2026-11-21; Undo not yet confirmed by a test): it shows ONE track in one colour
(a selected note is yellow). A click on an empty spot adds a short (1/16) note; a right-click on a note deletes it; the
toolbar has Select All, Delete, Quantize (raw ticks) and Transpose. None of these is recorded for Undo, and the User Guide
describes the roll as a way of looking only. The maintainer uses it only for viewing.

1. **View-only by default** with an "Edit notes" switch that turns on click-to-add and right-click-to-delete; every roll edit
   goes on the Undo list. (A fix: a stray click must not change the music.) Later, note editing is dropped from the roll
   and the only editing there is fingering (step 7), only while fingering numbers are shown.
2. **Hand colours**: when a file has a right-hand and a left-hand track, an optional "Show both hands" draws both, one
   colour each. Blue for the left hand and orange for the right (not red against green: about 1 man in 12 cannot tell
   those apart; blue and orange also hold up in a black-and-white print). Off by default; the Score is unchanged (the
   grand staff already shows the hands). The selected note keeps a yellow outline.
3. **Vertical view, view-only** (first version v22ze-315, a separate window, View > Piano Roll (vertical)): time runs down, the keyboard sits at the bottom, notes fall onto it while playing, keys
   light up; hand colours apply. A second way of drawing the same roll, not a second window. The roll's drawing code
   assumes time runs left to right (`_tx`, `_py`, `_xt`, `_yp`), so this redoes the drawing and the mouse handling.
4. **Finger numbers** on the roll notes and on the keys when played. Carries the "suggestion, check it" caution.
5. **Reach check**: from the finger numbers and key positions, mark notes that need a stretch beyond a comfortable reach
   for a hand-size setting, and awkward moves (thumb under, finger passing over, a hand jump faster than a hand can move
   in the time available). Marks use a shape or outline as well as colour. Reach figures need a public source named in a
   code comment. Compare with the effort cost the fingering search uses: they can disagree, which is the point (check
   what the search really measures before claiming it looks for the least difficult fingering).
6. **Stylised hand** at each strike (five fingertip dots per hand over the keys), shown only as a snapshot at each strike:
   nothing between strikes is known, so no invented in-between movement. The time between strikes is used as a computed
   measure (distance and time available). A smooth, clearly schematic glide is an optional later extra. A drawn,
   realistic hand is not planned. The picture needs the "suggestion, check it" caution because a moving hand looks authoritative.
7. **Fingering editing on the roll**, with the companion file (a MIDI file has nowhere to keep fingering; this is feature 1
   in the list below).

Estimate: about 13 to 20 patches in all (steps 1 to 3 about 5 to 9). The maintainer tests the `dev-build` after steps 1, 2
and 3. Each step also updates the User Guide and adds tests.

**Considered, not planned (2026-11-21): video to hands.** Using a video of the player (own camera over own keyboard, audio for
the notes and timing) to decide which hand played each note, and perhaps the fingers. Reasons: two heavy machine-learning
libraries (audio transcription and hand tracking), larger installers on every platform, needs a straight-down camera
angle, crossing hands confuse trackers, and Separate Hands already does well from the notes alone; typing fingerings is
covered by step 7. Scraping YouTube is out (terms of use and copyright). Reopen if teachers ask. For getting MIDI from
a recording, services such as pianotomidi.app exist (paid, closed, no API, uploads audio, we have not tested it).

### Fingering trial 347 (idea 2026-12-07; after PIG, none of it tuned on PIG)

BUILT in v22ze-347 (all off by default; the PIG figures for 346 still describe the default): `_FP_SPAN_NOW`, `_fp_set_hand`, `_FP_OPTS`, `_fp_octave14`, constants `_OCT14_LOW = 43` (below G2) and `_OCT14_LOUD = 88`, both the author's judgement; the dialog shows them under 'Trial settings'. Not done: tying the hand size to the Separate Hands stretch setting; a right-hand version of the octave idea; scaling `_fp_shape` (the textbook chord shapes use fixed spans). The ideas below are the original notes.

Three optional parts, each off by default and judged by ear on real pieces. (1) Hand size: scale the span table (_FP_SPAN)
by a factor for a small hand; Parncutt et al. (1997) say the table is for an average adult male pianist and give about
0.9 as an example for smaller hands, and nothing for larger. Possibly tie it to the stretch setting of Separate Hands,
which today is separate from the fingering. (2) Octave pairs in the low register (left hand first) take 1-4 instead
of 1-5: the author's own judgement (1-4 allows an extended left hand and forte, 1-5 is stronger in the middle); no published
source found; mark it as such in the code comment. (3) The same, only when the notes are loud (MIDI velocity above a
threshold that is also a judgement); many files carry only a default velocity and would never trigger it. PIG has a
flat velocity of 64, so (3) could not have been tested on it. On PIG's odd half the annotators wrote 4 in place of 5 on
about 18 per cent of octave pairs (more often on black keys: about 28 to 34 per cent, against 7 to 13 on white); that is
an observation, not a rule to copy. Possible check later: PianoVAM (CC BY 4.0; Hugging Face PianoVAM/PianoVAM_v1; amateur
players, fingering inferred from video; check that the labels are really public) or ThumbSet (Zenodo 6433702, restricted).

### Auto-Correct Score, expanded (v22ze-348, 2026-12-07)

Asked for after impossible chords survived Separate Hands plus Auto-Correct. Auto-Correct now takes the hand size (span, notes), checks
the hands also on a file that already has two parts (follow where it looks wrong, ticked at the start; gentle by assumption, the
question was not answered), and runs Fix Chords headless: `_fix_chords_auto` (two rounds of fix-all-remaining and lock-all-changed with a
check between; locks go in `song._fc_finals`, as in the window) and `_soften_entry` (leave out the softest note that cannot move,
never the melody or bass note, only when the loudness differs). The leave-out box is ticked at the start and changes the sound, which
the old text said Auto-Correct never did; the dialog and guide now say so. Not done: a mode that leaves the loudness alone but keeps
the note in a quiet 'ghost' form, or a choice of three rounds.

### Auto-Correct, chord step, corrected (v22ze-349, 2026-12-07)

Found on a real prelude (span 15, 5 notes): at one moment the two hands together held more notes than two hands can play; Fix all
remaining moved a note one way, the next round moved it back, and Auto-Correct's own lock hid the line from its count, so the window
found more than Auto reported. Now: a line fixed before and flagged again has its notes left out (softest first) when the box is ticked,
otherwise it is left and counted; Auto no longer writes locks (only the person's own locks in the Fix Chords window are respected);
the count equals what the window lists. Still possible: a third round for chains longer than two.

### Auto-Correct, spread chords (v22ze-350, 2026-12-08)

Michael found three-note bass chords still impossible after Auto-Correct and Fix Chords (a Rachmaninoff prelude; bars 17, 29, 35, 86 and
others). Their notes were struck 20-60 ticks apart, so the 20-tick chord window did not group them and the roll rule needed four notes.
`_thin_plan`'s rolled-chord pass now also groups notes up to 60 ticks apart (90 in all) when that gives three or more notes wider than the
span; with avoid_rolls (Auto-Correct) the smallest transfer to the other hand is used, and a roll is the fallback. Michael prefers moving
the top bass note to the right hand over a roll sign, because rolls are rare. Checked on his original at span 15, 5 notes: chords found
and moved 36 -> 55, no wide groups left in the left hand. Not done: the Score still draws a spread chord at its true ticks; the 20-tick
chord window itself is unchanged.

### LilyPond repeats and parts that are not hands (v22ze-351, 2026-12-09)

Michael's Liszt1-1.mid (4 piano tracks, 7,262 notes). (1) to_ly lost 112 notes: a pitch struck twice inside one slot was written once
(a chord holds a pitch once). Step 2 of build_measure_str now moves the later strike to the next free 1/64 slot; the export writes all
7,262 notes (checked by compiling with LilyPond and comparing with the song bar by bar). (2) Tracks 0 and 1 each held low and high
notes, but two piano tracks in a row count as a hand pair (the Score and the export agree on that), so with Separate hands unticked Auto's
Fix Chords took mixed chords for impossible ones and left out or moved notes. `_parts_are_hands` (20% or more of each part across the
other's median means not hands; real splits tested at 0-13% / 0-5%, this file 33% / 27%) is used by the Auto-Correct dialog (352): the
Separate hands box is ticked for such a file, never forced. The threshold rests on 122 HANNDS files plus a few more (none flagged;
largest shares 23% and 30%, never both over 20% in one file): widen the test set if it ever misfires. Not changed: two or more piano tracks that really are two instruments still print as Piano 2.

### Auto-Correct dialog (v22ze-352, 2026-12-09)

Michael: Remove short rests off by default (on the Liszt bar 168 it made the beams a mixture of 1/8, 1/16 and 1/32; unticked they were
even), and the program must not override a file's own hand split (HANNDS files). The 351 override in `_auto_correct_run` is gone. The
Separate hands box in `_auto_correct_score` is always selectable: ticked when the file has no two parts or its two parts are not hands
(`_parts_are_hands`), unticked otherwise, with a red caution saying what counts as a right and a left hand. A tick on a file with two
parts is deliberate, so `_auto_correct_run(..., confirmed=True)` skips the "already on two staffs" question. Idea not built: Remove Short
Rests skipping fast passages (stretch only gaps of a sixteenth or more), then it could be on again by default.

### Right-click help (v22ze-353, 2026-12-11; menu items not done)

Built for buttons and tabs. `_HELP_TOPICS` in gui.py maps the text on a button or tab (lower case, spaces collapsed, "..." left off)
to a guide section and a one-line explanation; `help_topic_for` / `_help_widget_topic` look it up; `MidisoftStudio._install_help_bindings`
binds `<Button-3>`, `<Button-2>` and `<F1>` with `bind_all`, so every window of the program is covered, dialogs included. A dialog's own
F1 (`_dialog_help_button`) runs first and wins. Not bound: Control-Button-1. On Windows and Linux that click also presses the button.
Tk on macOS is expected to deliver Control-click as Button-2, so the Mac case needs a test on real hardware. The last tab of the editing
tabs already has a right-click menu of its own (`_tab_menu`), so right-click leaves it alone; F1 still reaches it. To add a button: put
its text in `_HELP_TOPICS` (tests/test_right_click_help_353.py checks that each key is a real button text and each section a guide heading).
Not done: menu items. The menus are `TkPopupMenu` rows (Labels, same on every system), so a right-click on a row could show the same box,
but a posted menu holds the grab, so it needs its own care; and the "Guide" entry at the foot of each menu.

### Cleanup after 0.4.2 (agreed 2026-11-21; not a feature, not security)

- **Look for dead (unused) code.** Read-only first: run `vulture` (functions and classes nothing calls) and pylint's unused
  checks (imports, variables, arguments; pylint already runs in `lint.yml`, check how strictly) over `gui.py` (about 24,000
  lines, some leftovers from earlier versions are likely) and the other files, and give the maintainer a short list of
  likely dead code. Expect false alarms in a Tk program (buttons and menus call functions by name, and tests call some
  directly), so every hit needs a human look; nothing is deleted without showing it first. This is not the same as test
  coverage (which lines the tests run): dead code is never run, but untested code is often in daily use.
- Codecov was removed in v22ze-310 (the project was never set up there, nobody read the reports). If other people start
  contributing, coverage numbers become more useful: add the step back with a Codecov token.

### Design notes (agreed, not built)

- **Printed score or performance.** A MIDI file does not say whether it was sequenced from a printed score. Plan: a question
  in the Separate Hands window, "Is this file sequenced from a printed score, where the composer's staves are the target?"
  Yes (and "Not sure", the default): keep the composer's staves; change them only when the person asks. No: the program's
  best effort leads, with levels Standard, Easier and Easiest. The levels need the optional alternative method (item 5)
  first. The effort cost would be tempo-aware (distance divided by time, squared; a physical principle, to be named in a
  code comment). Never done as part of normal Separate Hands: the composer's staves are the authority.
- **Effort flags.** First step, if wanted: mark fast octave runs and wide stretches as hard, changing no notes. An optional
  "Easy to Play" suggestion tool (an easier version to share) comes later and says it is a suggestion.
- **Help in windows.** Done for the windows that ask a question (284 to 287). Still open: the Help menu's User Guide entry
  does not show the "opening in your browser" note, and a "Where do I find" list prefilled with the window's name is only
  an idea. The Help button lowers always-on-top windows (Quantize, Rationalize Score, Score Settings) until clicked again.
- **One track, two staves.** A single-track keyboard file is drawn on two staves split at middle C, but the notes are
  still one track; Separate Hands makes a different, real split. Done (293): Fix Chords, Easy to Play, Octave Lines and
  Move to staff say so, and a red Caution button shows on the Score toolbar while the file is like that. Not done: any
  change to what Separate Hands does on load.
- **Clef window tests on macOS (v22ze-339a, 339b).** On the GitHub macOS machine `test_clef_click` hangs (skipped there)
  and the window part of `test_clef_marks` runs past its 120 seconds (a timeout counts as a skip on macOS only). Windows
  and Linux pass them. Cause not known; nobody has looked at it on a real Mac. If clicking a clef mark in the Score is
  slow or stuck on a Mac, start there.
- **Intel Mac.** Dropped in v22ze-359 (see the section at the end).
- **Later, if asked for:** a way to choose a non-keyboard sound number as the keyboard part (some files put the piano on
  another sound); effort-based sharing suggestions.

Scoring rule for everything above: report each result as a mean with one standard deviation and a 95 per cent range
from repeated draws of the pieces (bootstrap), and compare methods on the same draws.

Every one of these changes the written score only, keeps the sound as recorded, works with Undo, and says it is a suggestion.

### Split pitch moved to Separate Hands (v22ze-354, 2026-12-12)

The Score toolbar no longer has the **Split pitch** box (a relic: it changed only how a one-track file was drawn, and it was undocumented).
`self._split_var` still exists at 0 for the drawing code (`_draw_chords`, rests), so one-track files are still drawn at the automatic split.
The Separate Hands window has it under "By pitch and reach only" (usable only with that choice): a count from middle C (+1 = D4, -1 = B3,
+1/2 = C#4, -1-1/2 = Bb3, a note name also works) or a click on a small keyboard (C3 to B5); "Let the program decide" = 0.
`_split_text_to_midi` / `_split_midi_to_text` / `_split_note_name` do the counting (tests round-trip every pitch 40-89).  `_FC_OPTS["split"]` is
the MIDI pitch, 0 = none.  `_separate_hands` runs `_hand_split_apply(result, ri, li, split)` after the normal split when the choice is 0 and the
pitch is above 0: notes at or above go to the right hand, the rest to the left (via `_easy_apply`, staff only; tie continuations follow their
first note).  The Auto dialog does not use it.  The program's own split (`_find_split_pitch_for_track`, the Separate Hands search) never reads
the key.  Tests: tests/test_split_pitch_354.py.

### Separate Hands window height (v22ze-355, 2026-12-12)

Build 354 put a keyboard into the Separate Hands window, which made it taller than the window the program's own fitter allows (60 % of the
screen height, 40 % of its width; the fitter runs about 0.7 s after the window opens and re-wraps the text at that width), so the bottom of the
content overlapped the keyboard.  `_ask_separate_hands_options` now checks at 0.9 s and 1.7 s: if the content (`winfo_reqheight`) is taller than the
window, it hides the small grey hint lines (not the split-pitch line, which has a textvariable).  The check at build time alone was not enough,
because the content grows when the fitter narrows the window.

### Split pitch window (v22ze-356, 2026-12-12)

354 and 355 put the keyboard and entry inside the Separate Hands window.  On a screen of about 770 px the program's fitter caps a dialog at
60 % of the screen height (466 px), so the last two choices were pushed out of sight; 355's hint hiding was not enough.  The Split pitch choice now
opens its own small window: `_split_pitch_dialog(parent, current, (BG, FG, MUTED))` (module level, returns the pitch or None), from a button
on the same line as "By pitch and reach only".  The Separate Hands window is back to its 353 size.  The `_squeeze` hint hiding from 355 stays
as a safety.  Tests: tests/test_split_window_356.py.  Rule kept: nothing wider or taller may go into that window without a screenshot at
1366 x 768.

### macOS test job and Homebrew (v22ze-357, 2026-12-12)

`.github/workflows/tests.yml`: the macOS step used to run `brew install fluidsynth portaudio`.  On an Intel runner that upgraded cmake
and built it from source (`./bootstrap`, `make`) and ran past the job's 25 minutes.  The step now installs only `portaudio` (the Linux job
passes the same tests without fluidsynth), sets `HOMEBREW_NO_AUTO_UPDATE`, `HOMEBREW_NO_INSTALL_UPGRADE` and `HOMEBREW_NO_INSTALL_CLEANUP`,
and has its own `timeout-minutes: 8` with `continue-on-error: true`, so a slow Homebrew step ends early and the tests still run.
Not touched: `macos.yml` and `packaging/macos/fetch_payload.sh`, which build the Apple silicon release and do need fluidsynth.
If a macOS test starts to need fluidsynth, add it back to the `brew install` line there.  Tests: tests/test_ci_macos_357.py.

### Intel Mac build, second try (v22ze-358, 2026-12-13)

357's `brew pin cmake` did not stop "Upgrading fluid-synth dependency: cmake (4.4.3 -> 4.5.1)" on `macos-15-intel`.  The `intel` job now has a step
before the fetch step that installs fluid-synth without Homebrew's dependency handling: `brew deps fluid-synth` minus cmake, installed as
named formulae (ready-made packages), then `pkgconf gcem`, then `brew install --ignore-dependencies fluid-synth`, which compiles fluid-synth
with the cmake already on the runner if there is no package for it.  Every command ends in `|| true`, so if this step fails the fetch step
still runs (`fetch_payload.sh`: `brew list fluidsynth || brew install fluidsynth`; with `HOMEBREW_NO_INSTALL_UPGRADE` an already installed
fluid-synth is left alone).  The log prints the runtime dependency list and the cmake and fluid-synth versions afterwards.  NOT TRIED on a real
Intel runner.  If cmake is still upgraded, the next step is to bundle libfluidsynth from a release of our own instead of from Homebrew.
Tests: tests/test_ci_intel_358.py.

### Intel Macs dropped (v22ze-359, 2026-12-13)

The `intel` and `publish-test-intel` jobs are gone from `.github/workflows/macos.yml`.  Reasons: Apple has ended Intel macOS support (Tahoe 26 was
the last release for Intel); Homebrew moved Intel to Tier 3 (September 2026) and no longer builds packages for it, so `brew install fluidsynth` on the
`macos-15-intel` runner upgraded and compiled cmake from source (30+ minutes) and then failed; GitHub plans to end its Intel macOS runners in 2027.
Builds 357 and 358 tried to work around Homebrew (a cmake pin, then installing fluid-synth without its dependency handling) and failed: the pin
makes Homebrew refuse to install fluid-synth, and compiling it by hand with `--ignore-dependencies` stopped at its cmake configure step.  Do not
spend more time on this.  If Intel is ever wanted again: build libfluidsynth ourselves once, publish it with a release, and bundle it, with no
Homebrew on the runner.  Apple silicon (`apple-silicon` job) and `tests.yml` are unchanged.  Tests: tests/test_no_intel_359.py.

### Tempo marks (v22ze-360, 2026-12-13)

`_tempo_marks(song, mmap)` (module level in gui.py, after `_build_measure_map_core`) turns `song.tempo_changes()` into `{measure index: bpm}`.
Changes less than one bar apart form a group (a ritardando or accelerando written as many small steps); only the speed a group starts at
and the speed it arrives at can get a mark, and a speed within `TEMPO_MARK_THRESHOLD` (8 percent) of the last printed one gets none.
The Score draws the mark at `tt - 28` over the bar (canvas tag `tempo_mark`); LilyPond gets a `\tempo 4 = N` in the first staff pair's top voice
at that bar (one per bar for the whole score).  The mark at the start of the Score and the `\tempo` in the score block now show the speed at
tick 0 when the file has tempo changes (they used to show the last one).  Display only; playback is unchanged.  Not done: a switch to turn the
marks off, and typed tempo words (rit., a tempo).  Checked against Rach prelude 23-5 (15 tempo events): marks at bar 35 (56) and 58 (108).
Tests: tests/test_tempo_marks_360.py.

### Tests open no sound device (v22ze-361, 2026-12-13)

Every test process used to start the program's sound at import: it looked for MIDI ports, could show the "Multiple synthesizers were found"
window (three times in one tests/test_tempo_marks_360.py run on a computer with FluidSynth and TiMidity), and started FluidSynth, which tried each
audio driver in turn.  On the Mac runner several window tests timed out after 120 seconds, a different one each run, with no output to show why.
`midi_io` now reads `MIDI_STUDIO_NO_SOUND`; when it is `1` it skips `_init_midi()` and `_init_fluidsynth()` and the last-resort port (the module
constant `NO_SOUND`).  `tests/conftest.py` sets it for the whole test run, and a process a test starts inherits it.  The program itself never sets it,
so a normal start is unchanged.  Effect here: the full suite takes about 25 seconds instead of 4 minutes.  If a future test needs a real
port, set `MIDI_STUDIO_NO_SOUND=0` in that test's process.  Tests: tests/test_no_sound_361.py.

### CI test fixes (v22ze-362, 2026-12-13)

After 361 (no sound start-up in tests) the Windows runners still failed `tests/test_lyrics_karaoke.py::test_lyrics_removed_while_open`: the lyrics
window looks at the song again on a 30 ms timer, and the test gave it only 0.2 s; it now waits up to about 5 s for the "message" text.  The Mac runner
still hung in `tests/test_continue_button.py` (120 s, no output; a different window test hung on earlier runs).  That test now starts
`faulthandler.dump_traceback_later(60)` in its process and, on a timeout, fails with what the process had printed, so the next hang shows where it
was stuck.  Nothing else in the program changed.  Both Mac and Windows jobs are `continue-on-error`; Linux is what gates a release.

### Tests start Python without -I (v22ze-363, 2026-12-14)

The window tests start a separate Python process (tests/test_gui.py replaces tkinter with a mock for the whole run).  Thirteen of the test files used `python -I`
(isolated mode), which also hides the packages installed under the user's own account (`pip install --user`).  On a computer where `mido` lives there,
every such test failed with "No module named 'mido'" although the program was fine (seen on 2026-12-13 with Python 3.14).  They now start
`[sys.executable, "-c", ...]` like test_continue_button always did.  Do not add `-I` to a new test.

### A hung test process reports where (v22ze-364, 2026-12-14)

On the Mac runner a window test sometimes hung for the full 120 s with nothing in the log (test_continue_button, then test_false_ties on later runs).
`tests/conftest.py` now puts `tests/_hangguard/` on `PYTHONPATH`; its `sitecustomize.py` is loaded by every Python a test starts and calls
`faulthandler.dump_traceback_later(50, exit=True)`.  A process still running after 50 s writes its stack to stderr and exits, so the test fails with
that text (every window test prints `r.stdout + r.stderr` on failure).  This only works because 363 removed `-I` from those tests (`-I` ignores
`PYTHONPATH`).  Set `MIDI_STUDIO_HANG_GUARD=0` to switch it off.  No program file changes.  If the Mac job hangs again, the stack in its failure shows
the call it is stuck in.  Tests: tests/test_hang_guard_364.py.

### Reruns on macOS and Windows (v22ze-365, 2026-12-14)

The 362 diagnosis showed the Mac test hang is inside Tk's own `update()` in the test (the program's MIDI thread is just waiting).  It happens on
one or two jobs per run, a different test and Python each time, and a rerun passes: the hosted runners' window handling, not the program.
`tests.yml` now installs `pytest-rerunfailures` and runs `--reruns 2 --reruns-delay 3` on macOS and Windows (`--reruns 0` on Linux, which stays
strict and is what gates a release).  A test that passes on the retry is shown as RERUN in the log; one that fails three times still fails.
With 364's 50-second guard a hung process ends quickly, so a retry costs little.  Tests: tests/test_ci_reruns_365.py.

### The Continue-button test starts again after a hang (v22ze-366, 2026-12-14)

In the 365 runs the only test that needed its one RERUN, on every macOS and Windows job, was `tests/test_continue_button.py`: its process hangs in Tk's
`update()` (the 362 stack) about once per run.  It needs about 2 s, so the process now stops itself after 15 s (`faulthandler`, exit=True) and the test
starts it again, up to 3 times, only when the end came from that guard.  A real failure (no Continue button, button hidden) is reported at once.
After 3 hangs the test fails and shows the stacks.  A hang now costs 15 s instead of 50 s plus a pytest rerun.  Not understood yet: why `update()` hangs;
it has only been seen on the hosted macOS and Windows runners.  No program file changes.

### Tempo marks of your own (v22ze-367, 2026-12-14)

`Score > Tempo Marks…` (`_tempo_marks_dialog`).  A mark is `{"tick": bar start, "bpm": int or None, "words": str}` in `song.tempo_marks`; `song.show_auto_tempo`
(default True) hides the marks that `_tempo_marks()` finds in the file's tempo events.  `_tempo_marks_all()` merges them (a mark of the person's own
replaces the file's in the same bar) for the Score (`_tempo_mark_text`) and LilyPond (`_tempo_ly`: `\\tempo "words" 4 = n`; words alone: `\\tempo "rit."`).
python-ly turns the number into a metronome mark plus `<sound tempo>` (MuseScore plays it) and words alone into plain `<words>` (shown only); checked 2026-12-14.
Saved as MIDI **marker** events in the first track, text `MS-TEMPO: <bpm or -> | <words>`, and `MS-TEMPO-AUTO: off` at tick 0 when the file's marks are
hidden (`_tm_encode`, `_tm_decode`, `_load_tempo_marks`).  Markers, not text events: karaoke players may show text events as lyrics, and our own lyrics reader
reads text events.  Words are limited to 60 single-byte characters (`_tm_clean_words`; the note sign is never stored, the program draws it).  Undo/redo:
`TempoMarksAction`.  Bar 1 is refused (it shows the start speed).  Not done: marks for a part of a bar, detection from note spacing (see the 2026-12-14
experiment: spacing alone cannot tell a tempo change from a change of note values), marks in a copy made by a measure range.  Tests: tests/test_tempo_marks_own_367.py.

### Hide one tempo mark that comes from the file (v22ze-368, 2026-12-14)

The Tempo Marks dialog could add marks but not take away a single mark that comes from the file's own tempo events (only all of them, by the tick box).
Now the list rows have three kinds: `own`, `auto` (from the file) and `hidden`.  The button reads Remove / Hide / Show again.  A hidden mark is stored in
`song.tempo_hidden` (list of bar-start ticks) and saved as a marker event `MS-TEMPO-HIDE:` at that tick in the first track (`TEMPO_HIDE_PREFIX`; `_tm_decode`
returns `("hide",)`); `_load_tempo_marks` reads it, `_tempo_marks_all` filters it, undo/redo (`_tm_snapshot`/`_tm_restore`, key `hidden`) and `new_song` keep it.
The tempo events themselves are never changed, so the playback speed is not affected.  Test: `tests/test_tempo_marks_hide_368.py`.

### The learned hand helper (v22ze-369, 2026-12-15)

Separate Hands has a fifth choice (`_FC_OPTS["hands"] == 4`): the standard pipeline (first separator, then Follow the hands), then `_hand_learned_apply`.
For every note `_hl_features` makes 30 numbers (pitch, the hand it is in now, its place in its chord and the gaps inside the chord, how far it is from where each
hand has been over the last 2 beats, the next 2 beats and the 16 beats around it, how the chord and the notes next to it move), a logistic regression
(`_HL_MEAN`, `_HL_SCALE`, `_HL_W`, `_HL_B`) gives the chance that the note is a left-hand note, and `_hand_learned` then divides each chord at the one place (lowest
notes left) that fits those chances best and respects the person's hand size and finger count.  The notes are moved with the same `_easy_apply` that Follow the hands uses.
Pure Python; numpy and scikit-learn are needed only by `tools/fit_hand_helper.py`, which prints new constants and a Monte Carlo check (fit on half of the HANNDS pieces,
score on the other half).  The constants were fitted on all 122 HANNDS files (cemfi/hannds, MIT licence; no HANNDS file or music is in this repository; the credit is
in the code comment and here).  Results at the time (20 random halves, split by piece): standard 92.1%, helper 92.9% of notes in the labelled hand, +0.8 points,
sd 0.14, worst trial +0.5; splitting by work (all movements of a piece in the same half) gave the same.  The per-chord limits made no difference to accuracy
(+0.1) and the helper's raw chords broke the one-hand limits in 0.3% of chords (the human labels: 0.2%, the first separator: 0.7%).  Not tried: iterating the helper,
using the first separator's own guess as a feature (+0.1 more), gradient boosting (+1.4, too big to ship).
**Measure the standard choice with `score_hannds.py --mode 1`**: the old script stopped after the first separator and so showed about 86% where people really get
about 92%.  The final check against PIG has not been done; it is meant to be run once.  The choice is not the default yet; make it the default after more real use.

### Hover help on the tabs (v22ze-370, 2026-12-15)

`NotebookTabTips(nb)` (next to `ToolTip`) shows a one-line tip after 600 ms when the pointer rests on a tab of a ttk.Notebook.  The line is `help_topic_for(tab label)`, the same
`_HELP_TOPICS` entry that right-click help uses, so there is one list of help lines.  It is attached to both notebooks (the Score's editing tabs and the list view's Notes / Raw Events
tabs, which now have entries too: `"notes"`, `"raw events"`).  A new tab needs an entry in `_HELP_TOPICS`; `tests/test_tab_tips_370.py` fails when a `nb.add(..., text="...")` has none.

### Hover help on the menu names (v22ze-371, 2026-12-15)

`_MENU_BAR_HELP` (just above `TkMenuBar`) holds one line for each menu name across the top; `TkMenuBar.add_cascade` gives the name's label a `ToolTip` with that line.
It is a separate list from `_HELP_TOPICS` on purpose: right-click help looks a widget up by its text, and "Help" or "Edit" would then also match any button of that name.
A new top-row menu needs a line in `_MENU_BAR_HELP`; `tests/test_menu_tips_371.py` fails when one is missing or when a line has no menu.  Items inside the drop-down menus have no tips.

### Hover help on the items in the menus (v22ze-372, 2026-12-15)

`_MENU_ITEM_HELP` (just above `TkPopupMenu`) holds one line per menu item, keyed by the label without its accelerator.  `TkPopupMenu._build_rows` gives every widget of an item row a
`ToolTip(..., side="right")` with that line, or with the item's own `tooltip=` when it has one (Separate Hands, Easy to Play, Octave Lines, Fingering Numbers and MusicXML do); the tips are
kept in `self._tips` and `unpost` hides them.  `ToolTip(side="right")` puts the tip beside the menu so it does not cover the next item, and on the left when there is no room.
Items of the same label in other pop-up menus get the same line.  Not covered on purpose: the On/Off rows, the quantization sizes and the listening speeds (their parent item has a line).
`tests/test_menu_item_tips_372.py` fails when a menu item of `_build_menu` has no line or a line has no item.

### Two tests of the tab tips no longer assume where the tabs are (v22ze-373, 2026-12-15)

`tests/test_tab_tips_370.py` looked for tab 0 at the left edge of the notebook; on a Mac the tabs are centred, so macOS 3.9 and 3.11 found no tab there.  It now searches the tab row for a
point that is on tab 0.  A loose size check in `tests/test_menu_item_tips_372.py` was tidied at the same time.  No change to the program.

### Using the menus from the keyboard (v22ze-374, 2026-12-17)

`TkPopupMenu` keeps `_rowinfo` (one dict per visible row) and `_sel` (the lit row); `_set_sel` is the only place that lights a row, so the mouse hover and the keys cannot leave two rows lit.  The key logic is in plain methods
(`key_move`, `key_home`, `key_end`, `key_activate`, `key_right`, `key_left`, `key_escape`) that the tests call directly; `_bind_keys` only connects the keys to them.  `TkMenuBar` keeps `_items` (menu, label, name) and `_kb` (the name the
keys are on): `enter_bar`, `leave_bar`, `key_menu_step`, `key_menu_closed`, `_mnemonic`.  `_MENU_MNEMONICS` (above `TkMenuBar`) holds the Alt letters; they must be unique and each must occur in its name.  F10 works everywhere; Alt-tap and
Alt+letter are bound only off macOS, where Option+letter types characters.  The bar remembers the focus when it is entered and gives it back when the visit ends, unless a window the command opened has the focus.  Real key events are
not used in the tests (unreliable on the Mac and Windows runners), apart from one Linux-only check of F10.  If a window manager sends the menu a FocusOut that closes it early, look at `_on_map` (focus_force) and the bar's `_check_focus` first.

### Speech: the announcement layer (v22ze-375, 2026-12-17)

`speech.py` has no Tk.  It finds an engine (`find_engines`: espeak-ng, espeak, say on a Mac, Windows speech through PowerShell, spd-say, flite), builds the command (`build_command`; the text goes on standard input
where the engine allows it, otherwise after `--`/`-t`, and `clean_text` removes control characters and a leading dash), and runs one queue on one daemon thread (`Speaker.speak`).  A newer announcement drops the
older one (`interrupt=True`, the usual); `spd-say` is also sent `-C` because it hands the text to the server.  Settings are in `~/.midistudio_settings.json` under `"speech"` (`on` is never saved: speech is silent at
every start unless `start_on` or `--speech`).  Defaults come from the maintainer's ears: British eSpeak voice `en-gb`, 140 words a minute, word gap 4.  **gui.py** only decides WHAT to say and calls `_say(text)`
(a no-op when speech is off): the menu bar and popups (`TkMenuBar._set_kb`, `_open_at`; `TkPopupMenu._announce_row`, `key_read_help`, Alt+Right), `_wrap_message_boxes` (every `messagebox.show*`/`ask*` is read, which covers
about 99 call sites at once), opened/saved/undo/redo/play/stop, and the toggle (`_toggle_speech`: Alt+A and Ctrl+Shift+A, both with `bind_all`; Alt+A is not bound on a Mac, where Option+A types a character).
Setup > Speech… is `_speech_dialog`.  Tests use a fake engine (`tests/test_speech_375.py`); no test makes a sound.  **Later builds call `_say` too**: windows (Esc/Enter/focus), the main-window keys, tracks and note
editing.  Not done yet, on purpose: track-selected announcements (they belong with the main-window keys), a Windows-only download of eSpeak NG (the release has `espeak-ng.msi`; reuse the LilyPond download code),
singing (parked: see "Singing voice" above).  Add a module to `packaging/linux/stage_app.sh`, `lint.yml` and `build_windows.ps1` when it is added, as `speech` was here.

### Speech in windows, hints, and the key-signature fix (v22ze-376, 2026-12-18)

Every window already passes through `_toplevel_init_stay_on_top`; it now also binds `<Map>` (`_speech_window_mapped` -> `_speech_window_ready` after 200 ms), `<Destroy>` (`_speech_window_destroyed` -> "Back to ...", queued after
whatever was just said) and `<Alt-Right>` (`_speech_read_hint`; the main window has its own binding because a window's `<Right>` seek would otherwise also fire).  `_speech_window_ready` always installs the Esc / Enter keys
(`_dialog_keys`: only for a plain `tk.Toplevel`, only when the window has not bound the key itself, buttons found by their text in `_dialog_buttons`); only with speech on does it say "title window", the long labels
(`speech.window_text`; a window with more than 14 labels is not read out), move the keyboard to `speech.first_control` if nothing in the window has it, and say that control (`_SPEECH_STATE["skip"]` stops the first FocusIn
saying it twice).  `_on_focus_in` (bound with `bind_all`) says `speech.describe_widget(w)` for every later control; the name of a box comes from `speech.label_for` (the label to its left in the grid, or just before it when packed).
Hints: `ToolTip.__init__` keeps its text as `widget._hint_text`; `_hint_for_widget` falls back to the help registry (`_help_widget_topic`, tab text).  Setting `hints_auto` (Setup > Speech...) adds the hint to every name
spoken, menus included.  Floated panes and roll views are not read out in full (only plain dialogs are), and they keep their own focus.  **Key Signature**: `_set_key_signature(on_applied=...)` calls back when Apply is pressed
(Score Settings used to refresh its key line straight away, before the person had chosen); Apply now also marks the song modified (it only set an attribute of the program window, so the title showed no `*` and closing did not
ask about saving, though the key is written to the file).

### Speech fixes (v22ze-377, 2026-12-18)

Switching desktops (or Alt+Tab, or a menu closing) gives a window the keyboard focus back, and the control inside it fired `_on_focus_in`: the notebooks read out their tab names (heard as garbled speech).  A FocusIn on a Toplevel
or the main window now sets `_SPEECH_STATE["quiet"]` for 0.6 s, during which no control speaks; Alt+Up (`_speech_where`) says where you are instead of an automatic title (a title on every activation was too chatty: every closing menu
re-activates the main window).  Esc and a tap on Ctrl stop the voice (`bind_all` with add="+"; the small-window Esc goes through `_esc_press` because it returns "break").  The opening announcement is the first sentences only
(`speech.window_text`, 220 characters, whole sentences); Alt+Down (`_speech_read_window`) reads all of it.  **To find out what spoke:** start the program with `MIDI_STUDIO_SPEECH_LOG=~/speech.txt`; each spoken text is appended
with the time and the four nearest callers (`Speaker._log`); nothing is written otherwise.  Open: "File men" (the last word of an announcement sounds clipped): try `argv` instead of stdin for eSpeak, or a closing full stop, once the
maintainer's terminal test says which.

### Speech repairs (v22ze-378, 2026-12-19)

"File men": `espeak-ng --stdin` drops the end of text that has no line break (maintainer's test: `printf 'File menu' | espeak-ng --stdin` says "men"); `Speaker._work` now sends `text + "\n"`.
NameError at startup: the window hooks in `_toplevel_init_stay_on_top` named speech functions defined later in gui.py; windows mapped during import raised NameError for every Map/Destroy.  The hooks now go
through `_speech_late(name, ...)`, which looks the function up when the event fires and does nothing if it is not there yet.

### Window focus on Windows and macOS (v22ze-379, 2026-12-19)

CI showed that on Windows and macOS `win.focus_get()` right after a window opens returns the window itself, so `_speech_window_ready` found no control and read only the title and text.  The window itself (or any
non-control) is now treated as "nothing has the keyboard": the first control is chosen and given the keyboard, as on Linux.

### Piper engine (v22ze-380, 2026-12-19)

Piper (a local neural voice; no internet, no cloud) is the first engine tried when three things are present (`Speaker.engines`): the program (`find_piper`), a voice (`find_piper_model`) and a sound player (`player_command`).
Only the name `piper-tts` is searched for on the path: a plain `piper` is a mouse-settings program on Arch and starting it opens a window.  Other places: `/opt/piper-tts/piper`, `~/piper/piper`.  A voice is a `.onnx` file with a
`.onnx.json` beside it; the setting `piper_model` names one, otherwise the first `en_US*` (then `en_*`) file in `~/piper-voices` is used.  Each announcement is a `_PiperJob` (looks like a process to `Speaker`): Piper writes a
temporary .wav (`--output_file`), then the player plays it; `terminate()` stops whichever step is running, so Esc and a newer announcement work as with the other engines.  Speed maps to `--length_scale = 140 / speed`
(clamped 0.5..2.0; 140 is the voice's own pace).  Pitch, gap, volume and the eSpeak voice name do not apply to Piper.  Players: paplay, pw-play, aplay, play (Linux), afplay (macOS), PowerShell SoundPlayer (Windows).
Tested on EndeavourOS only (`yay -S piper-tts-bin`; voice `en_US-lessac-medium` downloaded from huggingface.co/rhasspy/piper-voices; 0.24 s for "File menu." on the maintainer's machine).  **Not yet done:** installing Piper on
Kubuntu, Windows and macOS (the Windows idea: a download step like LilyPond's, pinned checksums); the macOS and Windows players are untested.  Voice licences differ: check each before recommending one.
\n
### Keys for the main window (v22ze-381, 2026-12-19)

Few keys, because a person who cannot see the screen has to remember them: **F10** menus (existing), **F6 / Shift+F6** next / previous area, **Ctrl+K** find any command, **Ctrl+Tab / Ctrl+Shift+Tab** next / previous tab,
**F1** (speech on) reads the keys that work here, **Alt+Up** where am I (existing).  `_regions()` lists the areas F6 visits (playback buttons, score tools notebook `ScoreView._tool_nb`, score canvas, track list, mixer) that are on screen;
the area that holds the keyboard is found by walking up from the focused widget, so F6 after a Tab or a click continues from where the keyboard is.  The menu bar is not an F6 area: F10 is its key.  `_ctrl_tab` uses the notebook that
holds the keyboard, else the first visible one in the window; `_say` gives "<tab>, tab 2 of 5".  `_commands()` walks `TkMenuBar._items` / `TkPopupMenu._items` (and the toolbar buttons), so a command added to a menu is found by
Ctrl+K without any further work; `speech.filter_commands` keeps the commands that contain every typed word (names that start with the first word first).  The Find a command window is an ordinary Toplevel, so the window-opening
announcement applies (title, instructions, the text box).  Space no longer presses a focused button AND plays (`_key_is_for_control` in the root bindings; also Left / Right / Home while typing in a box or using a notebook or slider).
Choosing a track says its name, instrument, number of notes and muted / solo / armed (`_speech_track_selected`).  Button names: `speech.spoken_name` drops a leading picture and names the picture-only buttons ("Rewind to start").
A slider at 0 now says "slider, 0" (`clean_text(0)` was empty).  **Not yet done:** note-by-note reading and editing in the Score (the next big piece); F6 inside floated panes and other windows (F6 does nothing outside the main window); the tab keys do not work on the Score's note area.
Real-window behaviour of these keys is checked by stand-in tests only; the first run on a real desktop is the maintainer's.

### The guide for braille readers and screen readers (v22ze-382, 2026-12-19)

`docs/dev/build_user_guide.py` now writes three files from `USER_GUIDE.md` (the PDF, `MIDI-Studio-User-Guide.txt` via `pandoc -t plain`, `MIDI-Studio-User-Guide.docx` via `pandoc -t docx`) and
`docs/GUIDE-CHECKSUMS.txt` (SHA-256 of the three; the text file is hashed with plain line ends so every system gets the same sum).  Run it after editing the guide and commit all four.  The docx is deliberately **not locked**
(Word's protection is a courtesy that anyone can remove and can get in the way of reading software) and the Help items are **always visible**, not only with speech on (a braille-only user may never turn speech on).
Keep the guide friendly to the plain and Word versions: real headings (they are the navigation), no information only in a picture, and few tables.  The guide opens with *Start here: using the program without the screen*
(the keys, how the guide is organised, which file to use); keep its key list in step with the real keys.  `_open_guide_file(ext)` opens the file next to the program, else the copy on the project's web page.
The files travel with every package (stage_app.sh, the Windows installer and zip, the macOS bundle and zip, the release and dev-build uploads).
The Windows test for Piper compares paths with `os.path.normcase` (Windows reports the extension as `.BAT`).

### Windows start-up repair (v22ze-383, 2026-12-19)

Build 381 bound `<Control-ISO_Left_Tab>` (the name Linux gives to Shift+Tab); Windows and macOS do not know it, so `MidisoftStudio.__init__` raised `TclError: bad event type or keysym` and the program did not start there.
Only `tests/test_lyrics_edit.py` builds the real window, which is how CI found it; the stand-in tests of 381 could not.  **Rule:** any key bound in `__init__` goes through `_safe_bind` unless it is a name every system has
(`Control-Tab`, `Control-Shift-Tab`, `F6`, `Control-k` are fine; `ISO_*`, `KP_*` and other X11 names are not).  `tests/test_safe_bind_383.py` checks the helper and that no `ISO_` name is bound outside it.

### Enter on buttons, and choices said aloud (v22ze-384, 2026-12-19)

Tk buttons answer only Space.  `_enter_presses_button` is bound to the classes `Button` and `TButton` for Return and KP_Enter (returns "break", so a window's own Return binding for its OK button does not also run): Enter
presses the button that has the keyboard, in every window including Tk's own message boxes.  `_speaking_box` (used by `_wrap_message_boxes`) says title, words, then `speech.box_phrase`: the choices, which is selected and how
to choose.  A small window with 2 to 5 buttons and nothing to type (`speech.choice_buttons`) says "Choices: ..." after its first control, and its keyboard starts on the button Enter would have pressed (`_dialog_buttons`).

### Plainer names, Escape closes, screen layout (v22ze-385, 2026-12-19)

The main button row says "Piano roll", "MIDI actions list", "Play selection", "Record" and "Metronome click, on/off" (`speech.TOOLBAR_NAMES`, used when the button's parent has `_midi_toolbar`).  `_dialog_keys` now covers every
Toplevel: a plain window with no Cancel / Close button, and the roll, list and lyrics windows (subclasses), close on Escape through their own close handler (`_close_window`); floated panes (`_pane_shell`) are left alone so
Escape never docks them.  Help > Describe the screen layout shows (and with speech on, says) `speech.LAYOUT_TEXT`; the same words are on the guide's Start-here page: **keep the two in step when the window changes.**
Alt+A waits 0.6 s before "Speech on" so the first words are not clipped.

### The concept of operations (2026-12-19)

`docs/CONOPS.md` is the standard for use without sight: who it is for, a session step by step with what is done and not, what the program must say, the open question of its own voice against a screen reader (section 7), the ordered gaps, and the tester's keyboard-only list.
Update its status marks when a build changes them; run section 9's list before a release. This document-only change leaves the program version at 22ze-385.
