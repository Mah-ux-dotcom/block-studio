import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { characterTags, characterWorkflow, comboOptions, figureCrop, figurePrompt, figureTags, panelPrompt, pickModel, redrawWorkflow, workingSize } from "./comfyPlan";
import { ComfyClient, pngSize } from "./comfyClient";
import { compatibleControlNets } from "./handoffDrivers";
// @ts-expect-error plain JS test helper
import { startFakeComfy } from "./testdata/fake-comfy-server.mjs";

const hana={gender:"female" as const,age:18,hair:{length:"long" as const,style:"straight",color:"brown"},clothing:["white blouse","blue skirt"],skinTone:"light",facialHair:"none"};

test("character tags read like an anime model expects",()=>{
 assert.equal(characterTags(hana),"1girl, brown long hair, light skin, white blouse, blue skirt");
 assert.equal(characterTags({...hana,gender:"male",age:30,hair:{length:"bald",style:"straight",color:"black"},clothing:[],skinTone:"medium",facialHair:"beard"}),"1man, bald, beard");
});

test("panel prompt: style, shot, the visible characters and the place",()=>{
 const p=panelPrompt("manhwa",{shot:"close",heads:[{name:"Hana",visible:true},{name:"Jin",visible:false}],location:"street",timeOfDay:"night"},{Hana:"1girl, brown long hair",Jin:"1boy"});
 assert.match(p.positive,/manhwa/);assert.match(p.positive,/close-up/);assert.match(p.positive,/\(1girl, brown long hair\)/);
 assert.doesNotMatch(p.positive,/1boy/);assert.match(p.positive,/night/);assert.match(p.negative,/3d render/);
 assert.match(panelPrompt("manga",{shot:"wide"},{}).positive,/monochrome/);
 assert.match(panelPrompt("manga",{shot:"wide"},{}).negative,/colour/);
});

test("model choice and sizes",()=>{
 assert.deepEqual(comboOptions([["a","b"]]),["a","b"]);
 assert.deepEqual(comboOptions(["COMBO",{options:["c"]}]),["c"]);
 assert.equal(pickModel(["real.safetensors","animeX.safetensors"],undefined,["anime"]),"animeX.safetensors");
 assert.equal(pickModel(["real.safetensors","animeX.safetensors"],"real",["anime"]),"real.safetensors");
 assert.equal(pickModel([],undefined,["anime"]),null);
 assert.deepEqual(compatibleControlNets(["control_v11p_sd15_lineart.pth","xinsir_union_sdxl.safetensors"],"anime_sd15.safetensors"),["control_v11p_sd15_lineart.pth"]);
 assert.deepEqual(compatibleControlNets(["control_v11p_sd15_lineart.pth","xinsir_union_sdxl.safetensors"],"illustriousXL.safetensors"),["xinsir_union_sdxl.safetensors"]);
 assert.deepEqual(workingSize(1080,1350,640),{width:512,height:640});
});

test("workflow: img2img from the render, line art through the ControlNet, back to full size",()=>{
 const w=redrawWorkflow({checkpoint:"m",controlnet:"cn",colourImage:"c.png",linesImage:"l.png",positive:"p",negative:"n",width:512,height:640,outWidth:1080,outHeight:1350,
  seed:1,steps:14,cfg:6.5,denoise:0.6,lineStrength:0.85,prefix:"bt"});
 assert.equal(w["13"].inputs.denoise,0.6);
 assert.deepEqual(w["13"].inputs.positive,["12",0]);
 assert.deepEqual(w["8"].inputs.mask,["7",1]);assert.equal(w["9"].class_type,"ImageInvert");
 assert.equal(w["15"].inputs.width,1080);assert.equal(w["16"].class_type,"SaveImage");
 const plain=redrawWorkflow({checkpoint:"m",controlnet:null,colourImage:"c.png",linesImage:null,positive:"p",negative:"n",width:512,height:640,outWidth:1080,outHeight:1350,
  seed:1,steps:14,cfg:6.5,denoise:0.6,lineStrength:0.85,prefix:"bt"});
 assert.equal(plain["12"],undefined);assert.deepEqual(plain["13"].inputs.positive,["2",0]);
});

test("ComfyUI client: models, upload, queue, wait, download (fake server)",async()=>{
 const fake=await startFakeComfy();
 try{
  const dir=await fs.mkdtemp(path.join(os.tmpdir(),"comfy-"));
  // a 2x3 PNG header is enough for pngSize; the fake returns the uploaded bytes as the "redraw"
  const png=Buffer.alloc(33);png.write("\x89PNG\r\n\x1a\n",0,"latin1");png.writeUInt32BE(2,16);png.writeUInt32BE(3,20);
  const src=path.join(dir,"c.png");await fs.writeFile(src,png);
  assert.deepEqual(await pngSize(src),{width:2,height:3});
  const c=new ComfyClient(fake.url);
  await c.ping();
  assert.deepEqual(await c.options("CheckpointLoaderSimple","ckpt_name"),["animeModel_v1.safetensors"]);
  assert.deepEqual(await c.options("ControlNetLoader","control_net_name"),["control_v11p_sd15_lineart.pth"]);
  const name=await c.upload(src,"c.png");assert.equal(name,"c.png");
  const id=await c.queue({"4":{class_type:"LoadImage",inputs:{image:name}}});
  const imgs=await c.wait(id,{timeoutMs:5000,pollMs:10});
  const out=await c.download(imgs[0],path.join(dir,"out.png"));
  assert.deepEqual(await fs.readFile(out),png);
 }finally{fake.server.close();}
});

