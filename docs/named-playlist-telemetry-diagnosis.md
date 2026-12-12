# Named-playlist selection and independent Alexa telemetry

## Scope and conclusion

Initial investigation for Kanban `t_1c0d6568`, 2026-12-11. Source-only work; no music
commands, speaker playback, account/provider changes, installation, service
restarts, commits, merge, or publication were performed by this worker.

John's report that the wrong music (Mika) was audible is the playback outcome.
HA's conflicting radio metadata is not authority over that report. The exact
Amazon-side reason for the wrong selection remains unproven. The implemented
repair is to the observation/evidence boundary, not a claim that Amazon now
selects the right playlist or that live HA telemetry has been repaired.

## Evidence and boundaries

### Commands reached Alexa without a transport rewrite

The music profile's read-only SQLite history records supported-tool requests:

- `Play the playlist 70s French Pop Essentials on Apple Music`
- `Play the playlist Duos français les années 70 on Apple Music`

The Echo 5th Right history retrieved with `ha_get_state` contains those exact
summaries with empty response strings, at 12:31:24.270 UTC and 12:32:23.467 UTC.
An empty history response is neither a success nor a rejection receipt.
Some later session rows repeat earlier tool history; do not count those as new
physical dispatches without independent command history.

The actual DJ path is the native `music_playback_dispatch` plugin in
`music-preferences/plugins/music_playback/__init__.py`. It forwards the supplied
command as a subprocess argv value to the sole
`ha_conversation.py --script play_alexa_media` helper. In this repository,
`plugins/voice_stack/ha_conversation.py::_async_play_alexa_media` sends that
string unchanged as `media_content_id` with `media_content_type: custom`.
The legacy playlist constructors in `music.py` and `music_routing.py` construct
the same spoken form, but they are not evidence that these particular DJ tool
calls went through that resolver.

Before edits, SHA-256 comparisons showed source and installed copies of
`ha_conversation.py`, `playback_verification.py`, and `music_routing.py` were
byte-identical. This was not an installed-versus-source drift incident in those
files. No installed copy was changed.

### Spoken name resolution is not an Apple playlist-ID operation

Published alexapy 1.40.1 (`alexapy/alexaapi.py`, `run_custom`, lines 845–875)
sends `Alexa.TextCommand`, `skillId=amzn1.ask.1p.tellalexa`, `text=text`.
Its documentation describes running what one can say to Alexa. Current Alexa
Media Player development source (`media_player.py`, custom-media branch) calls
`run_custom` asynchronously. These are external reference implementations,
not proof of the exact dependency version running on HAOS.

References read without executing the downloaded code:
`https://pypi.org/pypi/alexapy/json` (the published 1.40.1 wheel) and
`https://raw.githubusercontent.com/alandtse/alexa_media_player/dev/custom_components/alexa_media/media_player.py`.

Consequently, a catalog playlist URL/ID is not transmitted by this supported
path. The explicit `on Apple Music` suffix is part of a natural-language request,
not a structured binding to a catalog object or subscription storefront.
Do not replace the sole supported transport with an unreviewed alternate API,
claim that adding a playlist ID to spoken text will work, or invent an Alexa
playlist-identity field.

Apple's official support page, `https://support.apple.com/en-us/119922`, confirms
Alexa support for Apple editorial playlists and library playlists, and documents
the explicit `on Apple Music` suffix. It does not establish that either of these
particular spoken names resolved correctly or recommend a playlist-ID command.
Thus blanket claims that Alexa cannot play editorial playlists are unsupported.

The device history also contains a Music DJ skill launch before the playlist
requests. This makes skill/session context a hypothesis worth checking, but
neither a launch nor an empty response proves interception. No native skill
request envelope or resolved Amazon media ID was available here to establish
which handler/provider selected Mika.

### Availability was not established for the linked subscription

DJ inspected public US and French Apple Music pages. During this investigation,
read-only GETs of the same stable IDs in the Swedish public storefront returned
HTTP 200:

