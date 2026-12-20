# MIDI Studio: concept of operations for use without sight

*Draft 1, 2026-12-19. Written for the maintainer, for testers, and for the teachers and transcribers who may recommend the program. Plain language on purpose.*

## 1. Purpose

MIDI Studio turns a MIDI file into readable music, plays it, and helps tidy it. This document describes how a person who cannot see the screen uses it from start to finish, what the program must say and do at each step, what works today, and what does not. It is the standard we build and test against. A feature is not finished for this purpose until a person can use it with the keyboard, hearing the result, without the mouse.

## 2. The people it is for

- **The audio-first student.** A 4th grader who reads some braille music on a notetaker with a single line of braille cells but prefers to learn by ear. Needs to hear a piece, one measure at a time and slowly, and to find his place again. Probably uses the program with an adult nearby, and may not run a screen reader.
- **The older student and future musician.** Wants to work independently: open, listen, correct, save. Likely already uses a screen reader (NVDA, JAWS, Orca or VoiceOver).
- **The transcriber or teacher of the visually impaired.** Receives print music and prepares braille music by hand. Needs to check a piece quickly by ear, and to have the guide in a form her braille tools open (text or Word).
- **Sighted helpers and the maintainer.** Must be able to use and test the same program without it getting in their way.

## 3. What a person already has

- A keyboard. Often a braille notetaker. Sometimes a screen reader, sometimes not.
- A computer on Windows, Linux or macOS. No internet is needed for anything the program does. Nothing is sent over the internet, and no cloud or hidden service is used for speech.
- A voice that is already on the computer (the Windows voice, eSpeak NG on Linux, `say` on a Mac), or Piper (a local voice) when someone has installed it.

## 4. The idea

There are three ways to take in the program, and a person may use more than one:

1. **The program's own voice** (Alt+A, or Ctrl+Shift+A). It reads menus, windows, choices, track names and messages, and answers "where am I" on request.
2. **A screen reader.** The person's own, with their own voice, speed and braille settings.
3. **Braille**, through the screen reader (a notetaker or display), and through the text and Word versions of the guide.

The rule behind all three: **give the person's tools the information, and never require sight.** Whatever the screen shows must be reachable and nameable by keyboard, and what changes (playing, a chosen track, a toggle) must be said.

## 5. A typical session, step by step

Status: **done** (built and tested), **partly**, **not yet**.

1. **Start the program and turn speech on.** Alt+A says "Speech on" and the key to turn it off. *Done.* The program starts silent each time; a setting can start it on. *Done.*
2. **Learn the layout.** Help ▸ Describe the screen layout says what is where. F1 says the keys that work here. *Done.*
3. **Open a piece.** Ctrl+O, choose a file in the file window, Enter. File and message windows say their title, their text, their first control and their choices. *Partly:* the operating system's file window is used; how well it speaks depends on the system.
4. **Hear it.** Space plays and stops, and says "Playing" and "Stopped". F6 moves to the playback buttons, which have plain names; Enter or Space presses one. *Done.*
5. **Find the track.** F6 to the track list, Up and Down; each track says its name, instrument, number of notes, and muted, solo or armed. *Done.*
6. **Move through the piece and hear a measure.** Left and Right move by a measure while playing. Reading a measure aloud (note names and lengths) and stepping note by note in the Score. *Not yet.* This is the largest gap.
7. **Change something.** Everything reached through the menus (Ctrl+K finds any command by typing part of its name). *Done for menus and windows.* Choosing and editing single notes in the Score. *Not yet.* The roll, list and lyrics windows: Escape closes them; their insides have not been surveyed for keyboard use. *Not yet.*
8. **Save and leave.** Ctrl+S says "Saved <name>". Quit asks about unsaved work with its choices said. *Done.*
9. **Recover from trouble.** Errors and messages are spoken with their choices; Escape stops the voice and closes a window. *Done.* Focus after a window closes returns to the main window and "Back to <title>" is said; whether focus lands on the control the person left has not been checked. *Partly.*

