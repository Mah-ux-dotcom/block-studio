import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { acting, characterTags, comboOptions, drawFrame, drawPrompt, drawWorkflow, inFrame, pickByName, pickModel, poseMap, sameFamily, seedOf, type Point } from "./comfyPlan";
import { ComfyClient, pngSize } from "./comfyClient";
import { encodePng } from "./characterDrawing";
// @ts-expect-error plain JS test helper
import { startFakeComfy } from "./testdata/fake-comfy-server.mjs";

const hana={gender:"female" as const,age:18,hair:{length:"long" as const,style:"straight",color:"brown"},clothing:["white blouse","blue skirt"],skinTone:"light",facialHair:"none"};

test("character tags read like an anime model expects, with the age said separately",()=>{
 assert.equal(characterTags(hana),"1girl, adult, brown long hair, light skin, (white blouse:1.15), (blue skirt:1.15)");
 assert.equal(characterTags({...hana,gender:"male",age:40,hair:{length:"bald",style:"straight",color:"black"},clothing:[],skinTone:"medium",facialHair:"beard"}),"1boy, male focus, mature adult, bald, beard");
});

test("acting follows the line: the speaker acts it, everyone else listens",()=>{
 const line={speaker:"Mara",text:"Move, Grey. This hallway is for Reds."};
 assert.equal(acting(line,"Mara").pose,"point");
 assert.match(acting(line,"Kai").tags,/closed mouth/);
 assert.equal(acting({speaker:"Mara",text:"Do you even know who I am?"},"Mara").pose,"crossed");
 assert.match(acting({speaker:"Narrator",text:"Stop!"},"Mara").tags,/closed mouth/);
});

test("prompt: style, shot and acting; manga is black and white; clothing stays on",()=>{
 const a=drawPrompt("manhwa",characterTags(hana),"close","smile");
 assert.match(a.positive,/manhwa.*solo.*1girl.*close-up.*smile.*white background/);
 assert.match(a.negative,/nsfw/);assert.match(a.negative,/child/);
 assert.match(drawPrompt("manga","1boy","wide","").positive,/monochrome.*full body/);
 assert.doesNotMatch(drawPrompt("manga","1boy, child","wide","").negative,/, child/);
});

test("model choice: by name, and only add-ons of the checkpoint's family",()=>{
 assert.deepEqual(comboOptions([["a","b"]]),["a","b"]);
 assert.deepEqual(comboOptions(["COMBO",{options:["c"]}]),["c"]);
 assert.equal(pickModel(["real.safetensors","animeX.safetensors"],undefined,["anime"]),"animeX.safetensors");
 assert.equal(pickModel(["real.safetensors","animeX.safetensors"],"real",["anime"]),"real.safetensors");
 assert.equal(pickModel([],undefined,["anime"]),null);
 assert.equal(pickByName(["lineart.pth"],undefined,["openpose"]),null);
 const nets=["control_v11p_sd15_openpose.pth","xinsir_union_sdxl.safetensors"];
 assert.deepEqual(sameFamily(nets,"anime_sd15.safetensors"),[nets[0]]);
 assert.deepEqual(sameFamily(nets,"illustriousXL.safetensors"),[nets[1]]);
});

// a standing figure: nose, neck, shoulders/arms, hips/legs, eyes, ears
const FIGURE:Point[]=[[.5,.2],[.5,.3],[.42,.31],[.4,.42],[.4,.52],[.58,.31],[.6,.42],[.6,.52],[.46,.55],[.46,.72],[.46,.9],[.54,.55],[.54,.72],[.54,.9],[.48,.19],[.52,.19],[.46,.2],[.54,.2]];

test("the drawing covers the whole figure at exactly the working size's aspect",()=>{
 const f=drawFrame(FIGURE,1000,1000,512*768);
 assert.ok(Math.abs(f.rect.w/f.rect.h-f.w/f.h)<1e-6);
 assert.equal(f.w%64+f.h%64,0);
 assert.ok(f.rect.y<150&&f.rect.y+f.rect.h>900&&f.rect.x<400&&f.rect.x+f.rect.w>600);
 // a close-up is cut at the panel's bottom edge, never below it
 const close=FIGURE.map(p=>p&&[p[0],(p[1]-.1)*4] as [number,number]);
 const c=drawFrame(close,1000,1000,512*768);
 assert.ok(c.rect.y+c.rect.h<=1000.001);
});

test("characters whose face is outside the frame are not drawn",()=>{
 const at=(dx:number)=>({name:"K",pose:"relaxed",depth:2,points:FIGURE.map(p=>p&&[p[0]+dx,p[1]] as [number,number])});
 assert.equal(inFrame(at(0)),true);assert.equal(inFrame(at(1)),false);assert.equal(inFrame(at(-.6)),false);
});

test("the pose picture marks the points where the figure stands, as a valid PNG",()=>{
 const f=drawFrame(FIGURE,1000,1000,512*512);
 const px=poseMap(FIGURE,1000,1000,f.rect,f.w,f.h);
 const x=Math.round((500-f.rect.x)/f.rect.w*f.w),y=Math.round((200-f.rect.y)/f.rect.h*f.h);
 assert.deepEqual([...px.subarray((y*f.w+x)*3,(y*f.w+x)*3+3)],[255,0,0]); // nose
 const png=encodePng(px,f.w,f.h);
 assert.equal(png.readUInt32BE(16),f.w);assert.equal(png.toString("latin1",12,16),"IHDR");
});

test("workflow: pose and reference sheet steer the drawing; each part is optional",()=>{
 const base={checkpoint:"m",positive:"p",negative:"n",width:512,height:640,seed:seedOf("Mara#1"),steps:8,cfg:5,sampler:"ddim",scheduler:"sgm_uniform",prefix:"bt"};
 const w=drawWorkflow({...base,fewStepLora:"fast",pose:{controlnet:"op",image:"pose.png"},reference:{adapter:"ip",vision:"cv",image:"ref.png",weight:.6},upscaler:"up"});
 assert.deepEqual(w["14"].inputs.model,["10",0]);assert.deepEqual(w["10"].inputs.model,["6",0]);
 assert.deepEqual(w["14"].inputs.positive,["13",0]);assert.equal(w["18"].inputs.width,1024);assert.deepEqual(w["19"].inputs.images,["18",0]);
 const plain=drawWorkflow(base);
 assert.deepEqual(plain["14"].inputs.model,["1",0]);assert.deepEqual(plain["14"].inputs.positive,["3",0]);assert.deepEqual(plain["19"].inputs.images,["15",0]);
 assert.equal(seedOf("Mara#1"),seedOf("Mara#1"));assert.notEqual(seedOf("Mara#1"),seedOf("Mara#2"));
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
