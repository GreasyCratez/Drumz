# GreasyCratez Drumz 0.2.0

![Drumz](docs/screenshots/drumz.png)

A real drum kit for Akai MPC standalone, with the whole kit on the screen to play. Four kits, recorded hit by hit. Mix
their drums into a kit of your own, and let the drummer come late. By GreasyCratez. MIT;
the recordings have their own free licences (below).

## Status (honest)

- 0.2.0 was tested on an MPC Key 61 (MPC OS 3.11.0.12). Everything under "Measured" was measured on a PC.
- Playing two drums at once on the screen needs an MPC that reports two fingers; that is untested.
- Not implemented: no own samples, no grooves, no separate outputs, no MPE.

## Play

- **Screen (PLAY):** tap any drum or cymbal. Softer towards the edge of a drum. The struck piece lights up or swings.
  - Snare: the head; the far rim = rimshot; the near rim = side stick (a sweep on the Brushes kit).
  - Hi-hat: near = closed, middle = half open, far = open. The foot pedal is on the left.
  - Ride: the middle is the bell.
  - Brushes: stir on the snare with one finger.
  - **?** shows what each spot plays.
- **Pads (A01 to A16 = notes 36 to 51):** the General MIDI drum map, or "Kit Order" on FEEL.

| Pad order | A01-A04 | A05-A08 | A09-A12 | A13-A16 |
|---|---|---|---|---|
| Standard | kick, side stick, snare, soft snare | rimshot, floor tom, closed hat, floor tom | hat pedal, mid tom, open hat, mid tom | high tom, left crash, high tom, ride |
| Kit Order | kick, snare, closed hat, open hat | side stick, rimshot, hat pedal, half-open hat | floor tom, mid tom, high tom, soft snare | left crash, right crash, ride, bell |

- Pads that start lower (A01 = note 29): A01-A06 play open hat, mid tom, high tom, left crash, ride, right crash, then the kick is on A07. Lower notes repeat those six.
- Above the pads: 52 china, 53 bell, 54 half-open hat, 55 and 57 right crash, 59 ride. 35 is a second kick.
- Closing the hat stops the open one. Leaning on a cymbal's pad stops it (needs poly aftertouch). MIDI CC 4 is the hat pedal.

## Pages

| Key | Page | What is there |
|---|---|---|
| PLAY | PLAY | the kit; Kit, Tune, Damp, Room |
| DRUMS | DRUMS | level, tune, damp, pan of kick, snare, hi-hat, high tom |
| DRUMS (2nd) | TOMS | the same for mid tom, floor tom, crashes, ride |
| MICS | MICS | close, overhead and room microphones, room length; kick and snare tone; reverb |
| TONE | TONE | punch, sustain, squash, drive; tone; tape; width and volume |
| FEEL | FEEL | the screen, the dynamics, the hi-hat, the pad order |
| BUILD | BUILD | swap single drums for those of another kit; late and drunk hits |
| FEEL (2nd) | PADS | your own pad layout |

36 programs, level matched: 28 over the four kits, 3 dry sixties soul kits, 3 more for jazz, 2 with a late drummer.

## Your own pad layout (PADS)

Like setting keys in a game: tap a drum's tile (it turns red), then hit the pad you want for it. The two pads swap, so nothing
gets lost. Tap another tile to change your mind; a wait ends by itself after 10 seconds. **Reset All** goes back to stock.

- Saved with your project, and programs do not change it.
- A new Drumz track starts with the pads you set last (`pads.dat` in the plugin folder). Replacing that folder forgets it;
  projects keep their own.
- Projects made before this keep the stock pads.

## Your own kit, and a late drummer (BUILD)

- **Swap:** kick, snare, rim + side stick, toms, hi-hat, crashes, ride and china can each come from any of the four kits. "As Kit" follows
  Kit on PLAY, so Kit still changes everything you have not swapped. A swapped drum wears its own kit's finish on the screen.
