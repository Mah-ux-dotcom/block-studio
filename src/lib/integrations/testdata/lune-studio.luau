--[[ Stand-in for Roblox Studio's MCP server, for tests on machines without Studio. NOT Roblox.
Runs execute_luau code for real in Lune (https://lune-org.github.io/docs), whose Instance, CFrame, Enum
and property names come from Roblox's own API dump, so wrong classes, properties or value types fail
here too. It does not simulate physics, rendering, networking or animation playback, and the few engine
methods below are simplified.

  lune run lune-studio.luau <place.rbxl>     (an existing place is opened; saved after every call)
As the Roblox Studio launcher in BlockTales: "<path to lune>" run "<this file>" "<place.rbxl>" ]]
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local process = require("@lune/process")
local roblox = require("@lune/roblox")
local serde = require("@lune/serde")
local stdio = require("@lune/stdio")
local task = require("@lune/task")

local Instance, CFrame, Vector3 = roblox.Instance, roblox.CFrame, roblox.Vector3
local out = process.args[1] or "studio.rbxl"
-- like an open place, an existing file is carried on with
local game = if fs.isFile(out) then roblox.deserializePlace(fs.readFile(out)) else Instance.new("DataModel")
local workspace = game:GetService("Workspace")
for _, name in { "StarterPlayerScripts", "StarterCharacterScripts" } do
	if not game:GetService("StarterPlayer"):FindFirstChild(name) then
		Instance.new(name).Parent = game:GetService("StarterPlayer")
	end
end

-- R15 block rig: joint positions (Roblox axes, studs) and part sizes
local RIG = {
	{ "LowerTorso", "HumanoidRootPart", { 0, 2, 0 }, { 0, 0.2, 0 }, { 2, 0.4, 1 }, "TorsoColor" },
	{ "UpperTorso", "LowerTorso", { 0, 2.4, 0 }, { 0, 0.8, 0 }, { 2, 1.6, 1 }, "TorsoColor" },
	{ "Head", "UpperTorso", { 0, 4, 0 }, { 0, 0.6, 0 }, { 1.2, 1.2, 1.2 }, "HeadColor" },
}
for side, x in { Left = -1, Right = 1 } do
	local arm, leg = side .. "ArmColor", side .. "LegColor"
	table.insert(RIG, { side .. "UpperArm", "UpperTorso", { 1.5 * x, 3.9, 0 }, { 0, -0.5, 0 }, { 1, 1, 1 }, arm })
	table.insert(RIG, { side .. "LowerArm", side .. "UpperArm", { 1.5 * x, 2.9, 0 }, { 0, -0.375, 0 }, { 1, 0.75, 1 }, arm })
	table.insert(RIG, { side .. "Hand", side .. "LowerArm", { 1.5 * x, 2.15, 0 }, { 0, -0.15, 0 }, { 1, 0.3, 1 }, arm })
	table.insert(RIG, { side .. "UpperLeg", "LowerTorso", { 0.5 * x, 2, 0 }, { 0, -0.5, 0 }, { 1, 1, 1 }, leg })
	table.insert(RIG, { side .. "LowerLeg", side .. "UpperLeg", { 0.5 * x, 1, 0 }, { 0, -0.375, 0 }, { 1, 0.75, 1 }, leg })
	table.insert(RIG, { side .. "Foot", side .. "LowerLeg", { 0.5 * x, 0.25, 0 }, { 0, -0.125, 0 }, { 1, 0.25, 1 }, leg })
end

roblox.implementMethod("Players", "CreateHumanoidModelFromDescription", function(_, description, rigType)
	assert(description:IsA("HumanoidDescription"), "HumanoidDescription expected")
	assert(rigType == roblox.Enum.HumanoidRigType.R15, "only R15 is simulated")
	local model = Instance.new("Model")
	local root = Instance.new("Part")
	root.Name, root.Size, root.Transparency, root.CFrame = "HumanoidRootPart", Vector3.new(2, 2, 1), 1, CFrame.new(0, 3, 0)
	root.Parent = model
	model.PrimaryPart = root
	Instance.new("Humanoid").Parent = model
	local parts = { HumanoidRootPart = root }
	for _, r in RIG do
		local part, joint = Instance.new("Part"), Vector3.new(table.unpack(r[3]))
		part.Name, part.Size, part.Color = r[1], Vector3.new(table.unpack(r[5])), description[r[6]]
		part.CFrame = CFrame.new(joint + Vector3.new(table.unpack(r[4])))
		part.Parent = model
		local motor = Instance.new("Motor6D")
		motor.Name, motor.Part0, motor.Part1 = r[1], parts[r[2]], part
		motor.C0 = parts[r[2]].CFrame:Inverse() * CFrame.new(joint)
		motor.C1 = part.CFrame:Inverse() * CFrame.new(joint)
		motor.Parent = part
		parts[r[1]] = part
	end
	return model
end)
roblox.implementMethod("Instance", "WaitForChild", function(self, name)
	return self:FindFirstChild(name) or error(name .. " is not a child of " .. self:GetFullName())
end)
roblox.implementMethod("Model", "GetPivot", function(self)
	return self.PrimaryPart and self.PrimaryPart.CFrame or CFrame.new()
end)
roblox.implementMethod("Model", "PivotTo", function(self, target)
	local move = target * self:GetPivot():Inverse()
	for _, d in self:GetDescendants() do
		if d:IsA("BasePart") then
			d.CFrame = move * d.CFrame
		end
	end
end)

local function run(code)
	local logs, env = {}, {
		game = game, workspace = workspace, task = task,
		print = function(...) table.insert(logs, table.concat({ ... }, " ")) end,
		warn = function(...) table.insert(logs, "WARN " .. table.concat({ ... }, " ")) end,
	}
	for name, value in roblox :: any do
		if env[name] == nil and string.match(name, "^%u") then
			env[name] = value -- Instance, CFrame, Enum, Vector3, ...
		end
	end
	local chunk = luau.load(luau.compile(code), { debugName = "execute_luau", environment = env })
	local ok, result = pcall(chunk)
	fs.writeFile(out, roblox.serializePlace(game))
	if result ~= nil then table.insert(logs, tostring(result)) end
	return ok, table.concat(logs, "\n")
end

local TOOLS = {
	{ name = "list_roblox_studios", inputSchema = { type = "object" } },
	{ name = "execute_luau", inputSchema = { type = "object", required = { "code", "datamodel_type" }, properties = {
		code = { type = "string" }, datamodel_type = { type = "string", enum = { "Edit", "Client", "Server" } } } } },
}
local function text(s, isError)
	return { content = { { type = "text", text = s } }, isError = isError or false }
end
local function answer(method, params)
	if method == "initialize" then
		return { protocolVersion = "2024-11-05", capabilities = { tools = { listChanged = false } }, serverInfo = { name = "lune-studio (stand-in, not Roblox)", version = "1" } }
	elseif method == "tools/list" then
		return { tools = TOOLS }
	elseif method == "tools/call" and params.name == "list_roblox_studios" then
		return text("stand-in: " .. out)
	elseif method == "tools/call" and params.name == "execute_luau" then
		if params.arguments.datamodel_type ~= "Edit" then
			return text("datamodel_type is required", true)
		end
		local ok, result = run(params.arguments.code)
		return text(result, not ok)
	end
	return nil
end

while true do
	local line = stdio.readLine()
	if line == "" then break end
	local message = serde.decode("json", line)
	if message.id ~= nil then
		local result = answer(message.method, message.params)
		stdio.write(serde.encode("json", { jsonrpc = "2.0", id = message.id, result = result,
			error = if result then nil else { code = -32601, message = "unknown method" } }) .. "\n")
	end
end