- `https://music.apple.com/se/playlist/70s-french-pop-essentials/pl.38e8e6f933d647c2b9f4551d64df331b`
  — current public title: `’70s French Pop: Essentials`.
- `https://music.apple.com/se/playlist/duos-fran%C3%A7ais-les-ann%C3%A9es-70/pl.b69bdcf00cfc4f9493b8374093990d1b`
  — redirects to `duos-français-des-années-1970`, same stable ID.

This weakens the hypothesis that these playlists simply have no Swedish public
page. It does NOT prove the linked Apple subscription country, entitlement,
Alexa name resolvability, full tracklist, or physical selection. The current
localized title differs from the earlier spoken name; that is a candidate
ambiguity, not a demonstrated root cause. No account settings were changed.

### Media state and command history are independent feeds

The same read-only Echo query reported:

- `state: playing`, title `SR P3`, artist `Vi älskar ny musik`;
- duration zero, position three;
- media-position timestamp `2026-12-11T12:32:35.622637+00:00`;
- HA entity `last_updated: 2026-12-11T12:42:35.355516+00:00`;
- the last playlist summary above, with no response.

Important ordering: 12:32:35 is AFTER the 12:32:23 command. Do not falsely
present this incident as an already-before-dispatch media timestamp. It is an
unchanged, untrustworthy snapshot at the later query, and does not identify the
audible selection. A replay holding the reported radio snapshot constant while
advancing correlated command history reproduces the observer's loss of detail:
it formerly returned no observation, ending as `no_fresh_playback_evidence`.
The replay is a deterministic boundary test, not a captured pre-dispatch state.

The existing verifier already refreshes `alexa_media.update_last_called` and
`homeassistant.update_entity` within its bounded poll. Adding another playback
command or claiming that refresh was missing would be unjustified. A successful
refresh request cannot guarantee fresh Amazon player data. The live HAOS source
read was not completed: SSH has no `python3`, and the subsequent read-only file
copy was approval-gated. That gate was not bypassed. The exact installed AMP
version and upstream reason for stale player data remain unverified.

## Ranked hypotheses and disposition

1. **Alexa name/context resolution selected another object:** plausible; exact
   commands reached history, but no resolved media identity was returned. Not
   proven, and no speculative command rewrite was installed.
2. **Independent/stale media telemetry obscures the result:** supported by the
   unchanged media clock and conflicting physical report. Reproduced evidence
   classification defects are repaired below; the live feed itself is not fixed.
3. **Storefront mismatch/unresolvable localized name:** possible; public SE pages
   exist, but the account storefront and Alexa compatibility remain unknown.
4. **Active skill interception:** possible context, no affirmative evidence.
5. **Our helper corrupted/dropped the playlist command:** contradicted by exact
   history summaries and unchanged command forwarding in source.

## Source repair

`plugins/voice_stack/playback_verification.py::observation` now:

- refuses to verify song/album/artist/genre selection using an explicitly
  before-dispatch media-position timestamp, even with fresh command history;
- rejects malformed/naive supplied media timestamps as inconclusive rather than
  treating history freshness as media freshness;
- distinguishes `stale_media_telemetry`, `invalid_media_timestamp`, and
  `command_observed_no_media_change`, retaining the observed-command fact and
  relevant media timestamp without claiming playback or playlist identity;
- preserves explicit correlated Alexa rejection precedence, another-command
  isolation, bounded polling, later fresh-media recovery, and no automatic replay.

Missing/null media timestamps preserve the existing changed-media plus correlated
history behavior. No baseline is fabricated. A fresh timestamp alone is never
identity evidence. The playlist `False` in `_matches_selection` remains deliberate:
track metadata does not uniquely identify a playlist. It is not a stub to replace
with success or a title guess. Track membership would be supporting evidence,
not unique identity; absence from an incomplete tracklist proves nothing.

## Separate guard defect and source ownership

