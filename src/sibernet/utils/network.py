import ipaddress
import socket
from typing import List

def parse_ip_range(ip_range: str) -> List[str]:
    ip_list = []
    try:
        if "/" in ip_range:
            network = ipaddress.ip_network(ip_range, strict=False)
            ip_list = [str(ip) for ip in network.hosts()]
        elif "-" in ip_range:
            if ip_range.count("-") == 1:
                start_ip, end_part = ip_range.split("-")
                start_ip = start_ip.strip()
                end_part = end_part.strip()
                start_addr = ipaddress.ip_address(start_ip)
                if "." not in end_part:
                    base_ip = ".".join(start_ip.split(".")[:-1])
                    start_octet = int(start_ip.split(".")[-1])
                    end_octet = int(end_part)
                    for i in range(start_octet, end_octet + 1):
                        ip_list.append(f"{base_ip}.{i}")
                else:
                    end_addr = ipaddress.ip_address(end_part)
                    current = start_addr
                    while current <= end_addr:
                        ip_list.append(str(current))
                        current += 1
        else:
            ip_addr = ipaddress.ip_address(ip_range)
            ip_list = [str(ip_addr)]
    except (ipaddress.AddressValueError, ValueError) as e:
        raise ValueError(f"Invalid IP range format: {ip_range}") from e
    return ip_list

def get_local_ips() -> List[str]:
    local_ips = []
    try:
        hostname = socket.gethostname()
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.connect(("8.8.8.8", 80))
                primary_ip = s.getsockname()[0]
                if primary_ip not in local_ips:
                    local_ips.append(primary_ip)
        except Exception:
            pass
        try:
            for addr_info in socket.getaddrinfo(hostname, None, socket.AF_INET):
                ip = addr_info[4][0]
                if ip not in local_ips and not ip.startswith("127."):
                    local_ips.append(ip)
        except Exception:
            pass
        try:
            _, _, ips = socket.gethostbyname_ex(hostname)
            for ip in ips:
                if ip not in local_ips and not ip.startswith("127."):
                    local_ips.append(ip)
        except Exception:
            pass
    except Exception:
        pass
    return local_ips

def is_local_ip(ip: str) -> bool:
    if ip.startswith("127."):
        return True
    return ip in get_local_ips()
