"""SNMP Polling Engine - supports SNMPv2c and SNMPv3"""
import asyncio
from typing import Optional, Dict, Any
from pysnmp.hlapi.asyncio import (
    getCmd, nextCmd, SnmpEngine, CommunityData,
    UdpTransportTarget, ContextData, ObjectType, ObjectIdentity,
    UsmUserData, usmHMACMD5AuthProtocol, usmDESPrivProtocol,
)
from loguru import logger
from app.core.config import settings

# Standard OID Mappings
OIDS = {
    "sysDescr":     "1.3.6.1.2.1.1.1.0",
    "sysUpTime":    "1.3.6.1.2.1.1.3.0",
    "sysName":      "1.3.6.1.2.1.1.5.0",
    "sysLocation":  "1.3.6.1.2.1.1.6.0",
    "sysContact":   "1.3.6.1.2.1.1.4.0",
    # CPU (HOST-RESOURCES-MIB)
    "hrProcessorLoad": "1.3.6.1.2.1.25.3.3.1.2",
    # Memory
    "hrStorageSize":   "1.3.6.1.2.1.25.2.3.1.5",
    "hrStorageUsed":   "1.3.6.1.2.1.25.2.3.1.6",
    "hrStorageDescr":  "1.3.6.1.2.1.25.2.3.1.3",
    # Interfaces (IF-MIB)
    "ifDescr":         "1.3.6.1.2.1.2.2.1.2",
    "ifOperStatus":    "1.3.6.1.2.1.2.2.1.8",
    "ifInOctets":      "1.3.6.1.2.1.2.2.1.10",
    "ifOutOctets":     "1.3.6.1.2.1.2.2.1.16",
    "ifSpeed":         "1.3.6.1.2.1.2.2.1.5",
    # LLDP
    "lldpRemSysName":  "1.0.8802.1.1.2.1.4.1.1.9",
    "lldpRemPortId":   "1.0.8802.1.1.2.1.4.1.1.7",
}


def _get_auth_data(device: Dict[str, Any]):
    """Build SNMP auth data object from device config."""
    version = device.get("snmp_version", settings.SNMP_VERSION)
    if version == "3":
        return UsmUserData(
            userName=device.get("snmp_v3_user", ""),
            authKey=device.get("snmp_v3_auth_key", ""),
            privKey=device.get("snmp_v3_priv_key", ""),
            authProtocol=usmHMACMD5AuthProtocol,
            privProtocol=usmDESPrivProtocol,
        )
    return CommunityData(device.get("snmp_community", settings.SNMP_COMMUNITY), mpModel=1)


async def snmp_get(host: str, oids: list, device: Dict[str, Any] = None) -> Dict[str, Any]:
    """Perform SNMP GET for a list of OIDs."""
    device = device or {}
    results = {}
    auth_data = _get_auth_data(device)
    transport = await UdpTransportTarget.create(
        (host, settings.SNMP_PORT),
        timeout=settings.SNMP_TIMEOUT,
        retries=settings.SNMP_RETRIES,
    )
    try:
        error_indication, error_status, error_index, var_binds = await getCmd(
            SnmpEngine(),
            auth_data,
            transport,
            ContextData(),
            *[ObjectType(ObjectIdentity(oid)) for oid in oids],
        )
        if error_indication:
            logger.warning(f"SNMP GET error on {host}: {error_indication}")
            return {}
        if error_status:
            logger.warning(f"SNMP GET status error on {host}: {error_status.prettyPrint()}")
            return {}
        for var_bind in var_binds:
            oid_str, value = var_bind
            results[str(oid_str)] = value.prettyPrint()
    except Exception as e:
        logger.error(f"SNMP GET exception for {host}: {e}")
    return results


async def snmp_walk(host: str, oid: str, device: Dict[str, Any] = None) -> Dict[str, Any]:
    """Perform SNMP WALK (GETNEXT) for table OIDs."""
    device = device or {}
    results = {}
    auth_data = _get_auth_data(device)
    transport = await UdpTransportTarget.create(
        (host, settings.SNMP_PORT),
        timeout=settings.SNMP_TIMEOUT,
        retries=settings.SNMP_RETRIES,
    )
    try:
        async for (error_indication, error_status, error_index, var_binds) in nextCmd(
            SnmpEngine(),
            auth_data,
            transport,
            ContextData(),
            ObjectType(ObjectIdentity(oid)),
            lexicographicMode=False,
        ):
            if error_indication:
                break
            if error_status:
                break
            for var_bind in var_binds:
                oid_str, value = var_bind
                results[str(oid_str)] = value.prettyPrint()
    except Exception as e:
        logger.error(f"SNMP WALK exception for {host}: {e}")
    return results


async def get_system_info(host: str, device: Dict[str, Any] = None) -> Dict[str, Any]:
    """Get basic system info via SNMP."""
    oids = [OIDS["sysDescr"], OIDS["sysUpTime"], OIDS["sysName"], OIDS["sysLocation"]]
    raw = await snmp_get(host, oids, device)
    return {
        "description": raw.get(OIDS["sysDescr"], "Unknown"),
        "uptime_ticks": raw.get(OIDS["sysUpTime"], "0"),
        "hostname": raw.get(OIDS["sysName"], host),
        "location": raw.get(OIDS["sysLocation"], ""),
    }


async def get_interfaces(host: str, device: Dict[str, Any] = None) -> list:
    """Walk interface table and return list of interface stats."""
    descr = await snmp_walk(host, OIDS["ifDescr"], device)
    status = await snmp_walk(host, OIDS["ifOperStatus"], device)
    in_octets = await snmp_walk(host, OIDS["ifInOctets"], device)
    out_octets = await snmp_walk(host, OIDS["ifOutOctets"], device)
    interfaces = []
    for oid_key, name in descr.items():
        idx = oid_key.split(".")[-1]
        interfaces.append({
            "index": idx,
            "name": name,
            "status": status.get(f"{OIDS['ifOperStatus']}.{idx}", "unknown"),
            "in_octets": int(in_octets.get(f"{OIDS['ifInOctets']}.{idx}", 0) or 0),
            "out_octets": int(out_octets.get(f"{OIDS['ifOutOctets']}.{idx}", 0) or 0),
        })
    return interfaces


async def get_cpu_usage(host: str, device: Dict[str, Any] = None) -> Optional[float]:
    """Get average CPU load from HOST-RESOURCES-MIB."""
    cpu_table = await snmp_walk(host, OIDS["hrProcessorLoad"], device)
    if not cpu_table:
        return None
    values = [float(v) for v in cpu_table.values() if v.isdigit()]
    return sum(values) / len(values) if values else None


async def get_memory_usage(host: str, device: Dict[str, Any] = None) -> Optional[Dict]:
    """Get RAM usage from HOST-RESOURCES-MIB storage table."""
    descr_table = await snmp_walk(host, OIDS["hrStorageDescr"], device)
    size_table = await snmp_walk(host, OIDS["hrStorageSize"], device)
    used_table = await snmp_walk(host, OIDS["hrStorageUsed"], device)
    for oid_key, name in descr_table.items():
        if "RAM" in name or "Physical" in name or "memory" in name.lower():
            idx = oid_key.split(".")[-1]
            total = int(size_table.get(f"{OIDS['hrStorageSize']}.{idx}", 0) or 0)
            used = int(used_table.get(f"{OIDS['hrStorageUsed']}.{idx}", 0) or 0)
            if total > 0:
                return {"total": total, "used": used, "percent": round((used / total) * 100, 2)}
    return None
