# Character model spec (Meshy cast)

Reference character: **Grace with hands** (`chars/grace_h.glb`), test link
https://schmidfr-bot.github.io/audit-finding-practice/?look=meshy&who=all&hands=1

This is the full list of what makes a character move and look alive, with the current settings, so the same model can be applied to Henry, Ben, Carol, Dale and future characters. Updated 2026-12-20 (PR 52 state).

Where things live:
- Build scripts: `tools/grace_base.py` (clean up and shrink the Meshy model), `tools/grace_rig.py` (face shapes, eyeballs, arm skeleton). Per-character settings: `tools/<name>_base.last-args`, `tools/<name>_rig.last-args`.
- Motion: `index.html` (functions `idleLife`, `faceLife`, `armLife`, `armGesture`, `mainPoint`, lip sync in `addAlignment` / `visemeAt`).
- Every setting below marked `?x=` can be tried live by adding it to the link (for example `&brows=1.8`).

---

## 1. Source picture and Meshy settings

| Item | Setting |
|---|---|
| Picture (Gemini) | Full body or waist down to mid-thigh, facing camera, arms slightly away from the torso with background between, hands open, neutral face, lips closed with level corners, soft natural lip colour, eyes open |
| Prompt template | `graphics/meshy/gemini-prompt-v3-hands.txt` (glossy eyes, skin sheen, side light) |
| Meshy | 7.5 High Detail, Ultra 2K geometry, texture Meshy 7 at 4K |
| Keep | Meshy's original eye picture (it becomes the iris of the real eyeballs) |

## 2. Base build (`grace_base.py`)

| Setting | Grace with hands | Purpose |
|---|---|---|
| scale | .658 | Eye spacing about x ±.030 m (sizing rule for all characters) |
| top, dy | 1.765, -.058 | Place the head height |
| ratio, factor | .3, 3 | Decimation (fewer points, same look) |
| cut_z | .86 | Cut the legs off below the frame |
| tex_col | 4096 | Keep colour at 4K, since the face is a small part of the picture |
| bake | 0 | Only use 1 for fine cloth patterns (Carol); check earrings, glasses, cheeks after |

## 3. Face rig (`grace_rig.py`, shape keys)

| Key | What it does | Grace settings |
|---|---|---|
| jawOpen, mouthWide, mouthRound, mouthPress, mouthFV | Mouth shapes for lip sync | lip_z 1.5698, lip_x .025, lip_curve .0003 |
| Soft mouth edges | Inner lip edge gets its own points, rolls in, lip-coloured band | rim_split 1, rim_dz 0, rim_roll .3, feather_in 1, feather_col [.5,.3,.3], cav_y .0095, cav_h .005 |
| blink | Both lids meet on one curve; lash band rigid | eyeballs 1, lid_low 1.6335, lid_top 1.6462, lid_meet .15, lid_taper 4 mm |
| browUp | Brow lift, soft depth edge | brow_soft 1, brow_amp .004 |
| smile | Soft smile, slight eye narrowing | |
| headNod, headTurn, headTilt | Head moves on the neck, body stays | |
| breath | Chest rise | |

Rule: if a dark rim shows around the open mouth, lower lip_z in .0007 steps.

## 4. Eyes (real eyeballs)

| Element | Setting | Notes |
|---|---|---|
| Eyeballs | eyeballs 1, eye_x .0305, eye_z 1.640, eye_R .015 | Sphere fitted to the painted eye, set back .8 mm |
| Iris | iris_r_fix .0069, iris_col [.17,.085,.05], eye_dark .0075 | Iris painted from Meshy's eye colour |
| Gloss | clearcoat material | Wet look |
| Eye contact | EYE_AIM .14 (`?aim=`) | Irises slightly low so she looks at the lens. On these eyes a positive value looks DOWN |
| Micro-darts (saccades) | ±.01 across, ±.004 up/down, every .45-1.35 s while talking (.9-2.5 s idle), eased at rate 12 (about .25 s) | Small and smooth, not jerky |
| Glances away | 20% of eye moves while talking, 10% idle; only to the side or slightly down | Back to the viewer after .9-1.8 s |
| Blink rate | every 1.4-4 s (about 22 a minute) | 360 ms soft blink, closes in the first 36%, slower opening |
| Blink extras | 30% chance with a glance away; 35% chance at a full stop | |
| Lid rest | LID_REST .04 (`?lids=`; .14 was the earlier relaxed look) | Lids nearly fully open (Frank 2026-12-20, from the main-point still) |
| Lid variation | Drifts every 2.5-7.5 s: wider 30%, normal 50%, heavier 20% | Opens fully when the brows lift |
| Smile eyes | Lids narrow by 10% of the smile | Upper-face engagement |

