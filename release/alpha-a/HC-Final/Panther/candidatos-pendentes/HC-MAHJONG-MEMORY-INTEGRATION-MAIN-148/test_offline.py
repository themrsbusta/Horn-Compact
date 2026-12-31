import copy
import json
import unittest
from analyze import APK,NATIVE,PACKAGE,TARGETS,parse_meminfo,parse_log,validate_run,pair_runs


def fixture():
    frames=[33.333]*900
    report={"workload_version":6,"tile_count":144,"quick":False,"sample_frames":900,
        "effect_quality":1,"redraw_all":False,"svg":False,"sound":True,"panther_effects":True,
        "procedural_glyphs":False,"os":"Android","packed_atlas":False,"engine":{"major":3,"minor":6},
        "mean_frame_ms":33.333,"p95_frame_ms":33.333,"max_frame_ms":33.333}
    samples=[dict(target_s=t,from_launch_ms=4000+t*1000,from_services_ms=t*1000+1,
        collection_ms=100,pid=123,package=PACKAGE,total_pss_kib=100000+t) for t in TARGETS]
    meta=dict(format="hc148-run/1",index=3,profile="stock",sampled=True,complete=True,
        apk_sha256=APK["stock"],native_sha256=NATIVE["stock"],pid=123,launch_ms=4000,
        service_marker_ms=3999,report=report,samples=samples,sampled_peak_pss_kib=100022)
    return meta,frames,report,frames.copy(),{t:(123,100000+t) for t in TARGETS}


class Tests(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(validate_run(*fixture()),[])

    def test_incomplete_or_different_workload(self):
        args=list(fixture());args[1]=args[1][:-1]
        self.assertIn("Frame sequence",validate_run(*args))
        args=list(fixture());args[2]=dict(args[2],tile_count=143)
        self.assertIn("Workload mismatch",validate_run(*args))

    def test_identity_and_pid(self):
        args=list(fixture());args[0]["native_sha256"]="wrong";args[4][5]=(999,100005)
        e=validate_run(*args)
        self.assertIn("APK/native identity",e)
        self.assertIn("Raw PSS mismatch",e)

    def test_missing_and_overlapping_pss(self):
        args=list(fixture());args[0]["samples"].pop()
        self.assertIn("PSS timeline incomplete or unordered",validate_run(*args))
        args=list(fixture());args[0]["samples"][1]["from_launch_ms"]=4001
        self.assertIn("PSS collection bracket",validate_run(*args))

    def test_pair_incomplete_and_wrong_load(self):
        runs=[dict(index=i,profile=p,sampled=True,samples=[
            dict(target_s=t,total_pss_kib=1000+(10 if p=="v17" else 0)) for t in TARGETS])
            for i,p in zip(range(3,9),("stock","v17","v17","stock","stock","v17"))]
        self.assertEqual(pair_runs(runs)[1],[])
        self.assertEqual(pair_runs(runs)[0][0]["v17_minus_stock_kib"],[10]*4)
        self.assertTrue(pair_runs(runs[:-1])[1])
        runs[1]["profile"]="stock"
        self.assertTrue(pair_runs(runs)[1])
        runs[1]["profile"]="v17";runs[1]["samples"].pop()
        self.assertTrue(pair_runs(runs)[1])

    def test_meminfo(self):
        s="** MEMINFO in pid 123 ["+PACKAGE+"] **\r\r\n TOTAL: 100000 TOTAL SWAP PSS: 0"
        self.assertEqual(parse_meminfo(s),(123,100000))
        with self.assertRaises(ValueError):parse_meminfo(s.replace(PACKAGE,"other"))
        with self.assertRaises(ValueError):parse_meminfo(s+s)

    def test_log_chunks(self):
        report={"tile_count":144}
        log='HC_FRAME_SAMPLES '+json.dumps({"index":0,"values_ms":[1,2]})+'\nHC_BENCHMARK '+json.dumps(report)
        self.assertEqual(parse_log(log),(report,[1,2]))
        with self.assertRaises(ValueError):parse_log(log+'\nHC_FRAME_SAMPLES '+json.dumps({"index":0,"values_ms":[1]}))
        with self.assertRaises(ValueError):parse_log(log+'\nHC_FRAME_SAMPLES '+json.dumps({"index":3,"values_ms":[1]}))


if __name__=="__main__":
    unittest.main()
