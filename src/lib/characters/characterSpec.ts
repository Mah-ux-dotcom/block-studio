import { randomUUID } from "node:crypto";
import { BODY_BUILDS, BUILD_MACROS, type BodyBuild } from "./bodyBuilds";
export { BODY_BUILDS, BUILD_LABELS, BUILD_MACROS, type BodyBuild } from "./bodyBuilds";
export type HairLength="bald"|"short"|"medium"|"long";
// words in a description -> a build (first match wins, so specific words come before general ones)
const BUILD_WORDS:[RegExp,BodyBuild][]=[
 [/\b(bulky|brawny|hulking|massive|bodybuilder|muscle[- ]?bound|heavyweight)\b/,"bulky"],
 [/\b(very muscular|muscular|ripped|buff|jacked|swole)\b/,"muscular"],
 [/\b(heavy[- ]?set|heavy|stocky|chubby|fat|overweight|plump|portly|big[- ]bellied)\b/,"heavy"],
 [/\b(curvy|hourglass|voluptuous)\b/,"curvy"],
 [/\b(skinny|scrawny|thin|bony|lanky|gaunt)\b/,"skinny"],
 [/\b(lean|wiry|toned|shredded)\b/,"lean"],
 [/\b(athletic|fit|sporty)\b/,"athletic"],
 [/\b(slim|slender|petite)\b/,"slim"],
 [/\b(average build|normal build|medium build)\b/,"average"]];
export function isBodyBuild(v:unknown):v is BodyBuild{return typeof v==="string"&&(BODY_BUILDS as readonly string[]).includes(v);}
/** set a spec's build and the muscle and weight that go with it */
export function applyBuild(spec:CharacterSpec,build:BodyBuild):CharacterSpec{spec.build=build;spec.muscle=BUILD_MACROS[build].muscle;spec.weight=BUILD_MACROS[build].weight;return spec;}
const LADDER:BodyBuild[]=["skinny","slim","lean","athletic","muscular","bulky"]; // "bulkier"/"leaner" step along this
export interface CharacterSpec {
 id:string; name:string; description:string; gender:"female"|"male"|"androgynous"|"unspecified";
 age:number; muscle:number; weight:number; height:number; race:string; proportions:{shoulderWidth:number;hipWidth:number;legLength:number};
 skinTone:string; hair:{length:HairLength;style:string;color:string}; facialHair:string;
 clothing:string[]; details:string[]; revision:number; updatedAt:string;
 /** body build; older specs have none and read as their muscle and weight */
 build?:BodyBuild;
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
 const named=BUILD_WORDS.find(([re])=>has(s,re));if(named)applyBuild(spec,named[1]);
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
  const step=has(s,/\b(more muscular|bulkier|buffer|beefier)\b/)?1:has(s,/\b(less muscular|leaner|skinnier)\b/)?-1:0;
  if(step&&!named){const at=LADDER.indexOf(spec.build&&LADDER.includes(spec.build)?spec.build:spec.muscle>=0.85?"muscular":spec.muscle>=0.6?"athletic":"slim");
   applyBuild(spec,LADDER[clamp(at+step,0,LADDER.length-1)]);}
  if(has(s,/\b(heavier|chubbier|fatter)\b/)&&!named){spec.weight=clamp(spec.weight+0.15,0,1);if(spec.weight>=0.9)spec.build="heavy";}
  else if(has(s,/\b(lighter|thinner|slimmer)\b/)&&!named){spec.weight=clamp(spec.weight-0.15,0,1);if(spec.build==="heavy")spec.build="average";}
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
 else if(has(s,/\bolive skin\b/))spec.skinTone="olive";
 else if(has(s,/\bmedium skin\b/))spec.skinTone="medium";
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
 if(has(s,/\b(beard|bearded)\b/))spec.facialHair="beard";
 else if(has(s,/\b(moustache|mustache)\b/))spec.facialHair="moustache";
 else if(has(s,/\b(clean[- ]shaven)\b/))spec.facialHair="none";
 const colors=["red","blue","black","white","green","yellow","brown","purple","grey","gray"];
 for(const g of ["jeans","shorts","skirt","hoodie","t-shirt","sweater","jacket","dress","suit"]){if(new RegExp("\\b(?:an?|in|wearing|and)\\s+"+g+"\\b").test(s)&&!spec.clothing.some(x=>x.split(" ").pop()===g))spec.clothing.push(g);}
 for(const color of colors){const re=new RegExp("\\b"+color+"\\s+(?:leather\\s+)?(jacket|coat|hoodie|t-shirt|tshirt|shirt|sweater|blouse|top|suit|dress|skirt|trousers|pants|jeans|shorts)\\b");const m=s.match(re);if(m){const item=color+" "+m[1];spec.clothing=spec.clothing.filter(x=>x.split(" ").pop()!==m[1]);spec.clothing.push(item);}}
 if(has(s,/\b(glasses|spectacles)\b/)&&!spec.details.includes("glasses"))spec.details.push("glasses");
 if(has(s,/\b(scar|scarred)\b/)&&!spec.details.includes("scar"))spec.details.push("scar");
 const removed=s.match(/\b(?:no|without|remove(?: the)?)\s+(?:\w+\s+)?(jacket|coat|hoodie|shirt|suit|dress|trousers|pants|glasses|beard|moustache|mustache)\b/g)||[];
 for(const phrase of removed){const garment=phrase.split(/\s+/).pop()!;spec.clothing=spec.clothing.filter(x=>x.split(" ").pop()!==garment);if(garment==="glasses")spec.details=spec.details.filter(x=>x!=="glasses");if(["beard","moustache","mustache"].includes(garment))spec.facialHair="none";}
 spec.revision=(base?.revision??0)+1;spec.updatedAt=new Date().toISOString();return spec;
}
export function reviseCharacterSpec(base:CharacterSpec,revision:string):CharacterSpec{return parseCharacterSpec(revision,base);}
