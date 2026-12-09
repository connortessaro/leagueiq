from storage.raw_payload import pack, unpack


def test_a_packed_payload_unpacks_to_the_same_value():
    payload = {
        "metadata": {"matchId": "NA1_1", "participants": ["a", "b"]},
        "info": {
            "gameDuration": 1800,
            "killParticipation": 0.6,
            "win": True,
            "x": None,
        },
    }

    assert unpack(pack(payload)) == payload
