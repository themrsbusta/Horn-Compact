"""Analyze the Main Panther HC148 collector format. Read-only, no ADB."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import statistics
from zipfile import ZipFile

APK = {"stock":"f936884b93ad4277f3ccb49cf3632de9c2e2d7b484b33a7e268a5159be9e6275",
       "v17":"827dc1d6601a36f048f667378c9be404d6da85c04976dabe68b97208988faa3d"}
NATIVE = {"stock":"558fea8535ba33f28c51500be1e0b1e10fb3ae3c04e2566b9c7204f1c1e7b4ad",
          "v17":"377319d62fdf7775cebbe5976cc448ccaaa0ef5b5e4a4a238d9b5d0c21621f19"}
LIB = "lib/armeabi-v7a/libgodot_android.so"
CXX = "lib/armeabi-v7a/libc++_shared.so"
PACKAGE = "com.panthera.hc.sdkconsumer"
SCHEDULE = [("stock",False),("v17",False),("stock",True),("v17",True),
            ("v17",True),("stock",True),("stock",True),("v17",True)]
TARGETS = [0,5,12,22]


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha(p):
    return sha_bytes(p.read_bytes())


def read(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))


def signature(n):
    n=n.upper()
    return n=="META-INF/MANIFEST.MF" or n.startswith("META-INF/") and n.endswith((".SF",".RSA",".DSA",".EC"))


def verify_inputs(folder):
    inventories = {}
    for profile in ("stock","v17"):
        p=folder/(profile+".apk")
        if sha(p)!=APK[profile]:
            raise ValueError("APK SHA mismatch: "+profile)
        with ZipFile(p) as z:
            names=[n for n in z.namelist() if not n.endswith("/") and not signature(n)]
            if len(names)!=len(set(names)):
                raise ValueError("Duplicate APK entry")
            inv={n:sha_bytes(z.read(n)) for n in names}
            if inv.get(LIB)!=NATIVE[profile]:
                raise ValueError("Native SHA mismatch: "+profile)
            inventories[profile]=inv
    a,b=inventories["stock"].copy(),inventories["v17"].copy()
    cxx=a.pop(CXX,None)
    if cxx!="3da7798b63ad270ebc5cb16afbbd11bcb9db2298e035d98ac1a8d6823aa3c2ea" or CXX in b:
        raise ValueError("C++ runtime mismatch")
    a.pop(LIB);b.pop(LIB)
    if a!=b:
        raise ValueError("Non-native payload mismatch")
    return {"apk_sha256":APK,"native_sha256":NATIVE,"stock_only_cxx_sha256":cxx,
            "common_payload_entries":len(a),"board_gdc_sha256":a.get("assets/board.gdc")}


def parse_meminfo(text):
    text=re.sub(r"\r+\n","\n",text).replace("\r","\n")
    proc=re.findall(r"(?m)^\*\* MEMINFO in pid (\d+) \[([^\]]+)\] \*\*",text)
    modern=re.findall(r"TOTAL PSS:\s*(\d+)",text)
    legacy=re.findall(r"(?m)^\s*TOTAL:\s*(\d+)",text)
    if len(proc)!=1 or proc[0][1]!=PACKAGE or len(modern or legacy)!=1:
        raise ValueError("Invalid process/PSS table")
    return int(proc[0][0]),int((modern or legacy)[0])


def parse_log(text):
    text=re.sub(r"\r+\n","\n",text).replace("\r","\n")
    if re.search(r"SCRIPT ERROR|FATAL EXCEPTION|Fatal signal",text):
        raise ValueError("Runtime error in log")
    reports=re.findall(r"HC_BENCHMARK (\{[^\n]*\})",text)
    if len(reports)!=1:
        raise ValueError("Missing or duplicate report")
    chunks={}
    for match in re.finditer(r"HC_FRAME_SAMPLES (\{[^\n]*\})",text):
        row=json.loads(match[1]);i=row["index"];v=row["values_ms"]
        if type(i) is not int or i in chunks or not v:
            raise ValueError("Duplicate or invalid frame chunk")
        chunks[i]=v
    frames=[]
    for i,v in sorted(chunks.items()):
        if i!=len(frames):
            raise ValueError("Missing frame chunk")
        frames.extend(v)
    return json.loads(reports[0]),frames


def validate_run(meta,frames,report,log_frames,raw_samples):
    errors=[]
    profile=meta.get("profile")
    if profile not in APK:
        return ["Unknown profile"]
    if meta.get("format")!="hc148-run/1" or meta.get("complete") is not True:
        errors.append("Incomplete run")
    if meta.get("apk_sha256")!=APK[profile] or meta.get("native_sha256")!=NATIVE[profile]:
        errors.append("APK/native identity")
    if type(meta.get("index")) is not int or not 1<=meta["index"]<=8:
        errors.append("Run index")
    if type(meta.get("sampled")) is not bool:
        errors.append("Sampling mode")
    if type(meta.get("pid")) is not int or meta["pid"]<=0:
        errors.append("PID")
    if meta.get("report")!=report:
        errors.append("Log/report mismatch")
    expected={"workload_version":6,"tile_count":144,"quick":False,"sample_frames":900,
        "effect_quality":1,"redraw_all":False,"svg":False,"sound":True,"panther_effects":True,
        "procedural_glyphs":False,"os":"Android","packed_atlas":False}
    if any(report.get(k)!=v for k,v in expected.items()):
        errors.append("Workload mismatch")
    if report.get("engine",{}).get("major")!=3 or report.get("engine",{}).get("minor")!=6:
        errors.append("Engine version")
    if frames!=log_frames or len(frames)!=900 or any(type(x) not in (int,float) or not math.isfinite(x) or x<=0 for x in frames):
        errors.append("Frame sequence")
    elif frames:
        p95=sorted(frames)[math.ceil(.95*len(frames))-1]
        for key,value in (("mean_frame_ms",statistics.mean(frames)),("p95_frame_ms",p95),("max_frame_ms",max(frames))):
            if not isinstance(report.get(key),(int,float)) or not math.isfinite(report[key]) or abs(report[key]-value)>.002:
                errors.append("Frame metric "+key)
    if not isinstance(meta.get("launch_ms"),(int,float)) or meta["launch_ms"]<=0:
        errors.append("Launch duration")
    if not isinstance(meta.get("service_marker_ms"),(int,float)) or meta["service_marker_ms"]<=0:
        errors.append("Service marker")
    samples=meta.get("samples",[])
    targets=TARGETS if meta.get("sampled") is True else []
    if [s.get("target_s") for s in samples]!=targets:
        errors.append("PSS timeline incomplete or unordered")
    last_end=-1
    for s in samples:
        target=s.get("target_s"); start=s.get("from_launch_ms"); cost=s.get("collection_ms")
        if not isinstance(start,(int,float)) or not isinstance(cost,(int,float)) or cost<=0 or start<last_end:
            errors.append("PSS collection bracket")
        else:
            last_end=start+cost
        relative=s.get("from_services_ms")
        if not isinstance(relative,(int,float)) or not isinstance(target,(int,float)) or relative<target*1000:
            errors.append("PSS target timing")
        marker=meta.get("service_marker_ms")
        if isinstance(start,(int,float)) and isinstance(marker,(int,float)) and isinstance(relative,(int,float)) and abs(start-marker-relative)>2:
            errors.append("PSS clock relation")
        if s.get("pid")!=meta.get("pid") or s.get("package")!=PACKAGE:
            errors.append("PSS PID/package")
        raw=raw_samples.get(target)
        if raw is None or raw!=(meta.get("pid"),s.get("total_pss_kib")) or not isinstance(s.get("total_pss_kib"),int) or s["total_pss_kib"]<=0:
            errors.append("Raw PSS mismatch")
    peak=max((s.get("total_pss_kib",0) for s in samples),default=None)
    if meta.get("sampled_peak_pss_kib")!=peak:
        errors.append("Sampled peak mismatch")
    return errors


def load_run(folder):
    m=read(folder/"run.json")
    frames=read(folder/"frames.json")
    log=(folder/"logcat.txt").read_text(encoding="utf-8-sig",errors="replace")
    report,log_frames=parse_log(log)
    marker_lines=[line for line in log.splitlines() if any(tag in line for tag in ("HC_SERVICES ","HC_FRAME_SAMPLES ","HC_BENCHMARK "))]
    for line in marker_lines:
        m_pid=re.match(r"^\d\d-\d\d\s+\d\d:\d\d:\d\d\.\d+\s+(\d+)\s+\d+\s+[A-Z]\s+godot\s*:",line)
        if not m_pid or int(m_pid[1])!=m.get("pid"):
            raise ValueError("Log marker PID mismatch")
    if sum("HC_SERVICES " in line for line in marker_lines)!=1:
        raise ValueError("Missing or duplicate services marker")
    raw={}
    for s in m.get("samples",[]):
        target=s.get("target_s")
        if target not in TARGETS or s.get("raw")!="meminfo-%02d.txt"%target:
            raise ValueError("Unsafe or unexpected meminfo path")
        raw[target]=parse_meminfo((folder/s["raw"]).read_text(encoding="utf-8-sig",errors="replace"))
    return m,frames,validate_run(m,frames,report,log_frames,raw)


def pair_runs(runs):
    pairs,errors=[],[]
    by_index={r["index"]:r for r in runs}
    if len(by_index)!=len(runs):
        errors.append("Duplicate run index")
    for i in (3,5,7):
        if i not in by_index or i+1 not in by_index:
            continue
        a,b=by_index[i],by_index[i+1]
        if {a["profile"],b["profile"]}!={"stock","v17"} or not a["sampled"] or not b["sampled"]:
            errors.append("Invalid pair "+str(i))
            continue
        stock,v17=(a,b) if a["profile"]=="stock" else (b,a)
        if any([s["target_s"] for s in r["samples"]]!=TARGETS for r in (stock,v17)):
            errors.append("Incomplete pair "+str(i))
            continue
        ds=[y["total_pss_kib"]-x["total_pss_kib"] for x,y in zip(stock["samples"],v17["samples"])]
        pairs.append({"indices":[i,i+1],"v17_minus_stock_kib":ds})
    if len(pairs)!=3:
        errors.append("Three complete sampled pairs required")
    return pairs,errors


def analyze(capture):
    device=read(capture/"device.json")
    guest_text=(capture/"guest-meminfo.txt").read_text(encoding="utf-8-sig",errors="replace")
    mem=re.search(r"(?m)^MemTotal:\s*(\d+)\s*kB",guest_text)
    errors=[]
    if not mem or device.get("ro.kernel.qemu")!="1" or device.get("ro.product.cpu.abilist","").find("armeabi-v7a")<0:
        errors.append("Guest memory or emulator ABI identity")
    runs=[]
    for i,(profile,sampled) in enumerate(SCHEDULE,1):
        matches=list(capture.glob("%02d-%s-%s"%(i,profile,"sampled" if sampled else "baseline")))
        if len(matches)!=1:
            errors.append("Missing run "+str(i));continue
        try:
            m,frames,e=load_run(matches[0])
            if (m.get("index"),m.get("profile"),m.get("sampled"))!=(i,profile,sampled):
                e.append("Schedule mismatch")
            if e:
                errors.append({"run":i,"errors":e});continue
            runs.append({"index":i,"profile":profile,"sampled":sampled,"pid":m["pid"],
                "launch_ms":m["launch_ms"],"service_marker_ms":m["service_marker_ms"],
                "frame_median_ms":statistics.median(frames),
                "frame_p95_ms":sorted(frames)[math.ceil(.95*len(frames))-1],
                "sampled_peak_pss_kib":m["sampled_peak_pss_kib"],
                "samples":m["samples"]})
        except (OSError,ValueError,KeyError,TypeError) as exc:
            errors.append({"run":i,"error":str(exc)})
    expected_dirs={ "%02d-%s-%s"%(i,p,"sampled" if s else "baseline") for i,(p,s) in enumerate(SCHEDULE,1)}
    if {p.name for p in capture.iterdir() if p.is_dir()}!=expected_dirs:
        errors.append("Unexpected run directory")
    pairs,pair_errors=pair_runs(runs)
    errors.extend(pair_errors)
    baseline_comparison={}
    for profile in ("stock","v17"):
        base=[r for r in runs if r["profile"]==profile and not r["sampled"]]
        sampled=[r for r in runs if r["profile"]==profile and r["sampled"]]
        if len(base)==1 and sampled:
            baseline_comparison[profile]={"baseline_p95_ms":base[0]["frame_p95_ms"],
                "sampled_p95_median_ms":statistics.median(r["frame_p95_ms"] for r in sampled),
                "baseline_launch_ms":base[0]["launch_ms"],
                "sampled_launch_median_ms":statistics.median(r["launch_ms"] for r in sampled)}
    dispersion={}
    for j,t in enumerate(TARGETS):
        values=[p["v17_minus_stock_kib"][j] for p in pairs]
        if values:
            dispersion[str(t)]={"median":statistics.median(values),"min":min(values),"max":max(values)}
    return {"format":"hc148-main-analysis/1","passed":not errors,"errors":errors,"device":device,
        "guest_mem_total_kib":int(mem[1]) if mem else None,
        "guest_mem_available_kib":int(m.group(1)) if (m:=re.search(r"(?m)^MemAvailable:\s*(\d+)\s*kB",guest_text)) else None,
        "guest_swap_total_kib":int(m.group(1)) if (m:=re.search(r"(?m)^SwapTotal:\s*(\d+)\s*kB",guest_text)) else None,
        "fps_cap_reported":None,"baseline_vs_sampled":baseline_comparison,"runs":runs,"pairs":pairs,
        "paired_pss_delta_kib_by_target_s":dispersion,
        "limits":["PSS is sampled process memory, not an exact peak.",
        "Host target times are relative to HC_SERVICES observation, not frame numbers.",
        "Force-stop and reinstall do not prove cold filesystem caches.",
        "Launch time and service marker include host/ADB overhead.",
        "Frame samples follow the 120-frame warmup; FPS limit is not reported by this collector.",
        "Baseline versus sampled runs differ in collection overhead; single baseline per profile.",
        "No physical-device or isolated native-module attribution."]}


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--capture",type=Path,required=True)
    p.add_argument("--inputs",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    inputs=verify_inputs(a.inputs)
    result=analyze(a.capture);result["inputs"]=inputs
    with a.output.open("x",encoding="utf-8") as f:
        json.dump(result,f,indent=2,allow_nan=False);f.write("\n")
    return 0 if result["passed"] else 1


if __name__=="__main__":
    raise SystemExit(main())
