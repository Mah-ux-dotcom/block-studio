/**
 * Reads what a description says about the face, hair and body, as numbers the moulder understands
 * (blender/mould_person.py): -1 = much less, 1 = much more than average, missing = not mentioned.
 */
export interface CharacterLook{
 jaw?:number;jawWidth?:number;chinLength?:number;chinWidth?:number;chinPoint?:number;cheekbones?:number;cheeks?:number;faceWidth?:number;
 eyeSize?:number;eyeOpen?:number;eyeTilt?:number;eyeSpacing?:number;eyeColor?:string;
 browThickness?:number;browAngle?:number;browHeight?:number;
 noseLength?:number;noseWidth?:number;noseBridge?:number;noseTip?:number;
 lipFullness?:number;mouthWidth?:number;smile?:number;earSize?:number;
 abs?:number;waist?:number;shirtless?:boolean;
 bangs?:"none"|"short"|"long"|"normal";part?:"left"|"right"|"middle";hairVolume?:number;
}
type Num=Exclude<{[K in keyof CharacterLook]-?:CharacterLook[K] extends number|undefined?K:never}[keyof CharacterLook],undefined>;

/** [part of the face, adjectives, what they change]. An adjective counts when it stands right before or after its part. */
const PARTS:[string,[string,Partial<Record<Num,number>>][]][]=[
 ["jaw(?: ?lines?)?",[["sharp|chiselled|chiseled|defined|angular|cut",{jaw:1}],["strong|square|heavy|powerful",{jaw:.7,jawWidth:.7}],["wide|broad",{jawWidth:.8}],["narrow|slim|slender|thin",{jawWidth:-.8}],["soft|round(?:ed)?|gentle|smooth",{jaw:-.8}],["delicate",{jaw:-.4,jawWidth:-.6}]]],
 ["chin",[["pointed|pointy|sharp",{chinPoint:.9}],["square|wide|broad|strong",{chinWidth:.9}],["narrow|small|delicate",{chinWidth:-.6,chinLength:-.5}],["long",{chinLength:.9}],["short",{chinLength:-.8}],["round(?:ed)?|soft",{chinPoint:-.7}],["cleft",{chinWidth:.4}]]],
 ["cheek ?bones?",[["high|sharp|prominent|defined|strong",{cheekbones:.9}],["soft|low|subtle",{cheekbones:-.6}]]],
 ["cheeks?",[["hollow|sunken|gaunt",{cheeks:-.9,cheekbones:.5}],["full|round|chubby|soft|rosy",{cheeks:.8}]]],
 ["face|features",[["oval",{jawWidth:-.2,chinPoint:.2}],["round",{cheeks:.7,jaw:-.6,chinLength:-.4}],["square",{jaw:.7,jawWidth:.7,chinWidth:.6}],["heart[- ]shaped",{jawWidth:-.6,chinPoint:.8,cheekbones:.4}],["diamond(?:[- ]shaped)?",{jawWidth:-.5,cheekbones:1,chinPoint:.4}],["long|narrow",{faceWidth:-.8,chinLength:.5}],["wide|broad",{faceWidth:.8}],["angular|sharp|chiselled|chiseled",{jaw:.8,cheekbones:.6}],["soft|gentle|delicate",{jaw:-.6,chinWidth:-.4}],["slim|slender|thin|lean",{jawWidth:-.6,cheeks:-.3}]]],
 ["eyes?|gaze|stare",[["big|large|wide|doe|huge",{eyeSize:.9,eyeOpen:.6}],["small|tiny",{eyeSize:-.8}],["narrow|sharp|piercing|cold|intense|fierce",{eyeOpen:-.7,eyeTilt:.4}],["sleepy|tired|hooded|heavy[- ]lidded|droopy",{eyeOpen:-.6,eyeTilt:-.6}],["almond(?:[- ]shaped)?",{eyeOpen:-.1,eyeTilt:.4}],["round",{eyeOpen:.8,eyeTilt:-.1}],["cat(?:[- ]like)?|fox(?:[- ]like)?|upturned|slanted",{eyeTilt:.9,eyeOpen:-.2}],["downturned|gentle|kind|soft|puppy",{eyeTilt:-.7,eyeOpen:.2}],["bright|sparkling",{eyeOpen:.4}],["wide[- ]set",{eyeSpacing:.9}],["close[- ]set",{eyeSpacing:-.9}]]],
 ["(?:eye ?)?brows?",[["thick|bushy|heavy|strong|full|bold",{browThickness:.9}],["thin|fine|slim|delicate",{browThickness:-.8}],["arched|high",{browAngle:.8}],["straight|flat",{browAngle:-.8}],["angry|stern|sharp|angled",{browAngle:.6,browHeight:-.8}],["low",{browHeight:-.8}]]],
 ["nose",[["straight",{noseBridge:.2}],["small|little|cute",{noseLength:-.8,noseWidth:-.4}],["button",{noseLength:-.9,noseTip:.9,noseBridge:-.4}],["long",{noseLength:.9}],["short",{noseLength:-.7}],["narrow|thin|slim|slender|fine|sharp|refined",{noseWidth:-.8,noseBridge:.4}],["wide|broad|flat",{noseWidth:.9,noseBridge:-.5}],["big|large|strong|prominent",{noseLength:.6,noseWidth:.5,noseBridge:.6}],["high[- ]bridged|high|tall",{noseBridge:.9}],["low[- ]bridged",{noseBridge:-.8}],["roman|aquiline|hooked|hawk(?:ish)?",{noseBridge:1,noseLength:.6,noseTip:-.7}],["upturned|snub|turned[- ]up",{noseTip:1}],["pointed|pointy",{noseWidth:-.6,noseTip:.1}]]],
 ["lips?",[["full|plump|thick|big",{lipFullness:.9}],["thin|narrow",{lipFullness:-.9}],["soft",{lipFullness:.4}]]],
 ["mouth",[["wide|big",{mouthWidth:.9}],["small|little",{mouthWidth:-.9}]]],
 ["ears?",[["big|large",{earSize:.9}],["small",{earSize:-.8}]]],
 ["abs|stomach|six[- ]pack|core",[["defined|ripped|shredded|chiselled|chiseled|sharp|hard|visible|carved|rock[- ]hard",{abs:1.1}],["toned|subtle|light|slight|soft",{abs:.45}],["flat",{abs:.25,waist:.4}]]],
 ["waist",[["slim|narrow|small|thin|slender|tiny",{waist:.9}],["thick|wide",{waist:-.7}]]],
];
const EYE_COLORS="light blue|dark brown|blue|green|brown|hazel|amber|golden|gold|yellow|grey|gray|silver|red|crimson|violet|purple|pink|orange|teal|black|white";
const HARDER=/^(?:very|extremely|really|super|incredibly)$/,SOFTER=/^(?:slightly|somewhat|a bit|fairly|subtly|softly)$/;
const clamp=(n:number)=>Math.max(-1.2,Math.min(1.2,Math.round(n*100)/100));
// words that may stand between an adjective and its part: other adjectives, colours, "and"
const NOUN_BREAK=/\b(?:and|with|but|his|her|their|has|having|a|an|the|,)\b/;

