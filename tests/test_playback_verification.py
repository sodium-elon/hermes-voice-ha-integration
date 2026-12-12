"""Correlated playback telemetry; never contact HA or speakers."""

import asyncio
import copy

import pytest

from plugins.voice_stack import ha_conversation as ha
from plugins.voice_stack import playback_verification as pv

COMMAND = "Play the album Boulevard by St Germain on Apple Music"
BASE = {
    "entity_id": "media_player.test",
    "state": "playing",
    "attributes": {
        "media_title": "BBC Radio 6 Music",
        "media_artist": "Music beyond the mainstream",
        "last_called_timestamp": 1000,
        "last_called_summary": COMMAND,
        "last_called_response": "I can't find that album.",
    },
}


def state(**attributes):
    result = copy.deepcopy(BASE)
    result["attributes"].update(attributes)
    return result


def test_old_playing_radio_and_stale_failure_are_not_new_evidence():
    assert pv.observation(COMMAND, BASE, BASE, 2000) is None


def test_new_rejection_catches_actual_failure_even_while_old_radio_is_playing():
    result = pv.observation(COMMAND, BASE, state(last_called_timestamp=3000), 2000)
    assert result["status"] == "failed"
    assert result["reason"] == "alexa_rejected_request"
    assert "can't find" in result["alexa_response"]


def test_rejection_for_another_command_is_not_assigned_to_this_request():
    result = pv.observation(
        COMMAND,
        BASE,
        state(last_called_timestamp=3000, last_called_summary="set an alarm"),
        2000,
    )
    assert result == {"status": "unverified", "reason": "another_command_observed"}


def test_different_history_preserves_independent_fresh_music_observation():
    # Synthetic dispatch baseline/clocks: the incident receipt did not retain
    # its actual before/after snapshots. Never infer provider-generated history.
    command = "Play the playlist 60s French Pop Essentials on Apple Music"
    current = state(
        last_called_timestamp=3000,
        last_called_summary="open Hermes Assistant",
        last_called_response="",
        media_title="Toujours un coin qui me rappelle",
        media_artist="Eddy Mitchell",
        media_content_type="music",
        media_position_updated_at="1970-01-01T00:00:03+00:00",
    )
    result = pv.observation(command, BASE, current, 2000)
    assert result["status"] == "unverified"
    assert result["reason"] == "another_command_observed"
    assert result["playback_state"] == "playing"
    assert result["media_title"] == "Toujours un coin qui me rappelle"
    assert result["media_artist"] == "Eddy Mitchell"
    assert result["command_correlation"] == "unverified"
    assert result["selection_identity"] == "unverified"


@pytest.mark.parametrize("override", [
    {"media_position_updated_at": None},
    {"media_position_updated_at": "invalid"},
    {"media_position_updated_at": "1970-01-01T00:00:03"},
    {"media_position_updated_at": "1970-01-01T00:00:01+00:00"},
    {"media_content_type": "video"},
    {"media_title": ""},
])
def test_different_history_never_promotes_stale_or_invalid_music(override):
    current = state(
        last_called_timestamp=3000,
        last_called_summary="set an alarm",
        media_title="New song",
        media_content_type="music",
        media_position_updated_at="1970-01-01T00:00:03+00:00",
    )
    current["attributes"].update(override)
    assert pv.observation(COMMAND, BASE, current, 2000) == {
        "status": "unverified", "reason": "another_command_observed",
    }


def test_different_history_requires_baseline_change_and_playing_state():
    current = state(
        last_called_timestamp=3000,
        last_called_summary="set an alarm",
        media_title="New song",
        media_content_type="music",
        media_position_updated_at="1970-01-01T00:00:03+00:00",
    )
    for baseline in (None, BASE):
        current["state"] = "paused"
        assert "playback_state" not in pv.observation(COMMAND, baseline, current, 2000)
    current["state"] = "playing"
    assert "playback_state" not in pv.observation(COMMAND, None, current, 2000)
    unchanged = copy.deepcopy(current)
    unchanged["attributes"]["last_called_timestamp"] = 1000
    assert "playback_state" not in pv.observation(COMMAND, unchanged, current, 2000)


def test_success_requires_matching_fresh_media():
    current = state(
        media_title="Rose rouge",
        media_artist="St Germain",
        media_album_name="Boulevard",
        last_called_timestamp=3000,
        last_called_response="Playing Boulevard",
    )
    assert pv.observation(COMMAND, BASE, current, 2000)["status"] == "verified"
    assert pv.observation(COMMAND, current, current, 2000) is None
    assert pv.observation(COMMAND, None, current, 2000) is None


