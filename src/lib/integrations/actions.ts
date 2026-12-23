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
   params:'{"characterId":"<uuid>","pose":"relaxed|walking|a_pose","rig":"default|game_engine|mixamo","skin":"procedural|mpfb","sculpt":"manhwa|manga|none (default: the job mode)"}',
   verified:"Run end to end through the app on Blender 5.3 + MPFB2 (Linux). Fallback strand hair, eyes and clothes run; real MakeHuman hair/eyes/clothes assets were not available, so their path is tested only with stand-ins" },
 { id:"panels.render", studio:"blender", title:"Render manga/manhwa panels", heavy:true, destructive:false,
   summary:"Open a built character, frame camera shots and render a line-art layer and a tone layer per panel.",
   params:'{"characterId":"<uuid>","panels":[{"shot":"close|medium|wide","yaw":0,"angle":"eye|low|high"}]}',
   verified:"Run end to end through the app on Blender 5.3 (Freestyle + Cycles, Linux)" },
 { id:"scene.render", studio:"blender", title:"Build a location and shoot it", heavy:true, destructive:false,
   summary:"Generate a furnished location (neighborhood with houses, street with shopfronts, park, bedroom, living_room, kitchen, classroom, office, cafe, shop, hallway), stand built characters in it (talking to each other when there are several), and render establishing angles plus wide/medium/close shots.",
   params:'{"preset":"neighborhood|street|park|bedroom|living_room|kitchen|classroom|office|cafe|shop|hallway","timeOfDay":"day|dusk|night","angles":[0],"characters":[{"characterId":"<uuid>","name":"Mara"}],"shots":[{"shot":"wide|full|medium|close|extreme|over","target":0,"yaw":15,"angle":"eye|low|high","expression":"smirk","pose":"arms_crossed","head":[0,0,6],"gaze":[0,0],"turn":0,"solo":false}],"artDirection":"action_ink","style":"none (optional: keep the plain 3D look in manga/manhwa mode)"}',
   verified:"Run on Blender 5.3 (Cycles, Linux): all ten locations rendered; two built characters staged with wide/medium/close shots; manga ink and manhwa cel styles run through the app" },
 { id:"animation.render", studio:"blender", title:"Render a Roblox-style animated scene", heavy:true, destructive:false,
   summary:"Animate blocky avatars dressed from saved characters in a generated location, following the story plan: narrated lines are acted out (walk, run, sit, wave, cheer, point, search, cry, startle, hold), spoken lines are talked, faces follow the feeling, and the camera cuts every second or two and travels with whoever is moving. Renders PNG frames; video.assemble cuts them into the finished MP4.",
   params:'{"location":"cafe","timeOfDay":"day|dusk|night","characters":[{"characterId":"<uuid>","name":"Mara"}],"cues":[1,2,3],"lines":[{"speaker":"Mara","text":"..."}],"fps":30,"intro":3,"outro":2,"aspect":"vertical|wide (default vertical 9:16)","look":"golden|plain","maxShot":1.8}',
   verified:"Run end to end through the app on Blender 5.3 (Cycles, Linux): two scenes animated and cut into the finished MP4 with voices (stand-in Piper) and subtitles" },
 { id:"pages.compose", studio:"blender", title:"Compose finished manga pages / manhwa strip", heavy:true, destructive:false,
   summary:"Lay the job's shots out as right-to-left manga pages (stepped B/W screentone, frames) or a colour manhwa strip, with speech balloons whose tails point at the speaker's mouth and lettering. Writes each layer (colour/screentone, lines, frames, balloons, lettering), the finished page PNG, a layered PSD and layout.json.",
   params:'{"layout":"manga|manhwa","fontPath":"<optional .ttf>"}',
   verified:"Run end to end through the app on Blender 5.3 (Cycles, Linux) in manga and manhwa mode, with the comic styles (ink plan, cel shading); PSD read back with psd-tools" },
 { id:"tts.lines", studio:"piper", title:"Synthesise dialogue lines", heavy:false, destructive:false,
   summary:"Speak each dialogue line to its own WAV with a local Piper voice model.",
   params:'{"lines":[{"speaker":"Narrator","text":"..."}],"speakers":{"Mia":{"gender":"female","age":8}},"voices":{"Mia":"<path .onnx>"},"lengthScale":1.0}',
   verified:"Run end to end through the app with real piper-tts 1.9 voices (john, kristin) on Linux; piper.exe on Windows NOT run" },
 { id:"audio.assemble", studio:"ffmpeg", title:"Assemble dialogue track + subtitles", heavy:false, destructive:false,
   summary:"Join the synthesised lines with pauses into dialogue.wav and write dialogue.srt timing.",
   params:'{"gapSeconds":0.4}', verified:"Run end to end through the app with FFmpeg 6.1 (Linux)" },
 { id:"video.assemble", studio:"ffmpeg", title:"Assemble video with dialogue and subtitles", heavy:true, destructive:false,
   summary:"Cut the job's rendered animation clips together with dialogue.wav (each clip's lines delayed by its intro) and burn in subtitles; or, given params.video, combine a recorded clip (e.g. a Roblox Studio capture) with the dialogue.",
   params:'{"video":"<optional absolute path to a recording>","burnSubtitles":true,"captions":"words|lines (default: words for vertical video)","glow":true,"music":"<optional path to a track>","musicVolume":0.22}', verified:"Run end to end through the app with FFmpeg 6.1 (Linux)" },
 { id:"pages.assemble", studio:"ffmpeg", title:"Assemble pages / vertical strip", heavy:false, destructive:false,
   summary:"Lay rendered panels out as manga pages (grid) or a manhwa vertical strip.",
   params:'{"layout":"manga|manhwa","columns":2,"gutter":24}', verified:"Run end to end through the app with FFmpeg 6.1 (Linux)" },
 { id:"handoff.prepare", studio:"clipStudioPaint", title:"Prepare Clip Studio Paint handoff", heavy:false, destructive:false,
   summary:"Copy the composed pages as layered PSDs (open directly in Clip Studio Paint) plus per-panel PNG layers into a new handoff folder with an import guide; optionally launch the app.",
   params:'{"launch":false}', verified:"File preparation run end to end; launching the app NOT tested (Windows only)" },
 { id:"krita.compose", studio:"krita", title:"Compose layered Krita document", heavy:true, destructive:false,
   summary:"Build one .kra per composed page (paint layers + Krita finishing layers + editable vector balloons + editable lettering) and Krita's own PNG render, headless with kritarunner or through the BlockTales Bridge plugin in a running Krita. Without composed pages: one .kra per panel.",
   params:'{}', verified:"Page building and the finishing pass (manhwa: brown line tint, glow, per-panel light, colour grade, warm balance, sharpen; manga: ink levels, sharpen) run headless with kritarunner on Krita 5.2.2 (Linux). Bridge-plugin path NOT run inside an open Krita window; Windows kritarunner NOT tested" },
 { id:"krita.redraw", studio:"krita", title:"Redraw panels with Krita's AI engine", heavy:true, destructive:false,
   summary:"Redraw the characters of every comic panel, one at a time inside their own mask, on the local ComfyUI server of the Krita AI Diffusion plugin: img2img from Blender's render, following Blender's Line Art (line-art ControlNet), prompted with the style, shot, place and each character's looks. Writes the redrawn panels, one layered .kra per panel (Blender render, Blender lines, Redraw), and points pages.compose at the redrawn art.",
   params:'{"layout":"manga|manhwa","characters":[{"name":"Mara","tags":"1girl, long red hair, white t-shirt","face":"aquiline nose"}],"strength":0.72,"artDirection":"action_ink|soft_drama|noir_wash|seinen_ink|fine_pen","headStrength":0.5,"only":[3]}',
   verified:"Run on a real ComfyUI 0.50 (CPU, Linux) with SD 1.5 models, manga and manhwa, draft. NOT run on Windows or through the Krita AI Diffusion plugin's own server" },
 { id:"krita.cover", studio:"krita", title:"Make the video cover / thumbnail in Krita", heavy:true, destructive:false,
   summary:"Take a frame from the first close-up of the animation and finish it in Krita: glow, vignette, colour grade and sharpen layers, and a big outlined title (editable text). Writes cover.png and the layered cover.kra.",
   params:'{"title":"optional; default: the first line","aspect":"vertical|wide"}', verified:"Run headless with kritarunner on Krita 5.2.2 (Linux)" },
 { id:"roblox.listStudios", studio:"robloxStudio", title:"List open Roblox Studio sessions", heavy:false, destructive:false,
   summary:"Call the Roblox Studio MCP tool list_roblox_studios.", params:"{}",
   verified:"MCP protocol client tested against a local fake server; real Roblox Studio NOT tested" },
 { id:"roblox.buildCutscene", studio:"robloxStudio", title:"Build a playable cutscene in Roblox Studio", heavy:true, destructive:true,
   summary:"Generate Luau that builds a set for the location, the cast as blocky avatars with drawn faces, hair and clothes, and scripts that play the same story plan as the Blender animation (acting, faces, word captions, cameras). Scenes play one after another. Saves it to the job and runs it through execute_luau. Press Play and record. For sound, upload dialogue.wav to Roblox and put its id in the scene\u2019s VoiceId attribute.",
   params:'{"sceneName":"Scene1_cafe","location":"cafe","timeOfDay":"day","characters":[{"characterId":"<uuid>","name":"Mara"}],"cues":[1,2,3],"run":true}',
   verified:"All places built and played against a mock of the Roblox API (scripts/roblox-mock) and compiled with luau-compile 0.7; NOT run in Roblox Studio" },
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
