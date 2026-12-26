"use client";
import { useEffect, useState } from "react";
import { card, fileUrl, input, label } from "@/components/ui";
import { PRESETS, STARTERS, TIPS, openStarter } from "@/lib/story/starters";
import { GENRES, LENGTHS, SHAPES, describe, type Genre, type Length, type Shape, type Written } from "@/lib/story/storyWriter";
import { postKit, postText } from "@/lib/story/storyPost";
import type { Story, StoryCharacter } from "@/lib/story/storyPlan";

export function Tips({of}:{of:keyof typeof TIPS}){
 return <details className="mt-3 text-sm text-mist-300"><summary className="cursor-pointer text-xs text-monitor">Tips for this step</summary><ul className="mt-2 list-disc space-y-1 pl-5">{TIPS[of].map(t=><li key={t}>{t}</li>)}</ul></details>;
}
const send=async(url:string,method:string,body?:unknown)=>{const r=await fetch(url,{method,...(body?{headers:{"Content-Type":"application/json"},body:JSON.stringify(body)}:{})});const d=await r.json();if(!r.ok)throw new Error(d.error||"That did not work.");return d;};

/** Step 1: one sentence becomes a story, or start from a ready-made one. */
export function StoryIdea({cast,onStory}:{cast:StoryCharacter[];onStory:(text:string,title:string,hooks:string[],ready?:Story)=>boolean}){
 const [idea,setIdea]=useState(""),[genre,setGenre]=useState<Genre>("adventure"),[length,setLength]=useState<Length>("medium"),[ai,setAi]=useState<{available:boolean;running:boolean;models:string[]}|null>(null),[model,setModel]=useState("");
 const [shape,setShape]=useState<Shape>("town"),[busy,setBusy]=useState(false),[error,setError]=useState(""),[use,setUse]=useState<string[]>([]);
 const look=()=>fetch("/api/story/write").then(r=>r.json()).then(d=>{setAi(d);setModel((m:string)=>d.models?.includes(m)?m:d.models?.[0]||"");}).catch(()=>setAi({available:false,running:false,models:[]}));
 useEffect(()=>{look();},[]);
 async function write(){
  setBusy(true);setError("");
  try{const d=await send("/api/story/write","POST",{idea,genre,length,shape,model,cast:cast.filter(c=>use.includes(c.name)).map(describe)}) as {story:Written};onStory(d.story.lines.join("\n"),d.story.title,d.story.hooks);}
  catch(e){setError(e instanceof Error?e.message:String(e));look();}finally{setBusy(false);}
 }
 return <section className={card+" mt-7"}>
  <h2 className="text-lg font-semibold">1. Your idea</h2>
  <label className={label+" mt-2"}>Say it in one sentence. The AI on your computer writes the story, and you can change every word.
   <textarea value={idea} onChange={e=>setIdea(e.target.value)} rows={2} maxLength={1000} placeholder="A boy finds a phone that only gets calls from tomorrow" className={input+" text-base"}/></label>
  <div className="mt-3 grid gap-3 sm:grid-cols-2">
   <label className={label}>Kind of story<select value={genre} onChange={e=>setGenre(e.target.value as Genre)} className={input}>{Object.entries(GENRES).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select></label>
   <label className={label}>Length<select value={length} onChange={e=>setLength(e.target.value as Length)} className={input}>{Object.entries(LENGTHS).map(([k,v])=><option key={k} value={k}>{v.label}</option>)}</select></label>
   <label className={label}>How it is told<select value={shape} onChange={e=>setShape(e.target.value as Shape)} className={input}>{Object.entries(SHAPES).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select></label>
   {!!ai?.models.length&&<label className={label}>AI writer<select value={model} onChange={e=>setModel(e.target.value)} className={input}>{ai.models.map(m=><option key={m}>{m}</option>)}</select></label>}
  </div>
  {!!cast.length&&<div className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-mist-300"><span className="text-mist-500">Put in my characters:</span>{cast.map(c=><label key={c.name} className="flex items-center gap-1"><input type="checkbox" checked={use.includes(c.name)} onChange={e=>setUse(u=>e.target.checked?[...u,c.name].slice(-6):u.filter(n=>n!==c.name))}/>{c.name}</label>)}</div>}
  <button disabled={busy||idea.trim().length<8||!ai?.available} onClick={write} className="mt-4 rounded bg-monitor px-5 py-3 text-sm font-bold text-ink-950 disabled:opacity-40">{busy?"Writing… this can take a minute or two":"Write my story"}</button>
  {ai&&!ai.available&&<p className="mt-2 text-xs text-tungsten">{ai.running?<>Ollama is running but has no AI model yet. In a terminal, run <code>ollama pull llama3.2</code>, then </>:<>The AI writer needs <a className="underline" href="https://ollama.com/download" target="_blank" rel="noreferrer">Ollama</a> (free, runs on your computer). Install it, run <code>ollama pull llama3.2</code> once, then </>}<button onClick={look} className="underline">check again</button>. Without it, use a ready-made story or write your own.</p>}
  {error&&<p role="alert" className="mt-3 rounded border border-tungsten p-3 text-sm">{error}</p>}
  <p className="mt-5 text-xs text-mist-500">Or start from a ready-made story:</p>
  <div className="mt-2 flex flex-wrap gap-2">{STARTERS.map(s=><button key={s.id} onClick={()=>onStory(s.text,s.title,[],openStarter(s))} title={s.text.split("\n")[0]} className="rounded border border-ink-600 px-3 py-2 text-left text-xs text-mist-100 hover:border-monitor"><span className="block font-semibold">{s.title}</span><span className="text-mist-500">{GENRES[s.genre]}</span></button>)}</div>
  <Tips of="idea"/>
 </section>;
}

/** Characters to put in: the ones you saved, and ours. */
export function CastShelf({saved,used,full,onAdd,onForget}:{saved:StoryCharacter[];used:string[];full:boolean;onAdd:(c:StoryCharacter)=>void;onForget:(name:string)=>void}){
 const chip=(c:StoryCharacter,about?:string)=><button key={c.name} disabled={used.includes(c.name)||full} onClick={()=>onAdd(c)} title={about} className="flex items-center gap-2 rounded border border-ink-600 px-2 py-1 text-xs text-mist-100 hover:border-monitor disabled:opacity-40"><span aria-hidden className="grid h-6 w-5 overflow-hidden rounded-sm">{[c.hairColour,c.skin,c.top,c.bottom].map((x,i)=><span key={i} style={{background:x}}/>)}</span><span className="text-left"><span className="block">{c.name}</span>{about&&<span className="text-mist-500">{about}</span>}</span></button>;
 return <div className="mt-4 border-t border-ink-700 pt-3">
  <p className="text-xs text-mist-500">My saved characters {saved.length?"(add one, or just use the name in your story and the look comes with it)":": none yet. Press Save next to a character to use the same one in every video."}</p>
  {!!saved.length&&<div className="mt-2 flex flex-wrap gap-2">{saved.map(c=><span key={c.name} className="flex items-center gap-1">{chip(c)}<button aria-label={"Forget "+c.name} title={"Forget "+c.name} onClick={()=>onForget(c.name)} className="text-xs text-mist-500 hover:text-tungsten">✕</button></span>)}</div>}
  <details className="mt-3"><summary className="cursor-pointer text-xs text-monitor">Ready-made characters</summary><div className="mt-2 flex flex-wrap gap-2">{PRESETS.map(({about,...c})=>chip(c,about))}</div></details>
 </div>;
}
export const saveCharacter=(c:StoryCharacter)=>send("/api/story/cast","POST",{character:c}).then(d=>d.cast as StoryCharacter[]);
export const forgetCharacter=(name:string)=>send("/api/story/cast?name="+encodeURIComponent(name),"DELETE").then(d=>d.cast as StoryCharacter[]);

/** Last step: what to write when you post it. */
export function PostStep({story,title,cover}:{story:Story;title:string;cover?:string}){
 const kit=postKit(story,title);const [text,setText]=useState(postText(kit)),[copied,setCopied]=useState("");
 const words=postText(kit);useEffect(()=>{setText(words);},[words]);
 const copy=async(what:string,t:string)=>{try{await navigator.clipboard.writeText(t);setCopied(what);}catch{setCopied("Could not copy: select the text and copy it yourself");}};
 return <section className={card+" mt-5"}>
  <h2 className="text-lg font-semibold">6. Post it</h2>
  <div className="mt-3 flex flex-wrap gap-5">{cover&&<div><img src={fileUrl(cover)} alt="Cover picture" className="max-h-72 rounded"/><a href={fileUrl(cover)} download="cover.jpg" className="mt-2 block text-xs text-monitor underline">Download the cover</a></div>}
   <div className="min-w-64 flex-1"><p className={label}>Title</p><p className="mt-1 text-sm">{kit.title} <button onClick={()=>copy("Title copied",kit.title)} className="ml-2 text-xs text-monitor underline">Copy</button></p>
    <label className={label+" mt-3"}>Caption and hashtags<textarea value={text} onChange={e=>setText(e.target.value)} rows={6} className={input}/></label>
    <button onClick={()=>copy("Caption copied",text)} className="mt-2 rounded border border-monitor px-4 py-2 text-sm text-monitor">Copy caption</button>{copied&&<span role="status" className="ml-3 text-xs text-mist-300">{copied}</span>}
    {!cover&&<p className="mt-3 text-xs text-mist-500">The cover picture appears here when the video is finished.</p>}</div></div>
  <Tips of="post"/>
 </section>;
}
