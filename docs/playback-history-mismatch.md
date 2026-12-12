# Playing telemetry and request correlation are separate

## Observed incident

On December 12, 2026, music-profile session
`alexa_hermes-adf825301b40440eb9bf5ee631bddb4f` requested French 1960s pop.
Message 4962 dispatched `Play the playlist 60s French Pop Essentials on Apple Music`.
Message 4963 returned positive transport acceptance with nested verification
`unverified / another_command_observed`. Message 4964 said the request was sent
but its start could not be verified and asked whether it was audible. John
subsequently confirmed that it worked. This establishes audible success for
that request, not unique catalog playlist identity.

The native music plugin launches installed `ha_conversation.py` in a fresh
subprocess. The helper maps this named-playlist command to the same HA
play_media endpoint, using APPLE_MUSIC and `playlist 60s French Pop Essentials`.
It retains the original spoken command for verification. The existing verifier
requires normalized exact equality with fresh last_called_summary. A different
fresh history entry returns immediately, before any media evidence is included.
The dispatcher preserves that nested result, so DJ receives no playing/title
observation and chooses the generic uncertainty reply. No transport retry occurs.

The actual differing summary and dispatch-time baseline/current state were NOT
retained in receipt 4963. Thus there is no evidence proving whether this was a
real competing command or history wording from provider-bound dispatch. Do not
invent an equivalent history string or label the competing-command classification
incorrect. The verified defect is evidence loss on this branch, not demonstrated
provider history rewriting. The original uncertainty reply was not a claim that
playback failed.

A later read-only HA inspection during this repair reported playing
`Toujours un coin qui me rappelle` by Eddy Mitchell, with album label
`’60s French Pop Essentials`. Its media timestamp was 09:36:04 UTC, after the
09:31 receipt. This supports John's report but cannot reconstruct the missing
baseline, prove exact command attribution, or uniquely identify a playlist.
The later history entry was `yes`; it is not assumed to be the mismatching entry
at dispatch time.

## Correction and invariant

Keep `status: unverified` and `reason: another_command_observed`. If independent
media telemetry has an explicit valid timezone-aware timestamp at/after send,
a nonmissing baseline, changed metadata or a nonplaying-to-playing transition,
playing state, music content type and nonempty title, include its title/artist
and playing state. Explicitly mark command_correlation and selection_identity
unverified. Do not claim that this request started it, or physical audibility.
Missing/invalid/stale clocks, unchanged media, missing baseline, paused states,
video, and empty titles do not produce that observation. Actual correlated
rejection still wins. Existing polling and the single dispatch remain unchanged.

DJ's source skill separately explains the difference between observed playing,
request attribution, selection identity and human audibility. Unknown correlation
must not become failure, automatic replay, or a request for another speaker test
after John's confirmation. Its installed-only bounded completion checklist and
review fixtures are reconciled in music-preferences, not in this transport repo.
The playback guard is unchanged; static Kanban consultation remains supported.

## Verification boundaries

The new synthetic regression failed on the old implementation with missing
playback_state, then passed with the correction. Its relative clocks and baseline
are explicitly synthetic, not a reconstruction of message 4963. Negative tests
preserve freshness, baseline and state boundaries. Full isolated suite passed:
786 passed, 1 optional external Edge TTS CLI skipped, 2 subtests passed. The first
isolated run could not download wheel/build dependencies; prefetching build wheels
and rerunning with PIP_NO_INDEX/PIP_FIND_LINKS made the full suite hermetic.
No test called real HA, sent music, changed accounts, installed runtime files,
or restarted a service. Source fixes are not resident-process activation.
