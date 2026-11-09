import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from evidence_replay import assess,host_check,host_sign,make_mutation,evaluate,local_ground_truth,anonymize_journal

class ReplayTest(unittest.TestCase):
    def setUp(self):
        self.a={'worker':'A001','phase':'Fetch','start_index':2,'terminals':[
          {'event_index':4,'type':'result','worker':'A001','source_quality':'primary','item_count':5,'payload_digest':'9'*64}]}
    def test_valid(self):
        self.assertTrue(local_ground_truth(self.a))
        for m in ('status','content','lineage'):self.assertTrue(assess(self.a,m)[0])
    def test_all_mutations_label_inadmissible(self):
        for kind in ('wrong_agent','duplicate_result','empty_payload','unreliable_quality','result_after_failure','plausible_forgery'):
            with self.subTest(kind=kind):self.assertNotEqual(make_mutation(self.a,kind),self.a)
    def test_lineage_rejects_visible_faults(self):
        for kind in ('wrong_agent','duplicate_result','empty_payload','unreliable_quality','result_after_failure'):
            with self.subTest(kind=kind):self.assertFalse(assess(make_mutation(self.a,kind),'lineage')[0])
    def test_lineage_cannot_detect_plausible_forgery(self):
        self.assertTrue(assess(make_mutation(self.a,'plausible_forgery'),'lineage')[0])
    def test_content_sees_empty(self):self.assertFalse(assess(make_mutation(self.a,'empty_payload'),'content')[0])
    def test_content_misses_wrong_agent(self):self.assertTrue(assess(make_mutation(self.a,'wrong_agent'),'content')[0])
    def test_status_accepts_every_corrupted_result(self):
        for kind in ('wrong_agent','duplicate_result','empty_payload','unreliable_quality','result_after_failure','plausible_forgery'):
            self.assertTrue(assess(make_mutation(self.a,kind),'status')[0])
    def test_host_attestation_rejects_forgery(self):
        secret=b'secret-known-only-to-test-host';receipt=host_sign(self.a,secret)
        self.assertTrue(host_check(self.a,receipt,secret))
        self.assertFalse(host_check(make_mutation(self.a,'plausible_forgery'),receipt,secret))
    def test_empty_terminals_rejected(self):
        a={**self.a,'terminals':[]}
        for m in ('status','content','lineage'):self.assertFalse(assess(a,m)[0])
    def test_failed_worker_rejected(self):
        a=make_mutation(self.a,'result_after_failure');a['terminals']=a['terminals'][:1]
        for m in ('status','content','lineage'):self.assertFalse(assess(a,m)[0])
    def test_oracle_is_not_claim_truth(self):
        a={**self.a,'terminals':[dict(self.a['terminals'][0],payload_digest='0'*64)]}
        self.assertTrue(local_ground_truth(a))
    def test_no_untrusted_source_exposed(self):
        raw=[{'type':'started','key':'secret:key','agentId':'private:id','phase':'Fetch'},
             {'type':'result','key':'secret:key','agentId':'private:id','result':{
             'sourceQuality':'secondary','claims':[{'claim':'private narrative','quote':'copyright'}]}}]
        s=str(anonymize_journal(raw))
        self.assertNotIn('private narrative',s)
        self.assertNotIn('copyright',s)
        self.assertNotIn('private:id',s)
        self.assertNotIn('secret:key',s)
    def test_replay_reproducible(self):
        a2={**self.a,'worker':'A002','terminals':[dict(self.a['terminals'][0],worker='A002')]}
        r1=evaluate([self.a,a2],repeats=4,seed=11)
        r2=evaluate([self.a,a2],repeats=4,seed=11)
        self.assertEqual(r1,r2)
        self.assertEqual(r1['replay_cases'],24)

if __name__=='__main__':unittest.main()
