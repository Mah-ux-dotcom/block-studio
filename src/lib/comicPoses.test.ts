import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { POSES, poseFor } from "./comicPoses";
import { drawingStatus } from "./integrations/drawings";

test("the speaker's pose follows the line; listeners and narrated panels stand relaxed",()=>{
 const line={speaker:"Mara",text:"Move, Grey. This hallway is for Reds."};
 assert.equal(poseFor(line,"Mara"),"point");assert.equal(poseFor(line,"Kai"),"relaxed");
 assert.equal(poseFor({speaker:"Mara",text:"Do you even know who I am?"},"Mara"),"hips");
 assert.equal(poseFor({speaker:"Narrator",text:"Move!"},"Mara"),"relaxed");
});
test("every pose name exists in the Blender mannequin",()=>{
 const py=fs.readFileSync("blender/pose_logic.py","utf8");
 for(const p of POSES)assert.match(py,new RegExp("\""+p+"\": \\{"));
});
test("the job waits for missing drawings once, and only goes on without them when some are drawn",()=>{
 assert.deepEqual(drawingStatus([1,2],[1,2],null),{go:true,missing:[]});
 assert.deepEqual(drawingStatus([1,2,3],[1],null),{go:false,missing:[2,3]});
 assert.equal(drawingStatus([1,2,3],[1],[2,3]).go,true);   // approved again, nothing changed: leave them empty
 assert.equal(drawingStatus([1,2,3],[1,2],[2,3]).go,false); // still drawing
 assert.equal(drawingStatus([1,2],[],[1,2]).go,false);      // nothing drawn at all
});