def test_song_requires_title_and_artist():
    command = "Play the song One by U2 on Apple Music"
    assert (
        pv.observation(
            command, BASE, state(media_title="One", media_artist="Metallica"), 2000
        )
        is None
    )
    assert (
        pv.observation(
            command,
            BASE,
            state(
                media_title="One",
                media_artist="U2",
                last_called_timestamp=3000,
                last_called_summary=command,
                last_called_response="Playing One",
            ),
            2000,
        )["status"]
        == "verified"
    )


def test_rejection_wins_over_matching_media():
    current = state(
        media_title="Rose rouge",
        media_artist="St Germain",
        media_album_name="Boulevard",
        last_called_timestamp=3000,
    )
    assert pv.observation(COMMAND, BASE, current, 2000)["status"] == "failed"


def test_playlist_activity_does_not_claim_playlist_identity():
    command = "Play the playlist Workout on Apple Music"
    current = state(
        media_title="One",
        media_artist="U2",
        last_called_timestamp=3000,
        last_called_summary=command,
        last_called_response="Playing Workout",
    )
    result = pv.observation(command, BASE, current, 2000)
    assert result["status"] == "unverified"
    assert result["reason"] == "playback_changed_selection_not_identified"


def test_post_update_french_playlist_station_replay_does_not_verify_selection():
    # Characterization of John's failed post-AMP-update test, not a selection
    # fix. The idle baseline and relative clocks are synthetic: no pre-dispatch
    # HA snapshot was captured by this investigation. Track/station names and
    # the exact command are observed evidence; no Amazon handler is inferred.
    command = "Play the playlist 70s French Pop Essentials on Apple Music"
    baseline = state(last_called_response="")
    baseline["state"] = "idle"
    current = state(
        media_title="Mysterious Girl",
        media_artist="Peter Andre",
        media_album_name="John’s Station",
        media_content_type="music",
        media_position_updated_at="1970-01-01T00:00:03+00:00",
        last_called_timestamp=3000,
        last_called_summary=command,
        last_called_response="",
    )
    assert pv.observation(command, baseline, current, 2000) == {
        "status": "unverified",
        "reason": "playback_changed_selection_not_identified",
        "verification_scope": "selection_identity",
        "playback_state": "playing",
        "media_title": "Mysterious Girl",
        "media_artist": "Peter Andre",
    }


@pytest.mark.parametrize("command", [
    "Play the playlist 70s French Pop Essentials on Apple Music",
    "Play the song Cette année-là by Claude François on Apple Music",
    "Play French 70s music on Apple Music",
])
def test_fresh_command_history_cannot_refresh_stale_media(command):
    # Independent feed regression: new history must not refresh old media.
    sent_at_ms = 1796992800000  # 2026-12-11T12:40:00Z
    baseline = state(media_position_updated_at="2026-12-11T12:32:35.622637+00:00")
    current = state(
        media_title="Cette année-là",
        media_artist="Claude François",
        media_content_type="music",
        media_position_updated_at="2026-12-11T12:32:35.622637+00:00",
        last_called_timestamp=sent_at_ms + 500,
        last_called_summary=command,
        last_called_response=None,
    )
    current["last_updated"] = "2026-12-11T12:42:35.355516+00:00"
    result = pv.observation(command, baseline, current, sent_at_ms)
    assert result is not None
    assert result["status"] == "unverified"
    assert result["reason"] == "stale_media_telemetry"
    assert result["command_observed"] is True
    assert result["media_position_updated_at"] == current["attributes"]["media_position_updated_at"]


def test_incident_history_seen_with_unchanged_radio_is_explicitly_inconclusive():
    command = "Play the playlist Duos français les années 70 on Apple Music"
    baseline = state(
        media_title="SR P3",
        media_artist="Vi älskar ny musik",
        media_position_updated_at="2026-12-11T12:32:35.622637+00:00",
    )
    current = copy.deepcopy(baseline)
    current["attributes"].update(
        last_called_summary=command,
        last_called_timestamp=1796992343467,
        last_called_response=None,
    )
    # The media clock is AFTER this command, not before it. It still cannot
    # identify a selection when the radio metadata has not changed at all.
    result = pv.observation(command, baseline, current, 1796992343000)
    assert result is not None
    assert result["status"] == "unverified"
    assert result["reason"] == "command_observed_no_media_change"
    assert result["command_observed"] is True
    assert result["selection_identity"] == "unverified"


