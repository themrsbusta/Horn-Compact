"""Compare a second isolated GLES2 run with the archived readbacks."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parent


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--stage",type=Path,required=True)
    a=p.parse_args()
    archive=ROOT/"results/captures.zip"
    with zipfile.ZipFile(archive) as z:
        names=[n for n in z.namelist() if n.endswith(".rgba")]
        differences=[n for n in names if z.read(n)!=(a.stage/"capture"/n).read_bytes()]
    result=dict(format="hc216-repeat/1",compared=len(names),differing=differences,
        first_archive_sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),
        second_capture_sha256=hashlib.sha256((a.stage/"capture/capture.json").read_bytes()).hexdigest())
    if result != json.loads((ROOT/"results/repeat.json").read_bytes()):
        raise ValueError("Repeat receipt differs")
    if differences:
        raise ValueError("Readbacks differ")
    print("Verified",len(names),"identical readbacks")


if __name__=="__main__":
    main()