export function parseLook(description:string,base?:CharacterLook):CharacterLook{
 const s=description.toLowerCase().replace(/[“”"]/g," ").replace(/\s+/g," ");
 const look:CharacterLook={...(base||{})};
 for(const [part,words] of PARTS){
  // "sharp narrow blue eyes", "eyes that are narrow", "his jaw is sharp"
  for(const m of s.matchAll(new RegExp("\\b(?:"+part+")\\b","g"))){
   const from=s.slice(Math.max(0,m.index-60),m.index),after=s.slice(m.index+m[0].length,m.index+m[0].length+34);
   const clause=from.split(/[.;:]|\b(?:with|has|have|having|his|her|their|an?|the|wearing|in)\b/).pop()||"";
   // in a list, only the last item belongs to this part: "sharp jaw, thin nose"
   const items=clause.split(/,|\band\b/);let own=items.pop()||"";
   while(items.length&&!hasOtherPart(items[items.length-1],part))own=items.pop()+" "+own;
   const behind=(after.match(/^\s*(?:that\s+)?(?:is|are|was|were|looks?)\s+([a-z\- ]+)/)||[])[1]||"";
   const text=own+" | "+behind.split(/\b(?:and|with|but)\b/)[0];
   for(const [w,change] of words){
    const hit=text.match(new RegExp("(?:\\b(very|extremely|really|super|incredibly|slightly|somewhat|fairly|subtly|not|no)\\s+)?(?<![a-z-])(?:"+w+")(?![a-z])"));
    if(!hit||hit[1]==="not"||hit[1]==="no")continue;
    const k=hit[1]?(HARDER.test(hit[1])?1.25:SOFTER.test(hit[1])?.5:1):1;
    for(const [key,v] of Object.entries(change) as [Num,number][])look[key]=clamp(v*k);
   }
  }
 }
 const eye=s.match(new RegExp("\\b("+EYE_COLORS+")(?:[- ](?!hair|skin)[a-z-]+){0,2}[- ]eye(?:s|d)?\\b"))||s.match(new RegExp("\\beyes?\\s+(?:is|are|as)\\s+(?:\\w+\\s+)?("+EYE_COLORS+")\\b"));
 if(eye)look.eyeColor=eye[1];
 if(/\b(?:handsome|good[- ]looking|attractive)\b/.test(s)){look.jaw??=.6;look.cheekbones??=.5;look.noseBridge??=.3;look.noseWidth??=-.4;look.eyeTilt??=.3;}
 if(/\b(?:beautiful|pretty|gorgeous|cute|lovely)\b/.test(s)){look.eyeSize??=.5;look.noseWidth??=-.5;look.noseLength??=-.3;look.lipFullness??=.4;if((look.cheeks??0)<=0&&(look.jaw??0)>=0){look.chinPoint??=.4;look.jawWidth??=-.3;}}
 if(/\b(?:six|eight)[- ]pack\b/.test(s)&&(look.abs??0)<.9)look.abs=1;
 else if(/\babs\b/.test(s)&&look.abs===undefined)look.abs=.85;
 if(/\b(?:shirtless|bare[- ]chested|topless|no shirt|without a shirt)\b/.test(s))look.shirtless=true;
 else if(/\b(?:shirt|hoodie|jacket|coat|sweater|suit)\b/.test(s)&&base)look.shirtless=false;
 if(/\b(?:smiling|smile|cheerful|grinning)\b/.test(s))look.smile=.8;
 else if(/\b(?:frowning|stern|serious|grim)\b/.test(s))look.smile=-.5;
 if(/\b(?:no bangs|without bangs|no fringe|swept[- ]back|slicked[- ]back)\b/.test(s))look.bangs="none";
 else if(/\blong (?:bangs|fringe)\b/.test(s))look.bangs="long";
 else if(/\bshort (?:bangs|fringe)\b/.test(s))look.bangs="short";
 else if(/\b(?:bangs|fringe)\b/.test(s))look.bangs="normal";
 if(/\b(?:middle|centre|center)[- ]part(?:ed|ing)?\b/.test(s))look.part="middle";
 else if(/\bpart(?:ed|ing) (?:on|to) the right\b/.test(s))look.part="right";
 else if(/\bpart(?:ed|ing) (?:on|to) the left\b/.test(s))look.part="left";
 if(/\b(?:voluminous|thick|fluffy|full)(?:[ ,][a-z-]+){0,3} hair\b/.test(s))look.hairVolume=.9;
 else if(/\b(?:thin|flat|fine)(?:[ ,][a-z-]+){0,2} hair\b/.test(s))look.hairVolume=-.6;
 return look;
}
const NAMES=PARTS.map(([p])=>p).concat(["hair","skin","shoulders?","legs?","arms?","beard"]);
function hasOtherPart(text:string,part:string){return NOUN_BREAK.test(text.trim().split(" ")[0]||"")||NAMES.some(n=>n!==part&&new RegExp("\\b(?:"+n+")\\b").test(text));}

/** Hairstyle named in the text, in the moulder's words. */
export function hairStyle(description:string):string|null{
 const s=description.toLowerCase();
 const list:[RegExp,string][]=[[/\bafro\b/,"afro"],[/\bmohawk\b/,"mohawk"],[/\bundercut\b/,"undercut"],[/\b(?:buzz ?cut|crew ?cut|shaved short|military cut)\b/,"buzz"],
  [/\b(?:slicked|swept|combed)[- ]back\b/,"slicked"],[/\b(?:pony ?tail)\b/,"ponytail"],[/\b(?:hair ?bun|top ?knot|man ?bun|in a bun|with a bun)\b/,"bun"],[/\b(?:braids?|braided|plait)\b/,"braided"],
  [/\b(?:dreadlocks|dreads|locs)\b/,"locs"],[/\b(?:curly|curls)\b/,"curly"],[/\bwavy\b/,"wavy"],[/\b(?:spiky|spiked)\b/,"spiky"],[/\b(?:messy|tousled|unkempt|wild|shaggy|untidy)\b/,"messy"],
  [/\b(?:side[- ]part(?:ed|ing)?|side[- ]swept|parted (?:on|to) the)\b/,"side"],[/\b(?:middle|centre|center)[- ]part/,"middle"],[/\bstraight(?:[ ,]+[a-z-]+){0,3} hair\b/,"straight"]];
 for(const [re,style] of list)if(re.test(s))return style;
 return null;
}
const GARMENT="turtleneck|t-shirt|tshirt|tank top|shirt|blouse|sweater|hoodie|vest|jacket|coat|blazer|cardigan|suit|robe|uniform|trousers|pants|jeans|leggings|joggers|shorts|skirt|dress|gown|boots|shoes|sneakers";
const CLOTH_COLORS="light blue|red|blue|black|white|green|yellow|brown|purple|grey|gray|cream|beige|navy|pink|orange|gold|silver|crimson|teal|khaki|maroon|olive|violet|turquoise";
/** ["black coat", "white shirt", ...]: every garment named, with its colour when given. */
export function garments(description:string):string[]{
 const s=description.toLowerCase();const out:string[]=[];
 for(const m of s.matchAll(new RegExp("(?:\\b(no|without|remove(?: the)?)\\s+)?(?:\\b("+CLOTH_COLORS+")\\b(?:[ -](?!and|with|hair|eyes)[a-z-]+){0,2}?[ -])?\\b("+GARMENT+")\\b","g"))){
  if(m[1])continue;
  const garment=m[3]==="tank top"?"tank":m[3];
  const item=m[2]?m[2]+" "+garment:garment;
  if(!out.some(x=>x.split(" ").pop()===garment))out.push(item);
  else if(m[2])out[out.findIndex(x=>x.split(" ").pop()===garment)]=item;
 }
 return out;
}
/** Words about looks that nothing here understands yet, so the app can say so instead of dropping them. */
export function notUnderstood(description:string):string[]{
 const s=description.toLowerCase();
 const list=["tattoos?","freckles?","piercings?","earrings?","necklace","horns","wings","tail","fangs","elf ears|pointed ears","eye ?patch","mask","hat","cap","crown","cape|cloak","armou?r","scarf","gloves","tie","belt","mole","dimples?","heterochromia","glasses|spectacles","scars?|scarred"];
 return list.map(w=>s.match(new RegExp("\\b(?:"+w+")\\b"))?.[0]).filter((x):x is string=>!!x);
}
