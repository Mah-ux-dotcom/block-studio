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

export const LOCATION_WORDS:[string,RegExp][]=[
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

export interface DirectedScene{preset:string;timeOfDay:"day"|"dusk"|"night";characters:string[];lines:{speaker:string;text:string}[];text:string}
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

const FIGHT=/\b(?:fight(?:s|ing)?|battles?|battling|duel(?:s|ing)?|spar(?:s|ring)?|brawl(?:s|ing)?|punch(?:es|ing)?|kick(?:s|ing)?|clash(?:es)?|attack(?:s|ing)?|martial arts|showdown)\b/i;
/** Look of human animation from the prompt's own words; anime when it does not say. */
export function filmStyle(text:string):"anime"|"semi"|"realistic"{
 const s=text.toLowerCase();
 if(/\bsemi[- ]?reali(?:stic|sm)\b/.test(s))return "semi";
 if(/\b(?:anime|cel[- ]shaded|shonen|manga[- ]style)\b/.test(s))return "anime";
 return /\b(?:reali(?:stic|sm)|photoreal(?:istic)?|live[- ]action|cinematic)\b/.test(s)?"realistic":"anime";
}
/** Who wins, when the prompt says so: "Kai beats Ren", "Ren is knocked out by Kai", "Kai wins". */
export function fightWinner(text:string,names:string[]):string|undefined{
 const n=names.map(x=>x.replace(/[^A-Za-z0-9 ]/g,"")).filter(Boolean).join("|");if(!n)return undefined;
 const lost=text.match(new RegExp("\\b("+n+")\\s+(?:loses|lost|is (?:beaten|defeated|knocked out))\\b","i"));
 if(lost){const other=names.filter(x=>x.toLowerCase()!==lost[1].toLowerCase());if(other.length===1)return other[0];}
 const won=text.match(new RegExp("\\b("+n+")\\s+(?:finally\\s+)?(?:wins|won|beats?|defeats?|knocks\\s+(?:out|down)|finishes|takes\\s+(?:down|out))\\b","i"));
 return won?names.find(x=>x.toLowerCase()===won[1].toLowerCase()):undefined;
}

function timeOf(text:string,fallback:DirectedScene["timeOfDay"]):DirectedScene["timeOfDay"]{
 const s=text.toLowerCase();return NIGHT.test(s)?"night":DUSK.test(s)?"dusk":fallback;
}

/** "She has long hair", "His jaw is sharp", "Ada wears a red coat": a sentence that only says what someone looks like. */
function describes(sentence:string,name=""){
 return new RegExp("^(?:(?:He|She|They"+(name?"|"+name:"")+")\\s+(?:also\\s+)?(?:has|have|wears?|(?:is|are)\\s+(?:also\\s+)?(?:wearing|dressed|very|tall|short|muscular|slim|shirtless))|(?:His|Her|Their)\\s+(?:[a-z-]+\\s+){0,4}(?:hair|eyes?|face|jaw|jawline|chin|nose|lips|cheekbones|cheeks|eyebrows|brows|skin|abs|body|clothes|outfit)\\s+(?:is|are))\\b").test(sentence);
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
  desc=desc.replace(/\s+(?:meet|meets|walk|walks|talk|talks|sit|sits|stand|stands|are|were|go|goes|run|runs|enter|enters|wait|waits|arrive|arrives|argue|argues|fight|fights|battle|battles|duel|duels|spar|spars|charge|charges|attack|attacks|punch|punches|kick|kicks|beat|beats|defeat|defeats|chat|chats|study|studies|eat|eats|work|works)\b.*$/i,"");
  // "face", "look" and "stare" are also parts of a description ("a slim face", "a cold stare"): only cut the action
  desc=desc.replace(/\s+(?:(?:face|faces)\s+(?:each other|one another|off|down|him|her|them|[A-Z])|(?:look|looks|stare|stares)\s+(?:at|out|up|down|away|around|back|over|into)\b).*$/,"");
  desc=desc.replace(/(?:,?\s*(?:and|with|while))?\s*,?\s*$/i,"").trim();
  const name=m[1];
  if(found.has(name)||desc.length<3)return;
  if(!/\b(man|woman|boy|girl|guy|lady|teen|teenager|kid|child|person|student|teacher|worker|barista|clerk|officer|male|female|gentleman|adult|elder)\b/i.test(desc))return;
  // the sentences right after it that go on describing: "She has long blonde hair. Her eyes are green."
  const rest=plain.slice(start+plain.slice(start,stop).split(/[.;:()"“”\n]/)[0].length,stop);
  for(const more of rest.split(/[.;\n]+/)){const t=more.trim();if(!t)continue;if(!describes(t,name))break;desc+=". "+t;}
  found.set(name,desc);
 });
 const named=/\b((?:an?|the)\s+[^.;"“”]{2,200}?)\s+(?:named|called)\s+([A-Z][a-z]{1,20})/g;
 for(const m of plain.matchAll(named)){if(!NOT_NAMES.has(m[2])&&!found.has(m[2]))found.set(m[2],m[1].trim());}
 return [...found].map(([name,description])=>({name,description}));
}

/** Script lines without quotation marks (`Mara: Hi there` on a line of its own) become quoted dialogue. */
export function quoteScriptLines(text:string):string{
 return text.replace(/^([ \t]*)([A-Z][a-z]{1,20})[ \t]*:[ \t]*([^"“”\r\n]+?)[ \t]*$/gm,(all,pad:string,name:string,line:string)=>NOT_NAMES.has(name)?all:pad+name+': "'+line+'"');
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
 const {mode,allowed}=input;const prompt=quoteScriptLines(input.prompt);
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
  const where=describes(sent)?null:locationOf(sent.replace(QUOTE," ")); // "She wears a school uniform" is not a place
  let scene=scenes[scenes.length-1];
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
  if(!sc.characters.includes(sp))sc.characters.push(sp);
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
 const roblox=mode==="roblox",film=mode==="animation";
 const style=filmStyle(prompt.replace(QUOTE," "));
 const allLines=scenes.length?scenes.flatMap(s=>s.lines):lines;
 let cue=0;const sceneCues=scenes.map(sc=>sc.lines.map(()=>++cue));
 const castOf=(sc:DirectedScene)=>sc.characters.map(n=>byName(n)).filter((c):c is {name:string;id:string;isNew:boolean}=>!!c);
 if(!has("blender"))notes.push("Blender is not enabled in this mode, so no characters, locations or renders can be made.");
 if(has("blender")&&!roblox){
  for(const c of characters){
   if(c.isNew||!input.built.has(c.id))steps.push({action:"character.build",title:"Build "+c.name+" in Blender",params:{characterId:c.id,pose:"relaxed",rig:"default",skin:"procedural",...(film?{sculpt:style==="anime"?"manhwa":"none"}:{})}});
   else notes.push(c.name+" already has a build; reusing it.");
  }
  if(!film)scenes.forEach((sc,i)=>{
   const cast=castOf(sc);
   const shots:{shot:string;target:number|null;yaw:number;angle?:string;line?:{speaker:string;text:string}}[]=[];
   if(cast.length)shots.push({shot:"wide",target:null,yaw:0});
   if(sc.lines.length){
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
   const people=characters.map(c=>({characterId:c.id,name:c.name,tags:tagsOf(c.id)}));
   if(people.length)steps.push({action:"krita.faces",title:"Draw the characters' faces in Krita's AI and save them for reuse",params:{layout:mode,characters:people}});
   steps.push({action:"krita.redraw",title:"Redraw the panels in Krita's AI engine (guided by Blender's line art)",
    params:{layout:mode,characters:characters.map(c=>({name:c.name,tags:tagsOf(c.id)}))}});
  }
  if(has("blender"))steps.push({action:"pages.compose",title:mode==="manhwa"?"Compose the manhwa strip in Blender (balloons + lettering)":"Compose manga pages in Blender (screentone, balloons, lettering)",params:{layout:mode}});
  else if(has("ffmpeg"))steps.push({action:"pages.assemble",title:mode==="manhwa"?"Assemble vertical strip":"Assemble manga pages",params:{layout:mode}});
  if(has("krita"))steps.push({action:"krita.compose",title:"Finish the pages in Krita (glow, light, grade; editable balloons and lettering)",params:{}});
  if(has("clipStudioPaint"))steps.push({action:"handoff.prepare",title:"Prepare Clip Studio Paint pages (layered PSD)",params:{launch:false}});
  if(has("procreate")){
   if(has("blender"))steps.push({action:"procreate.export",title:"Send the "+(mode==="manhwa"?"strips":"pages")+" to Procreate (layered PSD)",params:{}});
   else notes.push("Procreate needs pages composed in Blender, so nothing is sent to it. Enable Blender.");
  }
  if(has("ffmpeg")){
   const artist=[has("clipStudioPaint")&&"Clip Studio",has("procreate")&&has("blender")&&"Procreate"].filter(Boolean).join(" or ");
   steps.push({action:"publish.export",title:artist?"Publish: approve when your pages from "+artist+" are in the finished folder, or right away to publish Krita's / Blender's version":"Export the publish-ready "+(mode==="manhwa"?"slices":"pages"),params:{waitForArtist:!!artist},requiresApproval:!!artist});
  }else notes.push("Enable FFmpeg to get publish-ready files.");
  const missing=([["blender","Blender"],["krita","Krita"],["clipStudioPaint","Clip Studio Paint"],["procreate","Procreate"]] as const).filter(([id])=>!has(id)).map(([,n])=>n);
  if(missing.length)notes.push("Not enabled, so not used: "+missing.join(", ")+".");
 }
 if(allLines.length&&has("piper")){
  steps.push({action:"tts.lines",title:"Voice "+allLines.length+" line(s) with Piper",params:{lines:allLines}});
  if(has("ffmpeg"))steps.push({action:"audio.assemble",title:"Assemble dialogue track and subtitles",params:{gapSeconds:0.4}});
 }else if(allLines.length&&!comic)notes.push("Dialogue found but Piper is not enabled for this mode, so no voices are planned.");
 if(film&&scenes.length&&has("blender")){
  let animated=0;
  scenes.forEach((sc,i)=>{
   let cast=castOf(sc);if(!cast.length)return;
   const plain=sc.text.replace(QUOTE," ");
   const fights=FIGHT.test(plain)||(scenes.length===1&&FIGHT.test(prompt.replace(QUOTE," ")));
   if(fights&&cast.length<2)notes.push("Scene "+(i+1)+" mentions a fight but has one character; name a second one to get it.");
   if(fights&&cast.length>2){notes.push("Fights are one against one: "+cast[0].name+" against "+cast[1].name+" in scene "+(i+1)+".");cast=cast.slice(0,2);}
   const fight=fights&&cast.length===2;
   const names=cast.map(c=>c.name),told=fight?fightWinner(plain,names)||fightWinner(prompt.replace(QUOTE," "),names):undefined;
   if(fight&&!told)notes.push(names[0]+" wins the fight; write \""+names[1]+" wins\" to change that.");
   const seconds=Number(prompt.match(/\b(\d{1,2})[- ]?(?:s|sec|seconds?)\b/i)?.[1])||(fight?9:0);
   animated++;
   steps.push({action:"film.render",title:"Animate scene "+(i+1)+" ("+sc.preset.replace("_"," ")+(fight?", fight":"")+") in Blender, "+(style==="semi"?"semi-realistic":style)+" style",
    params:{style,location:sc.preset,timeOfDay:sc.timeOfDay,characters:cast.map(c=>({characterId:c.id,name:c.name})),cues:sceneCues[i],lines:sc.lines,
     entrance:/\b(?:run|runs|running|rush(?:es)?|charges?|sprints?|dash(?:es)?|chases?)\b/i.test(plain)?"run":"walk",
     aspect:/\b(?:vertical|tiktok|shorts?|reels?)\b/i.test(prompt)?"vertical":"wide",...(fight?{fight:{seconds,winner:told||names[0]}}:{})}});
  });
  if(animated&&has("ffmpeg"))steps.push({action:"video.assemble",title:"Cut the finished video with sound"+(allLines.length?", voices and subtitles":""),params:{burnSubtitles:true,glow:style==="anime"}});
  if(animated)notes.push("Style: "+(style==="semi"?"semi-realistic":style)+". Write anime, semi-realistic or realistic to change it.");
 }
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
