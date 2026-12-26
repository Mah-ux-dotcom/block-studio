import { NextResponse } from "next/server";
import path from "node:path";
import { dataRoot, exists, readJson, writeJson } from "@/lib/jobs/workspace";
import { cleanStory, type StoryCharacter } from "@/lib/story/storyPlan";
export const runtime="nodejs";
const file=()=>path.join(dataRoot(),"story-cast.json");const MOST=100;
const read=async()=>await exists(file())?await readJson<StoryCharacter[]>(file()):[];
// one change at a time, so two quick saves do not overwrite each other
let queue:Promise<unknown>=Promise.resolve();
const next=<T,>(work:()=>Promise<T>)=>{const p=queue.then(work,work);queue=p.catch(()=>{});return p;};

/** Characters kept for a series, by name. */
export async function GET(){try{return NextResponse.json({cast:await read()});}catch{return NextResponse.json({error:"Your saved characters could not be read: "+file()},{status:500});}}
export async function POST(req:Request){
 try{
  const [c]=cleanStory({cast:[(await req.json()).character],lines:[{text:"x"}]}).cast;
  return await next(async()=>{const cast=(await read()).filter(x=>x.name!==c.name);if(cast.length>=MOST)return NextResponse.json({error:"You can save at most "+MOST+" characters."},{status:400});cast.push(c);await writeJson(file(),cast);return NextResponse.json({cast});});
 }catch(e){return NextResponse.json({error:e instanceof Error?e.message:"Could not save."},{status:400});}
}
export async function DELETE(req:Request){
 const name=new URL(req.url).searchParams.get("name")||"";
 try{return await next(async()=>{const cast=(await read()).filter(x=>x.name!==name);await writeJson(file(),cast);return NextResponse.json({cast});});}catch(e){return NextResponse.json({error:e instanceof Error?e.message:"Could not remove."},{status:500});}
}