test("ComfyUI client: clear errors when the server is missing or refuses",async()=>{
 await assert.rejects(new ComfyClient("http://127.0.0.1:9",2000).ping(),/Cannot reach ComfyUI/);
 const fake=await startFakeComfy({failPrompt:true});
 try{await assert.rejects(new ComfyClient(fake.url).queue({}),/answered 400/);}finally{fake.server.close();}
});

test("figure crop: around the mannequin with room for hair, inside the picture, multiples of 8",()=>{
 const c=figureCrop([685,208,782,567],1280,720,22);
 assert.ok(c.x<=685-22&&c.y<=208-22&&c.x+c.width>=782+22&&c.y+c.height>=567+22,"covers the grown figure");
 assert.ok(c.x>=0&&c.y>=0&&c.x+c.width<=1280&&c.y+c.height<=720,"inside the picture");
 assert.equal(c.width%8,0);assert.equal(c.height%8,0);
 assert.ok(c.width>=c.height*0.6,"not a sliver: the model needs some width");
 const close=figureCrop([409,331,876,720],1280,720,43);
 assert.equal(close.y+close.height,720);assert.ok(close.height<=720);
});

test("figure tags weight the hair colour so the clothes' colours do not bleed into it",()=>{
 const t=figureTags({gender:"female",age:17,hair:{length:"long",style:"straight",color:"red"},clothing:["White t-shirt","blue jeans"],skinTone:"medium",facialHair:"none"});
 assert.equal(t,"1girl, (red hair:1.3), long hair, (white t-shirt:1.1), (blue jeans:1.1)");
 const p=figurePrompt("manhwa","close",t);
 assert.match(p.positive,/solo, portrait/);assert.match(p.negative,/multiple people/);
});

test("character workflow: one pass per figure, each over the last, a panel and a transparent characters layer",()=>{
 const fig=(k:number)=>({maskImage:"m"+k+".png",poseImage:"p"+k+".png",positive:"a",negative:"b",crop:{x:8*k,y:0,width:320,height:512},work:{width:400,height:640},grow:20,feather:7,seed:k});
 const w=characterWorkflow({checkpoint:"anime.safetensors",pose:"control_v11p_sd15_openpose_fp16.safetensors",background:"set.png",width:1280,height:720,
  steps:14,cfg:7,denoise:1,poseStrength:1,figures:[fig(1),fig(2)],prefix:"bt"});
 const of=(t:string)=>Object.entries(w).filter(([,n])=>n.class_type===t);
 assert.equal(of("KSampler").length,2);assert.equal(of("ControlNetLoader").length,1);assert.equal(of("ControlNetApplyAdvanced").length,2);
 const saves=of("SaveImage").map(([,n])=>n.inputs.filename_prefix);assert.deepEqual(saves,["bt-panel","bt-characters"]);
 // the second figure is cropped out of the panel that already has the first one drawn in
 const src=(n:{inputs:Record<string,unknown>})=>w[(n.inputs.image as string[])[0]];
 const crops=of("ImageCrop").filter(([,n])=>!String(src(n).inputs.image??"").startsWith("p"));  // not the pose pictures
 assert.equal(src(crops[0][1]).inputs.image,"set.png");
 assert.equal(src(crops[1][1]).class_type,"ImageCompositeMasked");
 // no pose model: still draws, without a ControlNet
 const bare=characterWorkflow({checkpoint:"a",pose:null,background:"s",width:64,height:64,steps:1,cfg:1,denoise:1,poseStrength:1,figures:[fig(1)],prefix:"x"});
 assert.equal(Object.values(bare).some(n=>n.class_type.startsWith("ControlNet")),false);
});

test("line-art prompt asks for clean inks and names only what the panel shows",async()=>{
 const { lineartPrompt } = await import("./comfyPlan");
 const p=lineartPrompt("manhwa",{shot:"medium",heads:[{name:"Kai",visible:true},{name:"Mara",visible:false}]},{Kai:"1boy, black hair",Mara:"1girl, red hair"});
 assert.match(p.positive,/clean lineart/);assert.match(p.positive,/black hair/);assert.doesNotMatch(p.positive,/red hair/);
 assert.match(p.negative,/messy lines/);
});
