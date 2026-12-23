-- A small stand-in for the parts of the Roblox API the generated cutscenes use, for the plain `luau`
-- command line. Unknown classes, properties and enums are errors, so typos fail here and not in Studio.
-- It is NOT Roblox: rendering, streaming, sound and permissions are not simulated.
local V3, CF = {}, {}
local function v3(x, y, z) return setmetatable({X = x or 0, Y = y or 0, Z = z or 0, kind = "Vector3"}, V3) end
V3.__index = function(v, k)
  if k == "Magnitude" then return math.sqrt(v.X * v.X + v.Y * v.Y + v.Z * v.Z) end
  if k == "Unit" then local m = v.Magnitude return v3(v.X / m, v.Y / m, v.Z / m) end
  if k == "Lerp" then return function(a, b, t) return a + (b - a) * t end end
  error("Vector3." .. tostring(k))
end
V3.__add = function(a, b) return v3(a.X + b.X, a.Y + b.Y, a.Z + b.Z) end
V3.__sub = function(a, b) return v3(a.X - b.X, a.Y - b.Y, a.Z - b.Z) end
V3.__mul = function(a, b) if type(a) == "number" then a, b = b, a end return type(b) == "number" and v3(a.X * b, a.Y * b, a.Z * b) or v3(a.X * b.X, a.Y * b.Y, a.Z * b.Z) end
V3.__div = function(a, b) return v3(a.X / b, a.Y / b, a.Z / b) end
local Vector3 = {new = v3, zero = v3()}
local function cross(a, b) return v3(a.Y * b.Z - a.Z * b.Y, a.Z * b.X - a.X * b.Z, a.X * b.Y - a.Y * b.X) end
-- r = rows of the rotation
local function cf(p, r) return setmetatable({p = p, r = r or {1, 0, 0, 0, 1, 0, 0, 0, 1}, kind = "CFrame"}, CF) end
local function turn(r, v) return v3(r[1] * v.X + r[2] * v.Y + r[3] * v.Z, r[4] * v.X + r[5] * v.Y + r[6] * v.Z, r[7] * v.X + r[8] * v.Y + r[9] * v.Z) end
CF.__index = function(c, k) if k == "Position" then return c.p end error("CFrame." .. tostring(k)) end
CF.__mul = function(a, b)
  if b.kind == "Vector3" then return a.p + turn(a.r, b) end
  local m, x, y = {}, a.r, b.r
  for i = 0, 2 do for j = 1, 3 do m[i * 3 + j] = x[i * 3 + 1] * y[j] + x[i * 3 + 2] * y[3 + j] + x[i * 3 + 3] * y[6 + j] end end
  return cf(a.p + turn(a.r, b.p), m)
end
local CFrame = {
  new = function(x, y, z) return cf(type(x) == "table" and x or v3(x, y, z)) end,
  Angles = function(x, y, z)
    local cx, sx, cy, sy, cz, sz = math.cos(x), math.sin(x), math.cos(y), math.sin(y), math.cos(z), math.sin(z)
    return cf(v3(), {1, 0, 0, 0, cx, -sx, 0, sx, cx}) * cf(v3(), {cy, 0, sy, 0, 1, 0, -sy, 0, cy}) * cf(v3(), {cz, -sz, 0, sz, cz, 0, 0, 0, 1})
  end,
  lookAt = function(at, to)
    local back = (at - to).Unit
    local right = cross(v3(0, 1, 0), back).Unit
    local up = cross(back, right)
    return cf(at, {right.X, up.X, back.X, right.Y, up.Y, back.Y, right.Z, up.Z, back.Z})
  end,
}
local Color3 = {new = function(r, g, b) assert(r and g and b); return {R = r, G = g, B = b, kind = "Color3"} end}
Color3.fromHex = function(h) return Color3.new(tonumber(h:sub(1, 2), 16) / 255, tonumber(h:sub(3, 4), 16) / 255, tonumber(h:sub(5, 6), 16) / 255) end
Color3.fromHSV = function(h, s, v)
  local function f(n) local k = (n + h * 6) % 6 return v - v * s * math.max(0, math.min(k, 4 - k, 1)) end
  return Color3.new(f(5), f(3), f(1))
