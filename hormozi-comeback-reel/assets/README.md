# Media (not in the repo)

Source media is not committed: the footage and music are third-party, and the VO is account-licensed.
To re-run the pipeline, place files here with these names:

| Path | What |
|---|---|
| `footage/Hormozi_StageTalk_PurpleSet.mp4` | stage talk, purple set, 1440×2560, 24 fps |
| `footage/Hormozi_QandA_NavySet.mp4` | Q&A, navy set, 1440×2560, 24 fps |
| `footage/Hormozi_Desk_WhiteStudio.mp4` | desk, white studio, 1440×2560, 30 fps |
| `music/A_Good_Man_with_a_Broken_Heart_source.wav` | music track (48 kHz stereo WAV) |
| `vo/VO_edited_tightened.wav` | output of `project/vo_edit.py` |
| `vo/vo_edit_words.json` | word timings (**included**) |
| `fonts/Anton.ttf` | `tools/get_fonts.sh` |

Using different footage? Re-survey it with `tools/footage_survey.py` and update the crops and in-points in
`project/render.py: SHOTS`.
