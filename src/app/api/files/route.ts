import { NextResponse } from "next/server";
import fs from "node:fs/promises";
import path from "node:path";
import { dataRoot } from "@/lib/jobs/workspace";
export const runtime="nodejs";
const TYPES:Record<string,string>={".png":"image/png",".jpg":"image/jpeg",".wav":"audio/wav",".mp4":"video/mp4",".srt":"text/plain; charset=utf-8",".json":"application/json",".md":"text/markdown; charset=utf-8"};

/** Serve a job output for preview. Only files inside the BlockTales data folder, only known types. */
export async function GET(req:Request){
 const raw=new URL(req.url).searchParams.get("path")||"";
 const root=dataRoot();const target=path.resolve(raw);
 if(!target.startsWith(root+path.sep))return NextResponse.json({error:"Only files inside the BlockTales data folder can be served."},{status:403});
 const type=TYPES[path.extname(target).toLowerCase()];
 if(!type)return NextResponse.json({error:"This file type is not previewable; open it from disk: "+target},{status:415});
 try{const real=await fs.realpath(target);if(!real.startsWith(await fs.realpath(root)+path.sep))return NextResponse.json({error:"Forbidden."},{status:403});
  // players ask for parts of a video; without this Safari shows nothing and others cannot seek
  const range=/^bytes=(\d+)-(\d*)$/.exec(req.headers.get("range")||"");
  if(range){const fh=await fs.open(real,"r");try{const size=(await fh.stat()).size;const from=Number(range[1]);const to=Math.min(size-1,range[2]?Number(range[2]):size-1,from+8*1024*1024-1);
   if(from>=size||to<from)return new NextResponse(null,{status:416,headers:{"Content-Range":"bytes */"+size}});
   const part=Buffer.alloc(to-from+1);await fh.read(part,0,part.length,from);
   return new NextResponse(new Uint8Array(part),{status:206,headers:{"Content-Type":type,"Content-Range":"bytes "+from+"-"+to+"/"+size,"Accept-Ranges":"bytes","Cache-Control":"no-store"}});}finally{await fh.close();}}
  const data=await fs.readFile(real);return new NextResponse(new Uint8Array(data),{headers:{"Content-Type":type,"Cache-Control":"no-store"}});}
 catch{return NextResponse.json({error:"File not found."},{status:404});}
}
