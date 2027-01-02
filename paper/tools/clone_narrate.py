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
    w=voice.generate(ln, exaggeration=0.5, cfg_weight=0.35, temperature=0.7).squeeze().numpy()
    d=len(w)/sr
    caps.append({"text":ln,"start":round(t,3),"end":round(t+d,3)})
    chunks+= [w, sil]; t+=d+gap/sr
    print("line %d/%d %.2fs"%(i+1,len(lines),d), flush=True)
full=np.concatenate(chunks).astype(np.float32)
torchaudio.save(outdir+"/voice.wav", torch.from_numpy(full).unsqueeze(0), sr)
json.dump(caps, open(outdir+"/caps.json","w"))
print("TOTAL %.2fs"%t)