## 5. Brows

| Trigger | Amount |
|---|---|
| Stressed word (louder than her recent average) | Lift on about half of them, .35-.65, at least .9 s apart |
| Question mark | .85-1.1, starts 450 ms before the "?", with a head tilt .55-.8 (2-3 degrees) |
| Exclamation | .7-.95 |
| Gesture nod | .3 x the nod (main point: .5) |
| Rest | BROW_REST .5 (`?browrest=`, 0 = old face): brows held a little raised, which opens the eyes; lifts add on top (max 1.4) |
| Strength | BROW_GAIN 1 (`?brows=`; 1.8 shown in the brows demo) |

## 6. Head

| Motion | Setting |
|---|---|
| Idle sway (head) | Nod period 7.3 s, tilt 8.3 s (about 1.5 degrees), turn 13.1 s (about half a degree). No shrug |
| Idle sway (whole body) | Side lean about .25 degree (9.5 s and 5.3 s waves), turn about .35 degree (12.7 s). Stays on while she talks (Frank 2026-12-20: keep as is); ?fast=1 fades it out instead |
| Talk nod | Follows loudness (x.01) |
| Stressed-word nod | On about 3 in 4 stressed words (voice jumps .14 above its recent average), size .018 x .6-1.1 at random, fades in about .2 s (Frank 2026-12-20: "a bit more nodding") |
| Gesture nod | Timed to the top of the hand gesture (x.03) |
| Nod strength | NOD_GAIN 1 (`?nods=`) scales stressed-word, gesture and punctuation nods; head follows at rate 7 |
| Main-point nod | 2.2 x wider |
| Punctuation nod | "!" adds a small nod when no main point fires |

## 7. Breathing

| Setting | Value |
|---|---|
| Period | 4.2 s, smooth in and out (chest shape key) |
| Runs | Always, including while talking |

## 8. Mouth and lip sync

| Setting | Value |
|---|---|
| Source | Word timings (ElevenLabs alignment) turned into mouth shapes, plus loudness |
| Lead | Mouth moves 60 ms before the sound |
| JAW_GAIN | 1.5 (`?jaw=`); 2 used in demo videos |
| MOUTH_MAX | 1.5 |
| Style | Subtle by default (Frank), no teeth |

## 9. Arm, hand and finger skeleton (`grace_rig.py` option `arms`)

Bones per side (L = her left): upper arm, elbow helper, forearm, hand, knuckles (fing1), mid-finger (fing2), under a body root. The body keeps its face shape keys while also being skinned.

| Joint | Position (Grace, metres) | Notes |
|---|---|---|
| Shoulder S | [.145, -.03, 1.47] | |
| Elbow E | [.203, -.043, 1.255] | Helper bone takes half of the forearm turn (needed for any joint that turns more than about 45 degrees) |
| Wrist Wr | [.258, -.079, 1.097] | Must sit just under the cuff, NOT at the knuckles, or the palm tears when it turns |
| Fingertip T | [.285, -.09, 1.0] | Finger bend axis runs wrist to tip |

| Setting | Value | Purpose |
|---|---|---|
| in_deg | 0 | Never lower Meshy's arms with weights; lower them with the shoulder bone instead |
| arm_x, pit_z, chest_x | .15, 1.31, .115 | Which points belong to the arm |
| blend_e, blend_w | .05, .03 | Soft blend across elbow and wrist |
| thick, thick_in, thick_smooth | .003, 3.0, 6 | Fuller sleeve, inner side x3 (was 2.2; Frank saw background between arm and side, 2026-12-20) |
| thick_up | .009 (was .005) | Extra fullness on the upper arm |
| fingers k1, k2 | .36, .58 | Knuckle and mid-finger lines (fraction wrist to tip); thumb left out |

## 10. Arm motion

