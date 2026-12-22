import pytest

from src.utils import dependencies
from src.utils.rate_limits import RateLimit

pytestmark = pytest.mark.anyio

OWNER = {"X-OWNER-ID": "7"}


async def test_wrong_keys_are_counted(client, services, monkeypatch):
    monkeypatch.setattr(dependencies, "WRONG_KEYS", RateLimit(2))
    wrong = {"API-KEY": "wrong"}
    answers = [
        await client.get("/simulation/algorithms", headers=wrong) for _ in range(3)
    ]
    assert [answer.status_code for answer in answers] == [401, 401, 429]
    # Who has the right key is not affected
    assert (
        await client.get("/simulation/algorithms", headers=OWNER)
    ).status_code != 429
