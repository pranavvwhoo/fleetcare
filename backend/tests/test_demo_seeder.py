import pytest

from scripts import seed_demo_data


def test_fleetcare_get_retries_transient_failures(monkeypatch):
    calls = []
    delays = []

    def request_json(*args, **kwargs):
        calls.append((args, kwargs))
        if len(calls) < 3:
            raise seed_demo_data.SeedError("temporary failure", retryable=True)
        return {"results": []}

    monkeypatch.setattr(seed_demo_data, "request_json", request_json)
    monkeypatch.setattr(seed_demo_data.time, "sleep", delays.append)
    api = seed_demo_data.FleetCareAPI("http://localhost:8000/api/v1", "token")

    assert api.request("users/") == {"results": []}
    assert len(calls) == 3
    assert delays == [1, 2]


def test_fleetcare_post_does_not_retry_transient_failures(monkeypatch):
    calls = []

    def request_json(*args, **kwargs):
        calls.append((args, kwargs))
        raise seed_demo_data.SeedError("temporary failure", retryable=True)

    monkeypatch.setattr(seed_demo_data, "request_json", request_json)
    api = seed_demo_data.FleetCareAPI("http://localhost:8000/api/v1", "token")

    with pytest.raises(seed_demo_data.SeedError):
        api.create("users/", {"email": "demo@example.test"})

    assert len(calls) == 1
