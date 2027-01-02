import sys, json, numpy as np, torch, torchaudio
import perth
class _NoWM:
    def apply_watermark(self, wav, sample_rate=None, watermark=None): return wav
perth.PerthImplicitWatermarker=_NoWM
from chatterbox.tts import ChatterboxTTS
ref, script, outdir = sys.argv[1], sys.argv[2], sys.argv[3]
lines=[l.strip() for l in open(script) if l.strip()]
voice=ChatterboxTTS.from_pretrained("cpu")
voice.prepare_conditionals(ref, exaggeration=0.5)
sr=voice.sr
gap=int(sr*0.4)
sil=np.zeros(gap,dtype=np.float32)
chunks=[]; caps=[]; t=0.0
for i,ln in enumerate(lines):
    cap=max(5.0, len(ln)*0.085)*2.2 + 2.0   # plausible upper bound; guard against TTS looping
    w=None; d=0.0
    for attempt in range(5):
        temp=0.7 if attempt==0 else 0.4
        cand=voice.generate(ln, exaggeration=0.5, cfg_weight=0.35, temperature=temp).squeeze().numpy()
        d=len(cand)/sr
        if d<=cap or w is None or d<len(w)/sr:
            w=cand                            # keep the shortest so far
        if len(w)/sr<=cap: break
        print("  retry line %d (%.1fs > cap %.1fs)"%(i+1,d,cap), flush=True)
    d=len(w)/sr
    caps.append({"text":ln,"start":round(t,3),"end":round(t+d,3)})
    chunks+= [w, sil]; t+=d+gap/sr
    print("line %d/%d %.2fs"%(i+1,len(lines),d), flush=True)
full=np.concatenate(chunks).astype(np.float32)
torchaudio.save(outdir+"/voice.wav", torch.from_numpy(full).unsqueeze(0), sr)
json.dump(caps, open(outdir+"/caps.json","w"))
print("TOTAL %.2fs"%t)
