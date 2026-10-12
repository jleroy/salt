import pytest

import salt.client
import salt.utils.json
from salt.netapi.rest_tornado import saltnado


@pytest.fixture
def app_urls():
    return [
        (r"/jobs/(.*)", saltnado.JobsSaltAPIHandler),
        (r"/jobs", saltnado.JobsSaltAPIHandler),
    ]


@pytest.fixture
def ping_jid(client_config, salt_minion):
    """Create a completed job instead of selecting another test's cached result."""
    with salt.client.LocalClient(mopts=client_config) as client:
        result = client.cmd(salt_minion.id, "test.ping", full_return=True, timeout=60)
    assert result[salt_minion.id]["ret"] is True
    return result[salt_minion.id]["jid"]


@pytest.mark.slow_test
@pytest.mark.async_timeout(seconds=120)
async def test_get(http_client, ping_jid):
    # test with no JID
    response = await http_client.fetch("/jobs", method="GET", follow_redirects=False)
    response_obj = salt.utils.json.loads(response.body)["return"][0]
    assert response_obj
    assert isinstance(response_obj, dict)
    required_fields = {
        "Function",
        "Target",
        "Target-type",
        "User",
        "StartTime",
        "Arguments",
    }
    # Per-field subtests trigger expensive process statistics collection in CI.
    for jid, ret in response_obj.items():
        missing = required_fields.difference(ret)
        assert not missing, f"Job {jid} is missing fields: {sorted(missing)}"

    # test with a specific JID passed in
    assert ping_jid in response_obj
    jid = ping_jid
    response = await http_client.fetch(
        f"/jobs/{jid}",
        method="GET",
        follow_redirects=False,
    )
    response_obj = salt.utils.json.loads(response.body)["return"][0]
    assert response_obj
    assert isinstance(response_obj, dict)

    missing = (required_fields | {"Result"}).difference(response_obj)
    assert not missing, f"Job {jid} is missing fields: {sorted(missing)}"

    assert response_obj["Function"] == "test.ping"
