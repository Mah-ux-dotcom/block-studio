/**
 * One-prompt director: turns a plain-English scene description into a full production plan
 * without needing a language model. It finds the characters (reusing saved ones by name),
 * the locations and time of day, the dialogue and who says it, then plans character builds,
 * location shoots with shots on the speakers, voices, pages and handoffs for the studios
 * that are enabled in the current mode.
 *
 * The rules are deliberately simple and predictable; everything it decided is listed in
 * `notes`, so the plan can be checked before anything runs.
 */
import { characterTags } from "../integrations/comfyPlan";
import { parseCharacterSpec, type CharacterSpec } from "../characters/characterSpec";
import type { IntegrationId, WorkspaceMode } from "../types";
import type { StepInput } from "./planner";
import { readCues, type Angle, type Mood, type ShotKind } from "./cues";
import { setMatch } from "../sets/library";
import { isEpisodeScript, parseEpisodeScript } from "./script";

export const LOCATION_WORDS:[string,RegExp][]=[
 // prison: before hallway/street, whose words ("corridor", "outside") also appear in prison scenes
 ["prison_block",/\b(?:cell ?block|cell rows|catwalks?|prison (?:interior|corridor|block|wing|hall)|tiers of cells)\b/],
 ["prison_yard",/\b(?:prison|exercise|jail|recreation) ?(?:court ?yard|yard)\b|\bthe yard\b/],
 ["prison_cell",/\b(?:prison |jail |his |the |a |inside the )?cell\b(?! ?phone)|\bbunk\b/],
 ["prison_exterior",/\b(?:prison|jail|penitentiary|correctional facility|maximum security|guard towers?|perimeter fenc\w*)\b/],
 ["hallway",/\b(hallway|corridor|lockers?)\b/],
 ["classroom",/\b(classroom|class ?room|lesson|blackboard|school)\b/],
 ["cafe",/\b(caf[eé]|coffee ?shop|coffeehouse|bistro|bakery)\b/],
 ["shop",/\b(shop|store|supermarket|grocery|convenience store|mall|market)\b/],
 ["office",/\b(office|workplace|cubicle|meeting room)\b/],
 ["kitchen",/\b(kitchen|dining room)\b/],
 ["living_room",/\b(living ?room|lounge|sitting room|couch|sofa)\b/],
 ["bedroom",/\b(bedroom|(?:his|her|their|my) room|dorm)\b/],
 ["park",/\b(park|garden|playground|meadow|pond)\b/],
 ["street",/\b(street|road|city|town|downtown|sidewalk|avenue|alley|crossing|outside)\b/],
];
const NIGHT=/\b(night|midnight|evening|dark|moonlight|late at night)\b/;
const DUSK=/\b(sunset|dusk|twilight|golden hour|sundown)\b/;
const NOT_NAMES=new Set(["The","A","An","In","At","On","Then","Later","She","He","They","It","We","I","You","Scene","Night","Day","Inside",
 "Outside","Meanwhile","Suddenly","After","Before","When","While","Next","Finally","Morning","Evening","Afternoon","Today","Tomorrow",
 "Make","Create","Build","Show","Render","Draw","Give","Add","Put","Have","Let","This","That","These","Those","Their","His","Her","Our",
 "My","Your","Panel","Page","Chapter","Episode","Manga","Manhwa","Roblox","Blender","Krita","Clip","Studio","Piper","FFmpeg","Both","Everyone",
 "Nobody","Someone","One","Two","Three","Hello","Hi","Hey","Yes","No","Okay","Ok","Please","Thanks","Thank","Oh","Wow","Good","Sorry","What","Why","How","Where","Who"]);

export interface Beat{at:number;line?:{speaker:string;text:string;kind?:"thought"|"chant"};shot?:ShotKind;angle?:Angle;mood?:Mood;target?:string;together?:boolean;
 caption?:string;sfx?:string;pose?:string;pov?:string;motion?:boolean;absent?:string[];crowd?:{name:string;count?:number;pose?:string}[]}
export interface DirectedScene{preset:string;timeOfDay:"day"|"dusk"|"night";characters:string[];lines:{speaker:string;text:string}[];text:string;
 /** an imported background (set id) rather than a generated location */
 imported?:boolean;interior?:boolean;
 /** dialogue and written camera directions, in prompt order */
 beats?:Beat[];
 /** written as an episode script: every panel is explicit (no automatic establishing shot, no panel cap) */
 script?:boolean;
 /** extras (CROWD builds) seen in this scene */
 crowd?:string[]}
