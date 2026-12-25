"""Voice + original synthesised score and effects -> mix.wav (stereo 44.1k)."""
import json,sys,numpy as np,wave
S=sys.argv[1]; sr=44100; tl=json.load(open(S+"/timeline.json")); T=tl[-1]["shotEnd"]; N=int(T*sr); r=np.random.default_rng(4)
v=np.load(S+"/voice.npy"); v=np.interp(np.arange(N)/sr,np.arange(len(v))/22050,v)
v=v/np.abs(v).max()*0.86
L=np.zeros(N+sr*6); R=L.copy()
def add(x,at,pan=0,g=1):
    i=int(at*sr); 
    if i<0 or i>=N: return
    n=min(len(x),len(L)-i); L[i:i+n]+=x[:n]*g*np.sqrt((1-pan)/2); R[i:i+n]+=x[:n]*g*np.sqrt((1+pan)/2)
f=lambda m:440*2**((m-69)/12)
def piano(m,d=2.8):
    t=np.arange(int(d*sr))/sr; y=sum(a*np.sin(2*np.pi*f(m)*k*(1+.0004*k*k)*t)*np.exp(-t*(1.3+.9*k)) for k,a in((1,1),(2,.45),(3,.2),(4,.1),(5,.05))); return y*np.minimum(1,t/.006)
def pad(ms,d):
    t=np.arange(int((d+1.5)*sr))/sr; e=np.clip(t/1.2,0,1)*np.clip((d+1.5-t)/1.5,0,1)
    return e*sum(np.sin(2*np.pi*f(m)*(1+c)*t+p)+.3*np.sin(4*np.pi*f(m)*(1+c)*t) for m in ms for c,p in((-.0018,0),(.0021,1)))/len(ms)/2
def noise(d,lo,hi):
    n=int(d*sr); F=np.fft.rfft(r.standard_normal(n)); q=np.fft.rfftfreq(n,1/sr); F*=1/(1+(lo/np.maximum(q,1))**4)/(1+(q/hi)**4); x=np.fft.irfft(F,n); return x/np.abs(x).max()
st=lambda n:tl[n-1]["shotStart"]; en=lambda n:tl[n-1]["shotEnd"]
beat=0.62; major=[(57,60,64),(53,57,60),(48,52,55),(55,59,62)]; dark=[(57,60,64),(53,56,60),(50,53,57),(52,56,59)]; end=[(53,57,60),(55,59,62),(57,60,64),(48,52,55)]
t=0;b=0
while t<T-1.5:
    storm=st(11)<=t<st(18)-.1; hush=st(18)-.1<=t<st(20); late=t>=st(20)
    ch=(dark if storm else end if late else major)[b%4]; bar=beat*4
    if hush: t+=beat; continue
    add(pad([ch[0]-12,*ch],bar),t,0,.10 if not storm else .13)
    pat=[0,1,2,1,2,1,0,2] if not storm else [0,2,1,2]
    for k,p in enumerate(pat):
        at=t+k*bar/len(pat)
        if at<T-2: add(piano(ch[p]+(12 if k%3 else 24 if late and k%4==0 else 12)),at+r.normal(0,.006),(-.3,.3)[k%2],.085*(1.25 if late else 1))
    add(piano(ch[0]-12,3.5),t,0,.12)
    if storm: 
        for k in range(4): x=np.arange(int(.35*sr))/sr; add(np.sin(2*np.pi*52*x)*np.exp(-x*14),t+k*beat,0,.22)
    t+=bar;b+=1
def chime(at,g=.12):
    for i,m in enumerate((76,83,88,95)): add(piano(m,3),at+i*.07,(-.5,.5)[i%2],g)
    x=np.arange(int(1.4*sr))/sr; add(np.sin(2*np.pi*(220+500*x)*x)*np.sin(np.pi*x/1.4)**2,at-.5,0,.05)
d=lambda n:en(n)-st(n)
chime(st(2)+.62*d(2)); chime(st(4)+.38*d(4)); [chime(st(6)+(.08+.24*k)*d(6),.08) for k in range(3)]; chime(st(18)+.47*d(18),.14); chime(st(19)+.1,.15); chime(st(27)+.4*d(27),.1)
# truck: engine, horn, brakes
x=np.arange(int(1.7*sr))/sr; add(noise(1.7,40,300)*np.minimum(1,x/1.2),st(4),.2,.35)
h=np.arange(int(.7*sr))/sr; add(np.sign(np.sin(2*np.pi*311*h))*.5+np.sign(np.sin(2*np.pi*392*h))*.5,st(4)+.55,.1,.055)
q=np.arange(int(.7*sr))/sr; add(noise(.7,1800,4200)*np.exp(-q*4),st(4)+.38*d(4),.2,.12)
# storm: rain, thunder, power down
a,bz=st(11),en(19); n=bz-a; e=np.arange(int(n*sr))/sr; add(noise(n,700,7000)*np.clip(e/.6,0,1)*np.clip((n-e)/.8,0,1),a,0,.17)
def thunder(at,g=.6): x=np.arange(int(2.6*sr))/sr; add(noise(2.6,25,170)*np.exp(-x*1.5)*np.minimum(1,x/.03),at,0,g)
thunder(st(11)+.5);thunder(st(12)+1.35,.4);thunder(st(13)+.7,.4);thunder(st(13)+.5*d(13)+1,.5);thunder(st(14)+.9,.5)
x=np.arange(int(1.5*sr))/sr; add(np.sin(2*np.pi*(160*x-48*x*x))*np.exp(-x*1.6),st(15)+.5*d(15),0,.25)
x=np.arange(int(d(20)*sr))/sr; add(noise(d(20),200,1600)*(x/x[-1])**2,st(20),0,.10)
# whoosh on scene changes
for k in(3,5,7,10,16,22): x=np.arange(int(.5*sr))/sr; add(noise(.5,300,2500)*np.sin(np.pi*x/.5)**2,st(k)-.25,0,.10)
bed=np.stack([L[:N],R[:N]]); 
# small room reverb, then duck under the voice
ir=np.exp(-np.arange(int(1.6*sr))/sr*4.2)*r.standard_normal(int(1.6*sr))*.02; M=2**21*4
wet=np.stack([np.fft.irfft(np.fft.rfft(c,M)*np.fft.rfft(np.roll(ir,i*331),M),M)[:N] for i,c in enumerate(bed)]); bed=bed+wet*.35
env=np.convolve(np.abs(v),np.ones(4410)/4410,'same'); bed*=1-.5*np.clip(env/.08,0,1)
bed*=np.clip((T-np.arange(N)/sr)/2.2,0,1)
m=np.tanh((bed*1.15+v)*1.02); m=m/np.abs(m).max()*.93
w=wave.open(S+"/mix.wav","wb"); w.setnchannels(2); w.setsampwidth(2); w.setframerate(sr); w.writeframes((m.T*32767).astype("<i2").tobytes()); print("mix",T,"bed rms",bed.std(),"voice rms",v.std())
