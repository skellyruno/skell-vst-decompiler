import unittest, xml.etree.ElementTree as ET
from family_audit import bounded_xml, schema, module_schema, verified_pe

class TestPresetSchema(unittest.TestCase):
    def fixture(self, entries='<entry id="attack" type="float64" value="0.2"/>', client='OWN1'):
        return f'<package><manifest><client id="{client}-preset"/></manifest><archives><archive client_id="{client}-preset"><section id="ParameterValues">{entries}</section></archive></archives></package>'
    def test_fields_ignore_values(self):
        a=bounded_xml(self.fixture()); b=bounded_xml(self.fixture().replace('0.2','0.9'))
        self.assertEqual(schema(a,'OWN1'), {'attack':'float64'});self.assertEqual(schema(a,'OWN1'),schema(b,'OWN1'))
    def test_module_identity(self):
        self.assertEqual(module_schema(bounded_xml(self.fixture()),{'OWN1':{}})[0],'OWN1')
        with self.assertRaises(ValueError):module_schema(bounded_xml(self.fixture()),{'OTHER':{}})
    def test_duplicate_field(self):
        with self.assertRaises(ValueError):schema(bounded_xml(self.fixture('<entry id="a" type="float64"/><entry id="a" type="bool"/>')),'OWN1')
    def test_missing_field_id(self):
        with self.assertRaises(ValueError):schema(bounded_xml(self.fixture('<entry type="float64"/>')),'OWN1')
    def test_wrong_client(self):
        with self.assertRaises(ValueError):schema(bounded_xml(self.fixture()),'OTHER')
    def test_missing_section(self):
        with self.assertRaises(ValueError):schema(bounded_xml(self.fixture().replace('ParameterValues','Other')),'OWN1')
    def test_duplicate_manifest(self):
        with self.assertRaises(ValueError):schema(bounded_xml(self.fixture().replace('</manifest>','<client id="OWN1-preset"/></manifest>')),'OWN1')
    def test_xml_limits(self):
        for b in ('<!DOCTYPE package [<!ENTITY e "x">]><package/>','<other/>',b'\x00<package/>',b'x'*(2*1024*1024+1)):
            with self.assertRaises(ValueError):bounded_xml(b)
    def test_state_format_not_preset(self):
        with self.assertRaises(ValueError):module_schema(bounded_xml(self.fixture().replace('-preset','-state')),{'OWN1':{}})
    def test_hash_gate(self):
        with self.assertRaisesRegex(ValueError,'fingerprint mismatch'):verified_pe(b'not a PE','0'*64)
if __name__=='__main__':unittest.main()
