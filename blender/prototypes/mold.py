"""Mould a figure from basic shapes: cones, capsules and egg shapes, fused into one skin (numpy only)."""
import numpy as np
V=lambda *a: np.array(a,float)
def unit(v): return v/np.linalg.norm(v)
class Clay:
    def __init__(s): s.ops=[]
    def add(s,kind,k,mirror=True,cut=False,**a):
        s.ops.append((kind,k,cut,a))
        if mirror:
            m=lambda v: v*V(-1,1,1)
            s.ops.append((kind,k,cut,{q:(m(v) if q in("a","b","n") else v) for q,v in a.items()}))
    def cone(s,a,b,ra,rb,k=.02,**o): s.add("cone",k,a=V(*a),b=V(*b),ra=ra,rb=rb,**o)
    def egg(s,a,b,w,d,n=(0,-1,0),k=.015,**o): s.add("egg",k,a=V(*a),b=V(*b),w=w,d=d,n=V(*n),**o)
    def ball(s,c,r,k=.015,**o):
        r=V(*r) if hasattr(r,"__len__") else V(r,r,r); c=V(*c)
        s.add("egg",k,a=c-V(0,0,r[2]),b=c+V(0,0,r[2]),w=r[0],d=r[1],n=V(0,-1,0),**o)
def dist(kind,p,a):
    if kind=="cone":
        ab=a["b"]-a["a"]; q=p-a["a"]; t=np.clip(q@ab/(ab@ab),0,1)
        return np.linalg.norm(q-t[...,None]*ab,axis=-1)-(a["ra"]+(a["rb"]-a["ra"])*t)
    u=unit(a["b"]-a["a"]); n=unit(a["n"]-(a["n"]@u)*u); w=np.cross(u,n); L=np.linalg.norm(a["b"]-a["a"])/2
    q=p-(a["a"]+a["b"])/2; R=V(a["w"],a["d"],L); l=np.stack([q@w,q@n,q@u],-1)
    k0=np.linalg.norm(l/R,axis=-1); k1=np.linalg.norm(l/R**2,axis=-1)
    return k0*(k0-1)/np.maximum(k1,1e-9)
def bounds(kind,a):
    r=max(a["ra"],a["rb"]) if kind=="cone" else max(a["w"],a["d"])
    return np.minimum(a["a"],a["b"])-r,np.maximum(a["a"],a["b"])+r
def field(clay,lo,hi,h):
    ax=[np.arange(lo[i],hi[i]+h,h) for i in range(3)]; F=np.full([len(x) for x in ax],.05,np.float32)
    for kind,k,cut,a in clay.ops:
        l,u=bounds(kind,a); m=k*1.6+2*h
        sl=tuple(slice(np.searchsorted(ax[i],l[i]-m),np.searchsorted(ax[i],u[i]+m)) for i in range(3))
        if any(s.stop<=s.start for s in sl): continue
        P=np.stack(np.meshgrid(*[ax[i][sl[i]] for i in range(3)],indexing="ij"),-1)
        d=dist(kind,P,a); f=F[sl]
        if cut: d=-d; g=np.maximum(k-np.abs(f-d),0)/k; F[sl]=np.maximum(f,d)+g**3*k/6
        else: g=np.maximum(k-np.abs(f-d),0)/k; F[sl]=np.minimum(f,d)-g**3*k/6
    return F,ax
def skin(F,ax):
    """Surface nets: one vertex per crossed cell, quads."""
    h=ax[0][1]-ax[0][0]; S=F<0; c=[slice(None,-1),slice(1,None)]
    corners=[(i,j,k) for i in(0,1) for j in(0,1) for k in(0,1)]
    n=sum(S[c[i],c[j],c[k]].astype(np.int8) for i,j,k in corners); cell=(n>0)&(n<8)
    I=np.argwhere(cell); idx=np.full(cell.shape,-1,int); idx[cell]=np.arange(len(I))
    pos=np.zeros((len(I),3)); cnt=np.zeros(len(I))
    for x in corners:
        for d in range(3):
            if x[d]: continue
            y=list(x); y[d]=1; A=I+x; B=I+y; fa=F[tuple(A.T)]; fb=F[tuple(B.T)]; m=(fa<0)!=(fb<0)
            t=np.where(m,fa/np.where(m,fa-fb,1),0); q=np.array(x,float)+np.zeros((len(I),3)); q[:,d]+=t
            pos[m]+=q[m]; cnt[m]+=1
    v=(I+pos/cnt[:,None])*h+np.array([a[0] for a in ax]); quads=[]
    for d in range(3):
        a=[slice(None)]*3; b=[slice(None)]*3; a[d]=c[0]; b[d]=c[1]; X=S[tuple(a)]!=S[tuple(b)]
        E=np.argwhere(X); o=[(d+1)%3,(d+2)%3]; E=E[(E[:,o[0]]>0)&(E[:,o[1]]>0)&(E[:,o[0]]<S.shape[o[0]]-1)&(E[:,o[1]]<S.shape[o[1]]-1)]
        Q=[]
        for i,j in((1,1),(0,1),(0,0),(1,0)):
            e=E.copy(); e[:,o[0]]-=i; e[:,o[1]]-=j; Q.append(idx[tuple(e.T)])
        Q=np.stack(Q,1); f=~S[tuple(E.T)]; Q[f]=Q[f][:,::-1]; quads.append(Q)
    return v,np.concatenate(quads)
