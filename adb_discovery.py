"""Targeted wireless ADB discovery when multicast cannot cross a VPN."""
import ipaddress
import socket
import struct
import time

SERVICE = '_adb-tls-connect._tcp.local'


def dns_name(data, offset):
    labels = []
    end = None
    visited = set()
    for _ in range(128):
        if offset in visited or offset >= len(data):raise ValueError('Invalid DNS name')
        visited.add(offset)
        size = data[offset]
        offset += 1
        if size == 0:return '.'.join(labels), end if end is not None else offset
        if size & 0xc0 == 0xc0:
            if offset >= len(data):raise ValueError('Truncated DNS pointer')
            if end is None:end = offset + 1
            offset = ((size & 0x3f) << 8) | data[offset]
        else:
            if size > 63 or offset + size > len(data):raise ValueError('Invalid DNS label')
            labels.append(data[offset:offset + size].decode('ascii'))
            offset += size
    raise ValueError('DNS name too long')


def connection_ports(data):
    try:
        _, flags, questions, answers, authority, additional = struct.unpack('!6H', data[:12])
        if not flags & 0x8000 or flags & 0x020f:return []
        offset = 12
        for _ in range(questions):
            _, offset = dns_name(data, offset)
            offset += 4
        ports = []
        for _ in range(answers + authority + additional):
            name, offset = dns_name(data, offset)
            kind, record_class, ttl, size = struct.unpack('!HHIH', data[offset:offset + 10])
            offset += 10
            if offset + size > len(data):raise ValueError('Truncated DNS record')
            if (kind == 33 and record_class & 0x7fff == 1 and ttl and size >= 7
                    and name.lower().endswith('.' + SERVICE)):
                port = struct.unpack('!H', data[offset + 4:offset + 6])[0]
                if port and port not in ports:ports.append(port)
            offset += size
        return ports
    except (ValueError, UnicodeError, struct.error, IndexError):return []


def discover_at(address, timeout=1.5):
    """Ask only the entered IPv4 TV; never scan ports or accept pairing records."""
    try:
        ip = ipaddress.IPv4Address(address.rsplit(':', 1)[0])
        if ip.is_multicast or ip.is_unspecified or int(ip) == 0xffffffff:return []
        host = str(ip)
    except (ValueError, AttributeError):return []
    name = b''.join(bytes([len(label)]) + label.encode('ascii') for label in SERVICE.split('.')) + b'\0'
    query = struct.pack('!6H', 0, 0, 1, 0, 0, 0) + name + struct.pack('!HH', 12, 0x8001)
    deadline = time.monotonic() + timeout
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.sendto(query, (host, 5353))
            while time.monotonic() < deadline:
                sock.settimeout(max(.01, deadline - time.monotonic()))
                data, sender = sock.recvfrom(65535)
                if sender != (host, 5353):continue
                ports = connection_ports(data)
                if ports:return [f'{host}:{port}' for port in ports]
    except OSError:pass
    return []
