# Audit Finding Practice

A voice role-play for audit seniors and managers: communicate an audit finding to someone at a fictional client (Harbor Ridge Manufacturing) and agree on next steps. A coach briefs each meeting, gives hints on "coach", and feedback on "done". Built on the same engine as the DCPA26 booth practice pilot.

- `index.html`: the page (three.js toon shading, ink outlines, blinks, audio-driven mouth, fade between characters)
- `chars/*.glb`: characters reused from the DCPA26 pilot until the audit cast has its own models (conference badges hidden by the page)
- `vendor.js`: three.js and the ElevenLabs client, bundled
- ElevenLabs agent: **Audit Finding Conversation Practice** (`agent_2901m9nz1nk2ewg9gj345d47s6cn`), a copy of the pilot agent with its own prompt, voices and `set_persona` tool

| Persona id | Character | Model | Finding |
|---|---|---|---|
| controller | Dana Ortiz, controller (defensive) | nina | No independent review of manual journal entries |
| cfo | Greg Hollis, CFO (minimizes) | paul | 480K inventory obsolescence adjustment |
| owner | Walt Becker, owner and CEO (anxious about the bank) | dale | Debt covenant falls to 1.16 vs 1.20 |
| staff | Megan Cho, staff accountant (made the error) | jess | 38K of stale bank reconciling items |
| committee | Elaine Marsh, audit committee chair (wants the bottom line) | rachel | Overall results briefing (always last) |

To swap in a new model, export it to `chars/<name>.glb` and change `CHAR_OF` in `index.html`. The persona ids must match the `set_persona` tool's list in ElevenLabs.

## Sales conversations (`sales/`)

A second role play on the same engine and character library: the learner is a sales associate at a fictional store and helps four shoppers who have the wrong idea about a product. Live at `/sales/`. It has its own ElevenLabs agent, **Sales Conversation Practice** (`agent_3701m9ry6qxnfcprjpkzcs3286gg`), with its own `set_persona`, `show_followups` and `show_scorecard` tools, so changes to it never touch the audit agent.

| Persona id | Customer | Model | Product |
|---|---|---|---|
| ebike | Henry Lawson, retired shop teacher | henry | Strider C1 e-bike |
| airfryer | Tasha Greene, ER nurse with twin teens | tasha | CrispWave air fryer |
| camera | Carol Whitfield, retired librarian | carol | Porchlight Duo camera |
| feeder | Ben Carter, lab tech with a beagle | ben | PawTime dog feeder |

After each conversation the coach grades seven skills from 1 to 4 (`show_scorecard`), which the page shows above the spoken feedback with the outcome (sold, next step, no sale) and how many of the customer's three wrong ideas were cleared up.
