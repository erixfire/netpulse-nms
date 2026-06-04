"""ICMP Ping Engine for host reachability checks."""
import asyncio
import subprocess
import ipaddress
from typing import List, Dict
from loguru import logger
from app.core.config import settings


async def ping_host(host: str, timeout: int = None) -> Dict:
    """Async ping a single host. Returns dict with reachability and latency."""
    timeout = timeout or settings.DISCOVERY_TIMEOUT
    try:
        proc = await asyncio.create_subprocess_exec(
            "ping", "-c", "3", "-W", str(timeout), "-q", host,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await proc.communicate()
        output = stdout.decode()
        is_alive = proc.returncode == 0
        latency = None
        packet_loss = 100.0
        # Parse rtt stats: rtt min/avg/max/mdev = 0.5/0.6/0.7/0.05 ms
        for line in output.splitlines():
            if "rtt" in line or "round-trip" in line:
                parts = line.split("=")[-1].strip().split("/")
                if len(parts) >= 2:
                    try:
                        latency = float(parts[1])
                    except ValueError:
                        pass
            if "packet loss" in line:
                for part in line.split(","):
                    if "packet loss" in part:
                        try:
                            packet_loss = float(part.strip().split("%")[0].split()[-1])
                        except ValueError:
                            pass
        return {
            "host": host,
            "alive": is_alive,
            "latency_ms": latency,
            "packet_loss_pct": packet_loss if is_alive else 100.0,
        }
    except Exception as e:
        logger.error(f"Ping error for {host}: {e}")
        return {"host": host, "alive": False, "latency_ms": None, "packet_loss_pct": 100.0}


async def ping_range(cidr: str, concurrency: int = 50) -> List[Dict]:
    """Ping all hosts in a CIDR range concurrently. Returns list of alive hosts."""
    try:
        network = ipaddress.ip_network(cidr, strict=False)
    except ValueError as e:
        logger.error(f"Invalid CIDR: {cidr} - {e}")
        return []

    hosts = [str(ip) for ip in network.hosts()]
    logger.info(f"Scanning {len(hosts)} hosts in {cidr}")
    results = []
    semaphore = asyncio.Semaphore(concurrency)

    async def bounded_ping(host):
        async with semaphore:
            return await ping_host(host, timeout=1)

    tasks = [bounded_ping(host) for host in hosts]
    raw = await asyncio.gather(*tasks, return_exceptions=True)
    for r in raw:
        if isinstance(r, dict) and r.get("alive"):
            results.append(r)
    logger.info(f"Found {len(results)} alive hosts in {cidr}")
    return results
