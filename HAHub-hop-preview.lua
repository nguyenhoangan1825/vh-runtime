-- HAHub 3.5.6 Hop Preview
if game.PlaceId ~= 1537690962 then return end

local env = getgenv()
local config = type(env.HAHub) == "table" and table.clone(env.HAHub) or {}
config.syncmode = "cloud"
config.searcher_low_resource = true
config.searcher_scan_seconds = 3

env.VicHopOwnConfig = config
if config.mainuser ~= nil then env.mainuser = config.mainuser end
if config.hook ~= nil then env.hook = config.hook end
if config.cloud_url ~= nil then env.VicHopCloudURL = config.cloud_url end
env.VicHopAutoExecuteOnly = false
env.VicHopReleaseURL = "https://raw.githubusercontent.com/nguyenhoangan1825/vh-runtime/cf59ac3ff29115cb4de4fb4227e3f8946dfabd83/HAHub-hop-preview-runtime.lua"
loadstring(game:HttpGet(env.VicHopReleaseURL))()
