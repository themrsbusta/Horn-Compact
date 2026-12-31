"""Referencia CPU independente OS109. RGBA straight, inteiros half-up."""
from collections import deque

def rounded(n,d):
    if n<0 or d<=0: raise ValueError("arredondamento exige inteiros positivos")
    return (2*n+d)//(2*d)

def flood(labels,width,height,seed,previous=None,respect_label=True):
    if len(labels)!=width*height: raise ValueError("labels")
    x,y=seed
    if not (0<=x<width and 0<=y<height): raise ValueError("seed")
    label=labels[y*width+x]
    if label not in (1,2,3): raise ValueError("seed em barreira")
    fills=bytearray(width*height) if previous is None else bytearray(previous)
    if len(fills)!=width*height: raise ValueError("fills")
    seen=bytearray(width*height)
    start=y*width+x
    seen[start]=1
    queue=deque([start])
    while queue:
        i=queue.popleft()
        fills[i]=label
        px,py=i%width,i//width
        for n in ([i-1] if px>0 else [])+([i+1] if px+1<width else [])+([i-width] if py>0 else [])+([i+width] if py+1<height else []):
            if not seen[n] and labels[n] and (not respect_label or labels[n]==label):
                seen[n]=1
                queue.append(n)
    return fills

def compose(labels_filled,coverage,ink,palette):
    if len(labels_filled)!=len(coverage): raise ValueError("tamanhos")
    out=bytearray()
    for label,ia in zip(labels_filled,coverage):
        fill=palette[str(label)] if label else (0,0,0,0)
        fa=fill[3]
        a=ia+rounded(fa*(255-ia),255)
        if a:
            rgb=[rounded(ink[c]*ia*255+fill[c]*fa*(255-ia),a*255) for c in range(3)]
        else: rgb=[0,0,0]
        if any(not 0<=v<=255 for v in (*rgb,a)): raise ValueError("canal fora de RGBA8")
        out.extend((*rgb,a))
    return bytes(out)

def view(paint,width,height,bg,scale):
    if len(paint)!=width*height*4 or scale not in (1,2):
        raise ValueError("imagem ou escala")
    out=bytearray()
    for y in range(96):
        for x in range(128):
            sx,sy=x//scale,y//scale
            if sx>=width or sy>=height:
                out.extend((*bg,255))
            else:
                p=(sy*width+sx)*4
                r,g,b,a=paint[p:p+4]
                out.extend((*[rounded(c*a+bg[i]*(255-a),255) for i,c in enumerate((r,g,b))],255))
    return bytes(out)

def bbox(before,after,width,height):
    if len(before)!=width*height*4 or len(after)!=len(before): raise ValueError("bbox")
    x0,y0,x1,y1=width,height,-1,-1
    for i in range(width*height):
        p=i*4
        if before[p:p+4]!=after[p:p+4]:
            x,y=i%width,i//width
            x0,y0,x1,y1=min(x0,x),min(y0,y),max(x1,x),max(y1,y)
    return [x0,y0,x1-x0+1,y1-y0+1] if x1>=0 else None