The music-profile guard in the music-preferences repository scans serialized
arguments for `ha_conversation.py`, `play_alexa_media`, or
`music_playback_dispatch` on arbitrary tools. Read-only `delegate_task` goal/context
that mentions those symbols therefore triggers a playback denial. Incident
message rows 4027, 4070, and 4102 preserve these denials; preceding calls explicitly
requested read-only diagnosis. Installed and source guard code were inspected,
not disabled or bypassed.

An in-memory, registration-only reproduction of the source pre-tool hook also
returned `action: block` for an inert `delegate_task` diagnosis mentioning
`music_playback_dispatch`, and no directive for equivalent diagnosis text without
that symbol. No child was actually launched by this reproduction.

Follow-up `t_1f850eed` is assigned to the discovered `coder` profile, dependent on
this task, in the owning music-preferences repository. Its scope is a narrow,
source-only repair with public-hook regression tests and preserved direct-playback
blocks, not a blanket delegation/execution exemption. Production remains unchanged.

## Verification

Interpreter: `/home/john/.hermes/hermes-agent/venv/bin/python`.

- Initial focused baseline: 26 passed.
- RED: explicit stale-history/media regressions reproduced false song/genre
  verification and missing playlist freshness diagnostics. After correcting the
  fixture's UTC timing, the corrected regression was independently run against
  `git show HEAD:plugins/voice_stack/playback_verification.py`: all three cases
  failed on the original code.
- RED: exact held-radio/new-history regression failed (`None` observation).
- RED: seven malformed timestamp cases failed before their repair.
- Final focused command:
  `python -m pytest tests/test_playback_verification.py tests/test_alexa_dispatch_receipt.py -q -o addopts=''`
  — 40 passed. Includes stale → fresh/rejection/timeout poll paths, timezone
  offsets, unchanged-radio diagnosis, and no playback endpoints during polling.
- Canonical full command `python -m pytest -q -o addopts='' tests/`:
  769 passed, 1 failed, 2 subtests passed. The failure is the existing, unmocked
  `TestTTSEngine.test_edge_tts_synthesize`: its external Edge TTS CLI received
  Microsoft HTTP 403. No speaker playback is part of that test.
- Full offline-compatible run with the optional CLI absent from PATH:
  `HERMES_VOICE_CACHE="$PWD/.pytest_cache/voice-cache" PATH=/usr/bin:/bin /home/john/.hermes/hermes-agent/venv/bin/python -m pytest -q -o addopts='' tests/`
  — 769 passed, 1 skipped (optional Edge TTS integration), 2 subtests passed.
  This is not a successful live Edge TTS test.
- Added-line static scan: no credential assignment, shell injection, dynamic
  execution, unsafe pickle, or formatted-SQL patterns. `git diff --check` passes.

## Remaining gates

Human source review is required. No deployment/restart or speaker test is
currently authorized. Resolving the wrong-selection root cause requires a scoped,
user-approved observation that links Alexa's actual resolved object/handler to
what John hears, plus linked-storefront verification if necessary. Do not replay
old requests, assume a new public title works, or count these source tests as
physical playlist success. A stale radio snapshot must never override John.

## Resumed investigation after the failed post-update physical test

This section supersedes earlier unknown-installation/live-telemetry statements,
not the original evidence. Between runs John authorized a verifier-only trial
and an Alexa Media Player (AMP) update plus HA restart. The board receipts record
AMP 5.24.1, pinned AlexaPy 1.40.0, and cleared SR P3 metadata. The renewed scope
permits read-only investigation and demonstrated source repairs, NOT playback,
another installation/restart, account changes, merge or publication. This resumed
worker performed none of those live operations.

### New evidence: the requested playlist is still not playing

John's post-update physical test failed: `Mysterious Girl` by `Peter Andre`,
not French 1970s music. The DJ receipt reported changed playback with unverified
selection; John explicitly confirmed the wrong heard identity. A fresh read-only
HA query in this run independently returned:

