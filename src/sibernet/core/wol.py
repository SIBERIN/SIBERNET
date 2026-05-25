import socket
import re
from typing import Optional

class WakeOnLan:
    WOL_PORT = 9
    BROADCAST_ADDR = "255.255.255.255"

    @staticmethod
    def validate_mac(mac_address: str) -> bool:
        pattern = r"^([0-9A-Fa-f]{2}[:-]?){5}([0-9A-Fa-f]{2})$"
        return bool(re.match(pattern, mac_address.replace(" ", "")))

    @staticmethod
    def normalize_mac(mac_address: str) -> str:
        clean_mac = mac_address.replace(":", "").replace("-", "").replace(" ", "").lower()
        return ":".join(clean_mac[i:i+2] for i in range(0, 12, 2))

    @staticmethod
    def create_magic_packet(mac_address: str) -> bytes:
        if not WakeOnLan.validate_mac(mac_address):
            raise ValueError(f"Invalid MAC address: {mac_address}")
        clean_mac = mac_address.replace(":", "").replace("-", "").replace(" ", "")
        mac_bytes = bytes.fromhex(clean_mac)
        return b"\xff" * 6 + mac_bytes * 16

    @staticmethod
    def send_magic_packet(
        mac_address: str,
        ip_address: Optional[str] = None,
        port: int = WOL_PORT,
        interface: Optional[str] = None
    ) -> bool:
        try:
            magic_packet = WakeOnLan.create_magic_packet(mac_address)
            broadcast_ip = ip_address or WakeOnLan.BROADCAST_ADDR
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            if interface:
                sock.bind((interface, 0))
            sock.sendto(magic_packet, (broadcast_ip, port))
            sock.close()
            return True
        except Exception as e:
            print(f"Failed to send WoL packet: {e}")
            return False

    @staticmethod
    def send_to_subnet(mac_address: str, subnet: str, port: int = WOL_PORT) -> bool:
        import ipaddress
        try:
            network = ipaddress.ip_network(subnet, strict=False)
            broadcast_ip = str(network.broadcast_address)
            return WakeOnLan.send_magic_packet(mac_address, broadcast_ip, port)
        except ValueError:
            return False

def wake_device(mac_address: str, broadcast_ip: Optional[str] = None) -> bool:
    return WakeOnLan.send_magic_packet(mac_address, broadcast_ip)