## 6. What the program must say (the standard)

- Every control has a **name**, said when it gets the keyboard. A button with only a picture gets a spoken name ("Rewind to start", never "button, button, button").
- **State** is said with the name: on or off, selected, "2 of 5", a slider's value, including zero.
- **A window** says its title, its main text, its first control and, when it is a choice, the choices and which one Enter takes.
- **Change is announced**: playing, stopped, saved, undone, a track chosen, a tab changed.
- **Position on request**: Alt+Up where am I, Alt+Right the hint for this control, Alt+Down all the text in the window. Hints are never forced.
- **Quiet by default** when the person has not asked for speech, and never chatter: a newer announcement replaces an older one, and Escape or Ctrl stops it.
- **Keys are few and consistent**: F10 menus, F6 areas, Ctrl+K any command, Ctrl+Tab tabs, F1 the keys. Anything else is reachable through Ctrl+K.
- **Nothing depends on colour, position or the mouse.**

## 7. The open design question: our voice, or the screen reader's?

A blind Linux user wrote recently (a public forum post, 2026) that applications should give their information to the screen reader and **not speak through their own synthesiser**, because people already have voices, speeds and braille set up the way they like. We take that seriously. It is right for ordinary desktop programs.

Our situation differs in one important way: the toolkit we use (Tk) exposes almost nothing to screen readers on Linux, and little elsewhere, so a screen reader alone hears little from this program. The program's own voice is therefore the only reliable output, and it is what the audio-first student needs (he may not run a screen reader at all).

For people who do use a screen reader, two voices talking at once is worse than either. So:

- **Option A (today):** our voice only. Simple, works for everyone without a screen reader. Collides with a screen reader.
- **Option B:** add a setting "Speak through: this program's voice / my screen reader / nothing". Where a screen reader offers a way to receive text from a program (for example NVDA's controller library, VoiceOver, Orca's remote interface; each must be checked before use), our announcements go there, and braille displays show them too.
- **Option C:** expose the program properly to accessibility interfaces (a toolkit change; very large; not planned).

**Recommendation:** keep A, build B for the screen readers that support it, starting with NVDA on Windows and Orca on Linux, and warn once when speech is turned on while a known screen reader is running. This is a decision for the maintainer.

## 8. Gaps, in order of how much they block the session

1. Note-level access in the Score (read a measure aloud, move note by note, choose and change notes).
2. The roll, list and lyrics windows by keyboard (survey first).
3. Screen-reader and braille output (section 7).
4. Focus return after windows close; the operating system's file window.
5. Voices on macOS (untested), Piper on Windows and macOS, and installing Piper on Linux for people who are not at ease with a terminal.
6. Braille music (BRF) output: wanted only if the transcriber says it would help her.

## 9. How we know it works

**Automated.** Each build runs the full test suite on Linux, Windows and macOS. New keys are checked in a real window as well as in stand-ins; a repair in December 2026 followed a key name that Windows and macOS refuse.

**By a person, each release.** One tester, keyboard only, with speech on and the screen turned off or covered, does this list without help, and writes down where they got stuck, what was said, and what they expected:

1. Start the program and turn speech on. 2. Open a MIDI file. 3. Play it and stop it. 4. Choose the second track and say what it is. 5. Open Setup ▸ Speech and change the speed. 6. Use Ctrl+K to open the User Guide as text. 7. Make one change (for example, mute a track). 8. Save under a new name. 9. Close every window. 10. Quit, answering the question about unsaved work.

A step the tester cannot finish is a bug, however small. Reports from testers who cannot program are welcome and useful: what they did, what was said, what they expected.

**Testers.** The transcriber's coworker and his older student; the audio-first student with an adult; any blind musician. The README says how to report.

## 10. Out of scope

- Voices that need the internet, or any voice that sends the person's music or words anywhere.
- Singing voices (parked).
- Turning the program into a text-only program: the screen stays, for sighted helpers, shared screens and people with some sight.