- state `paused`, title `Mysterious Girl`, artist `Peter Andre`;
- `media_album_name: John’s Station`;
- locale `en-us`, connected Bluetooth `null`, source `Local Speaker`;
- exact last-called summary `Play the playlist 70s French Pop Essentials on Apple Music`;
- last-called timestamp `1797001247839`, empty last-called response;
- media-position timestamp `2026-12-11T15:03:11.030394+00:00`.

Do not treat the later paused snapshot as the original dispatch-time snapshot.
The station label supports the station/fallback hypothesis; it does not prove
whether Alexa resolved the request to that station, resumed it, or another
command intervened. No resolved handler/media ID is exposed in this snapshot.

A read-only GET of the Swedish catalog page's `MusicPlaylist` JSON-LD reports
99 tracks and embeds 99 track entries. None is named `Mysterious Girl`; the page
contains neither that title nor `Peter Andre`. Its first three titles are
`Le mal aimé`, `Et si tu n'existais pas`, and `Une belle histoire`. This is a
current public catalog comparison, not a historical snapshot or linked-account
entitlement check. Apple's official support page still explicitly supports
editorial playlists. The blanket explanation “Alexa cannot play editorial
playlists” remains unsupported.

### Trace through actual AMP and its pinned dependency

Read-only remote SHA-256 of `/config/custom_components/alexa_media/media_player.py`
matches the inspected official 5.24.1 release copy:
`6135c46c8af9ccfe090f410f96a4b0db57ff0c3ff197d54f32c8f148332497eb`.
Its custom branch, lines 2175–2198, passes `media_id` unchanged to `run_custom`,
with device customer ID and queue delay. It does NOT use its generic music-provider
branch. Consequently, the helper's use of `media_content_type: custom` is not
accidentally hitting AMP's `music` branch (which has unrelated TTS semantics).

The published **pinned 1.40.0** AlexaPy wheel was inspected, rather than assuming
the previously inspected 1.40.1 was deployed. `run_custom` (lines 845–875) uses
`Alexa.TextCommand`, `skillId=amzn1.ask.1p.tellalexa`, and the exact `text`.
`send_sequence` (718–796) uses the device locale, with a default only if absent.
`run_behavior` (626–715) queues intact nodes and posts a behavior preview; no
playlist-specific rewrite or automatic station fallback appears in those methods.

Pinned source discovery: `https://pypi.org/pypi/alexapy/1.40.0/json`, wheel
`alexapy-1.40.0-py3-none-any.whl`, member `alexapy/alexaapi.py`.

An isolated execution of only the inspected `run_custom` and `send_sequence`
methods with fake device/account objects and a capture-only `run_behavior`
confirmed exact text, `en-us` locale, no structured music provider or playlist ID,
and **zero transport calls**. This replay is pinned-dependency reference evidence;
the actual imported AlexaPy file in HA Core was not accessible from the SSH addon
shell, so byte-for-byte installed dependency equality is not claimed.

The replay also demonstrates an upstream defect: `run_custom` accepts but does
not forward `customer_id` (nor `extra`) to `send_sequence`, so the login customer
is used. That is a falsifiable household-account hypothesis, NOT established as
this incident's cause: whether the device owner and login customer differ, and
which owns the linked Apple subscription, remain unknown. No account IDs, tokens,
or credentials were collected or changed. Patching the voice helper cannot repair
an ignored upstream argument without widening the supported transport contract;
no alternate provider operation was introduced.

Read-only source/installed comparisons confirm the sole supported helper and
the trial verifier are currently identical in both locations:

- `ha_conversation.py`: `5ce2d582d83616c4514e53ef4562b24c59f74b620794c13e8fc1445da654dfbc`;
- `playback_verification.py`: `b9ef36fc74011358bbf83d07dc7a0e397afb3b949068eb8f5e51edb8c8b92a8b`.

