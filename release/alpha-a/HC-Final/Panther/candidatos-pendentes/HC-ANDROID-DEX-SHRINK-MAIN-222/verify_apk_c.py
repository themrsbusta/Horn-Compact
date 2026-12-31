"""Read-only APK comparison. External tools are local and never build."""
import argparse, hashlib, io, json, os, re, struct, subprocess, sys, zipfile, zlib
from pathlib import Path

ABI={"armeabi-v7a":(1,40),"arm64-v8a":(2,183),"x86":(1,3),"x86_64":(2,62)}
DEX=re.compile(r"classes(?:[2-9][0-9]*|1[0-9]+)?\.dex$")
SIG=re.compile(r"META-INF/(?:[^/]+\.(?:SF|RSA|DSA|EC)|MANIFEST\.MF)$",re.I)
def sha(b): return hashlib.sha256(b).hexdigest()
def dex(b):
    if len(b)<112 or not re.fullmatch(rb"dex\n[0-9]{3}\x00",b[:8]): raise ValueError("DEX magic")
    size,header,endian=struct.unpack_from("<III",b,32)
    if size!=len(b) or header<112 or endian!=0x12345678: raise ValueError("DEX header")
    if b[12:32]!=hashlib.sha1(b[32:]).digest() or struct.unpack_from("<I",b,8)[0]!=(zlib.adler32(b[12:])&0xffffffff):
        raise ValueError("DEX checksum")
    return dict(version=b[4:7].decode(),bytes=len(b),sha256=sha(b))
def elf(b):
    if len(b)<52 or b[:4]!=b"\x7fELF" or b[4] not in (1,2) or b[5]!=1: raise ValueError("ELF header")
    cls=b[4]; machine=struct.unpack_from("<H",b,18)[0]
    if cls==2:
        if len(b)<64: raise ValueError("ELF64 header")
        off=struct.unpack_from("<Q",b,32)[0]; ents,num=struct.unpack_from("<HH",b,54)
        fmt="<IIQQQQQQ"; minimum=56
    else:
        off=struct.unpack_from("<I",b,28)[0]; ents,num=struct.unpack_from("<HH",b,42)
        fmt="<IIIIIIII"; minimum=32
    if num and (ents<minimum or off+ents*num>len(b)): raise ValueError("ELF program headers")
    ids=[]
    for n in range(num):
        ph=struct.unpack_from(fmt,b,off+n*ents)
        if ph[0]!=4: continue
        start,length=(ph[2],ph[5]) if cls==2 else (ph[1],ph[4])
        end=start+length
        if end>len(b): raise ValueError("ELF note range")
        while start+12<=end:
            ns,ds,typ=struct.unpack_from("<III",b,start); start+=12
            name=b[start:start+ns]; start+=(ns+3)&~3
            desc=b[start:start+ds]; start+=(ds+3)&~3
            if start>end: raise ValueError("ELF note size")
            if name.rstrip(b"\0")==b"GNU" and typ==3: ids.append(desc.hex())
    return dict(elf_class=cls,machine=machine,build_ids=ids,sha256=sha(b),bytes=len(b))
def inspect(data):
    out={"dex":{},"native":{},"other":{},"signing_entries":{}}
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        seen=set()
        for item in z.infolist():
            n=item.filename
            if n in seen or "\\" in n or n.startswith("/") or ".." in n.split("/"): raise ValueError("ZIP name: "+n)
            seen.add(n)
            if item.is_dir(): continue
            if item.file_size>1024**3: raise ValueError("Entry too large")
            b=z.read(item)
            if DEX.fullmatch(n): out["dex"][n]=dex(b)
            elif re.fullmatch(r"lib/[^/]+/[^/]+\.so",n):
                abi=n.split("/")[1]; info=elf(b)
                if abi not in ABI or (info["elf_class"],info["machine"])!=ABI[abi]: raise ValueError("ABI mismatch: "+n)
                out["native"][n]=info
            elif SIG.fullmatch(n): out["signing_entries"][n]=sha(b)
            else: out["other"][n]=dict(sha256=sha(b),bytes=len(b),compression=item.compress_type)
    if "AndroidManifest.xml" not in out["other"] or not out["dex"]: raise ValueError("Manifest or DEX absent")
    return out
