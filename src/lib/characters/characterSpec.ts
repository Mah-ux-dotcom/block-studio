import { randomUUID } from "node:crypto";
export type HairLength="bald"|"short"|"medium"|"long";
export interface CharacterSpec {
 id:string; name:string; description:string; gender:"female"|"male"|"androgynous"|"unspecified";
 age:number; muscle:number; weight:number; height:number; race:string; proportions:{shoulderWidth:number;hipWidth:number;legLength:number};
 skinTone:string; hair:{length:HairLength;style:string;color:string;look?:string}; facialHair:string;
 clothing:string[]; details:string[]; revision:number; updatedAt:string;
 /** a ready-made character from the library, used as it is: a name in the bases folder or a character library, a file or folder ("file.blend#Asset" for one asset), or a link */
 base?:string|null;
 /** face design traits (manhwa face shapes): each picks a face shape in Blender and the drawn look */
 face?:FaceDesign;
}
export interface FaceDesign { jaw?:string; eyes?:string; brows?:string; browWeight?:string; nose?:string; lips?:string; cheekbones?:string; neck?:string }
/** Face words in a description -> traits. First match per feature wins; unknown features stay unset. */
const FACE_WORDS:[keyof FaceDesign,string,RegExp][]=[
 ["jaw","square",/\b(square|strong|wide|broad|chiseled|chiselled) (?:jaw|jawline|chin)\b/],
 ["jaw","sharp",/\b(sharp|v[- ]?line|v[- ]shaped|pointed|narrow|slim) (?:jaw|jawline|chin|face)\b/],
 ["jaw","long",/\b(long|oval) (?:face|jaw|jawline)\b/],
 ["jaw","round",/\b(round|soft|baby|chubby) face\b/],
 ["eyes","hooded",/\b(hooded|heavy[- ]lidded|half[- ]lidded|lazy) eyes\b/],
 ["eyes","droopy",/\b(droopy|tired|sleepy|downturned|puppy) eyes\b/],
 ["eyes","sharp",/\b(sharp|fox|cat|upturned|piercing|fierce) eyes\b/],
 ["eyes","narrow",/\b(narrow|slit|thin|small) eyes\b/],
 ["eyes","round",/\b(big|round|wide|large) eyes\b/],
 ["eyes","deep",/\bdeep[- ]set eyes\b/],
 ["browWeight","thick",/\b(thick|bushy|heavy|dark)(?: [a-z]+)? (?:eye)?brows\b/],
 ["browWeight","thin",/\b(thin|light|faint)(?: [a-z]+)? (?:eye)?brows\b/],
 ["brows","angled",/\b(angled|sharp|angry|stern|furrowed)(?: [a-z]+)? (?:eye)?brows\b/],
 ["brows","arched",/\b(arched|curved|raised)(?: [a-z]+)? (?:eye)?brows\b/],
 ["brows","straight",/\b(straight|flat|level)(?: [a-z]+)? (?:eye)?brows\b/],
 ["nose","hooked",/\b(hooked|crooked|broken|roman) nose\b/],
 ["nose","wide",/\b(wide|broad|flat) nose\b/],
 ["nose","small",/\b(small|button|tiny) nose\b/],
 ["nose","sharp",/\b(sharp|pointed|thin|narrow) nose\b|\bhigh (?:nose )?bridge\b/],
 ["nose","straight",/\bstraight nose\b/],
 ["lips","thin",/\bthin lips\b/],
 ["lips","full",/\b(full|thick|plump) lips\b/],
 ["cheekbones","high",/\b(high|sharp|prominent|defined) cheekbones\b/],
 ["neck","thick",/\b(thick|bull|short|wide) neck\b/],
 ["neck","long",/\b(long|slender) neck\b/],
];
export function faceDesignIn(text:string):FaceDesign{
 const s=text.toLowerCase();const face:FaceDesign={};
 for(const [feature,trait,re] of FACE_WORDS)if(!face[feature]&&re.test(s))face[feature]=trait;
 return face;
}
const clamp=(n:number,min:number,max:number)=>Math.max(min,Math.min(max,n));
const has=(s:string,re:RegExp)=>re.test(s);
/** "base model: giant-body", "base body: C:\\Models\\brute.fbx", "body from https://sketchfab.com/3d-models/..."
 * (the value runs to the next comma or semicolon; quotes keep commas); "no base model" clears it. */
