import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { newestPages, planSlices } from "./mediaDrivers";
import { muxGraph } from "./animationPlan";

test("strips are cut in the gaps between panels, and never above the limit",()=>{
 const rows=(...parts:[number,boolean][])=>parts.flatMap(([n,b])=>Array<boolean>(n).fill(b));
 const strip=rows([150,true],[760,false],[150,true],[760,false],[150,true]);
 const slices=planSlices(strip,1280);
 assert.deepEqual(slices.map(s=>[s.y,s.h,s.clean]),[[0,985,true],[985,985,true]]);
 const solid=planSlices(rows([3000,false]),1280);
 assert.deepEqual(solid.map(s=>[s.h,s.clean]),[[1280,false],[1280,false],[440,true]]);
 for(const list of [slices,solid,planSlices([],1280)])for(const s of list)assert.ok(s.h<=1280);
});
test("publishing takes the artist's page over Krita's, and Krita's over Blender's",async()=>{
 const ws=await fs.mkdtemp(path.join(os.tmpdir(),"publish-"));const put=async(rel:string)=>{const f=path.join(ws,rel);await fs.mkdir(path.dirname(f),{recursive:true});await fs.writeFile(f,"x");};
 for(const n of ["01","02","03"])await put("comic/page-"+n+".png");
 for(const n of ["01","02"])await put("final/krita/page-"+n+".png");
 await put("ipad/finished/manhwa-1234-page-02.PNG");await put("ipad/finished/page-09.png");await put("ipad/finished/notes.txt");
 await fs.writeFile(path.join(ws,"finished-folders.json"),JSON.stringify([{app:"Procreate",dir:path.join(ws,"ipad","finished")},{app:"Clip Studio Paint",dir:path.join(ws,"gone")}]));
 assert.deepEqual((await newestPages(ws)).map(p=>[p.n,p.from]),[[1,"Krita"],[2,"Procreate"],[3,"Blender"]]);
 await fs.rm(ws,{recursive:true});
});
test("sound effects are mixed under their own clip only",()=>{
 const g=muxGraph([{length:2,audioOffset:0,audio:null,sfxInput:2},{length:3,audioOffset:0,audio:null}],null,null);
 assert.match(g,/\[2:a\].*\[x0\];\[a0\]\[x0\]amix/);assert.match(g,/\[v0\]\[m0\]\[v1\]\[a1\]concat/);
});