- **Late:** how long after the pad a drum plays, up to 120 ms, for kick, snare, hi-hat, toms, crashes (with china) and ride.
- **Drunk:** every hit late by its own chance: 36 ms on average at 100 %, 85 ms at most. **Sway:** the whole drummer drifts up to 60 ms behind
  the beat and comes back, over about eight seconds.
- Hits only ever come late, never early. This counts for taps on the screen too.
- There are no period studio recordings in here: the soul programs are these four kits, damped, dry, narrow and on tape.

## Projects made with 0.1.0

They open and sound the same: nothing was moved or changed, and everything new starts off. Checked against the released 0.1.0 with its 28
programs, 24 saved states and automation of the Kit knob: every sample is identical (`tests/compat.py`).

## Measured on a PC (tests/probe.cpp)

- 633 hits, 17 sounds a kit, each with a close, an overhead and a room layer; no hit is repeated twice running.
- One kit is in memory at a time: 68 to 80 MB, a mixed one at most 81 MB (about twice that for a moment while the kit changes, if the MPC has room). On disk all four: 114 MB.
- A kit unpacks in 0.2 s on the PC. An MPC will take longer; the old kit plays on until then.
- CPU on the PC: 0.7 % of a core for a full beat, 3.5 % with every voice busy and tape and drive on. Not measured on an MPC.
- The touch map agrees with the picture at every one of 8,540 points tried.

## Install

Copy the folder `GreasyCratez - VST - Drumz` into a `VST2 Plugins` folder on a drive of your MPC. The MPC needs MPC OS
3.10.1 or later, and External plugins switched on: Preferences → Enhancements (Beta) → Enable Enhancements and External
Plugin Support. It is an instrument, so it does not run on the MPC Sample.

## Build

`python tools/build_all.py`. The kit files and the pictures are made once and kept in the project. To make them again:
`tools/make_kits.py` (needs the decoded recordings), and with Blender `tools/render_kit.py` then `python tools/cut_kit.py`,
and `python tools/panel_paint.py` then `tools/render_plates.py -- --all`.

## Changes

- **0.2.0**: new page PADS: put each drum on the pad you like. New page BUILD: swap single drums between the kits, late hits, Drunk and Sway. Eight new programs. Older projects are unchanged.
- **0.1.0**: first public release.

## Contact

Found a bug? Open an issue here with the plugin version, your MPC model and MPC OS version.
Anything else: [support@greasy.wtf](mailto:support@greasy.wtf). New releases and announcements:
[Discord](https://greasy.wtf/discord). Made something with it? We love being tagged:
[X @GreasyCratez](https://x.com/GreasyCratez) · [Instagram @greasy.wtf](https://instagram.com/greasy.wtf) ·
[Reddit u/GreasyCratez](https://www.reddit.com/user/GreasyCratez/),
or post it in #show-and-tell on [Discord](https://greasy.wtf/discord).
All GreasyCratez plugins: [greasy.wtf/cratez](https://greasy.wtf/cratez) and [mpcplug.com](https://mpcplug.com).
The plugins are free. [Leave a tip](https://ko-fi.com/greazy).

## Licence

Code, pictures and programs: MIT, Copyright (c) 2026 GreasyCratez. Fonts: Barlow Semi Condensed and Titillium Web (SIL Open Font
License, see `tools/fonts/`).

Recordings (details and changes in [Content/Kits/CREDITS.txt](Content/Kits/CREDITS.txt)):

- **Studio:** [DRSKit](https://github.com/sfzinstruments/DrumGizmo.DRSKit) by the DrumGizmo team (Lars Muldjord, Bent Bisballe Nyeng)
  and Jes Eiler of DRSDrums, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), changed.
- **Big Rock, Brushes:** [Big Rusty Drums](https://github.com/sfzinstruments/karoryfer.big-rusty-drums) by Karoryfer Samples, CC0.
- **Jazz:** [Virtuosity Drums](https://github.com/sfzinstruments/virtuosity_drums) by Versilian Studios and Karoryfer Samples, CC0.