export function baseModelIn(text:string):string|null|undefined{
 if(/\bno base (?:model|body)\b/i.test(text))return null;
 const m=/\b(?:base(?:[- ](?:model|body|mesh))?\s*[:=]|base (?:model|body|mesh)\s+(?:is\s+)?|body from\s+)\s*("[^"]+"|'[^']+'|https?:\/\/[^\s,;]+|[^,;\n]+)/i.exec(text);
 if(!m)return undefined;
 const v=m[1].trim().replace(/^["']|["']$/g,"").replace(/[.)]+$/,"").trim();
 return v||undefined;
}
export function parseCharacterSpec(description:string,base?:CharacterSpec):CharacterSpec {
 const text=description.trim();const s=text.toLowerCase();
 const spec:CharacterSpec=base?structuredClone(base):{
  id:randomUUID(),name:"New Character",description:"",gender:"unspecified",age:25,muscle:0.45,weight:0.5,height:1.7,race:"unspecified",
  proportions:{shoulderWidth:0.5,hipWidth:0.5,legLength:0.5},skinTone:"medium",hair:{length:"short",style:"straight",color:"black"},
  facialHair:"none",clothing:[],details:[],revision:0,updatedAt:new Date().toISOString()
 };
 spec.description=text||spec.description;
 const face=faceDesignIn(text);if(Object.keys(face).length)spec.face={...(spec.face||{}),...face};
 const age=s.match(/\b(\d{1,3})\s*(?:years? old|yo)\b/);if(age)spec.age=clamp(Number(age[1]),1,90);
 if(has(s,/\b(female|woman|girl)\b/))spec.gender="female";
 else if(has(s,/\b(male|man|boy)\b/))spec.gender="male";
 else if(has(s,/\bandrogynous\b/))spec.gender="androgynous";
 if(has(s,/\b(east asian|chinese|japanese|korean)\b/))spec.race="East Asian";
 else if(has(s,/\b(south asian|indian|pakistani|bangladeshi)\b/))spec.race="South Asian";
 else if(has(s,/\b(middle eastern|arab)\b/))spec.race="Middle Eastern";
 else if(has(s,/\b(african|black (?:man|woman|person|character))\b/))spec.race="African";
 else if(has(s,/\b(european|white (?:man|woman|person|character))\b/))spec.race="European";
 else if(has(s,/\b(latino|latina|hispanic)\b/))spec.race="Latino/Hispanic";
 if(has(s,/\b(hulking|massive|huge|enormous|giant|colossal|extremely muscular)\b/)&&has(s,/\b(muscular|muscles?|build|body|frame)\b/)){spec.muscle=1;spec.weight=Math.max(spec.weight,0.75);}
 else if(has(s,/\b(muscular|muscle[- ]?bound|bodybuilder|very muscular)\b/))spec.muscle=0.9;
 else if(has(s,/\b(athletic|toned|fit)\b/))spec.muscle=0.7;
 else if(has(s,/\b(slim|lean|slender)\b/))spec.muscle=0.3;
 // "short"/"long" also describe hair, legs and sleeves; only bare body descriptors set height.
 const BODY_PART="(?!\\s*[- ]?(?:hair|haired|legs?|legged|sleeves?|sleeved|torso|neck|arms?|beard|skirt|shorts|coat|dress))";
 const relative=!!base;
 if(relative&&has(s,/\b(much taller|a lot taller)\b/))spec.height=clamp(spec.height+0.12,0.8,2.5);
 else if(relative&&has(s,/\b(much shorter|a lot shorter)\b/))spec.height=clamp(spec.height-0.12,0.8,2.5);
 else if(relative&&has(s,/\b(slightly|a bit|a little) taller\b/))spec.height=clamp(spec.height+0.03,0.8,2.5);
 else if(relative&&has(s,/\b(slightly|a bit|a little) shorter\b/))spec.height=clamp(spec.height-0.03,0.8,2.5);
 else if(relative&&has(s,new RegExp("\\btaller\\b"+BODY_PART)))spec.height=clamp(spec.height+0.07,0.8,2.5);
 else if(relative&&has(s,new RegExp("\\bshorter\\b"+BODY_PART)))spec.height=clamp(spec.height-0.07,0.8,2.5);
 else if(has(s,/\b(very tall|towering|giant)\b/))spec.height=1.95;
 else if(has(s,new RegExp("\\btall(?:er)?\\b"+BODY_PART)))spec.height=1.85;
 else if(has(s,new RegExp("\\b(?:very )?short(?:er)?\\b"+BODY_PART+"(?!\\s+(?:red|black|blonde|blond|brown|grey|gray|white|silver|ginger|blue|pink|purple|curly|wavy|straight|spiky)\\s+hair)")))spec.height=1.58;
 else if(has(s,/\baverage height\b/))spec.height=1.7;
 if(relative){
  if(has(s,/\b(more muscular|bulkier|buffer)\b/))spec.muscle=clamp(spec.muscle+0.15,0,1);
  else if(has(s,/\b(less muscular|leaner|skinnier)\b/))spec.muscle=clamp(spec.muscle-0.15,0,1);
  if(has(s,/\b(heavier|chubbier|fatter)\b/))spec.weight=clamp(spec.weight+0.15,0,1);
  else if(has(s,/\b(lighter|thinner|slimmer)\b/))spec.weight=clamp(spec.weight-0.15,0,1);
  if(has(s,/\bolder\b/))spec.age=clamp(spec.age+10,1,90);
  else if(has(s,/\byounger\b/))spec.age=clamp(spec.age-10,1,90);
 }
 // 6 ft 7 in, 6'7", 6 feet 2, 188 cm, 1.88 m, 7ft+
 const feetInches=s.match(/\b(\d)\s*(?:ft|feet|foot|'|’)\s*(\d{1,2})\s*(?:in|inch|inches|"|”|'')?(?![\d.])/);
 const explicitHeight=s.match(/\b(\d+(?:\.\d+)?)\s*(m|cm|ft|feet|foot)(?![a-z])/);
 if(feetInches)spec.height=clamp(Number(feetInches[1])*0.3048+Number(feetInches[2])*0.0254,0.8,2.5);
 else if(explicitHeight){const n=Number(explicitHeight[1]);const unit=explicitHeight[2];spec.height=clamp(unit==="cm"?n/100:unit==="ft"||unit==="feet"||unit==="foot"?n*0.3048:n,0.8,2.5);}
 const mass=s.match(/\b(\d{2,3})\s*kg\b/);if(mass)spec.weight=clamp((Number(mass[1])-35)/115,0,1);
 if(has(s,/\b(broad shoulders|wide shoulders)\b/))spec.proportions.shoulderWidth=0.8;
 else if(has(s,/\bnarrow shoulders\b/))spec.proportions.shoulderWidth=0.3;
 if(has(s,/\bwide hips\b/))spec.proportions.hipWidth=0.8;
 else if(has(s,/\bnarrow hips\b/))spec.proportions.hipWidth=0.3;
 if(has(s,/\blong legs\b/))spec.proportions.legLength=0.8;
 else if(has(s,/\bshort legs\b/))spec.proportions.legLength=0.3;
 if(has(s,/\b(fair skin|pale skin)\b/))spec.skinTone="fair";
 else if(has(s,/\blight skin\b/))spec.skinTone="light";
 else if(has(s,/\bolive skin\b/))spec.skinTone="olive";
 else if(has(s,/\b(medium|tan|tanned) skin\b/))spec.skinTone="medium";
 else if(has(s,/\bdark skin\b/))spec.skinTone="dark";
 else if(has(s,/\bdeep skin\b/))spec.skinTone="deep";
 if(has(s,/\b(long|waist[- ]length|flowing)(?:\s+[a-z]+){0,2}\s+hair\b/)||has(s,/\bhair down to\b/))spec.hair.length="long";
 else if(has(s,/\b(medium[- ]length|medium|shoulder[- ]length)(?:\s+[a-z]+){0,2}\s+hair\b/))spec.hair.length="medium";
 else if(has(s,/\bshort(?:\s+[a-z]+){0,2}\s+hair\b/)||has(s,/\b(buzz cut|crew cut)\b/))spec.hair.length="short";
 else if(has(s,/\b(bald|shaved head)\b/))spec.hair.length="bald";
 const hairColor=s.match(/\b(black|brown|blonde|blond|red|ginger|white|silver|grey|gray|blue|pink|purple) hair\b/);if(hairColor)spec.hair.color=hairColor[1];
 if(has(s,/\b(curly|curls)\b/))spec.hair.style="curly";
 else if(has(s,/\b(wavy)\b/))spec.hair.style="wavy";
 else if(has(s,/\b(braids|braided)\b/))spec.hair.style="braided";
 else if(has(s,/\b(ponytail)\b/))spec.hair.style="ponytail";
 else if(has(s,/\b(dreadlocks|locs)\b/))spec.hair.style="locs";
 else if(has(s,/\b(straight)\b/))spec.hair.style="straight";
 // the cut's look picks between meshes of the same length (falling fringe, slicked back, messy)
 if(has(s,/\b(?:a few|loose|stray|some)\s+(?:\w+\s+)?strands\b/))spec.hair.look="strands";
 else if(has(s,/\b(falling|fringe|bangs|hair (?:falls|falling|hanging) over|over (?:his|her|their) (?:eyes|forehead))\b/))spec.hair.look="fringe";
 else if(has(s,/\b(slicked|swept (?:back|up)|combed back|side[- ]swept|side part)\b/))spec.hair.look="slicked";
 else if(has(s,/\b(messy|shaggy|tousled|spiky|unkempt)\b/))spec.hair.look="messy";
 if(has(s,/\b(beard|bearded)\b/))spec.facialHair="beard";
 else if(has(s,/\b(moustache|mustache)\b/))spec.facialHair="moustache";
 else if(has(s,/\b(clean[- ]shaven)\b/))spec.facialHair="none";
 const colors=["red","blue","black","white","green","yellow","brown","purple","grey","gray","orange","navy","khaki","beige"];
 for(const g of ["jeans","shorts","skirt","hoodie","t-shirt","sweater","jacket","dress","suit","pants","trousers","uniform","jumpsuit"]){if(new RegExp("\\b(?:an?|in|wearing|and)\\s+"+g+"\\b").test(s)&&!spec.clothing.some(x=>x.split(" ").pop()===g))spec.clothing.push(g);}
 for(const color of colors){const re=new RegExp("\\b"+color+"\\s+(?:leather\\s+|loose\\s+|baggy\\s+|prison\\s+|tank\\s+)?(jacket|coat|hoodie|t-shirt|tshirt|shirt|sweater|blouse|top|suit|dress|skirt|trousers|pants|jeans|shorts|uniform|jumpsuit)\\b");const m=s.match(re);if(m){const item=color+" "+m[1];spec.clothing=spec.clothing.filter(x=>x.split(" ").pop()!==m[1]);spec.clothing.push(item);}}
 // bare-chested: no top at all (a bottom garment still applies)
 if(has(s,/\b(shirtless|bare[- ]chested|topless|no shirt)\b/)){
  spec.clothing=spec.clothing.filter(x=>!/\b(jacket|coat|hoodie|t-shirt|tshirt|shirt|sweater|blouse|top|suit|uniform|jumpsuit)$/.test(x));
  if(!spec.details.includes("shirtless"))spec.details.push("shirtless");
  if(!spec.clothing.some(x=>/\b(trousers|pants|jeans|shorts|skirt)$/.test(x)))spec.clothing.push("pants");
 }
 if(has(s,/\b(glasses|spectacles)\b/)&&!spec.details.includes("glasses"))spec.details.push("glasses");
 if(has(s,/\bmole\b/)&&!spec.details.includes("mole"))spec.details.push("mole");
 const eye=s.match(/\b(split[- ]iris|heterochromia|scarred eye|one eye)\b/);if(eye&&!spec.details.includes(eye[1]))spec.details.push(eye[1]);
 if(has(s,/\b(scar|scarred)\b/)&&!spec.details.includes("scar"))spec.details.push("scar");
 const removed=s.match(/\b(?:no|without|remove(?: the)?)\s+(?:\w+\s+)?(jacket|coat|hoodie|shirt|suit|dress|trousers|pants|glasses|beard|moustache|mustache)\b/g)||[];
 for(const phrase of removed){const garment=phrase.split(/\s+/).pop()!;spec.clothing=spec.clothing.filter(x=>x.split(" ").pop()!==garment);if(garment==="glasses")spec.details=spec.details.filter(x=>x!=="glasses");if(["beard","moustache","mustache"].includes(garment))spec.facialHair="none";}
 const baseModel=baseModelIn(text);if(baseModel!==undefined)spec.base=baseModel;
 spec.revision=(base?.revision??0)+1;spec.updatedAt=new Date().toISOString();return spec;
}
export function reviseCharacterSpec(base:CharacterSpec,revision:string):CharacterSpec{return parseCharacterSpec(revision,base);}
