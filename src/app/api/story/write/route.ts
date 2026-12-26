import { NextResponse } from "next/server";
import { generate, listModels } from "@/lib/ollama";
import { GENRES, LENGTHS, SHAPES, WRITER, readWritten, writerPrompt, type Genre, type Length, type Shape } from "@/lib/story/storyWriter";
export const runtime="nodejs";

/** Is a local AI writer there, and which ones? */
export async function GET(){const m=await listModels();return NextResponse.json({available:m.available&&m.models.length>0,running:m.available,models:m.models});}

/** One sentence in, a finished story out, written by a model on this computer (Ollama). Nothing is sent to the internet. */
export async function POST(req:Request){
 try{
  const b=await req.json();const idea=String(b.idea??"").trim().slice(0,1000);
  if(idea.length<8)return NextResponse.json({error:"Write your idea first, in one sentence."},{status:400});
  const genre=(Object.prototype.hasOwnProperty.call(GENRES,b.genre)?b.genre:"adventure") as Genre,length=(Object.prototype.hasOwnProperty.call(LENGTHS,b.length)?b.length:"medium") as Length,shape=(Object.prototype.hasOwnProperty.call(SHAPES,b.shape)?b.shape:"free") as Shape;
  const {available,models}=await listModels();
  if(!available||!models.length)return NextResponse.json({error:available?"Ollama is running but has no model yet. In a terminal, run: ollama pull llama3.2":"The AI writer is not running. Install Ollama (free) from ollama.com and open it, or pick a ready-made story below."},{status:503});
  const model=models.includes(String(b.model))?String(b.model):models[0];
  const cast=(Array.isArray(b.cast)?b.cast:[]).map((x:unknown)=>String(x).trim().slice(0,60)).filter(Boolean).slice(0,6);
  const ask=()=>generate(model,writerPrompt(idea,genre,length,cast,shape),WRITER).then(t=>readWritten(t,length));
  // small models sometimes stop early; one more try, then keep the longer one
  let story;try{story=await ask();if(story.lines.length<LENGTHS[length].lines*0.6){const again=await ask().catch(()=>null);if(again&&again.lines.length>story.lines.length)story=again;}}catch{story=await ask();}
  return NextResponse.json({story,model});
 }catch(e){const m=e instanceof Error?(e.name==="AbortError"?"The AI took longer than 3 minutes. Try a shorter story or a smaller model.":e.message):"The story could not be written.";return NextResponse.json({error:m},{status:502});}
}
