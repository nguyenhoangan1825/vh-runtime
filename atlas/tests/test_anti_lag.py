"""Exercise the shipped Anti-Lag code against a small Roblox instance model."""

import argparse
from pathlib import Path
import subprocess
import tempfile


ENGINE = r"""
local function signal()
    local listeners = {}
    local event = {}
    function event:Connect(callback)
        local connection = {}
        listeners[connection] = callback
        function connection:Disconnect()
            listeners[self] = nil
        end
        return connection
    end
    function event:Fire(...)
        for connection, callback in pairs(table.clone(listeners)) do
            if listeners[connection] then callback(...) end
        end
    end
    return event
end

local objects = setmetatable({}, { __mode = "k" })
local methods = {}
function methods:IsA(class)
    return self.ClassName == class or (class == "BasePart" and self.ClassName == "Part")
end
function methods:GetChildren()
    return table.clone(objects[self].children)
end
function methods:GetDescendants()
    local result = {}
    local function appendChildren(parent)
        for _, child in ipairs(parent:GetChildren()) do
            table.insert(result, child)
            appendChildren(child)
        end
    end
    appendChildren(self)
    return result
end
function methods:IsDescendantOf(wantedAncestor)
    local ancestor = self.Parent
    while ancestor do
        if ancestor == wantedAncestor then return true end
        ancestor = ancestor.Parent
    end
    return false
end
function methods:FindFirstChild(name)
    for _, child in ipairs(self:GetChildren()) do
        if child.Name == name then return child end
    end
end
function methods:FindFirstChildOfClass(class)
    for _, child in ipairs(self:GetChildren()) do
        if child.ClassName == class then return child end
    end
end
function methods:GetPropertyChangedSignal(property)
    local signals = objects[self].signals
    if not signals[property] then signals[property] = signal() end
    return signals[property]
end
function methods:Destroy()
    self.Parent = nil
end

local function notifyAncestors(parent, eventName, object, descendants)
    while parent do
        parent[eventName]:Fire(object)
        for _, descendant in ipairs(descendants) do parent[eventName]:Fire(descendant) end
        parent = parent.Parent
    end
end

local function instance(class, name, parent)
    local data = {
        ClassName = class, Name = name, LocalTransparencyModifier = 0,
        Transparency = 0.25, CastShadow = true, Enabled = true, CanTouch = true,
        Position = 14, Texture = "Token icon", children = {}, signals = {},
        ChildAdded = signal(), ChildRemoved = signal(),
        DescendantAdded = signal(), DescendantRemoving = signal(),
    }
    local object = setmetatable({}, {
        __index = function(self, key) return methods[key] or data[key] end,
        __newindex = function(self, key, value)
            local old = data[key]
            if old == value then return end
            if key == "Parent" then
                local descendants = self:GetDescendants()
                if old then
                    notifyAncestors(old, "DescendantRemoving", self, descendants)
                    local siblings = objects[old].children
                    table.remove(siblings, table.find(siblings, self))
                end
                data.Parent = value
                if old then old.ChildRemoved:Fire(self) end
                if value then
                    table.insert(objects[value].children, self)
                    value.ChildAdded:Fire(self)
                    notifyAncestors(value, "DescendantAdded", self, descendants)
                end
            else
                data[key] = value
            end
            local event = data.signals[key]
            if event then event:Fire() end
        end,
    })
    objects[object] = data
    object.Parent = parent
    return object
end

local nativeTypeof = typeof
local function typeof(value)
    if objects[value] then return "Instance" end
    return nativeTypeof(value)
end

local workspace = instance("Workspace", "Workspace")
local gameApi = {}
local connections = { list = {} }
function connections:Cancel(key)
    local previous = self.list[key]
    if previous then previous:Disconnect() end
    self.list[key] = nil
end
function connections:Add(key, connection)
    self:Cancel(key)
    self.list[key] = connection
end
function connections:Get(key)
    return self.list[key]
end

-- No external game services or hooks are available in this fixture.
local function getService() return nil end
local cfg = { autofarm = { farmleaves = true, farmballoons2 = true }, autoquest = {} }
local state = {}
local threads = { Cancel = function() end, Add = function() end }
"""