| Element | Setting |
|---|---|
| Rest | ARM_REST -16 degrees at the shoulder (`?rest=`), forearm back out 5 degrees (`?elb=`), arms beside the hips |
| Idle drift | Out from the body at most 2 degrees (more opens a gap at the armpit). Small random shifts every 5-13 s idle, 2.5-6.5 s while talking; ARM_AMT 1 (`?arms=`, 0 = still) |
| Fingers | Relaxed curl 14 degrees (`?curl=`), slow drift ±7 degrees every 2-8 s |
| Variations | palm (weight 3, the original), small [-2,0,0,-32,0,32,-4,0,-45,0] (3, hold x.6), offer [-9,0,0,-58,0,22,-6,0,-80,-8] (2, hold x1.1, hand forward palm up), settle [-4,0,0,-50,0,38,-12,0,-15,8] (2, palm in, one hand only), lift [-5,0,0,-60,0,44,-2,0,-75,-6] (1, higher and across, one hand only). `?gest=` plays only one |
| Variety rules | Never the same variation twice in a row; never the same hand three times running; hold x.8-1.2 at random; the nod with a gesture is .5-1.1 of normal and skipped 25% of the time (brows follow the nod) |
| Gesture pose "low" (palm) | [-3,0,0, -48,0,42, -4,0,-70, -3]: shoulder, elbow, hand (x,y,z degrees) and extra finger curl. Hand comes up to the sweater hem, palm turns open (40% of the turn done by the forearm) |
| Timing | Rise in about .4-.55 s (springs 6.2 shoulder, 5.4 elbow, 4.6 hand, 3.8 fingers; x1.7 while rising), hold .5 s at the top (`?hold=`), back down in about 1 s |
| Trigger | Only while she talks: on a stressed word once 5-14 s have passed since the last one (or 4 s later without one) |
| First answer | Her first answer in each meeting always gets a gesture with a clear nod (x1-1.2), .5-1 s after she starts, without waiting for a stressed word; if she stops first, it carries to her next answer (Frank 2026-12-20) |
| Answering | Counts as still talking until 1 s of quiet, so pauses between words don't restart the wait |
| Left palm | On palm-up moves her left hand turns 25 degrees further open and fingers straighten 5 degrees (`?lpalm=`; Frank 2026-12-20) |
| Which arm | Right 45%, left 35%, both 20% |
| Main point | Both hands, big nod, strong brows, 1.4x hold; fires on "!" at most every 12 s |
| Off switches | `?bend=0` no gestures, `?pose=low` holds the pose, `?beat=7` brings back the small bounce |

## 11. Framing and look

| Setting | Value |
|---|---|
| Camera | (0, 1.44, 1.46) aimed at (0, 1.33, .04); `?zoom=` changes distance |
| Bottom fade | VEIL_Y .855 |
| Skin sheen | .4 (`?sheen=`) |
| Lip gloss | .6 (`?lips=`), LIP_AT [half width, lip line height, half height] per model |

## 12. Steps to apply this to a new character

1. Gemini picture with the v3 hands prompt, then Meshy with the settings in section 1. Save the GLB to Downloads.
2. Base build: copy `graceh_base.last-args`, set scale so the eyes sit at about x ±.030, set cut_z below the frame, keep tex_col 4096.
3. Measure the face with `facemap.py` and `probe3.py`: lip line, eye centres, lid heights, brow height.
4. Rig build: copy `graceh_rig.last-args`, replace the face measurements, then set the four arm joints (S, E, Wr, T) from the new model. Check the wrist is at the cuff, not the knuckles.
5. Check stills: open mouth (dark rim), blink closed, brows up, both gesture poses, armpits and inner sleeve at rest.
6. Add the model to the page tables: MESHY cast, EYES, LIP_AT, VEIL_Y, camera.
7. Make a voiced test video (as in `graphics/meshy/grace-talking-paragraph.mp4`) and compare with Grace.

Things that don't carry over automatically: the joint positions, face heights and iris colour are measured per model; everything in sections 4-8 and 10 (timing, rates, amounts) carries over unchanged.

