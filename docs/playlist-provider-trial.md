# Provider-bound named-playlist trial

John authorized implementing and activating this playlist-only trial, with playback
initiated by him. This is not authorization for account changes, service restarts,
merging, publication, or unsolicited music.

## Evidence and hypothesis

After the skill-readiness recovery, DJ searched online and opened the real Apple
Music page for the requested 1960s French playlist. The command
`Play the playlist 60s French Pop Essentials on Apple Music` was accepted, but
fresh telemetry reported `Complicated` by Miss Li. The earlier post-upgrade trial
reported `Mysterious Girl` by Peter Andre. Catalog evidence and transport
acceptance therefore did not establish the requested selection.

The previously inspected installed Alexa Media Player 5.24.1 implementation
forwards `custom` to `run_custom`. Published pinned AlexaPy 1.40.0 emits generic
`Alexa.TextCommand` for that route. AMP also supports provider-bound music types:
its general music branch passes the media type, search phrase, and customer ID
to `play_music`. AlexaPy emits `Alexa.Music.PlaySearchPhrase` with a structured
`musicProviderId` and forwards the customer ID.

Hypothesis: explicitly binding the existing request to `APPLE_MUSIC` avoids generic
TextCommand resolution that has returned unrelated music. This is an experiment,
not a demonstrated root cause or proof that Alexa can resolve this playlist.
The provider path still searches by phrase, not by Apple catalog playlist ID.

## Change and boundaries

Only the exact supported named-playlist command form, matched case-insensitively,
changes the payload sent by `plugins/voice_stack/ha_conversation.py`:

- `media_content_type`: `APPLE_MUSIC`
- `media_content_id`: `playlist TITLE`
- endpoint and entity: unchanged

DJ still uses the sole guarded `music_playback_dispatch` tool and the same helper.
Songs, albums, artist, genre and shuffle commands retain their existing custom
text payload. The original command remains in the receipt and is passed to the
conservative telemetry verifier. Provider commands may yield differently worded
history, so missing correlation must remain unverified, not be manufactured into
success. Exactly one service dispatch occurs; failure never retries as custom.

## Verification and activation

Regression tests failed on the original payload, then passed with the scoped
change. Full offline-compatible suite: 778 passed, 1 optional Edge TTS CLI test
skipped, 2 subtests passed. The optional CLI was excluded from PATH; this does not
certify live Edge TTS synthesis. `git diff --check` passes.

Activation is a separately recorded authorized pre-merge trial: back up the
installed helper, reject unexpected baseline drift, replace only that helper,
verify its SHA-256 against source, and retain an explicit rollback receipt. Do
not rewrite the clean-main release manifest to pretend this trial is merged.
DJ invokes the helper in a new subprocess per dispatch, so no gateway restart
is needed on this path. No music is sent during installation or verification.

Success remains a new user-initiated test yielding the requested music as
physically confirmed by John. Neither tests nor provider binding alone prove it.

## User acceptance and release scope

John subsequently confirmed that the Telegram-to-DJ request
`play some 60s french playlist on apple music` worked with this provider-bound
change. That is physical acceptance of the Telegram listening test, not proof
of every playlist or entry point. The equivalent transcript was classified by
the actual Jev assist router as `music` (confidence 1.0); routing plus receipt
tests passed, but a real spoken Alexa-to-Hermes test remains separate.

John then authorized committing and merging the related fixes and skills and
restarting the affected gateways. The release includes the previously tested
conservative media-freshness diagnostics, provider-bound playlist payload, DJ
current-request catalog research and one-shot post-compression readiness recovery.
It does not include account changes, a new playback tool, HA Core upgrades,
unsolicited music or unrelated playback-guard work.
