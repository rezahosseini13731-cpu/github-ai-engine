import asyncio

import pytest

from scripts.cloudflare_smoke import main


def test_cloudflare_smoke_exits_safely_when_secrets_are_missing(monkeypatch):
    monkeypatch.delenv("CLOUDFLARE_ACCOUNT_ID", raising=False)
    monkeypatch.delenv("CLOUDFLARE_API_TOKEN", raising=False)
    with pytest.raises(SystemExit, match="Set CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN"):
        asyncio.run(main())
