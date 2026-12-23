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
import { comicShot, cuesByName, lineExpression, type Cue, type PlannedShot } from "./acting";
import { isNarration, wantsNarration } from "../integrations/storyPlan";
import { faceTags } from "../characters/faceProfile";
import { parseCharacterSpec, type CharacterSpec } from "../characters/characterSpec";
import type { IntegrationId, WorkspaceMode } from "../types";
import type { StepInput } from "./planner";

export const LOCATION_WORDS:[string,RegExp][]=[
 ["neighborhood",/\b(neighbou?rhood|suburbs?|front yard|back ?yard|driveway|(?:his|her|their|my|the) house|(?:walk|walks|walked|way|went|go|goes|going|ran|run|runs) home)\b/],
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

export interface DirectedScene{preset:string;timeOfDay:"day"|"dusk"|"night";characters:string[];lines:{speaker:string;text:string}[];text:string;
 /** Story beats in order (comics): lines and actions with the acting written around them. */
 beats?:{at:number;name:string;cue:Cue;line?:{speaker:string;text:string}}[]}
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
export function findDialogue(text:string,known:string[]):{speaker:string;text:string;at:number}[]{
 const lines:{speaker:string;text:string;at:number}[]=[];
 const names=known.length?known.map(n=>n.replace(/[^A-Za-z]/g,"")).filter(Boolean).join("|"):"[A-Z][a-z]{1,20}";
 const before=new RegExp("\\b("+names+")\\s*(?::|(?:says|said|asks|asked|shouts|shouted|whispers|whispered|replies|replied|yells|yelled|answers|answered|adds|added)\\s*,?:?)\\s*[\"“]([^\"”]{1,400})[\"”]","g");
 const after=new RegExp("[\"“]([^\"”]{1,400})[\"”]\\s*,?\\s*(?:(?:says|said|asks|asked|shouts|shouted|whispers|whispered|replies|replied|yells|yelled|answers|answered)\\s+("+names+")|("+names+")\\s+(?:says|said|asks|asked|shouts|shouted|whispers|whispered|replies|replied|yells|yelled|answers|answered))","g");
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

function locationOf(sentence:string):string|null{
 const s=sentence.toLowerCase();
 for(const [preset,re] of LOCATION_WORDS)if(re.test(s))return preset;
 return null;
}

export function direct(input:{prompt:string;mode:WorkspaceMode;allowed:IntegrationId[];saved:CharacterSpec[];built:Set<string>;redraw?:boolean}):DirectorResult{
 const {prompt,mode,allowed}=input;
 const notes:string[]=[];
 const has=(id:IntegrationId)=>allowed.includes(id);
 const globalTime=timeOf(prompt.replace(QUOTE," "),"day");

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
  let where=locationOf(sent.replace(QUOTE," "));
  let scene=scenes[scenes.length-1];
  if(where==="street"&&scene?.preset==="neighborhood")where=null; // the road outside the houses is the same set
  if(where&&(!scene||scene.preset!==where)){
   const prev=scene;
   scene={preset:where,timeOfDay:"day",characters:[],lines:[],text:""};scenes.push(scene);starts.push(Math.max(0,at));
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
  (sc.beats||=[]).push({at:l.at,name:sp,cue:{},line:{speaker:sp,text:l.text}});
  if(!sc.characters.includes(sp))sc.characters.push(sp);
 }
 // acting written into the story: "Jin smirks", "she crosses her arms"
 if(scenes.length){let from=0;const names=characters.map(c=>c.name);
  for(const sent of sentences(prompt)){
   const at=Math.max(0,prompt.indexOf(sent,from));from=at+sent.length;
   let k=0;for(let i=0;i<starts.length;i++)if(starts[i]<=at)k=i;
   const sc=scenes[k];const beats=(sc.beats||=[]);
   for(const [name,cue] of Object.entries(cuesByName(sent.replace(QUOTE," "),names))){
    const spoken=beats.find(b=>b.line&&b.name===name&&b.at>=at&&b.at<=from);
    if(spoken)spoken.cue=cue;else beats.push({at,name,cue});
   }
  }
  for(const sc of scenes)sc.beats?.sort((a,b)=>a.at-b.at);
 }
 // a told story: every sentence that is not dialogue is read by the narrator, in the order it is written
 if(mode==="roblox"&&scenes.length&&characters.length&&wantsNarration(prompt)){
  let from=0,told=0;const spoken=findDialogue(prompt,characters.map(c=>c.name));
  const placed=scenes.map(()=>[] as {at:number;line:{speaker:string;text:string}}[]);
  const sceneAt=(at:number)=>{let k=0;for(let i=0;i<starts.length;i++)if(starts[i]<=at)k=i;return k;};
  for(const l of spoken)placed[sceneAt(l.at)].push({at:l.at,line:{speaker:byName(l.speaker)?.name||l.speaker,text:l.text}});
  for(const sent of sentences(prompt)){
   const at=Math.max(0,prompt.indexOf(sent,from));from=at+sent.length;
   if(isNarration(sent)){told++;placed[sceneAt(at)].push({at,line:{speaker:"Narrator",text:sent.replace(/\s+/g," ").trim()}});}
  }
  if(told){
   scenes.forEach((sc,i)=>{sc.lines=placed[i].sort((a,b)=>a.at-b.at).map(p=>p.line);});
   notes.push("Told by a narrator: "+told+" sentence(s) read as voice-over"+(spoken.length?", with "+spoken.length+" spoken line(s)":"")+". Write \"no narrator\" for dialogue only.");
  }
 }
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
 for(const sc of scenes)notes.push("Scene: "+sc.preset.replace("_"," ")+" ("+sc.timeOfDay+") with "+(sc.characters.join(", ")||"no characters")+(sc.lines.length?", "+sc.lines.length+" line(s) of dialogue":"")+".");

 // ---- steps: three finished productions
 //  roblox:        voices -> Blender-rendered animation per scene -> finished MP4; Roblox Studio cutscene per scene
 //  manga/manhwa:  MPFB characters -> shots per scene -> Blender page composer -> Krita pages + Clip Studio PSDs
 //  custom:        characters, shots, voices
 const steps:StepInput[]=[];
 const comic=mode==="manga"||mode==="manhwa";
 const roblox=mode==="roblox";
 const allLines=scenes.length?scenes.flatMap(s=>s.lines):lines;
 const told=roblox&&allLines.some(l=>l.speaker==="Narrator");
 const speakerInfo=()=>Object.fromEntries(characters.map(c=>{const sp=[...input.saved,...newCharacters].find(x=>x.id===c.id);return [c.name,{gender:sp?.gender,age:sp?.age}];}));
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
   const shots:PlannedShot[]=[];
   if(cast.length)shots.push({shot:"wide",target:null,yaw:0});
   if(comic&&sc.beats?.length&&cast.length){
    // one panel per line, plus one per bodily action; a feeling set by an action carries into the next line
    const mood:Record<string,Cue>={};let k=0;
    for(const beat of sc.beats.slice(0,14)){
     const target=cast.findIndex(c=>c.name===beat.name);if(target<0)continue;
     const cue:Cue={...mood[beat.name],...beat.cue};
     if(beat.line){
      const expression=lineExpression(cue,beat.line.text);const frame=comicShot(k++,expression,cast.length);
      shots.push({...frame,target,expression,...(cue.pose?{pose:cue.pose}:{}),...(cue.turned?{turn:150,shot:"medium"}:{}),line:beat.line});
      mood[beat.name]={...(cue.pose&&!cue.turned?{pose:cue.pose}:{})};
     }else{
      mood[beat.name]=cue;
      if(beat.cue.pose)shots.push({shot:beat.cue.turned?"medium":"full",target,yaw:beat.cue.turned?0:28,angle:"low",pose:beat.cue.pose,...(beat.cue.turned?{turn:180}:{}),...(cue.expression?{expression:cue.expression}:{})});
     }
    }
   }else if(sc.lines.length){
    sc.lines.slice(0,12).forEach((l,k)=>{const t=Math.max(0,cast.findIndex(c=>c.name===l.speaker));shots.push({shot:k%3===2?"medium":"close",target:t,yaw:k%2?-15:15,line:l});});
   }else{
    cast.slice(0,3).forEach((_,t)=>shots.push({shot:"medium",target:t,yaw:t%2?-20:20}));
    if(cast.length)shots.push({shot:"close",target:0,yaw:10});
   }
   steps.push({action:"scene.render",title:"Shoot scene "+(i+1)+": "+sc.preset.replace("_"," ")+(cast.length?" with "+cast.map(c=>c.name).join(" & "):""),
    params:{preset:sc.preset,timeOfDay:sc.timeOfDay,angles:cast.length?[0]:[0,45,90],characters:cast.map(c=>({characterId:c.id,name:c.name})),shots}});
  });
 }
 if(comic&&scenes.length){
  if(input.redraw&&has("krita")&&has("blender")){
   const specs=[...input.saved,...newCharacters];
   const tagsOf=(id:string)=>{const sp=specs.find(x=>x.id===id);return sp?characterTags(sp):"";};
   const faceOf=(id:string)=>{const sp=specs.find(x=>x.id===id);return sp?faceTags(sp):"";};
   steps.push({action:"krita.redraw",title:"Redraw the panels in Krita's AI engine (guided by Blender's line art)",
    params:{layout:mode,characters:characters.map(c=>({name:c.name,tags:tagsOf(c.id),face:faceOf(c.id)}))}});
  }
  if(has("blender"))steps.push({action:"pages.compose",title:mode==="manhwa"?"Compose the manhwa strip in Blender (balloons + lettering)":"Compose manga pages in Blender (screentone, balloons, lettering)",params:{layout:mode}});
  else if(has("ffmpeg"))steps.push({action:"pages.assemble",title:mode==="manhwa"?"Assemble vertical strip":"Assemble manga pages",params:{layout:mode}});
  if(has("krita"))steps.push({action:"krita.compose",title:"Finish the pages in Krita (glow, light, grade; editable balloons and lettering)",params:{}});
  if(has("clipStudioPaint"))steps.push({action:"handoff.prepare",title:"Prepare Clip Studio Paint pages (layered PSD)",params:{launch:false}});
 }
 if(allLines.length&&has("piper")){
  steps.push({action:"tts.lines",title:"Voice "+allLines.length+" line(s) with Piper",params:{lines:allLines,...(roblox?{speakers:speakerInfo(),lengthScale:told?0.94:1}:{})}});
  if(has("ffmpeg"))steps.push({action:"audio.assemble",title:"Assemble dialogue track and subtitles",params:{gapSeconds:told?0.18:0.4}});
 }else if(allLines.length&&!comic)notes.push("Dialogue found but Piper is not enabled for this mode, so no voices are planned.");
 if(roblox&&scenes.length){
  const animated:number[]=[];
  if(has("blender"))scenes.forEach((sc,i)=>{
   const cast=castOf(sc);if(!cast.length)return;animated.push(i);
   steps.push({action:"animation.render",title:"Animate scene "+(i+1)+" ("+sc.preset.replace("_"," ")+") in Blender, Roblox style",
    params:{location:sc.preset,timeOfDay:sc.timeOfDay,characters:cast.map(c=>({characterId:c.id,name:c.name})),cues:sceneCues[i],lines:sc.lines}});
  });
  if(animated.length&&has("ffmpeg"))steps.push({action:"video.assemble",title:"Cut the finished animation with voices and subtitles",params:{burnSubtitles:true}});
  if(animated.length&&has("krita"))steps.push({action:"krita.cover",title:"Make the cover / thumbnail in Krita",params:{}});
  if(has("robloxStudio"))scenes.forEach((sc,i)=>{
   const cast=castOf(sc);if(!cast.length)return;
   steps.push({action:"roblox.buildCutscene",title:"Build scene "+(i+1)+" as a playable cutscene in Roblox Studio",
    params:{sceneName:"Scene"+(i+1)+"_"+sc.preset,location:sc.preset,timeOfDay:sc.timeOfDay,characters:cast.map(c=>({characterId:c.id,name:c.name})),cues:sceneCues[i],lines:sc.lines}});
  });
  if(has("robloxStudio"))notes.push("The Roblox Studio cutscene plays when you press Play; record it to get the Roblox-rendered cut. The Blender animation is the finished video.");
 }
 if(!steps.length)notes.push("Nothing to do: describe at least one character or a place.");
 const summary=[characters.length?characters.length+" character(s): "+characters.map(c=>c.name).join(", "):"",
  scenes.length?scenes.length+" scene(s): "+scenes.map(s=>s.preset.replace("_"," ")+" ("+s.timeOfDay+")").join(", "):"",
  allLines.length?allLines.length+" dialogue line(s)":""].filter(Boolean).join(" · ")||"No characters or places recognised";
 return {summary,newCharacters,characters,scenes,lines:allLines,steps,notes};
}
