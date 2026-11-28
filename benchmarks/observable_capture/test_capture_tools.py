import copy,json,tempfile,unittest
from pathlib import Path
import observable_audio as oa
from fixture_bench import cohort
from prepare_capture import template,seal
import key_observation as ko

class AdditionalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.root=Path(cls.tmp.name);cls.probes=cls.root/'audio';oa.generate(cls.probes,44100);cls.key=cls.root/'key';cls.km=ko.generate(cls.key,44100);cls.wet=cls.root/'wet';cls.decl=cohort(cls.probes,cls.wet,'stereo',44100);cls.d=oa.read_json(cls.decl)
        cls.plan=cls.root/'plan.json';rows=[dict(target=f'test{i}',binary_sha256=cls.d['binary_sha256'],families=['stereo'],capture_status='ready_for_declared_audio_capture') for i in range(47)];cls.plan.write_text(json.dumps(dict(schema=1,targets=rows)))
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()
    def test_template_unqualified(self):
        p=self.root/'blank.json';d=template(self.plan,self.probes,'test0','stereo',p);self.assertEqual(len(d['renders']),12);self.assertFalse(d['authorized']);self.assertIsNone(d['reported_latency_samples']);self.assertEqual(d['states']['low'],{})
        with self.assertRaises(ValueError):oa.validate_identity(d)
    def test_seal(self):
        d=copy.deepcopy(self.d);d.update(scope='owner_declared_reference',target='test0');d['state_inventory_sha256']=None;d['bypass']={k:None for k in oa.STIMULI}
        for r in d['renders']:r['sha256']=None
        p=self.root/'filled.json';p.write_text(json.dumps(d));out=self.root/'sealed.json';r=seal(self.plan,self.probes,self.wet,p,out);self.assertEqual(r['status'],'SCREENED_OWNER_DECLARED');self.assertEqual(oa.analyze(self.probes,self.wet,out,target_plan=self.plan),r)
    def key_decl(self):
        d=dict(schema=1,processor='simulated known-answer test',version='test',host='test only',settings='fixed',observation_method='synthetic metadata fixture, not Auto-Key',binary_sha256=ko.AUTO_KEY_SHA,authorized=True,fresh_reset=True,same_settings=True,observations=[])
        folder=self.root/'evidence';folder.mkdir(exist_ok=True)
        for c in self.km['cases']:
            for t in ('a','b'):
                e=folder/f"{c['id']}_{t}.json";e.write_text(json.dumps(dict(scope='simulated test observation',case=c['id'],take=t)))
                d['observations'].append(dict(id=c['id'],take=t,tonic=c['intended_tonic'],mode=c['intended_mode'],source_sha256=c['sha256'],evidence_extension='json',observation_evidence_sha256=oa.digest(e)))
        return d
    def key_result(self,d):
        p=self.root/'key_declaration.json';p.write_text(json.dumps(d));return ko.screen(self.key,p)
    def test_key_fixture(self):
        d=self.key_decl();r=self.key_result(d);self.assertEqual((r['cases'],r['repeat_agreement'],r['intended_agreement']),(12,12,12))
    def test_key_unknown_and_drift(self):
        d=self.key_decl();d['observations'][0].update(tonic=None,mode=None);r=self.key_result(d);self.assertEqual((r['repeat_agreement'],r['intended_agreement'],r['unknown']),(11,11,1))
    def test_key_wrong_identity(self):
        d=self.key_decl();d['binary_sha256']='0'*64
        with self.assertRaises(ValueError):self.key_result(d)
    def test_key_missing_evidence(self):
        d=self.key_decl();d['observations'][0]['observation_evidence_sha256']='0'*64
        with self.assertRaises(ValueError):self.key_result(d)
    def test_key_duplicate(self):
        d=self.key_decl();d['observations'][1]=d['observations'][0]
        with self.assertRaises(ValueError):self.key_result(d)

if __name__=='__main__':unittest.main()
