import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
import numpy as np
import soundfile as sf
import observable_audio as oa
from fixture_bench import cohort

class CaptureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory();cls.root=Path(cls.temp.name);cls.probes=cls.root/'probes';oa.generate(cls.probes,44100)
        cls.wet=cls.root/'wet';cls.decl=cohort(cls.probes,cls.wet,'stereo',44100);cls.original=oa.read_json(cls.decl)
    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()
    def setUp(self):self.d=copy.deepcopy(self.original)
    def run_decl(self,**kwargs):
        self.decl.write_text(json.dumps(self.d));return oa.analyze(self.probes,self.wet,self.decl,**kwargs)
    def alter_wav(self,name,row=None,delta=.001):
        p=self.wet/name;data=p.read_bytes();x,fs=sf.read(p,always_2d=True,dtype='float32');x+=delta;sf.write(p,x,fs,subtype='FLOAT');self.addCleanup(p.write_bytes,data)
        if row is not None:self.d['renders'][row]['sha256']=oa.digest(p)
        return oa.digest(p)
    def test_valid(self):
        r=self.run_decl();self.assertEqual(r['status'],'SCREENED_FIXTURE');self.assertTrue(all(any(v['above_floor']) for v in r['observations']));self.assertLess(r['observations'][0]['high']['mono_delta_rms'],1e-7)
    def test_source_hash(self):
        self.d['renders'][0]['source_sha256']='0'*64
        with self.assertRaises(ValueError):self.run_decl()
    def test_duplicate_take(self):
        self.d['renders'][1]=self.d['renders'][0]
        with self.assertRaises(ValueError):self.run_decl()
    def test_readback_drift(self):
        self.d['renders'][0]['after']['test_control']=.1
        with self.assertRaises(ValueError):self.run_decl()
    def test_second_control(self):
        self.d['states']['low']['other']=.1;self.d['states']['high']['other']=.9
        with self.assertRaises(ValueError):self.run_decl()
    def test_wrong_inventory(self):
        self.d['state_inventory_sha256']='0'*64
        with self.assertRaises(ValueError):self.run_decl()
    def test_latency_mismatch(self):
        self.d['renders'][0]['reported_latency_samples']=10
        with self.assertRaises(ValueError):self.run_decl()
    def test_block_mismatch(self):
        self.d['renders'][0]['block_size']=128
        with self.assertRaises(ValueError):self.run_decl()
    def test_reset_missing(self):
        self.d['renders'][0]['reset']=False
        with self.assertRaises(ValueError):self.run_decl()
    def test_modified_wav(self):
        self.alter_wav('low_calibration_a.wav')
        with self.assertRaises(ValueError):self.run_decl()
    def test_repeat_drift(self):
        self.alter_wav('low_calibration_b.wav',1);r=self.run_decl();self.assertEqual(r['status'],'REVIEW_REQUIRED');self.assertNotIn('observations',r);self.assertIn('repeat drift: low/calibration',r['reasons'])
    def test_block_dependence(self):
        self.alter_wav('low_calibration_alternate_block.wav',2);r=self.run_decl();self.assertIn('block dependence: low/calibration',r['reasons']);self.assertNotIn('observations',r)
    def test_bypass_mismatch(self):
        self.d['bypass']['calibration']=self.alter_wav('bypass_calibration.wav');r=self.run_decl();self.assertIn('bypass mismatch: calibration',r['reasons'])
    def test_headroom(self):
        self.alter_wav('low_calibration_a.wav',0,1.5);r=self.run_decl();self.assertTrue(any('headroom review' in x for x in r['reasons']));self.assertNotIn('observations',r)
    def test_invalid_alignment(self):
        self.d['active_timeline_aligned']=False
        with self.assertRaises(ValueError):self.run_decl()
    def test_reference_no_plan(self):
        self.d['scope']='owner_declared_reference'
        with self.assertRaises(ValueError):self.run_decl()
    def test_reference_identity(self):
        self.d['scope']='owner_declared_reference';self.d['target']='test0';p=self.root/'plan.json';rows=[dict(target=f'test{i}',binary_sha256='f'*64,families=['stereo'],capture_status='ready_for_declared_audio_capture') for i in range(47)];p.write_text(json.dumps(dict(schema=1,targets=rows)))
        with self.assertRaises(ValueError):self.run_decl(target_plan=p)
        rows[0]['binary_sha256']=self.d['binary_sha256'];p.write_text(json.dumps(dict(schema=1,targets=rows)));self.assertEqual(self.run_decl(target_plan=p)['status'],'SCREENED_OWNER_DECLARED')
        rows[0]['capture_status']='processor_identity_required';p.write_text(json.dumps(dict(schema=1,targets=rows)))
        with self.assertRaises(ValueError):self.run_decl(target_plan=p)
    def test_container_is_not_processor(self):
        self.d['scope']='owner_declared_reference';self.d['identity_kind']='container'
        with self.assertRaises(ValueError):self.run_decl()
    def test_sparse_peak_drift(self):
        p=self.wet/'low_calibration_b.wav';old=p.read_bytes();x,fs=sf.read(p,always_2d=True,dtype='float32');x[100,0]+=.001;sf.write(p,x,fs,subtype='FLOAT');self.addCleanup(p.write_bytes,old);self.d['renders'][1]['sha256']=oa.digest(p);r=self.run_decl();self.assertIn('repeat drift: low/calibration',r['reasons']);self.assertLess(r['diagnostics'][0]['repeat_rms'][0],1e-5)
    def test_no_overwrite(self):
        with self.assertRaises(FileExistsError):oa.generate(self.probes,44100)

if __name__=='__main__':unittest.main()
