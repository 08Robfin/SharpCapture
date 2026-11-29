import pathlib,sys,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from app import endpoint
class InputTests(unittest.TestCase):
    def test_addresses(self):
        for value in ['192.168.1.2:5555','tv.local:40222']:self.assertEqual(endpoint(value),value)
    def test_reject_shell_and_invalid_ports(self):
        for value in ['-s:55','tv:0','tv:65536','tv:22;id','tv:22\n','http://tv:22',None]:
            with self.subTest(value=value),self.assertRaises(ValueError):endpoint(value)
if __name__=='__main__':unittest.main()
