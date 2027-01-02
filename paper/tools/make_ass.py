import json, sys
caps=json.load(open(sys.argv[1]))
def T(s):
    h=int(s//3600); m=int(s%3600//60); sec=s%60
    return "%d:%02d:%05.2f"%(h,m,sec)
hdr="""[Script Info]
ScriptType: v4.00+
PlayResX: 720
PlayResY: 1280
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,DejaVu Sans,44,&H00FFFFFF,&H00FFFFFF,&H9A000000,&H00000000,1,0,0,0,100,100,0,0,3,14,0,2,60,60,150,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
out=[hdr]
for c in caps:
    txt=c["text"].replace("\n"," ").strip()
    out.append("Dialogue: 0,%s,%s,Cap,,0,0,0,,%s"%(T(c["start"]),T(c["end"]),txt))
open(sys.argv[2],"w").write("\n".join(out))
print("ass %d caps"%len(caps))
