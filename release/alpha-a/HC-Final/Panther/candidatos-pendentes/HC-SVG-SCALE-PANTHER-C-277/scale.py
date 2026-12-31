"""Scale the intrinsic SVG viewport while preserving the coordinate system."""
import re
import xml.etree.ElementTree as ET
from decimal import Decimal, InvalidOperation, localcontext
from xml.parsers import expat

SVG="{http://www.w3.org/2000/svg}svg"
NUM=r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?"
LENGTH=re.compile(r"("+NUM+r")(px)?\Z")
SEP=r"(?:\s*,\s*|\s+)"
VIEW=re.compile(r"\s*("+NUM+r")"+SEP+r"("+NUM+r")"+SEP+r"("+NUM+r")"+SEP+r"("+NUM+r")\s*\Z")
ATTR=re.compile(rb"""\s+([A-Za-z_:][A-Za-z0-9_:.-]*)\s*=\s*(["'])(.*?)\2""",re.S)

def require(ok,msg):
    if not ok: raise ValueError(msg)
def number(s):
    try: n=Decimal(str(s))
    except (InvalidOperation,ValueError): raise ValueError("invalid number") from None
    require(n.is_finite() and len(n.as_tuple().digits)<=18 and abs(n.adjusted())<=12,"number range")
    return n
def fmt(n):
    s=format(n,"f")
    return s.rstrip("0").rstrip(".") if "." in s else s
def inspect_svg(data):
    require(isinstance(data,bytes) and 0<len(data)<=4*1024*1024,"SVG bytes/size")
    data.decode("utf-8-sig")
    require(b"\x00" not in data and not re.search(rb"<!\s*(?:DOCTYPE|ENTITY)\b|<\?xml-stylesheet\b",data,re.I),"DTD/stylesheet unsupported")
    decl=re.match(rb"\xef\xbb\xbf|",data)
    enc=re.search(rb"""<\?xml\s+[^?]*encoding\s*=\s*["']([^"']+)["']""",data[:256],re.I)
    require(not enc or enc.group(1).lower() in (b"utf-8",b"us-ascii"),"encoding")
    try: root=ET.fromstring(data)
    except ET.ParseError as e: raise ValueError("invalid XML") from e
    require(root.tag==SVG,"SVG namespace/root")
    require("style" not in root.attrib and "class" not in root.attrib,"root CSS unsupported")
    for e in root.iter():
        tag=e.tag.rsplit("}",1)[-1]
        require(tag not in ("style","script","animate","animateTransform","animateMotion","set"),"dynamic/CSS unsupported")
    dims=[]
    for k in ("width","height"):
        m=LENGTH.fullmatch(root.get(k,""))
        require(m is not None,"explicit numeric/px "+k)
        v=number(m.group(1));require(v>0,"positive "+k)
        dims.append((v,m.group(2) or ""))
    view=None
    if "viewBox" in root.attrib:
        m=VIEW.fullmatch(root.attrib["viewBox"])
        require(m is not None,"viewBox syntax")
        view=tuple(number(v) for v in m.groups())
        require(view[2]>0 and view[3]>0,"viewBox extent")
    return dims,view
def scale_svg(data,factor):
    """Return SVG bytes with scaled width/height and unchanged artwork."""
    dims,view=inspect_svg(data)
    require(not isinstance(factor,bool),"boolean factor")
    f=number(factor);require(f>0,"positive factor")
    with localcontext() as ctx:
        ctx.prec=50
        sizes=[v*f for v,unit in dims]
    require(all(Decimal("0.000001")<=v<=Decimal("1000000") for v in sizes),"viewport budget")
    if f==1: return data
    parser=expat.ParserCreate()
    starts=[]
    def start(name,attrs):
        if not starts: starts.append(parser.CurrentByteIndex)
    parser.StartElementHandler=start
    parser.Parse(data,True)
    pos=starts[0]
    # Match the root tag while respecting quoted attribute values.
    tag=re.match(rb"<[A-Za-z_:][A-Za-z0-9_:.-]*",data[pos:])
    require(tag is not None,"root tag")
    cursor=pos+tag.end();spans={}
    while True:
        m=ATTR.match(data,cursor)
        if not m: break
        spans[m.group(1)]=(m.start(3),m.end(3))
        cursor=m.end()
    end=re.match(rb"\s*/?>",data[cursor:])
    require(end is not None,"root attributes")
    edits=[]
    for k,v,(_,unit) in zip((b"width",b"height"),sizes,dims):
        require(k in spans,"root dimension span")
        a,b=spans[k];edits.append((a,b,(fmt(v)+unit).encode("ascii")))
    if view is None:
        # Supply the original viewport as user coordinates so artwork scales.
        vb="0 0 "+fmt(dims[0][0])+" "+fmt(dims[1][0])
        edits.append((cursor,cursor,(' viewBox="'+vb+'"').encode("ascii")))
    out=data
    for a,b,value in sorted(edits,reverse=True): out=out[:a]+value+out[b:]
    inspect_svg(out)
    return out
