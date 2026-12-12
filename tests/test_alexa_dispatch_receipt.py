"""HA transport acknowledgments are acceptance, never audible playback proof."""
import json
import pytest
from plugins.voice_stack import ha_conversation as ha

class Response:
    def __init__(self, raw): self.raw = raw
    async def __aenter__(self): return self
    async def __aexit__(self, *args): pass
    def raise_for_status(self): pass
    async def read(self): return self.raw
    async def json(self): return json.loads(self.raw)

@pytest.fixture
def transport(monkeypatch):
    import aiohttp
    from plugins.voice_stack import playback_verification as pv
    async def baseline(*args, **kwargs): return None
    async def verify(*args, **kwargs): return {'status': 'unverified', 'reason': 'telemetry_unavailable'}
    monkeypatch.setattr(pv, 'read_player', baseline)
    monkeypatch.setattr(pv, 'verify', verify)
    calls=[]
    def install(raw):
        class Session:
            async def __aenter__(self): return self
            async def __aexit__(self,*args): pass
            def post(self,url,**kwargs):
                calls.append((url,kwargs));return Response(raw)
        monkeypatch.setattr(aiohttp,'ClientSession',Session)
        monkeypatch.setattr(ha,'_get_config',lambda:('http://ha.test','fixture-not-real'))
        return calls
    return install

@pytest.mark.parametrize('raw',[b'',b'not-json',b'null',b'{}',b'{"error":"dispatch failed"}',b'{"success":true,"affected_entities":[]}',b'[{"entity_id":""}]',b'[{"entity_id":"garbage"}]',b'[{"entity_id":"media_player.test","state":{},"attributes":[]}]'])
def test_invalid_service_ack_does_not_create_dispatch_receipt(transport,raw):
    transport(raw)
    result=ha.play_alexa_media('Play jazz music on Apple Music','media_player.test_echo')
    assert result['ok'] is False
    assert result['acceptance_kind']=='ha_failed'


@pytest.mark.parametrize('raw', [b'[]', b'[{"entity_id":"media_player.test_echo","state":"idle","attributes":{}}]'])
def test_valid_state_list_is_acceptance_not_playback(transport, raw):
    calls=transport(raw)
    result=ha.play_alexa_media('Play jazz music on Apple Music','media_player.test_echo')
    assert result['ok'] is True
    assert result['acceptance_kind']=='ha_accepted_unverified'
    assert result['command']=='Play jazz music on Apple Music'
    assert calls[0][1]['json']['media_content_type']=='custom'
    assert calls[0][1]['json']['entity_id']=='media_player.test_echo'


@pytest.mark.parametrize('title', [
    '60s French Pop Essentials',
    '1970 hits français',
    'Duos français des années 1970',
])
def test_named_playlist_binds_apple_provider_and_playlist_search(transport, title):
    calls = transport(b'[]')
    command = f'Play the playlist {title} on Apple Music'
    result = ha.play_alexa_media(command, 'media_player.test_echo')
    assert result['ok'] is True
    assert result['command'] == command
    assert result['acceptance_kind'] == 'ha_accepted_unverified'
    assert len(calls) == 1
    assert calls[0][0] == 'http://ha.test/api/services/media_player/play_media'
    assert calls[0][1]['json'] == {
        'entity_id': 'media_player.test_echo',
        'media_content_type': 'APPLE_MUSIC',
        'media_content_id': f'playlist {title}',
    }


@pytest.mark.parametrize('command', [
    'Play the song Complicated by Miss Li on Apple Music',
    'Play the album Blue by Joni Mitchell on Apple Music',
    'Play songs by Barbara on Apple Music',
    'Shuffle music by Dalida on Apple Music',
])
def test_non_playlist_commands_keep_existing_custom_transport(transport, command):
    calls = transport(b'[]')
    result = ha.play_alexa_media(command, 'media_player.test_echo')
    assert result['ok'] is True
    assert len(calls) == 1
    assert calls[0][1]['json']['media_content_type'] == 'custom'
    assert calls[0][1]['json']['media_content_id'] == command


def test_playlist_rejected_ack_does_not_retry_as_generic_custom(transport):
    calls = transport(b'{"error":"provider rejected"}')
    result = ha.play_alexa_media(
        'Play the playlist 60s French Pop Essentials on Apple Music',
        'media_player.test_echo',
    )
    assert result['ok'] is False
    assert len(calls) == 1
    assert calls[0][1]['json']['media_content_type'] == 'APPLE_MUSIC'
