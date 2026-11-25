# Credits & rights — "Alex Hormozi: The Comeback" (60 s, 9:16)

## Picture
| Asset | Source | Rights / status |
|---|---|---|
| Hormozi stage talk (purple set), Q&A (navy set), desk (white studio) | Client-supplied clips from Hormozi / Acquisition.com channels (`assets/footage/`) | **Third-party copyright (Acquisition.com).** Clearance for reuse is the publisher's responsibility. Their burned-in captions are cropped out; the clips are re-framed and graded. |
| Motion graphics, typography, timeline, diagram, chart, portfolio cards | Original, built in code (`project/render.py`) | Original work, no third-party assets |
| "Gym Launch", "Prestige Labs", "ALAN", "Acquisition.com" | Set as plain type (Anton), **not** logos | Company names used editorially. No logo files used. |

## Sound
| Asset | Source | Rights / status |
|---|---|---|
| Voiceover | ElevenLabs `eleven_v4`, library voice **"Atlas – Deep, Gravelly Narrator"** (generated on the account's **free plan**) | ElevenLabs' free plan is for non-commercial use and requires attribution. **Upgrade and regenerate (or re-download under a paid plan) before commercial or monetised use.** Check ElevenLabs' current terms. Not a clone or imitation of any real person's voice. |
| **Music (current mix):** "A Good Man with a Broken Heart" | Client-supplied file (a 240p YouTube download via vidssave.com, AAC 128 kbps). Composer/publisher not identified in the file. Re-cut on its own bar grid (`project/music_track.py`). | **Rights unknown, likely copyrighted.** Expect a Content ID claim, muting or a block on Instagram/YouTube unless it is licensed or royalty-free with attribution. Confirm the source and licence before posting. |
| Alternate score (drone, plucks, pulse, build, resolution) | Original, synthesised from scratch (`python3 audio.py --music synth`) | Original. No samples or library music, so no licence needed. A fallback if the track can't be cleared. |
| Sound effects (impacts, whooshes, risers, ticks, heartbeat, debris) | Original, synthesised (`project/audio.py`) | Original. No licence needed. |

## Fonts
- **Anton** by Vernon Adams, SIL Open Font License 1.1 (Google Fonts), used for display type
- **Inter** by Rasmus Andersson, SIL Open Font License 1.1, used for captions and kickers

## Tools
ffmpeg/x264, Skia (skia-python), NumPy/SciPy, faster-whisper (caption word alignment), ElevenLabs (voice).

## Fact sources consulted
On-screen claims follow Hormozi's own published timeline and Acquisition.com's own pages. The early losses (both "lost everything" events) are **self-reported** and have no independent verification.
- Acquisition.com: founder bio and firm page (Gym Launch, Prestige Labs, ALAN; 2021 sale of Gym Launch + Prestige Labs at a $46.2M valuation): https://acquisition.com/bio-alex, https://acquisition.com/firm
- Inc., "Behind the Brand with Alex Hormozi": https://www.inc.com/bryan-elliott/behind-brand-with-alex-hormozi.html
- Maxim, "How Gym Mogul Alex Hormozi Built a $100 Million Business": https://maxim.com/partner/how-gym-mogul-alex-hormozi-built-a-100-million-business
- Young and Profiting (transcript), "From Soul-Sucking Job to $100M in Revenue": https://podcasts.happyscribe.com/young-and-profiting-with-hala-taha/yapclassic-alex-hormozi-from-soul-sucking-job-to-100m-in-revenue
- The Game, Ep 880 "How I Lost Everything Twice and Kept Going": https://metacast.app/podcast/the-game-with-alex-hormozi/Nhx5RXdz/how-i-lost-everything-twice-and-kept-going-rachel-hollis-interview-ep-880/wqw3pVAZ
- My First Million, "I Lost Everything Twice… Then Made $26M In 18 Months": https://www.globalplayer.com/podcasts/episodes/7Drj711
- "Alex Hormozi – A Case Study": https://dannypasquantonio.substack.com/p/alex-hormozi-a-case-study
