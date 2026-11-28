"""Owned synthetic archive and PE negative controls; no vendor files needed."""
import hashlib
import io
import json
from pathlib import Path
import struct
import tempfile
import unittest
import zipfile
from vmr_archive_audit import Segments, audit, fingerprint, pe_metadata


def fixture_pe():
    b=bytearray(1024);b[:2]=b'MZ';struct.pack_into('<I',b,0x3c,128);b[128:132]=b'PE\0\0'
    struct.pack_into('<HHIIIHH',b,132,0x8664,1,0,0,0,240,0x2000)
    opt=152;struct.pack_into('<H',b,opt,0x20b);struct.pack_into('<I',b,opt+16,0x1000)
    struct.pack_into('<II',b,opt+56,0x2000,512);struct.pack_into('<I',b,opt+108,16)
    struct.pack_into('<II',b,opt+112,0x1040,40);struct.pack_into('<II',b,opt+112+3*8,0x1080,24)
    section=392;b[section:section+8]=b'.text\0\0\0';struct.pack_into('<IIII',b,section+8,512,0x1000,512,512)
    struct.pack_into('<I',b,section+36,0x60000020);struct.pack_into('<I',b,512+0x40+24,3)
    return bytes(b)


def digest(data):return hashlib.sha256(data).hexdigest()


class TestArchiveAudit(unittest.TestCase):
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
    def tearDown(self):self.tmp.cleanup()
    def parts(self,raw):
        pieces=[raw[:31],raw[31:93],raw[93:]];paths=[];rows=[]
        for i,b in enumerate(pieces):
            p=self.root/f'part{i}';p.write_bytes(b);paths.append(p);rows.append({'file':p.name,'sha256':digest(b),'size_bytes':len(b)})
        return paths,{'parts':rows,'original_sha256':digest(raw),'original_size_bytes':len(raw)}
    def archive(self, bad_descriptor=False, duplicate_id=False):
        data=io.BytesIO();names=[]
        with zipfile.ZipFile(data,'w',zipfile.ZIP_DEFLATED) as z:
            for i in range(31):
                name=f'Module{i}';base=f'Owned/Modules/{name}.epl/Contents/';engine=base+f'x64/{name}.epl';names.append(engine)
                z.writestr(engine,fixture_pe())
                z.writestr(base+'Resources/moduleInfo.json',json.dumps({'ModuleId':str(0 if duplicate_id else i),'Version':'1.0','FileName':'wrong' if bad_descriptor and i==10 else name,'EplCategoriesShort':['Test'],'PluginNames':[name]}))
        paths,m=self.parts(data.getvalue());m.update(candidate_module_paths=names,zip_entry_count=62);p=self.root/'manifest.json';p.write_text(json.dumps(m));return p,paths
    def test_segment_seek(self):
        raw=bytes(range(256));paths,_=self.parts(raw)
        with io.BufferedReader(Segments(paths),buffer_size=16) as f:
            self.assertEqual(f.read(45),raw[:45]);self.assertEqual(f.seek(-20,1),25);self.assertEqual(f.read(100),raw[25:125]);self.assertEqual(f.seek(-12,2),244);self.assertEqual(f.read(),raw[-12:]);self.assertEqual(f.read(),b'')
            with self.assertRaises(ValueError):f.seek(-1)
    def test_fingerprint_and_reordering(self):
        raw=bytes(range(256));paths,m=self.parts(raw);self.assertEqual(fingerprint(paths,m)[1],digest(raw))
        with self.assertRaises(ValueError):fingerprint(paths[::-1],m)
        paths[0].write_bytes(b'x'*31)
        with self.assertRaises(ValueError):fingerprint(paths,m)
    def test_pe(self):
        r=pe_metadata(fixture_pe());self.assertEqual(r['machine'],'0x8664');self.assertEqual(r['unwind_records_raw'],2);self.assertEqual(r['named_exports'],3);self.assertTrue(r['entry_in_executable_section'])
    def test_invalid_pe(self):
        for b in (b'MZ',fixture_pe()[:500],b'NO'+fixture_pe()[2:]):
            with self.assertRaises(ValueError):pe_metadata(b)
        b=bytearray(fixture_pe());struct.pack_into('<I',b,152+112+3*8+4,25)
        with self.assertRaises(ValueError):pe_metadata(b)
        b=bytearray(fixture_pe());struct.pack_into('<I',b,392+20,900)
        with self.assertRaises(ValueError):pe_metadata(b)
    def test_complete_archive(self):
        p,paths=self.archive();r=audit(p,paths);self.assertEqual(r['engine_count'],31);self.assertEqual(r['descriptor_count'],31);self.assertEqual(r['zip_entries'],62);self.assertEqual(len({x['module_id_sha256'] for x in r['rows']}),31)
    def test_descriptor_mismatch(self):
        p,paths=self.archive(bad_descriptor=True)
        with self.assertRaisesRegex(ValueError,'descriptor'):audit(p,paths)
    def test_duplicate_module_id(self):
        p,paths=self.archive(duplicate_id=True)
        with self.assertRaisesRegex(ValueError,'descriptor'):audit(p,paths)
    def test_manifest_mismatch(self):
        p,paths=self.archive();m=json.loads(p.read_text());m['candidate_module_paths'][0]='Owned/Other/Contents/x64/Missing.epl';p.write_text(json.dumps(m))
        with self.assertRaisesRegex(ValueError,'manifest'):audit(p,paths)

if __name__=='__main__':unittest.main()
