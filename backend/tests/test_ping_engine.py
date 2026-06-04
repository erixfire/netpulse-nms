import pytest
from unittest.mock import AsyncMock, patch
from app.core.ping_engine import ping_host


@pytest.mark.asyncio
async def test_ping_host_alive():
    mock_proc = AsyncMock()
    mock_proc.returncode = 0
    mock_proc.communicate = AsyncMock(return_value=(
        b"rtt min/avg/max/mdev = 0.5/1.0/1.5/0.5 ms\n"
        b"1 packets transmitted, 1 received, 0% packet loss\n",
        b""
    ))
    with patch("asyncio.create_subprocess_exec", return_value=mock_proc):
        result = await ping_host("192.168.1.1")
    assert result["alive"] is True
    assert result["host"] == "192.168.1.1"


@pytest.mark.asyncio
async def test_ping_host_dead():
    mock_proc = AsyncMock()
    mock_proc.returncode = 1
    mock_proc.communicate = AsyncMock(return_value=(b"", b""))
    with patch("asyncio.create_subprocess_exec", return_value=mock_proc):
        result = await ping_host("10.10.10.1")
    assert result["alive"] is False
    assert result["packet_loss_pct"] == 100.0
