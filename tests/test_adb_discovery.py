import pathlib
import struct
import subprocess
import sys
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from adb_discovery import connection_ports, discover_at
from app import Manager


def name(value):
    return b''.join(bytes([len(part)])+part.encode() for part in value.split('.'))+b'\0'


def response(service='_adb-tls-connect._tcp.local', ttl=120):
    question=name(service)+struct.pack('!HH',12,1)
    # Instance label followed by a compression pointer to the question name.
    owner=b'\x02tv\xc0\x0c'
    body=struct.pack('!HHH',0,0,40222)+name('tv.local')
    record=owner+struct.pack('!HHIH',33,0x8001,ttl,len(body))+body
    return struct.pack('!6H',0,0x8400,1,0,0,1)+question+record


class DiscoveryTests(unittest.TestCase):
    def test_compressed_connection_record_in_additional_section(self):
        self.assertEqual(connection_ports(response()),[40222])

    def test_pairing_cast_and_goodbye_records_are_not_connection_addresses(self):
        for service in ['_adb-tls-pairing._tcp.local','_googlecast._tcp.local']:
            self.assertEqual(connection_ports(response(service)),[])
        self.assertEqual(connection_ports(response(ttl=0)),[])

    def test_malformed_and_cyclic_dns_is_ignored(self):
        packet=struct.pack('!6H',0,0x8400,1,0,0,0)+b'\xc0\x0c'
        for data in [b'',response()[:-2],packet]:
            self.assertEqual(connection_ports(data),[])

    def test_only_the_entered_tv_can_supply_a_port(self):
        with patch('adb_discovery.socket.socket') as factory:
            sock=factory.return_value.__enter__.return_value
            sock.recvfrom.side_effect=[(response(),('192.0.2.99',5353)),(response(),('192.0.2.1',5353))]
            self.assertEqual(discover_at('192.0.2.1:40000'),['192.0.2.1:40222'])
            self.assertEqual(sock.sendto.call_args.args[1],('192.0.2.1',5353))

    def test_unavailable_or_invalid_target_returns_no_address(self):
        with patch('adb_discovery.socket.socket') as factory:
            factory.return_value.__enter__.return_value.recvfrom.side_effect=TimeoutError()
            self.assertEqual(discover_at('192.0.2.1:40000'),[])
        for address in [None,False,'tv.local:1234','not-an-ip','224.0.0.251:1234','0.0.0.0:1234','255.255.255.255:1234']:
            self.assertEqual(discover_at(address),[])


class ConnectionErrorTests(unittest.TestCase):
    def test_refused_port_does_not_direct_user_to_pair_again(self):
        manager=Manager()
        manager.adb=MagicMock(side_effect=RuntimeError('cannot connect: connection refused (10061)'))
        with self.assertRaisesRegex(RuntimeError,'does not require pairing again'):
            manager.connect('192.0.2.1:40000',save=False)

    def test_local_adb_failure_is_not_reported_as_a_tv_failure(self):
        manager=Manager()
        manager.adb=MagicMock(side_effect=RuntimeError('cannot connect to daemon: refused (10061)'))
        with self.assertRaisesRegex(RuntimeError,'daemon'):
            manager.connect('192.0.2.1:40000',save=False)

    def test_handshake_timeout_identifies_wrong_or_unavailable_port(self):
        manager=Manager()
        manager.adb=MagicMock(side_effect=subprocess.TimeoutExpired('adb',15))
        with self.assertRaisesRegex(RuntimeError,'did not answer as ADB'):
            manager.connect('192.0.2.1:40000',save=False)


if __name__=='__main__':unittest.main()
