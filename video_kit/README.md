# Reel Florida daily tip video kit (@fishing4513)

Makes one animated 1080x1920 TikTok video: **hook → 3 tips → fixed app CTA**.
Voice: ElevenLabs voice **Mike Mills** (`voice_id x2Mp3WLNhBEjiIBi4a4f`, model `eleven_v4`).
The CTA voice is pre-recorded in `assets/cta_voice.mp3` ("Save this post and follow for more tips! Caught a king? Share your catch in the Reel Florida app, link in bio. Learn from Florida anglers, and let's build this community together.") — never re-generate it.
**No music.** Sound effects only (already mixed quietly by the script).

## Daily steps
1. Pick today's species: `topics.json[(days since 2026-12-24) % len]` (Istanbul date). Each entry has a `species`, an `idea` and the `fish` photo for the hook.
   **No-repeat rule (Mohammed's):** a fish species is never posted again until 10 different species have been posted after it. The list holds 26 different species in a fixed order, so following it keeps that rule. Never swap in another species that is already in the list nearby.
   If that species' photo is missing from `assets/`, skip forward to the next species in the list whose photo exists, post that one, and tell Mohammed which photo is missing so he can add it.
2. Web-search the idea to get **accurate** Florida facts (baits, tides, seasons, FWC rules). Never invent regulations; if a tip involves size/bag limits, say "check FWC" instead of numbers.
3. Write `spec.json` (schema below). Keep it short and punchy:
   - hook: 2 short lines (top white, bottom coral), ≤ 22 characters each.
   - each tip title ≤ 28 characters, sub ≤ 40 characters.
   - voice_sections: 4 strings (hook, tip 1, tip 2, tip 3). Hook 1–2 sentences (~6 s spoken); each tip 1–2 sentences (~3–4 s). Say the tip naturally (e.g. "First, fish the incoming tide. Moving water gets them feeding."). Don't put a colon pause inside a section.
   - The hook must NOT mention the app; the CTA does that.
4. ElevenLabs: `creative_generate_speech` with prompt = `"[energetic] " + " ... ".join(voice_sections)`, `voice_id x2Mp3WLNhBEjiIBi4a4f`, `model_id eleven_v4`, `generations_count 1`. Call it ONCE (it spends credits; never retry). Poll `creative_get_flow_run_status` until done, then `creative_get_generations` → download `preview_url` with curl to `tips.mp3`.
5. `python3 make_video.py spec.json tips.mp3 out/<slug>.mp4` (~2–3 min). Optional preview frames: add `--preview 1.0 6.0 ...`.
6. Check 3–4 preview frames (hook, each tip) for overlapping/cut-off text; fix the spec and re-render if needed (re-rendering is free, voice is reused).
7. Send the mp4 + a caption (TikTok caption + 6–8 hashtags, mention "link in bio").

## spec.json
```json
{
  "slug": "redfish-incoming-tide",
  "hook": {"top": "Redfish", "bottom": "won't bite?", "fish": "redfish"},
  "tips": [
    {"label": "TIP #1", "title": "Fish the incoming tide", "sub": "Moving water = feeding fish",
     "visual": {"type": "tide", "direction": "in", "label": "Incoming tide"}},
    {"title": "Go at first light", "visual": {"type": "clock", "hour": 6, "label": "Dawn bite"}},
    {"title": "Stay quiet", "visual": {"type": "compare", "bad": "Loud trolling motor", "good": "Push pole / drift"}}
  ],
  "voice_sections": ["Redfish won't bite? Try these three tips.", "First, fish the incoming tide. Moving water gets them feeding.", "Second, go at first light, before the boats.", "Third, stay quiet. Drift in instead of running the motor."]
}
```
`label` defaults to "TIP #n". `sub` is optional (a green check also pops for non-compare/checklist tips).

## Visual types (use 3 different ones per video)
| type | fields | shows |
|---|---|---|
| `tide` | `direction` in/out, `label` | water level rising/falling + arrow |
| `clock` | `hour` (0–23), `label` | clock spinning to the time |
| `pin` | `label`, optional `x`,`y` (0–1) | map with mangroves, pin drops |
| `compare` | `bad`, `good`, optional `bad_img`,`good_img` | red ✗ vs green ✓ |
| `big` | `value` (e.g. "20 lb", "3 ft"), `label` | big number counting up |
| `hook` | `label`, optional `bait` image | hook dropping on a line |
| `checklist` | `items` (2–4 short) | items tick in |
| `photo` | `src` image, `caption` | photo card |
| `fish` | `name` image, `label` | fish swimming (cutouts) or photo card |

## Images (`assets/`)
Swimming cutouts (fish/*.png): `king_mackerel`, `redfish`, `mangrove_snapper`, `pompano`, `sheepshead`.
Photo cards: `fish/snook.jpg`, `fish/grouper.jpg`, `fish/permit.jpg`, `fish/pinfish.jpg`,
`baits/live_shrimp.jpg`, `baits/cut_bait_on_hook.jpg`, `baits/bucktail_jigs_colorful.jpg`, `baits/bucktail_jig_pink_green.jpg`, `baits/jig_lures_set.jpg`, `baits/sand_fleas_group.jpg`, `baits/sand_flea.png` (cutout).
Only show an image that is truly that species/bait. If a correct image is missing, use a drawn visual (tide/clock/pin/compare/big/hook/checklist) instead.

## Slides days (TikTok photo carousel)
The daily task alternates: **even** days since 2026-12-11 (Istanbul date) = video (steps above), **odd** days = slides.
Slides need no voice and no ElevenLabs credits.

1. Same species pick (`topics.json[(days since 2026-12-24) % len]`, same no-repeat and missing-photo rules) and the same web research. Never invent FWC limits; say "check FWC".
2. Write `slides.json` (schema at the top of `make_slides.py`): a cover (2 lines, ≤ 18 chars each) and **5 tips**, one tip per slide.
   Each tip has a `title` (≤ 30 chars), a `body` (≤ 110 chars, one or two short sentences) and a picture that MATCHES what the slide says (Mohammed's rule, no slide without one):
   - a bait slide → `img` of that exact bait (`baits/live_shrimp.jpg` …);
   - any other tip → an `emoji` that fits it (☀️ sunny day, 👀 look for tails, 🎯 cast ahead, 🤫 stay quiet, 🌙 night, 🌊 waves/surf, 🪝 hook, 🎣 rod, 🌬️ wind, 🌡️ water temp, ⏰ time) or a drawn `icon` (clock, tide, pin, wind, temp, check, cork).
   Never a random or reused photo. The cover names the species and shows its true photo. Don't use `fish/permit.jpg` (it looks like a jack).
   Set `"cta"`: the ending slide takes turns between `"catch"` ("Caught one? Post your catch in the Reel Florida app") and `"bite"` ("Today's bite score + the best time to fish your spot"). Both show the real app screenshot `assets/app_screen.jpg`. Pick `"catch"` when `(days since 2026-12-11) // 2` is even, else `"bite"`.
   App rule: a tip about weather, wind, tides or water temp ends its body with a short line such as "Track tides in the Reel Florida app."
3. `python3 make_slides.py slides.json out/<slug>/` → `01.jpg … 07.jpg` (1080x1350) + `contact_sheet.png`. Look at the contact sheet and fix any text that is cramped or cut off.
4. Send every jpg in order, plus caption (same rules as video) and a pinned comment. Remind him to add a trending sound in TikTok when posting.