## 14. Applying v1 to a new model (Randall, 2026-12-21)
Steps that worked for Randall (Meshy Ultra 4K, full body, arms hanging at the sides):
1. Base (`tools/randall_base.last-args`): scale so the eyes sit at about x ±.031 (here .744), `bake 1` for the herringbone tweed, `tex_col 4096`, `cut_z .70` (cut well below the fingertips so the hands are never in the bottom fade).
2. Measure the face on a facemap (lip line, corners, eye whites, lids, brows) and the arms with horizontal slices: the gap between torso and arm at each height, and the arm centre per height. Joints: S where the upper-arm line meets shoulder height, E about 54% of the way to the wrist, Wr just under the cuff, T toward the fingertips. Knuckles k1 .38, mid-finger k2 .65 of the hand length.
3. Rig (`tools/randall_rig.last-args`): new option `arms.arm_x_tab` [[z, x], ...] gives the torso/arm boundary per height (a jacket flares at the hips, so one arm_x doesn't fit); pit_z = armpit height. Sleeve fill kept light (thick .0015, thick_in 2, no thick_up) because a jacket sleeve is already full; jaw .0055 for a bearded face.
4. Page: `HAND_RIG[model]` holds the per-model arm numbers the rig prints (fing = curl axis, fax2 = elbow-to-wrist direction, rest = shoulder angle that brings the arms to the sides, elb). Plus LIP_AT, VEIL_Y, camera. Darker skin gets a lower default sheen (.25) and lip gloss (.45); the sheen mask (r - b, r in linear colour) already covers it.
Test link: ?look=meshy&who=randall (owner meeting, Roger's middle-aged male voice). All hands-test behaviour is on.
5. Eye clean-up options (added for Randall after Frank's close-up notes, 2026-12-21):
   - `eye_R` big enough that the ball's cap reaches both corners of the opening (Randall .017). Otherwise the outer corner shows a dark gap.
   - `eye_recess` (default .0008; Randall .0004).
   - `eye_clean` {band .0025, lash .003, blur 3}: leftover painted eye white on the lids takes the nearby skin colour, so the lids show no white or brown rim. The painted lashes are blurred into a soft, even line.
   - `ball_back` .003: the eyeball has its own blink key and slips back as the lids close, so no white peeks through at the corners or along the closed line.
   - `iris_on_ball` 1: the iris is drawn at the ball's centre, not where Meshy painted it (high and a little outward). With the page's eye aim .14 he then looks straight into the camera.
   - Page `HAND_RIG.randall_h.rest` -10, `elb` 4: arms a bit closer to his sides.
   - Page `HAND_RIG.<model>.base` {R: [9], L: [9]}: a resting pose of each arm's own (upper, fore, hand: x, y, z degrees as in ARM_POSES), so the arms don't mirror each other (Frank). Randall: R [-1,2,0, 0,0,0, 0,0,-14] (a touch out, back of the hand turned forward), L [1,-1,0, -6,0,3, -3,0,5] (forearm a little bent). Don't bend a resting forearm forward more than about 5 degrees: it uncovers a flat patch of jacket that the arm hid in the scan.
   - Randall's resting face is calmer than Grace's (Frank: eyes "a bit intense"): page LID_REST .2 and BROW_REST .15 for him (Grace .04 / .5). Shots graphics/meshy/randall-relaxed-eyes.jpg.
   - Randall lips (Frank: "opening is sharp edges, should fade out"): rig rim_roll .5, feather_in 1, feather_band 1, feather .5, feather_col [.2,.08,.08]; page gives his inner lip band (vertex colour < 1) a plain matte lip colour [.39,.19,.12] that the vertex colour fades to dark (the scan was streaked grey-blue there, which read as a hard light line). Eyes 'more relaxed': LID_REST .3, BROW_REST .1.
   - Randall mouth (Frank: sharp edge against the dark inside looks odd): rig band_nrm 1 (inner lip bands face forward and are lit like the lips) and feather_col [.28,.13,.11]; page MOUTH_C randall_h [.12,.045,.04] (dark warm red inside, ?mouthc=r,g,b). Options shot graphics/meshy/randall-mouth-options.jpg (now / soft / soft + ?jaw=1).

### Randall: darker lips (2026-12-21)
Page only, Randall only: `uLipDk` (LIP_DARK, default .45, `?lipdark=`) multiplies the lip area (LIP_AT) and the inner lip band by (1 - LIP_DARK), so the lips blend into the dark mouth inside. His lip gloss default is now -.6 (`?lips=`; negative = rougher than the scan, so the lips look matte), and LIP_AT randall_h is [.033, 1.568, .013] so the lower lip stays covered when the jaw opens. Grace has uLipDk 0 (unchanged). Known: a thin pale ridge on the lower lip's top edge comes from the Meshy texture.

### Randall: softer edge into the mouth (2026-12-21)
- grace_rig.py option `feather_lip` {w, amt}: grey vertex-colour darkening on the lip fronts within w of the lip line, growing to amt at the opening (quadratic), so the lip fades into the mouth instead of stopping at a hard line. Randall: w .006, amt .8. Also `uv_pull` .002 for Randall (rim and band sample lip colour above/below the pale painted seam, which removes the pale ridge on the lower lip).
- Page: grey vertex colours (equal r, g, b) inside the lip area are treated as lip darkening, not as inner band (`grey` term; only where uBandM is 1, so Grace is unchanged). Randall's inner band colour is now [.25,.12,.08] and his mouth inside MOUTH_C [.06,.022,.02] (darker, so the darkened lip edge melts into it).

### Randall: lip colour in the texture, steady relaxed lids (2026-12-21)
- grace_rig.py option `lip_paint` {mul [r,g,b], hw, hh, dz}: recolours the lips in the colour picture (multiplier blended by a soft ellipse round the lip line), so the lip colour is real paint with its detail, not a dark layer in the page. Randall: mul [.5,.47,.47], hw .031, taper .85, edge [.75,1] (stays inside the lip line at the corners), inner .9 over inner_w .007 toward inner_col [.16,.07,.06] (painted gradient into the mouth); masks dilated + blurred to fill sampling gaps. Page LIP_DARK default 0; feather_lip amt .25.
- Page: LID_WIDE (lid drift toward wide, Randall .25, Grace 1) and LID_BROW (how much a brow lift opens the lids, Randall .3, Grace 1), so his relaxed lids hold during dialogue.

### Randall: lips reverted (2026-12-21)
Frank asked to go back to the lips before any page darkening: chars/randall_h.glb from PR 60's first state (rig_M args, no feather_lip, uv_pull or lip_paint), lips gloss .45, LIP_AT [.031,1.5705,.0085], band colour [.39,.19,.12], MOUTH_C [.12,.045,.04], LIP_DARK 0. The steady relaxed lids (LID_WIDE, LID_BROW) stay. The lip_paint, feather_lip and uv_pull options remain in grace_rig.py for later.

### Randall: soft lip opening, take 2 (2026-12-21)
- Causes of the hard edge at wide openings: the pale painted ridge on the lower lip, a bright flat inner lip band, a cut 90 degree corner at the lip edge, and the jaw key reaching 1.45 on loud syllables (face.jawOpen up to .97 x JAW_GAIN 1.5).
- Rig: new `rim_round` (.0018 m: the lip front within that distance of the cut bends back on a quarter circle into the mouth), rim_split 0 and band_nrm 0 (smooth normals over the rounded edge), lip_depth .008, uv_pull .0035, feather .8, lip_paint {mul [.8,.76,.76], hw .031, taper .85, edge [.75,1], inner .7, inner_w .005, inner_col [.14,.06,.05]} (gentle painted darkening toward the opening).
- Page (Randall): lips gloss .15, BAND_C [.21,.1,.06] (?bandc=), BAND_E [.8,.35] (?bande=: the rim keeps the lip colour, the band colour takes over deeper in), MOUTH_C [.07,.03,.025], JAW_MAX 1.1 (?jawmax=) caps the jaw key.
- Talking stills: /tmp/rnd/rec3.mjs (face close-up, frames with jaw above JMIN, jaw.txt log).

### Randall: right arm in, hand in front (2026-12-21)
HAND_RIG.randall_h.base.R is now [-7,-5,0, -5,0,55, 0,0,0]: shoulder a little forward and in, forearm turned 55 degrees across the body (fore z), only 5 degrees of forward bend (more uncovers the flat jacket patch). The base pose now fades out as a gesture lifts the forearm (weight 1 - |pose fore x| / 25), so rest and gesture don't add up. ?baseR= / ?baseL= (9 numbers) try other resting poses.