end
local Vector2 = {new = function(x, y) return {X = x, Y = y, kind = "Vector2"} end}
local UDim = {new = function(s, o) return {Scale = s, Offset = o, kind = "UDim"} end}
local UDim2 = {fromOffset = function(x, y) return {xs = 0, xo = x, ys = 0, yo = y, kind = "UDim2"} end, fromScale = function(x, y) return {xs = x, xo = 0, ys = y, yo = 0, kind = "UDim2"} end}

local ENUMS = {Material = "SmoothPlastic Neon Concrete Asphalt Wood WoodPlanks Marble Fabric Brick Grass Glass Metal Sand Plastic", SurfaceType = "Smooth", PartType = "Ball Block Cylinder Wedge", MeshType = "Sphere Head",
  NormalId = "Front", SurfaceGuiSizingMode = "FixedSize PixelsPerStud", ZIndexBehavior = "Sibling Global", Font = "GothamBlack GothamBold", CameraType = "Scriptable Custom", BulkMoveMode = "FireCFrameChanged FireAllEvents", ModelStreamingMode = "Persistent Default Atomic"}
local Enum = setmetatable({}, {__index = function(_, name)
  local list = ENUMS[name]; assert(list, "no Enum." .. tostring(name))
  return setmetatable({}, {__index = function(_, item)
    assert((" " .. list .. " "):find(" " .. tostring(item) .. " ", 1, true), "no Enum." .. name .. "." .. tostring(item)); return name .. "." .. item end})
end})

local signals = {}
local function signal()
  local list = {}
  return {fire = function(...) for _, f in ipairs(table.clone(list)) do f(...) end end,
    Connect = function(_, f) table.insert(list, f); return {Disconnect = function() local i = table.find(list, f); if i then table.remove(list, i) end end} end,
    Wait = function() error("the mock cannot wait: a signal the script waits for never fires") end}
end
local GUI = "Size:UDim2 Position:UDim2 AnchorPoint:Vector2 Rotation:number BackgroundColor3:Color3 BackgroundTransparency:number BorderSizePixel:number ZIndex:number Visible:boolean ClipsDescendants:boolean "
local LIGHT = "Brightness:number Range:number Color:Color3 "
local PART = "Anchored:boolean Size:Vector3 Position:Vector3 CFrame:CFrame Color:Color3 Material:string TopSurface:string BottomSurface:string CanCollide:boolean CanQuery:boolean CanTouch:boolean Transparency:number Reflectance:number "
local CLASSES = {Part = PART .. "Shape:string", WedgePart = PART, Model = "ModelStreamingMode:string", Folder = "", Frame = GUI, UIStroke = "Thickness:number Color:Color3", UICorner = "CornerRadius:UDim",
  TextLabel = GUI .. "Text:string TextColor3:Color3 TextScaled:boolean Font:string", SurfaceGui = "Face:string SizingMode:string CanvasSize:Vector2 LightInfluence:number ZIndexBehavior:string", SpecialMesh = "MeshType:string",
  ScreenGui = "IgnoreGuiInset:boolean ResetOnSpawn:boolean Enabled:boolean", PointLight = LIGHT, SpotLight = LIGHT, SurfaceLight = LIGHT, ColorCorrectionEffect = "Saturation:number Contrast:number TintColor:Color3 Brightness:number",
  Script = "Source:string", LocalScript = "Source:string", Sound = "SoundId:string Looped:boolean Volume:number TimePosition:number",
  Workspace = "CurrentCamera:Instance", Camera = "CameraType:string FieldOfView:number CFrame:CFrame", Players = "CharacterAutoLoads:boolean LocalPlayer:Instance", Player = "Character:Instance", PlayerGui = "", StarterPlayer = "", StarterPlayerScripts = "", ServerScriptService = "",
  Lighting = "ClockTime:number Brightness:number GlobalShadows:boolean OutdoorAmbient:Color3 Ambient:Color3", RunService = ""}
