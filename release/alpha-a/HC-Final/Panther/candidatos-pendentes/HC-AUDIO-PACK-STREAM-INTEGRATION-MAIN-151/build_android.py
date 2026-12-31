"""Build two isolated, debug-signed APKs from verified OS119 native templates."""
import argparse,hashlib,json,os,shutil,struct,subprocess,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent
ENGINE_SHA="aa19acae5bbc67bd7b79e20328ae2d7e2c2bb8589a2934c43c9126d742f60c97"
TEMPLATE_SHA={"control":"bbcd2d44c5642396384dd6a819ebf670fdebff2f1839be087eda6a8d6b0c8450",
              "lean":"679cb156dc02b6e03d9a0d0c6d9404776447360d26665a52d998170357e8ac94"}
NATIVE_SHA={"control":"377319d62fdf7775cebbe5976cc448ccaaa0ef5b5e4a4a238d9b5d0c21621f19",
            "lean":"7dce0c5155f9d395e0f2e5c8b2bba4f9f6126e60251f282a97605e51146d98e8"}
FLAGS=subprocess.CREATE_NO_WINDOW if os.name=="nt" else 0
def sha(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""):h.update(b)
    return h.hexdigest()
def invoke(cmd,env,log,timeout=180):
    p=subprocess.run(list(map(str,cmd)),env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                     timeout=timeout,creationflags=FLAGS)
    log.write_bytes(p.stdout)
    if p.returncode or b"SCRIPT ERROR:" in p.stdout:raise RuntimeError(str(log)+": "+p.stdout[-1500:].decode(errors="replace"))
    return p.stdout
def main():
    p=argparse.ArgumentParser()
    for n in ("stage","godot","control","lean","build-tools","java","keytool","output"):
        p.add_argument("--"+n,type=Path,required=True)
    p.add_argument("--test-key",type=Path,help="Reuse an authorized temporary test key")
    a=p.parse_args();s=a.stage.resolve();out=a.output.resolve()
    if s.exists() or not s.name.endswith(".tempd") or out.exists() or sha(a.godot)!=ENGINE_SHA:
        p.error("New .tempd, new output and pinned Godot required")
    templates={"control":a.control,"lean":a.lean}
    if any(sha(v)!=TEMPLATE_SHA[k] for k,v in templates.items()):p.error("Template hash mismatch")
    s.mkdir(parents=True);(s/"stage.json").write_text(json.dumps(dict(task=151,purpose="build APK")))
    project=s/"project";shutil.copytree(ROOT/"app",project)
    env=os.environ.copy()
    for k in ("APPDATA","LOCALAPPDATA","TEMP","TMP"):
        d=s/("env-"+k.lower());d.mkdir();env[k]=str(d)
    common=[a.godot,"--path",project,"--no-window","--audio-driver","Dummy","--video-driver","GLES2"]
    invoke(common+["--editor","--quit"],env,s/"import.log")
    pack=s/"game.zip";invoke(common+["--export-pack","Android",pack],env,s/"export.log")
    with zipfile.ZipFile(pack) as z:
        members=[(n,z.read(n)) for n in z.namelist() if not n.endswith("/")]
    if not any(n=="project.binary" for n,_ in members):raise ValueError("Missing project.binary")
    password="hc144-local-test"
    if a.test_key:
        key=a.test_key.resolve()
        if not key.is_file() or not any(p.name.endswith(".tempd") for p in key.parents):
            raise ValueError("Temporary test key required")
    else:
        key=s/"temporary.jks"
        invoke([a.keytool,"-genkeypair","-keystore",key,"-storetype","JKS","-alias","hc144","-keyalg","RSA",
                "-keysize","2048","-validity","2","-storepass",password,"-keypass",password,
                "-dname","CN=HC144 local test","-noprompt"],env,s/"keytool.log")
    out.mkdir(parents=True)
    results={}
    for variant,template in templates.items():
        unsigned=s/(variant+"-unsigned.apk");aligned=s/(variant+"-aligned.apk");signed=out/(variant+".apk")
        with zipfile.ZipFile(template) as src,zipfile.ZipFile(unsigned,"x") as dst:
            native="lib/armeabi-v7a/libgodot_android.so"
            if hashlib.sha256(src.read(native)).hexdigest()!=NATIVE_SHA[variant]:raise ValueError("Native hash")
            for info in src.infolist():
                n=info.filename
                if n.startswith("assets/") and not n.startswith("assets/dexopt/"):continue
                if n.upper()=="META-INF/MANIFEST.MF" or (n.upper().startswith("META-INF/") and n.upper().endswith((".SF",".RSA",".DSA",".EC"))):continue
                dst.writestr(info,src.read(n))
            dst.writestr("assets/_cl_",struct.pack("<I",0))
            for n,data in members:
                if n.startswith("/") or ".." in Path(n).parts:raise ValueError("Unsafe pack")
                dst.writestr("assets/"+n,data,compress_type=zipfile.ZIP_DEFLATED)
        invoke([a.build_tools/"zipalign.exe","-p","-f","4",unsigned,aligned],env,s/(variant+"-align.log"))
        jar=a.build_tools/"lib/apksigner.jar"
        invoke([a.java,"-jar",jar,"sign","--ks",key,"--ks-key-alias","hc144","--ks-pass","pass:"+password,
                "--key-pass","pass:"+password,"--out",signed,aligned],env,s/(variant+"-sign.log"))
        invoke([a.java,"-jar",jar,"verify","--verbose",signed],env,s/(variant+"-verify.log"))
        with zipfile.ZipFile(signed) as z:
            if hashlib.sha256(z.read(native)).hexdigest()!=NATIVE_SHA[variant]:raise ValueError("Signed native changed")
        results[variant]=dict(apk_sha256=sha(signed),native_sha256=NATIVE_SHA[variant],bytes=signed.stat().st_size)
    (out/"build.json").write_text(json.dumps(dict(format="hc151-build/1",engine_sha256=ENGINE_SHA,
              pack_sha256=sha(pack),variants=results,signing="temporary debug key, excluded"),indent=2))
    print(json.dumps(results))
if __name__=="__main__":main()
