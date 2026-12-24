/**
 * Understands a comic scene and directs it: which genre it is, what each line feels like, how tense
 * the moment is, and from that the camera, the light and the colour look of every panel.
 *
 * Works from written rules, so it needs no AI model and always gives the same answer. A local Ollama
 * model may give a second opinion (reviewWithModel): it can only choose from the same fixed lists.
 * Nothing here, and no model, ever makes a picture.
 */
import { isNarrator } from "../script";

export const GENRES=["action","horror","mystery","romance","comedy","slice_of_life","fantasy","drama"] as const;
export type Genre=typeof GENRES[number];
export const EMOTIONS=["threat","anger","defiance","shock","reveal","fear","sadness","love","joy","calm"] as const;
export type Emotion=typeof EMOTIONS[number];
export interface Beat{emotion:Emotion;tension:number}
export interface Look{genre:Genre;emotion:Emotion;tension:number}
export interface Reading{genre:Genre;chosenBy:"you"|"your words"|"the story"|"the model"|"default";evidence:string[];beats:Beat[]}
export type Line={speaker:string;text:string};
export interface ShotPlan{shot:string;target:number|null;yaw:number;angle?:string;tilt?:number;line?:Line;look?:Look}

/** Said outright: "like an action manhwa", "make it a horror comic", "dark and dramatic". */
const NAMED:[Genre,RegExp][]=[
 ["action",/\b(action|fight(?:ing)?|battle|shonen|sh[oō]nen|murim|martial arts?)[ -]?(?:packed|style)?\s+(?:manhwa|manga|comic|webtoon|story|scene|genre|style|feel|vibe)\b|\bgenre\s*:\s*action\b/],
 ["horror",/\b(horror|scary|creepy|terrifying)\s+(?:manhwa|manga|comic|webtoon|story|scene|genre|style|feel|vibe)\b|\bgenre\s*:\s*horror\b/],
 ["mystery",/\b(mystery|detective|thriller|noir|crime|suspense)\s+(?:manhwa|manga|comic|webtoon|story|scene|genre|style|feel|vibe)\b|\bgenre\s*:\s*(?:mystery|thriller)\b/],
 ["romance",/\b(romance|romantic|love|shoujo|sh[oō]jo)\s+(?:manhwa|manga|comic|webtoon|story|scene|genre|style|feel|vibe)\b|\bgenre\s*:\s*romance\b/],
 ["comedy",/\b(comedy|funny|comedic|gag)\s+(?:manhwa|manga|comic|webtoon|story|scene|genre|style|feel|vibe)\b|\bgenre\s*:\s*comedy\b/],
 ["slice_of_life",/\bslice[ -]of[ -]life\b|\bgenre\s*:\s*slice\b/],
 ["fantasy",/\b(fantasy|isekai|magical)\s+(?:manhwa|manga|comic|webtoon|story|scene|genre|style|feel|vibe)\b|\bgenre\s*:\s*fantasy\b/],
 ["drama",/\b(drama|melodrama)\s+(?:manhwa|manga|comic|webtoon|story|scene|genre|style|feel|vibe)\b|\bgenre\s*:\s*drama\b/],
];
const CLUES:Record<Genre,RegExp>={
 action:/\b(fights?|fighting|punch\w*|kick(?:s|ed)?|sword|blade|gun|gang|rival|enem(?:y|ies)|attack\w*|chase[sd]?|escape[sd]?|battle|warrior|strongest|power|rank(?:ed|s)?|weak(?:est)?|beat(?:en)?|revenge|fist|blood|bully|bullies|move,|out of my way|come at me|bring it)\b/g,
 horror:/\b(ghost|monster|haunted|scream\w*|corpse|dead|demon|curse[ds]?|creep\w*|whisper\w* in the dark|something (?:is|was) (?:there|behind|watching)|don'?t look|blood(?:y|stained)|nightmare|it'?s behind)\b/g,
 mystery:/\b(detective|clue|murder(?:er)?|suspect|case|evidence|missing|disappear\w*|secret|truth|who did|witness|police|spy|identity|lied|hiding something)\b/g,
 romance:/\b(love[ds]?|kiss\w*|crush|heart(?:beat)?|blush\w*|date|confess\w*|beautiful|holding hands|boyfriend|girlfriend|miss(?:ed)? you|like you|together forever)\b/g,
 comedy:/\b(laugh\w*|joke|silly|funny|prank|oops|clumsy|ridiculous|awkward|trips? over|lol|haha\w*|seriously\?|not again)\b/g,
 slice_of_life:/\b(coffee|lunch|homework|class|after school|weekend|breakfast|bus|shopping|cook(?:ing)?|study|neighbou?r|new kid|tired|weather)\b/g,
 fantasy:/\b(magic|dragon|wizard|witch|spell|kingdom|prince(?:ss)?|dungeon|portal|elf|mana|guild|hunter|gate|quest|reincarnat\w*|summon\w*)\b/g,
 drama:/\b(family|father|mother|goodbye|cry|cries|tears|betray\w*|forgive|alone|promise[ds]?|divorce|hospital|leave me|regret|sorry|poor|rich|status)\b/g,
};
const FEEL:[Emotion,number,RegExp][]=[
 ["shock",0.9,/\b(what\?!|no way|impossible|can'?t be|how (?:is|did)|oh no|it'?s you)\b|\?!|!\?/],
 ["reveal",0.95,/\b(secret (?:was|is) out|truth|it was (?:you|me|him|her)|you were (?:a|an|the|one)|i(?:'m| am) your|all along|real identity|finally (?:knew|know|understood))\b/],
 ["threat",0.8,/\b(move|out of my way|or else|i(?:'ll| will) (?:kill|end|crush|destroy|make you)|last (?:warning|chance)|get out|back off|you'?ll regret|do(?:n'?t)? you (?:even )?know who i am|kneel)\b/],
 ["anger",0.8,/\b(how dare|hate|shut up|enough|damn|furious|liar|idiot)\b/],
 ["fear",0.75,/\b(help|run|scared|afraid|please don'?t|don'?t hurt|behind (?:you|me|us)|hide)\b/],
 ["defiance",0.7,/\b(i(?:'m| am) not (?:afraid|scared|moving|leaving)|i was here first|make me|never|no\.|won'?t|talked back|try me|stand up to)\b/],
 ["sadness",0.45,/\b(sorry|goodbye|miss(?:ed)?|alone|cry|tears|gone|lost|died|dead)\b/],
 ["love",0.35,/\b(love|like you|beautiful|kiss|hold my hand|stay with me|blush\w*)\b/],
 ["joy",0.25,/\b(haha\w*|yay|great|awesome|thank(?:s| you)|happy|let'?s go|fun|congrat\w*)\b/],
];
const BASE:Record<Genre,number>={action:0.55,horror:0.55,mystery:0.45,romance:0.2,comedy:0.2,slice_of_life:0.12,fantasy:0.4,drama:0.35};
const clamp=(n:number,a=0,b=1)=>Math.min(b,Math.max(a,n));
const unquoted=(s:string)=>s.replace(/["“][^"”]{1,400}["”]/g," ").toLowerCase();

export function namedGenre(prompt:string):{genre:Genre;words:string}|null{
 const s=unquoted(prompt);
 for(const [g,re] of NAMED){const m=s.match(re);if(m)return {genre:g,words:m[0].trim()};}
 return null;
}

/** Feeling and tension of each line. The story builds: later lines run hotter, the last one peaks. */
export function readBeats(lines:Line[],genre:Genre):Beat[]{
 return lines.map((l,i)=>{
  const s=l.text.toLowerCase();
  const hit=FEEL.find(([,,re])=>re.test(s));
  const emotion:Emotion=hit?hit[0]:"calm";
  const at=lines.length>1?i/(lines.length-1):0.5;
  let t=(hit?hit[1]:0.3)*0.55+BASE[genre]*0.35+at*0.2;
  if(/!/.test(l.text))t+=0.08;
  if(l.text.split(/\s+/).length<=5&&hit)t+=0.05; // short lines hit harder
  if(isNarrator(l.speaker)&&!hit)t-=0.05;
  if(i===lines.length-1&&lines.length>2)t+=0.08;
  return {emotion,tension:Math.round(clamp(t)*100)/100};
 });
}

export function readStory(input:{prompt:string;text?:string;lines:Line[];genre?:string}):Reading{
 const all=(input.prompt+" "+(input.text||"")).toLowerCase();
 const pick=(genre:Genre,chosenBy:Reading["chosenBy"],evidence:string[]):Reading=>({genre,chosenBy,evidence,beats:readBeats(input.lines,genre)});
 if(input.genre&&(GENRES as readonly string[]).includes(input.genre))return pick(input.genre as Genre,"you",[]);
 const named=namedGenre(input.prompt);
 if(named)return pick(named.genre,"your words",[named.words]);
 const scored=GENRES.map(g=>{const words=[...new Set([...all.matchAll(CLUES[g])].map(m=>m[0]))];return {g,words,n:words.length};}).sort((a,b)=>b.n-a.n);
 if(scored[0].n&&scored[0].n>scored[1].n)return pick(scored[0].g,"the story",scored[0].words.slice(0,6));
 if(scored[0].n){ // a tie: let the feelings in the dialogue decide
  const hot=readBeats(input.lines,"drama").filter(b=>["threat","anger","defiance"].includes(b.emotion)).length;
  const tied=scored.filter(x=>x.n===scored[0].n);
  const best=(hot>=2&&tied.find(x=>x.g==="action"))||tied[0];
  return pick(best.g,"the story",best.words.slice(0,6));
 }
 return pick("drama","default",[]);
}

/** Camera and light for every panel from its beat. Keeps who is in the panel and who speaks. */
/** "dark, dramatic" and the like: a wish for the whole look, so even the quiet panels are painted that way. */
export function wantsHeavyLook(prompt:string):boolean{
 return /\b(darker|dramatic|intense|gritty|moody|brutal|dark(?=\s*(?:,|and\b|action|horror|fantasy|mystery|manga|manhwa|comic|story|style|look|mood|tone)))/i.test(prompt.replace(/["“][^"”]*["”]/g," "));
}

export function directShots(shots:ShotPlan[],lines:Line[],reading:Reading,heavy=false):ShotPlan[]{
 const {genre,beats}=reading;const hard=genre==="action"||genre==="horror"||genre==="fantasy"||genre==="mystery";
 return shots.map((s,i)=>{
  const k=s.line?lines.findIndex(l=>l.speaker===s.line!.speaker&&l.text===s.line!.text):-1;
  const beat:Beat=k>=0?beats[k]:{emotion:"calm",tension:clamp(BASE[genre])};
  const out:ShotPlan={...s,look:{genre,emotion:beat.emotion,tension:heavy?Math.max(beat.tension,0.65):beat.tension}};
  const side=i%2?-1:1;
  if(s.shot==="wide")return out; // the establishing panel shows the whole place, ground included: level camera
  if(beat.tension>=0.8){out.shot=isNarrator(s.line?.speaker||"")&&beat.emotion!=="reveal"?"medium":"close";}
  else if(beat.tension<0.4&&out.shot==="close")out.shot="medium";
  if(["threat","anger","defiance"].includes(beat.emotion))out.angle="low";      // powerful
  else if(["fear","sadness"].includes(beat.emotion))out.angle="high";           // small and exposed
  if(hard&&beat.tension>=0.7&&beat.emotion!=="calm")out.tilt=side*(genre==="horror"?9:6+Math.round((beat.tension-0.7)*12));
  return out;
 });
}

export function describeReading(r:Reading):string{
 const why=r.chosenBy==="you"?"you chose it":r.chosenBy==="your words"?"you asked for it: \""+r.evidence[0]+"\"":r.chosenBy==="the model"?"read by your local model":
  r.chosenBy==="default"?"nothing pointed to another genre; name one (\"an action manhwa\") to change it":"from: "+r.evidence.join(", ");
 const peak=r.beats.reduce((m,b,i)=>b.tension>(r.beats[m]?.tension??-1)?i:m,0);
 return "Genre: "+r.genre.replace(/_/g," ")+" ("+why+")."+(r.beats.length?" Tension builds "+r.beats.map(b=>Math.round(b.tension*10)).join("-")+" of 10; the peak is line "+(peak+1)+" ("+r.beats[peak].emotion+").":"");
}

export const REVIEW_SYSTEM=`You read a comic script and classify it. Return ONLY JSON: {"genre":"...","beats":[{"emotion":"...","tension":0.0}]}
genre is one of: ${GENRES.join(", ")}. Give one beat per line, in order. emotion is one of: ${EMOTIONS.join(", ")}. tension is 0 (quiet) to 1 (the peak).
Judge only. Do not write story, dialogue or image descriptions.`;

/** A local language model's second opinion. Anything outside the fixed lists is ignored, and the rules'
 * reading stands when the model is missing or answers badly. A genre you named yourself is never changed. */
export async function reviewWithModel(reading:Reading,input:{prompt:string;lines:Line[]},ask:(prompt:string,system:string)=>Promise<string>):Promise<{reading:Reading;note:string}>{
 try{
  const raw=JSON.parse(await ask(JSON.stringify({script:input.prompt,lines:input.lines}),REVIEW_SYSTEM)) as {genre?:unknown;beats?:unknown};
  const free=reading.chosenBy==="the story"||reading.chosenBy==="default";
  const genreOk=(GENRES as readonly unknown[]).includes(raw.genre);
  const genre=free&&genreOk?raw.genre as Genre:reading.genre;
  const own=readBeats(input.lines,genre);const given=Array.isArray(raw.beats)&&raw.beats.length===own.length?raw.beats as Partial<Beat>[]:[];
  let used=0;
  const beats=own.map((b,i)=>{const g=given[i];
   if(!g||!(EMOTIONS as readonly unknown[]).includes(g.emotion)||typeof g.tension!=="number"||!Number.isFinite(g.tension))return b;
   used++;return {emotion:g.emotion as Emotion,tension:Math.round(clamp((g.tension+b.tension)/2)*100)/100};});
  if(!genreOk&&!used)return {reading,note:"The local model's answer could not be used; kept the built-in reading."};
  return {reading:{...reading,genre,beats,...(genre!==reading.genre?{chosenBy:"the model" as const,evidence:[]}:{})},note:"A local model checked the reading ("+used+" of "+own.length+" line(s) used). It only judged the story; it makes no pictures."};
 }catch(e){return {reading,note:"The local model was not available ("+(e instanceof Error?e.message:"error").slice(0,120)+"); kept the built-in reading."};}
}
