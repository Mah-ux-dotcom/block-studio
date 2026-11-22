/** Shared data model. Everything is plain JSON so projects can be exported/imported. */

export type Vec3 = [number, number, number];

export interface Character {
  id: string;
  name: string;
  role: string;
  description: string;
  personality: string;
  clothing: string;
  hair: string;
  accessories: string;
  body: string;
  voice: string;
  /** Free-form visual references: file paths, URLs, or notes. One per entry. */
  references: string[];
  /** Character-specific dialogue lines. */
  dialogue: string[];
  /** Optional real Roblox user id; used to load that avatar at runtime. 0/null = blank R15 rig. */
  robloxUserId: number | null;
}

export interface EnvironmentProfile {
  id: string;
  name: string;
  kind: string;
  description: string;
  requirements: string;
  atmosphere: string;
  /** Roblox Lighting.ClockTime (0-24). */
  clockTime: number;
  brightness: number;
  /** Hex colour, e.g. #404040. */
  ambient: string;
  fogEnd: number;
  assetRefs: string[];
  /** Name of a model stored in ServerStorage that is cloned in as the set. Empty = flat placeholder floor. */
  modelName: string;
}

export const SHOT_TYPES = [
  "establishing",
  "wide",
  "medium",
  "closeup",
  "extreme_closeup",
  "over_shoulder",
  "tracking",
  "pan",
  "tilt",
  "dolly",
  "static",
] as const;
export type ShotType = (typeof SHOT_TYPES)[number];

export const ACTION_KINDS = [
  "wait",
  "walk",
  "run",
  "sit",
  "stand",
  "jump",
  "turn",
  "open_door",
  "pickup",
  "fight",
  "speak",
] as const;
export type ActionKind = (typeof ACTION_KINDS)[number];

export interface SceneAction {
  id: string;
  /** Character name. Empty for scene-level waits. */
  character: string;
  kind: ActionKind;
  /** World position for walk/run/turn. */
  target: Vec3 | null;
  /** Name of a Workspace instance (e.g. a door) for open_door. */
  targetName: string;
  /** Optional rbxassetid://... animation. Never invented; empty means "use Config default". */
  animationId: string;
  /** Dialogue text for speak actions. */
  line: string;
  /** Seconds. */
  duration: number;
}

export interface Shot {
  id: string;
  type: ShotType;
  /**
   * Character name. If set, position/lookAt/endPosition/endLookAt are offsets in that
   * character's local space (Roblox: -Z is the direction the character faces).
   * If empty they are absolute world positions.
   */
  subject: string;
  position: Vec3;
  lookAt: Vec3;
  endPosition: Vec3 | null;
  endLookAt: Vec3 | null;
  fov: number;
  duration: number;
}

export interface Scene {
  id: string;
  title: string;
  description: string;
  environmentId: string;
  /** Character names that appear in the scene. */
  characters: string[];
  /** Start position per character name. */
  positions: Record<string, Vec3>;
  actions: SceneAction[];
  shots: Shot[];
  sfx: string[];
  lighting: string;
}

export interface StoryDoc {
  title: string;
  premise: string;
  genre: string;
  sceneCount: number;
  narration: string;
  text: string;
}

export interface ProductionSettings {
  aspect: "16:9" | "9:16";
  width: number;
  height: number;
  fps: number;
}

export interface Project {
  id: string;
  name: string;
  createdAt: string;
  updatedAt: string;
  story: StoryDoc;
  characters: Character[];
  environments: EnvironmentProfile[];
  scenes: Scene[];
  production: ProductionSettings;
}

export interface ProjectSummary {
  id: string;
  name: string;
  updatedAt: string;
  characters: number;
  environments: number;
  scenes: number;
}

export interface SystemStatus {
  ffmpeg: { available: boolean; version: string | null; path: string };
  ollama: { available: boolean; url: string; models: string[] };
  dataDir: string;
}

export interface ExportFile {
  name: string;
  size: number;
  modified: string;
}
