# Blender animations in your Roblox game

## Get the animations
Roblox page → **Game animations** → *Queue animation export* → approve it in the job queue.

- **Empty file box:** a starter pack of nine clips: Idle, Walk, Run, Jump, Fall, Wave, Talk, Cheer, Punch.
  The job also saves `game-animations/starter-pack.blend`. Open it, change the actions, save it under
  your own name, and export that file next time.
- **Your own `.blend`:** any armature whose bones have Roblox's R15 part names (`UpperTorso`,
  `LeftUpperArm`, ...). Every action that moves those bones becomes one clip with the action's name.

In Blender's Action settings:

| Setting | Effect in Roblox |
|---|---|
| Action name | Clip name |
| Manual Frame Range + Cyclic | The clip loops |
| Pose markers (Pose Markers on, then add a marker) | Events you can listen for, such as `Hit` |
| Custom property `priority` = `Idle`, `Movement` or `Action` | Priority (otherwise guessed from the name) |

Animate the body with the `LowerTorso` bone. Moving the whole armature object is not exported, because
in a game the Humanoid moves the character.

## Put them in Studio
- **By hand:** right-click ReplicatedStorage → Insert from File → `final/roblox/BlockTalesAnimations.rbxmx`.
- **Automatically:** with Studio open and its MCP server on, tick *Import into the open Roblox Studio place*.

Either way you get `ReplicatedStorage.BlockTalesAnimations`.

## Use them
```lua
local Anim = require(game.ReplicatedStorage.BlockTalesAnimations.BlockTalesAnimator)
Anim.play(character, "Wave")

local punch = Anim.play(character, "Punch")
if punch then
	punch:GetMarkerReachedSignal("Hit"):Connect(function() print("damage now") end)
end
```
Play them from a LocalScript for the player's own character, and from a server Script for NPCs.

To make players walk, run, jump and stand with these clips, copy `UseForPlayers` into
StarterPlayer → StarterCharacterScripts (or tick the box when importing).

## Before you publish
Studio plays the clips as they are. A **published game only plays uploaded animations**, so once per clip:
right-click it → *Save to Roblox*, copy the asset id, and add it to the clip as an attribute named `AssetId`.
The animation must belong to the same user or group that owns the game.

If you import a clip again after changing it, its old id moves to `PreviousAssetId` so the game doesn't
quietly keep playing the old motion: upload it again.