@pytest.mark.parametrize("timestamp", ["", False, 0, {}, [], "invalid", "2026-12-11T12:40:00"])
def test_invalid_media_timestamp_cannot_verify_matching_selection(timestamp):
    current = state(
        media_title="Rose rouge",
        media_artist="St Germain",
        media_album_name="Boulevard",
        media_position_updated_at=timestamp,
        last_called_timestamp=3000,
        last_called_response=None,
    )
    result = pv.observation(COMMAND, BASE, current, 2000)
    assert result is not None
    assert result["status"] == "unverified"
    assert result["reason"] == "invalid_media_timestamp"


@pytest.mark.parametrize("outcome", ["verified", "failed", "unverified"])
def test_poller_waits_past_stale_media_without_replaying(monkeypatch, outcome):
    from types import SimpleNamespace

    clock = [0.0]
    calls = []
    reads = []
    sent_at_ms = 1796992800000
    stale = state(
        media_position_updated_at="2026-12-11T12:32:35.622637+00:00",
        last_called_timestamp=sent_at_ms + 500,
        last_called_response=None,
    )
    fresh = state(
        media_title="Rose rouge",
        media_artist="St Germain",
        media_album_name="Boulevard",
        media_position_updated_at="2026-12-11T13:40:01+01:00",
        last_called_timestamp=sent_at_ms + 500,
        last_called_response=None,
    )
    rejection = copy.deepcopy(stale)
    rejection["attributes"]["last_called_response"] = "I can't find that album"

    async def read(*args, **kwargs):
        reads.append(1)
        if len(reads) == 1 or outcome == "unverified":
            return stale
        return fresh if outcome == "verified" else rejection

    async def sleep(seconds):
        clock[0] += seconds

    class Response:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        def raise_for_status(self):
            pass

        async def read(self):
            return b"[]"

    class Session:
        def post(self, url, **kwargs):
            calls.append((url, kwargs["json"]))
            return Response()

    monkeypatch.setattr(pv, "time", SimpleNamespace(monotonic=lambda: clock[0]))
    monkeypatch.setattr(pv, "read_player", read)
    monkeypatch.setattr(pv.asyncio, "sleep", sleep)
    result = asyncio.run(pv.verify(
        Session(), "http://ha.test", {}, "media_player.test", COMMAND,
        BASE, sent_at_ms, timeout=5,
    ))
    assert len(reads) >= 2
    assert result["status"] == outcome
    assert result["audibility"] == "unverified"
    if outcome == "unverified":
        assert result["reason"] == "stale_media_telemetry"
        assert result["command_observed"] is True
    assert calls
    assert all(url in {
        "http://ha.test/api/services/alexa_media/update_last_called",
        "http://ha.test/api/services/homeassistant/update_entity",
    } for url, payload in calls)


def test_poller_refreshes_then_detects_failure_without_replaying(monkeypatch):
    calls = []
    reads = iter([BASE, state(last_called_timestamp=3000)])

    async def read(*args, **kwargs):
        return next(reads)

    async def sleep(*args):
        pass

    class Response:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        def raise_for_status(self):
            pass

        async def read(self):
            return b"[]"

    class Session:
        def post(self, url, **kwargs):
            calls.append(url)
            return Response()

    monkeypatch.setattr(pv, "read_player", read)
    monkeypatch.setattr(pv.asyncio, "sleep", sleep)
    result = asyncio.run(
        pv.verify(
            Session(), "http://ha.test", {}, "media_player.test", COMMAND, BASE, 2000
        )
    )
    assert result["status"] == "failed" and result["audibility"] == "unverified"
    assert calls == [
        "http://ha.test/api/services/alexa_media/update_last_called",
        "http://ha.test/api/services/homeassistant/update_entity",
    ]


def test_timeout_is_unverified_not_success_or_failure(monkeypatch):
    clock = iter(range(100))
    from types import SimpleNamespace

    monkeypatch.setattr(pv, "time", SimpleNamespace(monotonic=lambda: next(clock)))

    async def read(*args, **kwargs):
        return BASE

    async def sleep(*args):
        pass

    monkeypatch.setattr(pv, "read_player", read)
    monkeypatch.setattr(pv.asyncio, "sleep", sleep)

    class Session:
        def post(self, *args, **kwargs):
            raise OSError("refresh unavailable")

    result = asyncio.run(
        pv.verify(
            Session(),
            "http://ha.test",
            {},
            "media_player.test",
            COMMAND,
            BASE,
            2000,
            timeout=8,
        )
    )
    assert result["status"] == "unverified"
    assert result["reason"] == "no_fresh_playback_evidence"