local SCHEMA = {}
for class, text in pairs(CLASSES) do SCHEMA[class] = {Name = "string"}; for k, t in text:gmatch("(%w+):(%w+)") do SCHEMA[class][k] = t end end
local DEFAULTS = {Visible = true, Transparency = 0, BackgroundTransparency = 0, Rotation = 0, ZIndex = 1}
local methods, made = {}, 0
local function kindOf(v) return type(v) == "table" and (rawget(v, "kind") or (rawget(v, "class") and "Instance")) or type(v) end
local Inst = {}
Inst.__index = function(o, k)
  if k == "Parent" then return o.parent or nil elseif k == "ClassName" then return o.class end
  if methods[k] then return methods[k] end
  if SCHEMA[o.class][k] then local v = o.props[k]; if v == nil then return DEFAULTS[k] end return v end
  if o.events[k] then return o.events[k] end
  for _, c in ipairs(o.children) do if c.Name == k then return c end end
  error(o.class .. " has no member " .. tostring(k), 2)
end
Inst.__newindex = function(o, k, v)
  if k == "Parent" then
    assert(not rawget(o, "dead"), "parent of a destroyed instance is locked")
    if o.parent then local i = table.find(o.parent.children, o); if i then table.remove(o.parent.children, i) end end
    rawset(o, "parent", v or false); if v then table.insert(v.children, o) end
    return
  end
  local want = SCHEMA[o.class][k]
  if not want then error(o.class .. " has no property " .. tostring(k), 2) end
  if v ~= nil and kindOf(v) ~= want then error(o.class .. "." .. k .. " wants " .. want .. ", got " .. kindOf(v), 2) end
  if k == "Position" and want == "Vector3" then o.props.CFrame = cf(v) end
  o.props[k] = v
end
local function make(class)
  assert(SCHEMA[class], "no class " .. tostring(class)); made += 1
  return setmetatable({class = class, props = {Name = class, CFrame = SCHEMA[class].CFrame and cf(v3()) or nil}, children = {}, attrs = {}, events = {}, id = made, parent = false}, Inst)
