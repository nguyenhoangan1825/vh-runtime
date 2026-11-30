-- HAHub 3.5.5 Preview
if game.PlaceId ~= 1537690962 then return end

local g = getgenv()
local config = type(g.HAHub) == "table" and table.clone(g.HAHub) or {}
config.syncmode = "cloud"
config.searcher_low_resource = true
config.searcher_scan_seconds = 3

g.VicHopOwnConfig = config
if config.mainuser ~= nil then g.mainuser = config.mainuser end
if config.hook ~= nil then g.hook = config.hook end
if config.cloud_url ~= nil then g.VicHopCloudURL = config.cloud_url end
g.VicHopAutoExecuteOnly = false
g.VicHopReleaseURL = "https://raw.githubusercontent.com/nguyenhoangan1825/vh-runtime/dc8cca1312be7a5db966e4a66f2cd3acfcd926b0/HAHub-preview-runtime.lua"
loadstring(game:HttpGet(g.VicHopReleaseURL))()
