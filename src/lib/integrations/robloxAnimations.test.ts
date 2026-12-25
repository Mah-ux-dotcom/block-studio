import test from "node:test";
import assert from "node:assert/strict";
import { animationImportLuau, animationModelXml, attributesBase64, clipHash, validateClips, R15_PARENTS, type AnimationClip } from "./robloxAnimations";
import { luauArguments } from "./mcpClient";

const clip:AnimationClip={name:"Slash & <Dash>",loop:true,priority:"Action",length:0.5,keys:[
 {t:0,poses:{Head:[0,0,0,0,0,0,1]}},
 {t:0.5,markers:["Hit"],poses:{Head:[0,0.5,0,0,Math.SQRT1_2,0,Math.SQRT1_2]}}]};

test("model file: one KeyframeSequence per clip with nested poses, rotation matrices and markers",()=>{
 const x=animationModelXml([clip]);
 assert.ok(x.includes("Slash &amp; &lt;Dash&gt;"));
 assert.equal(x.match(/class="Keyframe"/g)?.length,2);
 assert.equal(x.match(/class="Pose"/g)?.length,2*(Object.keys(R15_PARENTS).length+1));
 assert.ok(x.includes('class="KeyframeMarker"'));
 // 90 degrees about Y: right -> back
 assert.ok(x.includes("<X>0</X><Y>0.5</Y><Z>0</Z><R00>0</R00><R01>0</R01><R02>1</R02><R10>0</R10><R11>1</R11><R12>0</R12><R20>-1</R20>"));
 assert.equal(x.match(/<Item /g)?.length,x.match(/<\/Item>/g)?.length);
});

test("Studio import: setup chunk, then one per clip; players only change when asked",()=>{
 const [setup,first]=animationImportLuau([clip]);
 assert.ok(!setup.includes("StarterCharacterScripts\"), "));
 assert.ok(animationImportLuau([clip],{useForPlayers:true})[0].includes("BlockTalesMovement"));
 assert.ok(first.includes("Enum.AnimationPriority.Action"));
 assert.ok(first.includes("{0, {}, {}},"),"rest poses are left out");
 assert.ok(first.includes("[[Hit]]"));
});

test("the motion hash follows the motion, not the name",()=>{
 assert.equal(clipHash({...clip,name:"Other"}),clipHash(clip));
 assert.notEqual(clipHash({...clip,loop:false}),clipHash(clip));
 assert.equal(Buffer.from(attributesBase64({A:"b"}),"base64").toString("hex"),"01000000"+"01000000"+"41"+"02"+"01000000"+"62");
});

test("bad clips are refused",()=>{
 assert.throws(()=>validateClips({clips:[]}),/no animation clips/);
 assert.throws(()=>validateClips({clips:[{...clip,name:"UseForPlayers"}]}),/Rename/);
 assert.throws(()=>validateClips({clips:[{...clip,keys:[{t:0,poses:{Tail:[0,0,0,0,0,0,1]}}]}]}),/bad pose for Tail/);
});

test("execute_luau gets the edit data model only when its schema asks for one",()=>{
 const code={code:{type:"string"}};
 assert.deepEqual(luauArguments({name:"execute_luau",inputSchema:{properties:code}},"x"),{code:"x"});
 assert.deepEqual(luauArguments({name:"execute_luau",inputSchema:{properties:{...code,datamodel_type:{type:"string",enum:["Client","Edit"]}}}},"x"),{code:"x",datamodel_type:"Edit"});
});