end
function methods.FindFirstChild(o, name) for _, c in ipairs(o.children) do if c.Name == name then return c end end return nil end
function methods.WaitForChild(o, name) return methods.FindFirstChild(o, name) or error("WaitForChild would hang: " .. o.Name .. "." .. name, 2) end
function methods.GetChildren(o) return table.clone(o.children) end
function methods.Destroy(o) o.Parent = nil; rawset(o, "dead", true) end
function methods.SetAttribute(o, k, v) assert(v == nil or table.find({"string", "number", "boolean", "Vector3", "CFrame", "Color3"}, kindOf(v)), "attribute type " .. kindOf(v)); o.attrs[k] = v end
function methods.GetAttribute(o, k) return o.attrs[k] end
function methods.GetAttributeChangedSignal() return signal() end
function methods.IsA(o, c) return o.class == c end
function methods.Play(o) assert(o.class == "Sound"); print("SOUND " .. o.SoundId .. " at " .. tostring(o.props.TimePosition)) end
function methods.Stop(o) assert(o.class == "Sound") end
local clock = 0
function methods.GetServerTimeNow() return 1000 + clock end
function methods.BulkMoveTo(_, parts, frames, mode)
  assert(#parts == #frames and mode, "BulkMoveTo needs one CFrame per part")
  for i, p in ipairs(parts) do p.CFrame = frames[i] end
end
function methods.GetPlayers(o) return o.children end

local workspace, Players, player = make("Workspace"), make("Players"), make("Player")
workspace.CurrentCamera = make("Camera"); player.Name = "Player1"; make("PlayerGui").Parent = player; player.Parent = Players
player.events.CharacterAdded = signal(); Players.events.PlayerAdded = signal()
local services = {Players = Players, Lighting = make("Lighting"), StarterPlayer = make("StarterPlayer"), ServerScriptService = make("ServerScriptService"), RunService = make("RunService")}
make("StarterPlayerScripts").Parent = services.StarterPlayer
services.RunService.events.RenderStepped = signal()
local game = {GetService = function(_, name) return services[name] or error("no service " .. tostring(name)) end}
local task = {wait = function() error("the script would wait here") end, defer = function(f) f() end, spawn = function(f) f() end, delay = function() end}
local env = {game = game, workspace = workspace, Instance = {new = function(c) return make(c) end}, Vector3 = Vector3, Vector2 = Vector2, CFrame = CFrame, Color3 = Color3, UDim = UDim, UDim2 = UDim2, Enum = Enum, task = task}
local function run(source, name)
  local f, err = loadstring(source, name); if not f then error(name .. ": " .. tostring(err)) end
  setfenv(f, setmetatable(table.clone(env), {__index = getfenv()})); return f()
end

-- build in edit mode, press Play, then watch
for i, chunk in ipairs(CHUNKS) do print("BUILD " .. tostring(run(chunk, "setup" .. i))) end
for _, s in ipairs(services.ServerScriptService:GetChildren()) do run(s.Source, s.Name) end
services.Players.LocalPlayer = player
for _, s in ipairs(services.StarterPlayer.StarterPlayerScripts:GetChildren()) do run(s.Source, s.Name) end

local function n(v) return string.format("%.4g", v) end
local function col(c) return n(c.R) .. "," .. n(c.G) .. "," .. n(c.B) end
local function flat(c) local r = c.r return table.concat({n(c.p.X), n(c.p.Y), n(c.p.Z), n(r[1]), n(r[2]), n(r[3]), n(r[4]), n(r[5]), n(r[6]), n(r[7]), n(r[8]), n(r[9])}, ",") end
local function dump(o, near)
  if o.class == "Part" or o.class == "WedgePart" then
    if o.Transparency >= 1 or (o.CFrame.p - near).Magnitude > 260 then return end
    local mesh = o:FindFirstChild("Mesh") or o:FindFirstChild("SpecialMesh")
    local shape = o.class == "WedgePart" and "wedge" or (mesh or o.props.Shape == "PartType.Ball") and "ball" or "box"
    print(table.concat({"P", shape, flat(o.CFrame), n(o.Size.X) .. "," .. n(o.Size.Y) .. "," .. n(o.Size.Z), col(o.Color), tostring(o.props.Material == "Material.Neon")}, "|"))
    for _, g in ipairs(o.children) do if g.class == "SurfaceGui" then
      local function marks(node, x, y)
        for _, m in ipairs(node.children) do if m.class == "Frame" or m.class == "TextLabel" then
          if m.Name == "Mark" then print(table.concat({"M", n(x + m.Position.xo), n(y + m.Position.yo), n(m.Size.xo), n(m.Size.yo), n(m.Rotation), col(m.BackgroundColor3), m.class == "TextLabel" and m.Text or "", tostring(m:FindFirstChild("UICorner") ~= nil), node.Name == "Cut" and (m.Position.yo == 0 and "bottom" or "top") or "", n(g.CanvasSize.X), n(g.CanvasSize.Y)}, "|"))
          elseif m.Visible then local p = m.props.Position; marks(m, x + (p and p.xo or 0), y + (p and p.yo or 0)) end
        end end
      end
      marks(g, 0, 0)
    end end
  end
  for _, c in ipairs(o.children) do dump(c, near) end
end
local captions = 0
for _, t in ipairs(TIMES) do
  clock = t + 4 -- the start script waits four seconds
  services.RunService.events.RenderStepped.fire()
  local cam = workspace.CurrentCamera
  local text = ""
  for _, g in ipairs(player.PlayerGui.children) do local l = g:FindFirstChild("TextLabel"); if l and l.Text ~= "" and g.Enabled then text = l.Text end end
  if text ~= "" then captions += 1 end
  if DUMP then print(table.concat({"FRAME", n(t), flat(cam.CFrame), n(cam.FieldOfView), text}, "|")); dump(workspace, cam.CFrame.p) end
end
print("PLAYED " .. #TIMES .. " moments, " .. captions .. " with a caption, " .. made .. " instances")