def test_accepted_dispatch_always_checks_result(monkeypatch):
    calls = []

    class Response:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        def raise_for_status(self):
            pass

        async def json(self):
            return []

    class Session:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        def post(self, url, **kwargs):
            calls.append(url)
            return Response()

    import aiohttp

    monkeypatch.setattr(aiohttp, "ClientSession", Session)
    monkeypatch.setattr(ha, "_get_config", lambda: ("http://ha.test", "fixture"))

    async def baseline(*args, **kwargs):
        return BASE

    async def verify(*args, **kwargs):
        calls.append("verification")
        return {"status": "failed", "reason": "alexa_rejected_request"}

    monkeypatch.setattr(pv, "read_player", baseline)
    monkeypatch.setattr(pv, "verify", verify)
    result = ha.play_alexa_media(COMMAND, "media_player.test")
    assert result["ok"] is True  # Transport acceptance is retained separately.
    assert result["playback_verification"]["status"] == "failed"
    assert calls == [
        "http://ha.test/api/services/media_player/play_media",
        "verification",
    ]


def test_actual_genre_case_verifies_start_without_a_fixed_playlist_identity():
    command = "Play chill house jazz music on Apple Music"
    current = state(
        media_title="Chill Jazz Beats Playlist",
        media_artist="Chill Jazz",
        media_album_name="Apple Music",
        media_content_type="music",
        last_called_timestamp=3000,
        last_called_summary=command,
        last_called_response=None,
    )
    result = pv.observation(command, BASE, current, 2000)
    assert result["status"] == "verified"
    assert result["verification_scope"] == "playback_started"
    assert result["playback_state"] == "playing"
    assert result["media_title"] == "Chill Jazz Beats Playlist"


def test_genre_request_still_rejects_old_radio_and_unrelated_commands():
    command = "Play chill house jazz music on Apple Music"
    assert pv.observation(command, BASE, BASE, 2000) is None
    current = state(
        media_title="Chill Jazz Beats Playlist",
        media_artist="Chill Jazz",
        media_content_type="music",
        last_called_timestamp=3000,
        last_called_summary="Play the radio",
        last_called_response=None,
    )
    assert pv.observation(command, BASE, current, 2000)["status"] == "unverified"


def test_matching_metadata_without_new_command_does_not_verify_selection():
    current = state(
        media_title="Rose rouge",
        media_artist="St Germain",
        media_album_name="Boulevard",
    )
    assert pv.observation(COMMAND, BASE, current, 2000) is None



def test_poller_does_not_stop_when_previous_queue_advances(monkeypatch):
    command = "Play the song Agitations tropicales by L'Impératrice on Apple Music"
    old_queue = state(media_title="Walk Your Talk", media_artist="Chill Jazz",
                      last_called_timestamp=3000, last_called_summary=command,
                      last_called_response=None)
    requested = state(media_title="Agitations tropicales", media_artist="L'Impératrice",
                      last_called_timestamp=3000, last_called_summary=command,
                      last_called_response=None)
    reads = iter([old_queue, requested])
    count = []
    async def read(*a, **kw):
        count.append(1)
        return next(reads)
    async def sleep(*a):
        pass
    class Session:
        def post(self, *a, **kw):
            raise OSError("refresh unavailable")
    monkeypatch.setattr(pv, "read_player", read)
    monkeypatch.setattr(pv.asyncio, "sleep", sleep)
    result = asyncio.run(pv.verify(Session(), "http://test", {}, "media_player.test",
                                  command, BASE, 2000))
    assert len(count) == 2
    assert result["status"] == "verified"
    assert result["media_title"] == "Agitations tropicales"


def test_poller_detects_delayed_rejection_after_old_queue_change(monkeypatch):
    current = state(media_title="Another old track", last_called_timestamp=3000,
                    last_called_response=None)
    rejection = state(last_called_timestamp=3000, last_called_response="I can't find that album")
    reads = iter([current, rejection])
    async def read(*a, **kw):
        return next(reads)
    async def sleep(*a):
        pass
    class Session:
        def post(self, *a, **kw):
            raise OSError("refresh unavailable")
    monkeypatch.setattr(pv, "read_player", read)
    monkeypatch.setattr(pv.asyncio, "sleep", sleep)
    result = asyncio.run(pv.verify(Session(), "http://test", {}, "media_player.test", COMMAND, BASE, 2000))
    assert result["status"] == "failed"