CASES = r"""
local failures = {}
local tests = 0
local function check(label, condition)
    tests += 1
    if not condition then table.insert(failures, label) end
end
local function requestUltra(enabled)
    if ultraAntiLag.SetUltra then
        ultraAntiLag:SetUltra(enabled)
    else
        ultraAntiLag:Set(enabled)
    end
end

local tokens = instance("Folder", "Collectibles", workspace)
local token = instance("Part", "Token", tokens)
local icon = instance("Decal", "FrontDecal", token)
icon.LocalTransparencyModifier = 0.2
local particles = instance("Folder", "Particles", workspace)
local warningDisk = instance("Part", "WarningDisk", particles)
local remoteCamera = instance("Camera", "Camera", workspace)
workspace.CurrentCamera = remoteCamera
local balloons = instance("Folder", "Balloons", workspace)
local fieldBalloons = instance("Folder", "FieldBalloons", balloons)
local fieldBalloon = instance("Model", "YellowBalloon", fieldBalloons)
local body = instance("Part", "BalloonBody", fieldBalloon)
local hiveBalloons = instance("Folder", "HiveBalloons", balloons)
local hiveBody = instance("Part", "BalloonBody", hiveBalloons)

requestUltra(true)
check("Existing token meshes and decals are hidden locally", token.LocalTransparencyModifier == 1 and icon.LocalTransparencyModifier == 1)
check("Token stays usable and retains its base transparency and texture", token.Parent == tokens and token.Position == 14
    and token.CanTouch and token.Transparency == 0.25 and icon.Texture == "Token icon" and icon.Transparency == 0.25)
check("Field and hive balloons are both hidden", body.LocalTransparencyModifier == 1 and hiveBody.LocalTransparencyModifier == 1)
check("Unaffiliated warning disks stay visible", warningDisk.LocalTransparencyModifier == 0)

local lateBalloons = instance("Model", "BlueBalloon", fieldBalloons)
local lateBody = instance("Part", "BalloonBody", lateBalloons)
local lateBillboard = instance("BillboardGui", "Gui", lateBody)
local lateBeam = instance("Beam", "String", lateBody)
check("Parts, labels and lines arriving after a balloon model are hidden", lateBody.LocalTransparencyModifier == 1
    and not lateBillboard.Enabled and not lateBeam.Enabled)
local lateToken = instance("Part", "Late Token", tokens)
local lateIcon = instance("Decal", "FrontDecal", lateToken)
check("An active new token gets hidden with its late decal", lateToken.LocalTransparencyModifier == 1 and lateIcon.LocalTransparencyModifier == 1)

local dupedFolder = instance("Folder", "DupedTokens", remoteCamera)
local duped = instance("Part", "Duped Token", dupedFolder)
check("Duped-token folder can arrive after its camera", duped.LocalTransparencyModifier == 1)
local nextCamera = instance("Camera", "New Camera", workspace)
local newDupedFolder = instance("Folder", "DupedTokens", nextCamera)
local newDuped = instance("Part", "New Duped Token", newDupedFolder)
workspace.CurrentCamera = nextCamera
check("Changing cameras restores the old folder and hides the new one", duped.LocalTransparencyModifier == 0
    and newDuped.LocalTransparencyModifier == 1)

token.Parent = nil
check("Pooled tokens get their original visuals back on removal", token.LocalTransparencyModifier == 0 and icon.LocalTransparencyModifier == 0.2)
token.Parent = tokens
check("A reused token is hidden when it returns", token.LocalTransparencyModifier == 1 and icon.LocalTransparencyModifier == 1)

balloons.Parent = nil
local replacement = instance("Folder", "Balloons", workspace)
local replacementBody = instance("Part", "BalloonBody", replacement)
check("Replacing the balloon root restores the discarded folder and binds the new root",
    body.LocalTransparencyModifier == 0 and lateBillboard.Enabled and replacementBody.LocalTransparencyModifier == 1)

ultraAntiLag:SetMaxAlt(true)
check("Max Alt parks Ultra", ultraAntiLag.maxAlt and not ultraAntiLag.enabled)
ultraAntiLag:SetMaxAlt(false)
check("Turning off Max Alt resumes a requested Ultra immediately", ultraAntiLag.enabled and not ultraAntiLag.maxAlt
    and token.LocalTransparencyModifier == 1 and replacementBody.LocalTransparencyModifier == 1)

ultraAntiLag:SetMaxAlt(true)
requestUltra(false)
ultraAntiLag:SetMaxAlt(false)
check("Turning Ultra off during Max Alt stays off when Max Alt ends", not ultraAntiLag.enabled and token.LocalTransparencyModifier == 0
    and icon.LocalTransparencyModifier == 0.2 and replacementBody.LocalTransparencyModifier == 0)
check("Turning the mode off releases all visual listeners", not next(connections.list))

ultraAntiLag:SetMaxAlt(true)
requestUltra(true)
check("A request to enable Ultra can wait while Max Alt stays active", ultraAntiLag.maxAlt and not ultraAntiLag.enabled)
ultraAntiLag:Shutdown()
check("Shutdown drops a pending Ultra request without rebinding visuals", not ultraAntiLag.enabled and not ultraAntiLag.maxAlt
    and token.LocalTransparencyModifier == 0 and not next(connections.list))

if #failures > 0 then error(table.concat(failures, "\n")) end
print("ANTI_LAG_CHECKS_PASSED", tests)
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path(__file__).resolve().parents[1] / "source.lua")
    parser.add_argument("--luau", required=True)
    args = parser.parse_args()
    source = args.source.read_text(encoding="utf-8")
    first = source.index("local COSMETIC_LOCAL_FX = {")
    last = source.index("\nlocal crabPlatformSupport = ", first)
    with tempfile.TemporaryDirectory(prefix="atlas-anti-lag-") as temp:
        fixture = Path(temp) / "test.luau"
        fixture.write_text(ENGINE + source[first:last] + CASES, encoding="utf-8")
        subprocess.run([args.luau, str(fixture)], check=True)


if __name__ == "__main__":
    main()