def run(args):
    try:
        r=subprocess.run(list(map(str,args)),capture_output=True,text=True,timeout=120)
        return dict(code=r.returncode,stdout=r.stdout,stderr=r.stderr)
    except (OSError,subprocess.TimeoutExpired) as e: return dict(code=-1,stdout="",stderr=str(e))
def compare(a,b):
    problems=[]
    if a["native"]!=b["native"]: problems.append("native identity changed")
    if a["other"]!=b["other"]: problems.append("non-DEX entries changed (manifest/resources/assets or ZIP compression)")
    if len(b["dex"])>len(a["dex"]): problems.append("DEX count increased")
    size=lambda x:sum(d["bytes"] for d in x["dex"].values())
    if size(b)>size(a): problems.append("DEX bytes increased")
    return problems
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("baseline",type=Path);ap.add_argument("candidate",type=Path)
    ap.add_argument("--sdk",type=Path,default=Path(os.environ.get("LOCALAPPDATA",""))/"Android/Sdk")
    ap.add_argument("--java",type=Path,default=Path(os.environ.get("JAVA_HOME",""))/"bin/java.exe")
    ap.add_argument("--build-tools",default="27.0.3")
    ap.add_argument("--cert-sha256",help="Expected signing certificate SHA-256")
    ap.add_argument("--require-shrink",action="store_true",help="Require a strict reduction in total DEX bytes")
    args=ap.parse_args()
    if args.cert_sha256 and not re.fullmatch("[0-9a-fA-F]{64}",args.cert_sha256): ap.error("Invalid certificate hash")
    files=[args.baseline.resolve(),args.candidate.resolve()]
    bt=args.sdk/"build-tools"/args.build_tools
    result={"format":"hc222-apk-compare/1","artifacts":[],"problems":[]}
    for p in files:
        raw=p.read_bytes(); inv=inspect(raw)
        sig=run([args.java,"-jar",bt/"lib/apksigner.jar","verify","--verbose","--print-certs",p])
        align=run([bt/"zipalign.exe","-c","4",p])
        manifest=run([bt/"aapt.exe","dump","xmltree",p,"AndroidManifest.xml"])
        certs=re.findall(r"Signer #\d+ certificate SHA-256 digest:\s*([0-9a-fA-F]{64})",sig["stdout"])
        certs=sorted(c.lower() for c in certs)
        if sig["code"] or not certs: result["problems"].append("Signature verification failed: "+str(p))
        if args.cert_sha256 and certs!=[args.cert_sha256.lower()]: result["problems"].append("Certificate not expected: "+str(p))
        if align["code"]: result["problems"].append("Alignment failed: "+str(p))
        if manifest["code"] or not manifest["stdout"].strip(): result["problems"].append("Manifest decode failed: "+str(p))
        result["artifacts"].append(dict(path=str(p),sha256=sha(raw),inventory=inv,certificates=certs,
            signature=sig,alignment=align,manifest_decode=manifest))
    a,b=result["artifacts"]
    result["problems"]+=compare(a["inventory"],b["inventory"])
    total=lambda item:sum(d["bytes"] for d in item["inventory"]["dex"].values())
    result["dex_bytes"]={"baseline":total(a),"candidate":total(b),"saved":total(a)-total(b)}
    if args.require_shrink and total(b)>=total(a): result["problems"].append("No strict DEX reduction")
    if not a["inventory"]["native"] or not b["inventory"]["native"]: result["problems"].append("Native libraries absent")
    if a["certificates"]!=b["certificates"]: result["problems"].append("Signer identity changed")
    if a["manifest_decode"]["stdout"]!=b["manifest_decode"]["stdout"]: result["problems"].append("Decoded manifest changed")
    result["passed"]=not result["problems"]
    result["limits"]=["No runtime validation","Certificate equality does not establish production trust without --cert-sha256",
        "zipalign -c 4 checks 4-byte alignment only","Resource equality uses exact uncompressed bytes and compression"]
    print(json.dumps(result,indent=2)); return 0 if result["passed"] else 1
if __name__=="__main__":
    try: sys.exit(main())
    except (OSError,ValueError,zipfile.BadZipFile,struct.error) as e:
        print(json.dumps(dict(passed=False,error=str(e))));sys.exit(2)
