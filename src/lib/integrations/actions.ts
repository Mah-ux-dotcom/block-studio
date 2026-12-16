import type { IntegrationId } from "../types";

/**
 * Every operation a driver can really perform. The planner may only choose from
 * this list; anything else is rejected before a job is created.
 * `verified` says how the action has been tested — never claim more than this.
 */
export interface ActionDefinition {
 id: string; studio: IntegrationId; title: string; summary: string; params: string;
 heavy: boolean; destructive: boolean; verified: string;
}

export const ACTIONS: ActionDefinition[] = [
 { id:"mpfb.probe", studio:"blender", title:"Probe MPFB2 installation", heavy:true, destructive:false,
   summary:"Run Blender headlessly, detect MPFB2 and list its operators and installed assets.",
   params:"{}", verified:"Run through the app on Blender 5.3 + MPFB2 (Linux, bpy module)" },
 { id:"character.build", studio:"blender", title:"Build character with MPFB2", heavy:true, destructive:false,
   summary:"Build a saved CharacterSpec: macros, height, targets, rig, assets, skin, pose, renders, exports.",
   params:'{"characterId":"<uuid>","pose":"relaxed|walking|a_pose","rig":"default|game_engine|mixamo","skin":"procedural|mpfb"}',
   verified:"Run end to end through the app on Blender 5.3 + MPFB2 (Linux). Fallback strand hair, eyes and clothes run; real MakeHuman hair/eyes/clothes assets were not available, so their path is tested only with stand-ins" },
 { id:"panels.render", studio:"blender", title:"Render manga/manhwa panels", heavy:true, destructive:false,
   summary:"Open a built character, frame camera shots and render a line-art layer and a tone layer per panel.",
   params:'{"characterId":"<uuid>","panels":[{"shot":"close|medium|wide","yaw":0,"angle":"eye|low|high"}]}',
   verified:"Run end to end through the app on Blender 5.3 (Freestyle + Cycles, Linux)" },
 { id:"scene.render", studio:"blender", title:"Build a location and shoot it", heavy:true, destructive:false,
   summary:"Generate a furnished location (street with shopfronts, park, bedroom, living_room, kitchen, classroom, office, cafe, shop, hallway), stand built characters in it (talking to each other when there are several), and render establishing angles plus wide/medium/close shots.",
   params:'{"preset":"street|park|bedroom|living_room|kitchen|classroom|office|cafe|shop|hallway","timeOfDay":"day|dusk|night","angles":[0],"characters":[{"characterId":"<uuid>","name":"Mara"}],"shots":[{"shot":"wide|medium|close","target":0,"yaw":15,"angle":"eye|low|high"}]}',
   verified:"Run on Blender 5.3 (Cycles, Linux): all ten locations rendered; two built characters staged in the cafe with wide/medium/close shots" },
 { id:"tts.lines", studio:"piper", title:"Synthesise dialogue lines", heavy:false, destructive:false,
   summary:"Speak each dialogue line to its own WAV with a local Piper voice model.",
   params:'{"lines":[{"speaker":"Narrator","text":"..."}],"lengthScale":1.0}',
   verified:"Driver run with a stand-in Piper; arguments match piper-tts 1.9 and piper.exe. Real voice synthesis NOT run (no voice model available)" },
 { id:"audio.assemble", studio:"ffmpeg", title:"Assemble dialogue track + subtitles", heavy:false, destructive:false,
   summary:"Join the synthesised lines with pauses into dialogue.wav and write dialogue.srt timing.",
   params:'{"gapSeconds":0.4}', verified:"Run end to end through the app with FFmpeg 6.1 (Linux)" },
 { id:"video.assemble", studio:"ffmpeg", title:"Assemble video with dialogue and subtitles", heavy:true, destructive:false,
   summary:"Combine a recorded clip (e.g. a Roblox Studio capture) with dialogue.wav and burn or attach subtitles.",
   params:'{"video":"<absolute path to recording>","burnSubtitles":true}', verified:"Run end to end through the app with FFmpeg 6.1 (Linux)" },
 { id:"pages.assemble", studio:"ffmpeg", title:"Assemble pages / vertical strip", heavy:false, destructive:false,
   summary:"Lay rendered panels out as manga pages (grid) or a manhwa vertical strip.",
   params:'{"layout":"manga|manhwa","columns":2,"gutter":24}', verified:"Run end to end through the app with FFmpeg 6.1 (Linux)" },
 { id:"handoff.prepare", studio:"clipStudioPaint", title:"Prepare Clip Studio Paint handoff", heavy:false, destructive:false,
   summary:"Copy layered PNGs into a handoff folder with canvas specs and an import guide; optionally launch the app.",
   params:'{"launch":false}', verified:"File preparation run end to end; launching the app NOT tested (Windows only)" },
 { id:"krita.compose", studio:"krita", title:"Compose layered Krita document", heavy:true, destructive:false,
   summary:"Ask the BlockTales Krita plugin to build a .kra with one layer per rendered pass.",
   params:'{}', verified:"App-side request/reply exchange tested with a stand-in; the Krita plugin itself NOT run (needs Krita)" },
 { id:"roblox.listStudios", studio:"robloxStudio", title:"List open Roblox Studio sessions", heavy:false, destructive:false,
   summary:"Call the Roblox Studio MCP tool list_roblox_studios.", params:"{}",
   verified:"MCP protocol client tested against a local fake server; real Roblox Studio NOT tested" },
 { id:"roblox.stageScene", studio:"robloxStudio", title:"Stage a Roblox scene", heavy:true, destructive:true,
   summary:"Run generated Luau through execute_luau: place named rigs, a camera part and a dialogue folder.",
   params:'{"sceneName":"Scene1","characters":[{"name":"Rook","position":[0,3,0]}],"camera":{"position":[0,6,-14],"lookAt":[0,3,0]},"dialogue":[{"speaker":"Rook","text":"..."}]}',
   verified:"Luau generation unit-tested; execution in Roblox Studio NOT tested" },
 { id:"roblox.runLuau", studio:"robloxStudio", title:"Run Luau in Roblox Studio", heavy:true, destructive:true,
   summary:"Run reviewed Luau code through execute_luau. Always requires approval.", params:'{"code":"print(\\"hi\\")"}',
   verified:"MCP protocol client tested against a local fake server; real Roblox Studio NOT tested" },
];

export const actionById=(id:string|undefined)=>ACTIONS.find(a=>a.id===id);
export const actionsForStudios=(studios:IntegrationId[])=>ACTIONS.filter(a=>studios.includes(a.studio));
