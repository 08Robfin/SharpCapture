import pathlib,sys,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from app import endpoint,discovered_endpoints
class InputTests(unittest.TestCase):
    def test_discovery_excludes_pairing_ports_and_unauthorized_devices(self):
        devices='List of devices attached\n192.0.2.1:40000 device\n192.0.2.2:40001 unauthorized\n'
        mdns='tv _adb-tls-connect._tcp. 192.0.2.1:40000\ntv _adb-tls-pairing._tcp. 192.0.2.1:41000\nother _adb-tls-connect._tcp. 192.0.2.3:40002'
        self.assertEqual(discovered_endpoints(devices,mdns),['192.0.2.1:40000','192.0.2.3:40002'])
    def test_addresses(self):
        for value in ['192.168.1.2:5555','tv.local:40222']:self.assertEqual(endpoint(value),value)
    def test_reject_shell_and_invalid_ports(self):
        for value in ['-s:55','tv:0','tv:65536','tv:22;id','tv:22\n','http://tv:22',None]:
            with self.subTest(value=value),self.assertRaises(ValueError):endpoint(value)
if __name__=='__main__':unittest.main()