export interface SetRef{id:string;name:string;aliases:string[];interior?:boolean}
export interface DirectorResult{
 summary:string;
 newCharacters:CharacterSpec[];
 characters:{name:string;id:string;isNew:boolean}[];
 scenes:DirectedScene[];
 lines:{speaker:string;text:string}[];
 steps:StepInput[];
 notes:string[];
}

const QUOTE=/["“]([^"”]{1,400})["”]/g;

function sentences(text:string):string[]{
 // keep quoted speech intact while splitting on sentence ends
 const out:string[]=[];let cur="";let inQuote=false;
 for(const ch of text){
  cur+=ch;
  if(ch==='"'||ch==="“"||ch==="”"){
   inQuote=ch==="“"?true:ch==="”"?false:!inQuote;
   // a quoted line that ends a sentence ('... kid?"') ends the sentence too
   if(!inQuote&&/[.!?]/.test(cur.slice(-2,-1))){out.push(cur.trim());cur="";}
   continue;
  }
  if(!inQuote&&/[.!?\n]/.test(ch)){if(cur.trim())out.push(cur.trim());cur="";}
 }
 if(cur.trim())out.push(cur.trim());
 return out;
}

function timeOf(text:string,fallback:DirectedScene["timeOfDay"]):DirectedScene["timeOfDay"]{
 const s=text.toLowerCase();return NIGHT.test(s)?"night":DUSK.test(s)?"dusk":fallback;
}

/** Character introductions: "Mara, a 20 year old woman with...", "a boy named Kai", "Rook is a tall man...". */
export function findCharacterIntros(text:string):{name:string;description:string}[]{
 const found=new Map<string,string>();
 const plain=text.replace(QUOTE," ");
 const anchor=/\b([A-Z][a-z]{1,20})(?:\s*,\s*|\s+is\s+|\s+was\s+|\s*\(\s*|\s+-\s+|\s*:\s*)(?=(?:an?|the)\s)/g;
 const anchors=[...plain.matchAll(anchor)].filter(m=>!NOT_NAMES.has(m[1]));
 anchors.forEach((m,i)=>{
  const start=(m.index??0)+m[0].length;
  const stop=i+1<anchors.length?anchors[i+1].index??plain.length:plain.length;
  let desc=plain.slice(start,stop).split(/[.;:()"“”\n]/)[0];
  desc=desc.replace(/\s+(?:meet|meets|walk|walks|talk|talks|sit|sits|stand|stands|are|were|go|goes|run|runs|enter|enters|wait|waits|arrive|arrives|argue|argues|chat|chats|look|looks|stare|stares|study|studies|eat|eats|work|works)\b.*$/i,"");
  desc=desc.replace(/(?:,?\s*(?:and|with|while))?\s*,?\s*$/i,"").trim();
  const name=m[1];
  if(found.has(name)||desc.length<3)return;
  if(!/\b(man|woman|boy|girl|guy|lady|teen|teenager|kid|child|person|student|teacher|worker|barista|clerk|officer|male|female|gentleman|adult|elder)\b/i.test(desc))return;
  found.set(name,desc);
 });
 const named=/\b((?:an?|the)\s+[^.;"“”]{2,200}?)\s+(?:named|called)\s+([A-Z][a-z]{1,20})/g;
 for(const m of plain.matchAll(named)){if(!NOT_NAMES.has(m[2])&&!found.has(m[2]))found.set(m[2],m[1].trim());}
 return [...found].map(([name,description])=>({name,description}));
}

/** Dialogue: `Mara: "Hi"`, `Mara says "Hi"`, `"Hi," says Mara`, `"Hi," Mara said`. */
const SAY="says|said|asks|asked|shouts|shouted|whispers|whispered|replies|replied|yells|yelled|answers|answered|adds|added|mutters|muttered|murmurs|murmured|sighs|sighed|snaps|snapped|cries|cried|laughs|laughed|exclaims|exclaimed|continues|continued|tells|told|calls|called";
export function findDialogue(text:string,known:string[]):{speaker:string;text:string;at:number}[]{
 const lines:{speaker:string;text:string;at:number}[]=[];
 const names=known.length?known.map(n=>n.replace(/[^A-Za-z]/g,"")).filter(Boolean).join("|"):"[A-Z][a-z]{1,20}";
 // "Kai says", "Kai says angrily", "Kai angrily says", "Kai:" before the quote; the same after it
 const ADV="(?:[a-z]+ly\\s+)?";
 const before=new RegExp("\\b("+names+")\\s*(?::|"+ADV+"(?:"+SAY+")(?:\\s+[a-z]+ly)?(?:\\s+(?:to\\s+)?(?:him|her|them|[A-Z][a-z]+))?\\s*,?:?)\\s*[\"“]([^\"”]{1,400})[\"”]","g");
 const after=new RegExp("[\"“]([^\"”]{1,400})[\"”]\\s*,?\\s*(?:(?:"+SAY+")\\s+("+names+")|("+names+")\\s+"+ADV+"(?:"+SAY+"))","g");
 const used=new Set<number>();
 for(const m of text.matchAll(before)){
  if(NOT_NAMES.has(m[1]))continue;
  const q=(m.index??0)+m[0].search(/["“]/);used.add(q);
  lines.push({speaker:m[1],text:m[2].trim(),at:q});
 }
 for(const m of text.matchAll(after)){
  const sp=m[2]||m[3];const q=m.index??0;
  if(!sp||NOT_NAMES.has(sp)||used.has(q))continue;
  // "..." Kai says "..." : the name introduces the NEXT quote, not this one
  if(/^\s*[,:]?\s*["“]/.test(text.slice(q+m[0].length)))continue;
  used.add(q);lines.push({speaker:sp,text:m[1].trim(),at:q});
 }
 return lines.sort((a,b)=>a.at-b.at);
}

function locationOf(sentence:string,sets:SetRef[]=[]):string|null{
 // the most specific words win: "prison courtyard" is the prison yard, not an imported "palace courtyard"
 const imported=setMatch(sentence,sets);
 const s=sentence.toLowerCase();
 let builtin:{id:string;len:number}|null=null;
 for(const [preset,re] of LOCATION_WORDS){const m=re.exec(s);if(m){builtin={id:preset,len:m[0].length};break;}}
 if(imported&&(!builtin||imported.len>=builtin.len))return imported.id;
 return builtin?.id??null;
}

export function direct(input:{prompt:string;mode:WorkspaceMode;allowed:IntegrationId[];saved:CharacterSpec[];built:Set<string>;redraw?:boolean;sets?:SetRef[]}):DirectorResult{
 const sets=input.sets||[];
 const {prompt,mode,allowed}=input;
 const notes:string[]=[];
 const has=(id:IntegrationId)=>allowed.includes(id);
 const globalTime=timeOf(prompt.replace(QUOTE," "),"day");
 if(isEpisodeScript(prompt))return planSteps(input,readScript(input,notes),notes);

 // ---- characters
 const characters:{name:string;id:string;isNew:boolean}[]=[];const newCharacters:CharacterSpec[]=[];
 const intros=findCharacterIntros(prompt);
 for(const saved of input.saved){
  const re=new RegExp("\\b"+saved.name.replace(/[^A-Za-z0-9 ]/g,"")+"\\b","i");
  if(saved.name&&re.test(prompt)&&!intros.some(i=>i.name.toLowerCase()===saved.name.toLowerCase())){characters.push({name:saved.name,id:saved.id,isNew:false});notes.push("Using saved character "+saved.name+".");}
 }
 for(const intro of intros.slice(0,6)){
  const existing=input.saved.find(s=>s.name.toLowerCase()===intro.name.toLowerCase());
  const spec=parseCharacterSpec(intro.description,undefined);
  spec.name=intro.name;
  if(existing){spec.id=existing.id;spec.revision=existing.revision+1;notes.push("Updating saved character "+intro.name+" from the prompt: "+intro.description+".");}
  else notes.push("New character "+intro.name+": "+intro.description+".");
  newCharacters.push(spec);characters.push({name:intro.name,id:spec.id,isNew:true});
 }
 const dialogue=findDialogue(prompt,[]).filter(l=>!NOT_NAMES.has(l.speaker));
 for(const l of dialogue){
  if(characters.some(c=>c.name.toLowerCase()===l.speaker.toLowerCase()))continue;
  if(characters.length>=6)break;
  const spec=parseCharacterSpec("a person",undefined);spec.name=l.speaker;
  newCharacters.push(spec);characters.push({name:l.speaker,id:spec.id,isNew:true});
  notes.push(l.speaker+" speaks but is never described; created with default looks. Describe them (e.g. \""+l.speaker+", a tall man with short black hair\") to control how they look.");
 }
 if(!characters.length){
  const person=prompt.match(/\b(?:an?|the)\s+(?:[a-z0-9-]+\s+){0,8}(man|woman|boy|girl|guy|lady|person|teen|teenager|student|teacher|kid)\b[^.;"“]*/i);
  if(person){const spec=parseCharacterSpec(person[0],undefined);spec.name="Character 1";newCharacters.push(spec);characters.push({name:"Character 1",id:spec.id,isNew:true});notes.push("One unnamed character found: \""+person[0].trim()+"\". Name characters to reuse them later.");}
 }
 const byName=(n:string)=>characters.find(c=>c.name.toLowerCase()===n.toLowerCase());
 const lines=dialogue.map(l=>({speaker:byName(l.speaker)?.name||l.speaker,text:l.text}));

 // ---- scenes: each sentence belongs to the last location mentioned
 const scenes:DirectedScene[]=[];const starts:number[]=[];let offset=0;
 const PLURAL=/\b(they|both|together|the two|everyone|the group|the friends)\b/i;
 for(const sent of sentences(prompt)){
  const at=prompt.indexOf(sent,offset);offset=at>=0?at+sent.length:offset;
  const where=locationOf(sent.replace(QUOTE," "),sets);
  let scene=scenes[scenes.length-1];
  if(where&&(!scene||scene.preset!==where)){
   const prev=scene;
   const set=sets.find(x=>x.id===where);
   scene={preset:where,timeOfDay:"day",characters:[],lines:[],text:"",...(set?{imported:true,interior:!!set.interior}:{})};scenes.push(scene);starts.push(Math.max(0,at));
   if(prev&&PLURAL.test(sent.replace(QUOTE," ")))scene.characters.push(...prev.characters); // "they" = the people already on screen
  }
  if(!scene)continue;
  scene.text+=(scene.text?" ":"")+sent;
  scene.timeOfDay=timeOf(scene.text.replace(QUOTE," "),"day");
  for(const c of characters)if(new RegExp("\\b"+c.name+"\\b","i").test(sent.replace(QUOTE," "))&&!scene.characters.includes(c.name))scene.characters.push(c.name);
 }
 // dialogue belongs to the scene it is written in (lines before the first place go to the first scene)
 for(const l of findDialogue(prompt,characters.map(c=>c.name))){
  if(!scenes.length)break;
  let k=0;for(let i=0;i<starts.length;i++)if(starts[i]<=l.at)k=i;
  const sc=scenes[k];const sp=byName(l.speaker)?.name||l.speaker;
  sc.lines.push({speaker:sp,text:l.text});
  if(!sc.characters.includes(sp))sc.characters.push(sp);
 }
 // written directions: each dialogue line reads the narration of its own sentence ("Kai says angrily",
 // "close-up of Mara as she says ..."); sentences with no speech but a shot word become shots of their own
 const names=characters.map(c=>c.name);
 const spans:{start:number;end:number;text:string}[]=[];{let off=0;for(const sent of sentences(prompt)){const at=prompt.indexOf(sent,off);if(at<0)continue;spans.push({start:at,end:at+sent.length,text:sent});off=at+sent.length;}}
 const sceneAt=(at:number)=>{let k=0;for(let i=0;i<starts.length;i++)if(starts[i]<=at)k=i;return scenes[k];};
 const cueNotes:string[]=[];
 for(const l of findDialogue(prompt,names)){
  if(!scenes.length)break;
  const sp=byName(l.speaker)?.name||l.speaker;
  const span=spans.find(x=>x.start<=l.at&&l.at<x.end);
  const c=span?readCues(span.text,names):null;
  const beat:Beat={at:l.at,line:{speaker:sp,text:l.text}};
  if(c?.shot)beat.shot=c.shot;if(c?.angle)beat.angle=c.angle;if(c?.mood)beat.mood=c.mood;
  if(c?.shot&&c.target&&c.target!==sp)beat.target=c.target;
  const sc=sceneAt(l.at);(sc.beats||=[]).push(beat);
  if(c&&(c.shot||c.angle||c.mood))cueNotes.push("\""+l.text.slice(0,30)+(l.text.length>30?"…":"")+"\": "+[c.shot&&c.shot+" shot",c.angle&&c.angle+" angle",c.mood].filter(Boolean).join(", ")+".");
 }
 for(const span of spans){
  if(QUOTE.test(span.text)){QUOTE.lastIndex=0;continue;}
  QUOTE.lastIndex=0;
  const c=readCues(span.text,names);
  if(!c.shot||!scenes.length)continue;
  const sc=sceneAt(span.start);
  const beat:Beat={at:span.start,shot:c.shot,...(c.angle?{angle:c.angle}:{}),...(c.mood?{mood:c.mood}:{}),...(c.target&&!c.together?{target:c.target}:{}),together:c.together};
  (sc.beats||=[]).push(beat);
  if(beat.target&&!sc.characters.includes(beat.target))sc.characters.push(beat.target);
  cueNotes.push("Shot from \""+span.text.slice(0,50)+"\": "+[c.shot,c.angle&&c.angle+" angle",beat.target&&"on "+beat.target,c.mood].filter(Boolean).join(", ")+".");
 }
 for(const sc of scenes)sc.beats?.sort((a,b)=>a.at-b.at);
 // text before the first location (introductions, opening lines) belongs to the first scene
 if(scenes.length){
  const firstAt=prompt.indexOf(scenes[0].text.slice(0,40));
  const head=firstAt>0?prompt.slice(0,firstAt):"";
  for(const c of characters)if(head&&new RegExp("\\b"+c.name+"\\b","i").test(head)&&!scenes[0].characters.includes(c.name))scenes[0].characters.push(c.name);
  if(head)scenes[0].timeOfDay=timeOf((head+" "+scenes[0].text).replace(QUOTE," "),"day");
 }
 if(!scenes.length&&(lines.length||characters.length>1)){
  scenes.push({preset:"street",timeOfDay:globalTime,characters:characters.map(c=>c.name),lines,text:prompt});
  notes.push("No location was named; staged it on a street. Name a place (classroom, cafe, bedroom, park...) to choose.");
 }
 for(const sc of scenes)if(!sc.characters.length)sc.characters=characters.map(c=>c.name);
 notes.push(...cueNotes);
 for(const sc of scenes)notes.push("Scene: "+(sc.imported?"imported set ":"")+sc.preset.replace("_"," ")+" ("+sc.timeOfDay+") with "+(sc.characters.join(", ")||"no characters")+(sc.lines.length?", "+sc.lines.length+" line(s) of dialogue":"")+".");
 return planSteps(input,{characters,newCharacters,lines,scenes},notes);
}

interface Read{crowd?:Set<string>;characters:{name:string;id:string;isNew:boolean}[];newCharacters:CharacterSpec[];lines:{speaker:string;text:string}[];scenes:DirectedScene[]}

/** An episode script: characters from CAST lines, speakers and saved names; one scene per SCENE heading. */
function readScript(input:{prompt:string;saved:CharacterSpec[];sets?:SetRef[]},notes:string[]):Read{
 const sets=input.sets||[];
 const script=parseEpisodeScript(input.prompt,input.saved.map(s=>s.name));
 const characters:Read["characters"]=[];const newCharacters:CharacterSpec[]=[];
 const add=(name:string,description:string)=>{
  if(characters.some(c=>c.name.toLowerCase()===name.toLowerCase()))return;
  const saved=input.saved.find(s=>s.name.toLowerCase()===name.toLowerCase());
  if(saved&&!description){characters.push({name:saved.name,id:saved.id,isNew:false});notes.push("Using saved character "+saved.name+".");return;}
  const spec=parseCharacterSpec(description||"a person",undefined);spec.name=name;
  if(saved){spec.id=saved.id;spec.revision=saved.revision+1;notes.push("Updating saved character "+name+" from the script's cast list: "+description+".");}
  else if(description)notes.push("New character "+name+": "+description+".");
  else notes.push(name+" speaks but is not in the cast list or saved characters; created with default looks. Add \"CAST: "+name+" - a tall man with short black hair\" to control how they look.");
  newCharacters.push(spec);characters.push({name,id:spec.id,isNew:true});
 };
 for(const c of script.cast)add(c.name,c.description);
 // extras are built like anyone else, then copied into crowds; they never join a scene's cast
 const crowdNames=new Set(script.crowd.map(g=>g.name));
 for(const g of script.crowd)if(!characters.some(c=>c.name===g.name))add(g.name,g.description);
 const mentioned=(t:string)=>input.saved.filter(s=>s.name&&new RegExp("\\b"+s.name.replace(/[^A-Za-z0-9 ]/g,"")+"\\b","i").test(t));
 for(const sc of script.scenes)for(const p of sc.panels){
  if(p.line&&p.line.kind!=="chant")add(p.line.speaker,"");
  for(const s of mentioned(p.text))if(!crowdNames.has(s.name))add(s.name,"");
 }
 const scenes:DirectedScene[]=[];let prev="street";
 script.scenes.forEach((sc,i)=>{
  const all=sc.heading+" "+sc.panels.map(p=>p.text).join(" ");
  const where=locationOf(sc.heading,sets)||locationOf(all,sets);
  if(!where)notes.push("Scene "+(i+1)+" (\""+(sc.heading||"no heading")+"\"): no known place; "+(i?"kept the previous one":"staged on a street")+". Use a place word or an imported set's name.");
  const preset=where||prev;prev=preset;
  const set=sets.find(x=>x.id===preset);
  const cast:string[]=[];
  for(const p of sc.panels){
   for(const n of [p.line?.kind==="chant"?undefined:p.line?.speaker,p.target,p.pov].filter((x):x is string=>!!x))if(!cast.includes(n)&&!crowdNames.has(n))cast.push(n);
   for(const c of characters)if(!crowdNames.has(c.name)&&new RegExp("\\b"+c.name+"\\b","i").test(p.text)&&!cast.includes(c.name))cast.push(c.name);
  }
  // "both of them", "they", "together": the people already on screen come along into the new scene
  const prevCast=scenes[scenes.length-1]?.characters||[];
  // (only when the panel names nobody: "a two-shot of Jake and the Giant" is about those two)
  const names=characters.map(c=>c.name).filter(n=>!crowdNames.has(n));
  const namesNobody=(t:string)=>!names.some(n=>new RegExp("\\b"+n.replace(/[^A-Za-z0-9 ]/g,"")+"\\b","i").test(t));
  if(sc.panels.some(p=>(p.together||/\b(they|both|together|the two|everyone)\b/i.test(p.text))&&namesNobody(p.text)))for(const n of prevCast)if(!cast.includes(n))cast.push(n);
  const beats:Beat[]=sc.panels.map((p,k)=>({at:k,...(p.line?{line:p.line}:{}),...(p.shot?{shot:p.shot}:{}),...(p.angle?{angle:p.angle}:{}),
   ...(p.mood?{mood:p.mood}:{}),...(p.target?{target:p.target}:{}),...(p.together?{together:true}:{}),...(p.caption?{caption:p.caption}:{}),...(p.sfx?{sfx:p.sfx}:{}),
   ...(p.pose?{pose:p.pose}:{}),...(p.pov?{pov:p.pov}:{}),...(p.motion?{motion:true}:{}),...(p.crowd?{crowd:p.crowd}:{}),...(p.absent?{absent:p.absent}:{})}));
  const crowd=[...new Set(sc.panels.flatMap(p=>(p.crowd||[]).map(g=>g.name)))];
  scenes.push({preset,...(crowd.length?{crowd}:{}),timeOfDay:timeOf(all.replace(QUOTE," ").toLowerCase(),"day"),characters:cast,lines:sc.panels.filter(p=>p.line).map(p=>p.line!),text:all,beats,script:true,
   ...(set?{imported:true,interior:!!set.interior}:{})});
 });
 if(script.title)notes.push("Episode: "+script.title+".");
 const panels=scenes.reduce((a,s)=>a+(s.beats?.length||0),0);
 notes.push("Read as an episode script: "+scenes.length+" scene(s), "+panels+" panel(s).");
 const capt=script.scenes.flatMap(s=>s.panels).filter(p=>p.caption||p.sfx).length;
 if(capt)notes.push(capt+" caption/SFX note(s) lettered on their panels (caption boxes top-left, sound effects in bold).");
 if(crowdNames.size)notes.push("Extras: "+[...crowdNames].join(", ")+" (built once, copied into crowds where panels mention them).");
 return {crowd:crowdNames,characters,newCharacters,lines:scenes.flatMap(s=>s.lines).filter(l=>!crowdNames.has(l.speaker)),scenes};
}

function planSteps(input:{prompt:string;mode:WorkspaceMode;allowed:IntegrationId[];saved:CharacterSpec[];built:Set<string>;redraw?:boolean;sets?:SetRef[]},
 read:Read,notes:string[]):DirectorResult{
 const {mode,allowed}=input;
 const has=(id:IntegrationId)=>allowed.includes(id);
 const {characters,newCharacters,lines,scenes}=read;
 const byName=(n:string)=>characters.find(c=>c.name.toLowerCase()===n.toLowerCase());

 // ---- steps: three finished productions
 //  roblox:        voices -> Blender-rendered animation per scene -> finished MP4; Roblox Studio cutscene per scene
 //  manga/manhwa:  MPFB characters -> shots per scene -> Blender page composer -> Krita pages + Clip Studio PSDs
 //  custom:        characters, shots, voices
 const steps:StepInput[]=[];
 const comic=mode==="manga"||mode==="manhwa";
 const roblox=mode==="roblox";
 const allLines=scenes.length?scenes.flatMap(s=>s.lines):lines;
 let cue=0;const sceneCues=scenes.map(sc=>sc.lines.map(()=>++cue));
 const castOf=(sc:DirectedScene)=>sc.characters.map(n=>byName(n)).filter((c):c is {name:string;id:string;isNew:boolean}=>!!c);
 if(!has("blender"))notes.push("Blender is not enabled in this mode, so no characters, locations or renders can be made.");
 if(has("blender")&&!roblox){
  for(const c of characters){
   if(c.isNew||!input.built.has(c.id))steps.push({action:"character.build",title:"Build "+c.name+" in Blender",params:{characterId:c.id,pose:"relaxed",rig:"default",skin:"procedural"}});
   else notes.push(c.name+" already has a build; reusing it.");
  }
  scenes.forEach((sc,i)=>{
   const cast=castOf(sc);
   type Shot={shot:string;target:number|null;yaw:number;angle?:string;line?:{speaker:string;text:string;kind?:string};mood?:string;caption?:string;sfx?:string;
    poses?:{target:number|null;pose:string}[];pov?:number;motion?:boolean;frame?:string;hide?:number[];crowd?:{source:number;count?:number;pose?:string}[]};
   const crowdList=(sc.crowd||[]).map(n=>byName(n)).filter((c):c is {name:string;id:string;isNew:boolean}=>!!c);
   const shots:Shot[]=[];
   // a prose prompt gets at most 16 shots and an establishing shot; a script's panels are taken as written
   const beats=sc.script?(sc.beats||[]):(sc.beats||[]).slice(0,16);
   if(!sc.script&&cast.length&&!(beats[0]&&beats[0].shot==="wide"&&!beats[0].line))shots.push({shot:"wide",target:null,yaw:0});
   if(beats.length){
    let k=0;
    for(const b of beats){
     const who=b.target||b.line?.speaker;const idx=who?cast.findIndex(c=>c.name===who):-1;
     const kind=b.shot||(sc.script&&!b.line&&!b.target?"wide":b.angle==="overhead"?"medium":k%3===2?"medium":"close");
     const shot:Shot={shot:kind,target:(kind==="wide"&&(b.together||idx<0))||(kind==="medium"&&b.together&&cast.length>1)?null:Math.max(0,idx),yaw:k%2?-15:15};
     if(b.angle)shot.angle=b.angle;if(b.mood)shot.mood=b.mood;if(b.line)shot.line=b.line;
     if(b.caption)shot.caption=b.caption;if(b.sfx)shot.sfx=b.sfx;
     // a wide panel on nobody in particular (a building, an empty corridor, a crowd) uses the place's own camera
     if(sc.script&&kind==="wide"&&!b.target&&!b.line&&!b.together&&!b.pov)shot.frame="location";
     if(b.pose&&idx>=0)shot.poses=[{target:idx,pose:b.pose}];
     if(b.pov){const pv=cast.findIndex(c=>c.name===b.pov);if(pv>=0&&pv!==shot.target)shot.pov=pv;}
     if(b.motion)shot.motion=true;
     if(b.absent?.length){const h=b.absent.map(n=>cast.findIndex(c=>c.name===n)).filter(i=>i>=0);if(h.length)shot.hide=h;}
     if(b.crowd?.length)shot.crowd=b.crowd.map(g=>({source:crowdList.findIndex(c=>c.name===g.name),...(g.count?{count:g.count}:{}),...(g.pose?{pose:g.pose}:{})})).filter(g=>g.source>=0);
     shots.push(shot);k++;
    }
   }else{
    cast.slice(0,3).forEach((_,t)=>shots.push({shot:"medium",target:t,yaw:t%2?-20:20}));
    if(cast.length)shots.push({shot:"close",target:0,yaw:10});
   }
   steps.push({action:"scene.render",title:"Shoot scene "+(i+1)+": "+sc.preset.replace("_"," ")+(cast.length?" with "+cast.map(c=>c.name).join(" & "):""),
    params:{preset:sc.preset,timeOfDay:sc.timeOfDay,angles:sc.script&&shots.length?[]:cast.length?[0]:[0,45,90],characters:cast.map(c=>({characterId:c.id,name:c.name})),...(crowdList.length?{crowd:crowdList.map(c=>({characterId:c.id,name:c.name}))}:{}),shots}});
  });
 }
 if(comic&&scenes.length){
  if(input.redraw&&has("krita")&&has("blender")){
   const specs=[...newCharacters,...input.saved]; // a cast list that updates a saved character wins over the saved copy
   const tagsOf=(id:string)=>{const sp=specs.find(x=>x.id===id);return sp?characterTags(sp):"";};
   const skinOf=(id:string)=>specs.find(x=>x.id===id)?.skinTone||"medium";
   const hairLookOf=(id:string)=>specs.find(x=>x.id===id)?.hair?.look||null;
   steps.push({action:"krita.redraw",title:"Redraw the panels in Krita's AI engine (guided by Blender's line art)",
    params:{layout:mode,characters:characters.map(c=>({name:c.name,tags:tagsOf(c.id),skin:skinOf(c.id),hairLook:hairLookOf(c.id)}))}});
  }
  if(has("blender"))steps.push({action:"pages.compose",title:mode==="manhwa"?"Compose the manhwa strip in Blender (balloons + lettering)":"Compose manga pages in Blender (screentone, balloons, lettering)",params:{layout:mode}});
  else if(has("ffmpeg"))steps.push({action:"pages.assemble",title:mode==="manhwa"?"Assemble vertical strip":"Assemble manga pages",params:{layout:mode}});
  if(has("krita"))steps.push({action:"krita.compose",title:"Finish the pages in Krita (glow, light, grade; editable balloons and lettering)",params:{}});
  if(has("clipStudioPaint"))steps.push({action:"handoff.prepare",title:"Prepare Clip Studio Paint pages (layered PSD)",params:{launch:false}});
 }
 if(allLines.length&&has("piper")){
  steps.push({action:"tts.lines",title:"Voice "+allLines.length+" line(s) with Piper",params:{lines:allLines}});
  if(has("ffmpeg"))steps.push({action:"audio.assemble",title:"Assemble dialogue track and subtitles",params:{gapSeconds:0.4}});
 }else if(allLines.length&&!comic)notes.push("Dialogue found but Piper is not enabled for this mode, so no voices are planned.");
 // Roblox animations and cutscenes use the generated locations; an imported set stands in as a similar one
 const robloxPlace=(sc:DirectedScene)=>sc.imported?(sc.interior?"living_room":"street"):sc.preset;
 if(roblox&&scenes.some(sc=>sc.imported))notes.push("Roblox mode uses generated locations: imported sets are replaced by a living room (indoors) or a street (outdoors).");
 if(roblox&&scenes.length){
  const animated:number[]=[];
  if(has("blender"))scenes.forEach((sc,i)=>{
   const cast=castOf(sc);if(!cast.length)return;animated.push(i);
   steps.push({action:"animation.render",title:"Animate scene "+(i+1)+" ("+sc.preset.replace("_"," ")+") in Blender, Roblox style",
    params:{location:robloxPlace(sc),timeOfDay:sc.timeOfDay,characters:cast.map(c=>({characterId:c.id,name:c.name})),cues:sceneCues[i],lines:sc.lines}});
  });
  if(animated.length&&has("ffmpeg"))steps.push({action:"video.assemble",title:"Cut the finished animation with voices and subtitles",params:{burnSubtitles:true}});
  if(animated.length&&has("krita"))steps.push({action:"krita.cover",title:"Make the cover / thumbnail in Krita",params:{}});
  if(has("robloxStudio"))scenes.forEach((sc,i)=>{
   const cast=castOf(sc);if(!cast.length)return;
   steps.push({action:"roblox.buildCutscene",title:"Build scene "+(i+1)+" as a playable cutscene in Roblox Studio",
    params:{sceneName:"Scene"+(i+1)+"_"+sc.preset,location:robloxPlace(sc),timeOfDay:sc.timeOfDay,characters:cast.map(c=>({characterId:c.id,name:c.name})),cues:sceneCues[i],lines:sc.lines}});
  });
  if(has("robloxStudio"))notes.push("The Roblox Studio cutscene plays when you press Play; record it to get the Roblox-rendered cut. The Blender animation is the finished video.");
 }
 if(!steps.length)notes.push("Nothing to do: describe at least one character or a place.");
 const summary=[characters.length?characters.length+" character(s): "+characters.map(c=>c.name).join(", "):"",
  scenes.length?scenes.length+" scene(s): "+scenes.map(s=>s.preset.replace("_"," ")+" ("+s.timeOfDay+")").join(", "):"",
  allLines.length?allLines.length+" dialogue line(s)":""].filter(Boolean).join(" · ")||"No characters or places recognised";
 return {summary,newCharacters,characters,scenes,lines:allLines,steps,notes};
}
