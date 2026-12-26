import { randomUUID } from "node:crypto";
import { garments, hairStyle, parseLook, type CharacterLook } from "./characterLook";
export type HairLength="bald"|"short"|"medium"|"long";
export interface CharacterSpec {
 id:string; name:string; description:string; gender:"female"|"male"|"androgynous"|"unspecified";
 age:number; muscle:number; weight:number; height:number; race:string; proportions:{shoulderWidth:number;hipWidth:number;legLength:number};
 skinTone:string; hair:{length:HairLength;style:string;color:string}; facialHair:string;
 /** Face and body as described, for the moulder (see characterLook.ts). */
 look?:CharacterLook;
 clothing:string[]; details:string[]; revision:number; updatedAt:string;
}
const clamp=(n:number,min:number,max:number)=>Math.max(min,Math.min(max,n));
const has=(s:string,re:RegExp)=>re.test(s);
export function parseCharacterSpec(description:string,base?:CharacterSpec):CharacterSpec {
 const text=description.trim();const s=text.toLowerCase();
 const spec:CharacterSpec=base?structuredClone(base):{
  id:randomUUID(),name:"New Character",description:"",gender:"unspecified",age:25,muscle:0.45,weight:0.5,height:1.7,race:"unspecified",
  proportions:{shoulderWidth:0.5,hipWidth:0.5,legLength:0.5},skinTone:"medium",hair:{length:"short",style:"straight",color:"black"},
  facialHair:"none",clothing:[],details:[],revision:0,updatedAt:new Date().toISOString()
 };
 spec.description=text||spec.description;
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
 if(has(s,/\b(muscular|muscle[- ]?bound|bodybuilder|very muscular)\b/))spec.muscle=0.9;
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
 const explicitHeight=s.match(/\b(\d+(?:\.\d+)?)\s*(m|cm|ft|feet)\b/);
 if(explicitHeight){const n=Number(explicitHeight[1]);const unit=explicitHeight[2];spec.height=clamp(unit==="cm"?n/100:unit==="ft"||unit==="feet"?n*0.3048:n,0.8,2.5);}
 const mass=s.match(/\b(\d{2,3})\s*kg\b/);if(mass)spec.weight=clamp((Number(mass[1])-35)/115,0,1);
 if(has(s,/\b(broad shoulders|wide shoulders)\b/))spec.proportions.shoulderWidth=0.8;
 else if(has(s,/\bnarrow shoulders\b/))spec.proportions.shoulderWidth=0.3;
 if(has(s,/\bwide hips\b/))spec.proportions.hipWidth=0.8;
 else if(has(s,/\bnarrow hips\b/))spec.proportions.hipWidth=0.3;
 if(has(s,/\blong legs\b/))spec.proportions.legLength=0.8;
 else if(has(s,/\bshort legs\b/))spec.proportions.legLength=0.3;
 if(has(s,/\b(fair skin|pale skin)\b/))spec.skinTone="fair";
 else if(has(s,/\blight skin\b/))spec.skinTone="light";
 else if(has(s,/\b(?:olive|tan(?:ned)?|bronze|golden|honey)[- ]skin(?:ned)?\b/))spec.skinTone="olive";
 else if(has(s,/\bmedium skin\b/))spec.skinTone="medium";
 else if(has(s,/\b(?:dark(?:[- ]brown)?[- ]skin(?:ned)?|(?:black|brown)[- ]skin(?:ned)?|(?:black|african) (?:man|woman|boy|girl|male|female))\b/))spec.skinTone="dark";
 else if(has(s,/\b(?:deep|very dark|ebony)[- ]skin(?:ned)?\b/))spec.skinTone="deep";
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
 if(has(s,/\b(beard|bearded)\b/))spec.facialHair="beard";
 else if(has(s,/\bgoatee\b/))spec.facialHair="goatee";
 else if(has(s,/\b(moustache|mustache)\b/))spec.facialHair="moustache";
 else if(has(s,/\b(clean[- ]shaven)\b/))spec.facialHair="none";
 const style=hairStyle(s);if(style)spec.hair.style=style;
 const hairWords=s.match(/\b(black|brown|blonde|blond|red|ginger|white|silver|grey|gray|blue|pink|purple|green)(?:[ ,-]+(?!and\b|eyes?\b|skin\b|with\b)[a-z-]+){1,3}?[ -]hair(?:ed)?\b/);const styleWords=s.match(/\b(black|brown|blonde|blond|red|ginger|white|silver|grey|gray|blue|pink|purple|green)(?:[ ,-]+(?!and\b|eyes?\b|skin\b|with\b)[a-z-]+){0,3}?[ -](?:pony ?tail|braids?|bun|top ?knot|mohawk|afro|undercut|dreadlocks|locs|curls|buzz ?cut|bob|bangs|fringe)\b/);
 if(!hairColor&&(hairWords||styleWords))spec.hair.color=(hairWords||styleWords)![1];
 const lengthWords=s.match(/\b(long|medium|short|shoulder[- ]length|waist[- ]length)(?:[ ,-]+(?!and\b|eyes?\b|skin\b|with\b|legs?\b)[a-z-]+){1,4}?[ -](?:hair|braids?|ponytail|dreadlocks|locs|afro)\b/);
 if(lengthWords)spec.hair.length=/long|waist/.test(lengthWords[1])?"long":lengthWords[1]==="short"?"short":"medium";
 else if(style&&["ponytail","braided"].includes(style)&&!base&&!/\bshort\b/.test(s))spec.hair.length="long";
 spec.look=parseLook(description,base?.look);
 const colors=["red","blue","black","white","green","yellow","brown","purple","grey","gray"];
 for(const g of ["jeans","shorts","skirt","hoodie","t-shirt","sweater","jacket","dress","suit"]){if(new RegExp("\\b(?:an?|in|wearing|and)\\s+"+g+"\\b").test(s)&&!spec.clothing.some(x=>x.split(" ").pop()===g))spec.clothing.push(g);}
 for(const color of colors){const re=new RegExp("\\b"+color+"\\s+(?:leather\\s+)?(jacket|coat|hoodie|t-shirt|tshirt|shirt|sweater|blouse|top|suit|dress|skirt|trousers|pants|jeans|shorts)\\b");const m=s.match(re);if(m){const item=color+" "+m[1];spec.clothing=spec.clothing.filter(x=>x.split(" ").pop()!==m[1]);spec.clothing.push(item);}}
 for(const item of garments(s)){const g=item.split(" ").pop();const at=spec.clothing.findIndex(x=>x.split(" ").pop()===g);if(at<0)spec.clothing.push(item);else if(item.includes(" "))spec.clothing[at]=item;}
 if(has(s,/\b(glasses|spectacles)\b/)&&!spec.details.includes("glasses"))spec.details.push("glasses");
 if(has(s,/\b(scar|scarred)\b/)&&!spec.details.includes("scar"))spec.details.push("scar");
 const removed=s.match(/\b(?:no|without|remove(?: the)?)\s+(?:\w+\s+)?(jacket|coat|hoodie|shirt|suit|dress|trousers|pants|glasses|beard|moustache|mustache)\b/g)||[];
 for(const phrase of removed){const garment=phrase.split(/\s+/).pop()!;spec.clothing=spec.clothing.filter(x=>x.split(" ").pop()!==garment);if(garment==="glasses")spec.details=spec.details.filter(x=>x!=="glasses");if(["beard","moustache","mustache"].includes(garment))spec.facialHair="none";}
 spec.revision=(base?.revision??0)+1;spec.updatedAt=new Date().toISOString();return spec;
}
export function reviseCharacterSpec(base:CharacterSpec,revision:string):CharacterSpec{return parseCharacterSpec(revision,base);}
