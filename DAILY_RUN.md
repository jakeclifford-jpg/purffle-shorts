# DAILY_RUN.md: the daily Tiny Histories run

Settings live in `daily.json`. Change `shorts_per_day` to go from 1 to 2 a day.
The look and the render steps are in TASTE.md (section 11 is the approved recipe). This file covers the order of
work and the approval gate.

## Rules that never change
- **Nothing posts without Jake's OK.** Each Short is sent to the project chat. It goes to Buffer only after Jake
  says yes in words about that Short. Silence is not a yes. A yes covers only the Short it answers.
- **Family-friendly only** (TASTE.md section 9). The story gate and `taste.check_script()` must both pass.
- **Budget:** about 205 Higgsfield credits per Short. Stop and ask if the balance drops below 3 Shorts' worth
  or one Short would go over 260.

## Each day
1. **Pick the story.** Take the top unused pick Jake chose from the latest shortlist
   (`/mnt/project-files/tiny-histories/story-gate/shortlist-NN.md`), or refill the queue with
   `purffle-shorts stories --count 8 --queue` (the story gate on PR 1 rejects anything not family-friendly; it needs
   an LLM key and Wikipedia access). Log it in `episodes/USED.md` so it's never made twice.
2. **Script.** 200–280 words, 30–36 scenes, hook split over 2–3 short shots, ending on a payoff line.
   `taste.check_script()` must return no problems. Save it as `episodes/epNN-<slug>.json`.
3. **Voice and timing.** ElevenLabs v4 Callum, one take, then faster-whisper scene timing (`timing.json`).
4. **Character sheets**, then **first frames** (8 jobs at a time), then a contact-sheet QA. Redo anything with
   a leaked or wrong character.
5. **Clips:** Grok 1.5 Lite, 720p 9:16, 6 jobs at a time.
6. **Assemble:** `python scripts/higgsfield_assemble.py <dir> --fix "Whisper=Script" --out epNN.mp4`.
7. **QA** against the TASTE.md section 10 checklist. Spot-check 12 frames and the caption spellings.
8. **Upload** the MP4 to Higgsfield (media_upload, PUT, media_confirm) to get a public link.
9. **Ask Jake:** post the link in the project chat with the title, description and credit cost, and ask
   for his OK.
10. **On his yes:** upload the link to Buffer (`upload_asset` url), then `create_post` to the YouTube channel
    with `youtube.type = short`, the title, `categoryId = 27` (Education), `madeForKids = false`,
    `isAiGenerated = true`, mode `addToQueue`. Report the post back in the chat.

## Title and description
- Title: under 60 characters, the hook as a question or a claim ("The dad who waited at the payphone").
- Description: 2 sentences of story with no spoilers for the twist, then 3 hashtags (#history #truestory #shorts).
