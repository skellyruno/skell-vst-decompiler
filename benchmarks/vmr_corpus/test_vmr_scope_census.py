"""Owned decoder and selection regressions; never require a commercial binary."""
import hashlib
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest
from test_vmr_archive_audit import fixture_pe
from vmr_scope_census import eligible_ranges,select,parse,compare,decoder


class TestScopeCensus(unittest.TestCase):
    def test_selection(self):
        rows=[(i*512,i*512+128,0,i) for i in range(20)]
        a=select(rows);self.assertEqual(len(a),8);self.assertEqual(len({r[:2] for r in a}),8);self.assertEqual(a,select(rows));self.assertEqual([r[-1] for r in a],['stratified']*4+['marker_count']*4)
        with self.assertRaises(ValueError):select(rows,0)
    def test_bounds(self):
        b=bytearray(fixture_pe());struct.pack_into('<III',b,512+0x80,0x1100,0x1180,0);struct.pack_into('<III',b,512+0x80+12,0x1180,0x1200,0)
        data=bytes(b);sha=hashlib.sha256(data).hexdigest();_,n,r=eligible_ranges(data,sha,[]);self.assertEqual(n,2);self.assertEqual(len(r),2)
        self.assertEqual(len(eligible_ranges(data,sha,[(0x1101,0x1102)])[2]),1)
        with self.assertRaisesRegex(ValueError,'fingerprint'):eligible_ranges(data,'0'*64,[])
        b=bytearray(fixture_pe());struct.pack_into('<I',b,152+108,1)
        with self.assertRaisesRegex(ValueError,'exception directory'):eligible_ranges(bytes(b),hashlib.sha256(b).hexdigest(),[])
    def test_parse(self):
        s='  1000: addss xmm0,xmm1\n1004: mulss xmm0,xmm2\n1008: ret\n1010: nop'
        self.assertEqual(parse(s,0x1000,0x1010),[(0x1000,'addss'),(0x1004,'mulss'),(0x1008,'ret')])
        with self.assertRaisesRegex(ValueError,'duplicate'):parse(s+'\n1004: addss',0x1000,0x1010)
        with self.assertRaisesRegex(ValueError,'first'):parse(s,0x1001,0x1010)
    def test_compare(self):
        a=[(0x1000,'addss'),(0x1004,'mulss'),(0x1008,'ret')];r=compare(a,a);self.assertEqual(r['agreed_sites'],2);self.assertEqual(r['agreed_fp_sites'],2);self.assertEqual(r['agreed_span_bytes'],8)
        b=[(0x1000,'subss'),(0x1004,'mulss'),(0x1008,'ret')];self.assertEqual(compare(a,b)['mnemonic_or_span_disagreement'],1)
        self.assertIsNone(r['shape'])
    def test_shape_is_relative(self):
        a=[(100+i*4,'addss') for i in range(18)];b=[(200+i*4,'addss') for i in range(18)]
        self.assertEqual(compare(a,a)['shape'],compare(b,b)['shape']);self.assertIsNotNone(compare(a,a)['shape']);b[5]=(220,'mulss');self.assertIsNone(compare(a,b)['shape'])
    @unittest.skipUnless(all(shutil.which(x) for x in ['clang','lld-link','objdump','llvm-objdump']),'requires owned PE compiler and both decoders')
    def test_actual_owned_pe_decoders(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);(p/'owned.c').write_text('int _fltused=0; __declspec(dllexport) double owned(double a,double b){return a*b+a-b;}\n')
            subprocess.run(['clang','--target=x86_64-pc-windows-msvc','-O2','-c',str(p/'owned.c'),'-o',str(p/'owned.obj')],check=True,capture_output=True,timeout=20)
            subprocess.run(['lld-link','/dll','/noentry','/nodefaultlib',f'/out:{p/"owned.dll"}',str(p/'owned.obj')],check=True,capture_output=True,timeout=20)
            b=(p/'owned.dll').read_bytes();pe=struct.unpack_from('<I',b,0x3c)[0];opt=pe+24;osize=struct.unpack_from('<H',b,pe+20)[0];base=struct.unpack_from('<Q',b,opt+24)[0];s=opt+osize
            vs,va,rs,fo=struct.unpack_from('<IIII',b,s+8);self.assertEqual(b[s:s+5],b'.text');end=base+va+min(vs,rs)
            r=compare(decoder(p/'owned.dll',base+va,end,'objdump'),decoder(p/'owned.dll',base+va,end,'llvm-objdump'))
            self.assertGreaterEqual(r['agreed_fp_sites'],2);self.assertEqual(r['mnemonic_or_span_disagreement'],0)

if __name__=='__main__':unittest.main()