HA exposes one automation, `automation.hermes_reply_to_alexa`, currently `off`;
the listed script entities show TV/briefing helpers, no named-playlist handler.
This weakens that specific HA-automation interference hypothesis. It is not a
complete audit of Amazon skills, routines or all possible external controllers.

### Ranked hypotheses and the blocked observation boundary

1. **Alexa/Apple natural-language resolution or station resume:** strongest
   current candidate. Exact text reaches history; a station label and wrong track
   are now visible. Distinguish resolution from resume using the expanded Amazon
   activity response and existing AMP/AlexaPy command/player logs for the failed
   turn. No arbitrary title rewrite can be justified yet.
2. **Household customer mismatch:** the pinned library demonstrably drops the
   supplied customer ID. Prediction: device owner and login/Apple-link owner
   differ. Read-only owner-equality/link-owner evidence is required before calling
   this causal; do not copy credentials or switch accounts to test it.
3. **Locale/storefront/name ambiguity:** `en-us` is a real device preference, not
   evidence of an incorrect locale or US Apple storefront. Public SE availability
   does not answer account availability. Read-only linked-storefront details and
   Amazon's recognized/resolved request are needed; no locale change is justified.
4. **Active custom skill/routine interception:** still possible, no affirmative
   evidence. Local HA state cannot reveal the active Amazon handler.
5. **Our command corruption or verifier drift:** contradicted by exact history,
   source trace and current hashes. Telemetry-only repair is not selection repair.

Two concrete access boundaries prevent completing that causal distinction:

- The read-only `ssh ... 'ha core logs'` inspection was approval-gated by the
  terminal scanner (`tirith:pipe_to_interpreter`). Its Python stage was intended
  only to filter text, but the gate is real: it was NOT retried in disguised form,
  and no logs from that call were obtained. Approval for a **sanitized read-only
  HA Core log inspection** is needed; no debug-level change/restart is requested.
- Opening `https://www.amazon.com/alexa-privacy/apd/rvh` in the available browser
  redirects to Amazon Sign in. There is no authenticated activity/skills view.
  John can supply the expanded activity details for the already-failed command,
  or provide an authenticated read-only browser session. Do not send passwords,
  cookies or tokens. No new spoken/music test is needed for this inspection.

Until those observations are available, the wrong-selection root cause is
**unresolved**, and no new selection-code patch is evidence-justified. The added
post-update regression is a characterization of the existing conservative
verifier: wrong Peter Andre/station metadata cannot become playlist success.
Its baseline and relative clocks are explicitly synthetic, not fabricated live
evidence. It is not a RED→GREEN selection fix. A future selection repair still
needs independent review and a separately authorized physical test confirmed by
John. Do not roll back working telemetry or repeat the update/restart.

**NOT READY FOR USER PLAYLIST TEST.** John should not perform another blind
retry. A future READY handoff must name a concrete tested selection change,
verify any separately authorized activation, and specify what John should
observe. The next requested action here is inspection of the already-failed
turn, not a new music request.

### Resumed-run source verification

- Focused `tests/test_playback_verification.py tests/test_alexa_dispatch_receipt.py`
  with `-q -o addopts=''`: **41 passed**.
- Full hermetic suite, preserving the existing optional external TTS exclusion:
  `PYTHONDONTWRITEBYTECODE=1 HERMES_VOICE_CACHE="$PWD/.pytest_cache/voice-cache" PATH=/usr/bin:/bin /home/john/.hermes/hermes-agent/venv/bin/python -m pytest -q -o addopts='' tests/`
  — **770 passed, 1 skipped, 2 subtests passed**. This does not claim a live
  Edge TTS or physical music test succeeded.
- In-memory mutation check: temporarily making `_matches_selection` return
  `True` makes the new incident characterization fail; restoring the real
  function passes. This proves it catches an optimistic identity regression,
  not that it reproduces Amazon's resolver or fixes wrong playback.
- `git diff --check`: passed. No new production-code changes in this run;
  existing verifier WIP and deployment backups preserved.
