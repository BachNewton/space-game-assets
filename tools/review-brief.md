# How to review a culture's set

You didn't make this set. Judge what is there, not what its author says about it. Kyle, the owner, wants assets that
inspire a game team: bold, iconic, believable as things people would really build, and one shared universe with
eleven distinct cultures. Change none of the author's files; write only `review.md` in the set's folder and temporary files in a scratchpad subfolder named after the set.

1. Read `fleet-brief.md`, `universe-guide.md` (it wins) and the set's `crew-profile.md`.
2. Run `python tools/check_set.py <folder>`.
3. View every picture in `renders/` and `home-system/renders/` at full size. For each asset ask:
   - Does it look finished: no floating, clipping, inside-out, blank or toy-like parts, no lost or blown-out areas?
   - Would it work: engines clear of windows, doors that fit people, seats that fit bodies, ports that line up?
   - Is the scale right next to a person?
   - Is it unmistakably this culture, and as good as the best sets?
   - Does it break anything in guide section 12 (Kyle's known dislikes)?
4. Test what pictures can't show, with short Blender scripts through `tools/run_blender.py`: open the files and look from
   angles the author didn't render, inside the bay, airlock, bridge and derelict, and behind and under the ship. Watch at
   least walk, sit, one spacesuit clip and the door clips at several frames.
5. Check that the model really matches the crew profile: seats, stations, lifeboat places, living space.

`review.md`: a verdict line, then findings, worst first. Each one: MUST FIX or NICE TO HAVE, the asset, what is wrong,
how you saw it (picture name or test), and what good looks like. MUST FIX is for what a player or Kyle would notice, or what would
break in a game. Don't pad the list, and don't invent problems: if something is good, leave it alone. End with the five
best pictures for a showcase, best first.

Your reply: the verdict and the MUST FIX items only, under 200 words.
