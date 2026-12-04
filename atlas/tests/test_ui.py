from pathlib import Path
import json,subprocess
import argparse,tempfile
P=Path(__file__).resolve().parent
parser=argparse.ArgumentParser()
parser.add_argument('--source',default=str(P.parent/'source.lua'))
parser.add_argument('--luau',default=str(P.parent/'luau_tools/luau'))
args=parser.parse_args()
source=Path(args.source).read_text(encoding="utf-8")
helper=source[source.index('-- Vietnamese display text + width-aware rows.'):source.index('\nlocal uiParts = {}')]
pre=r'''
local queue={}
local deferredCount=0
local task={defer=function(fn)deferredCount+=1;table.insert(queue,fn)end}
local function flush()
 local count=0
 while #queue>0 do count+=1;assert(count<1000,"Layout refresh feedback loop");local fn=table.remove(queue,1);fn()end
end
local function signal()
 local s={listeners={}}
 function s:Connect(fn)
  local c={Connected=true}
  self.listeners[c]=fn
  function c:Disconnect()self.Connected=false;s.listeners[self]=nil end
  return c
 end
 function s:Fire(...)
  local copy={};for c,fn in pairs(self.listeners)do copy[c]=fn end
  for c,fn in pairs(copy)do if c.Connected then fn(...)end end
 end
 return s
end
local UDim2={new=function(xs,xo,ys,yo)return {X={Scale=xs or 0,Offset=xo or 0},Y={Scale=ys or 0,Offset=yo or 0}}end}
function UDim2.fromOffset(x,y)return UDim2.new(0,x,0,y)end
function UDim2.fromScale(x,y)return UDim2.new(x,0,y,0)end
local UDim={new=function(s,o)return {Scale=s,Offset=o}end}
local Vector2={new=function(x,y)return {X=x,Y=y}end}
local Color3={new=function(...)return {...}end,fromRGB=function(...)return {...}end}
local Enum={TextTruncate={None="None"},TextXAlignment={Left="Left"},TextYAlignment={Top="Top",Center="Center"},Font={GothamBold="Bold",GothamSemibold="Semibold"},ScrollingDirection={Y="Y"}}
local methods={}
local function ancestry(object)
 object.AncestryChanged:Fire()
 for _,child in ipairs(object:GetChildren())do ancestry(child)end
end
local function descendantsAdded(parent,object)
 while parent do
  parent.DescendantAdded:Fire(object)
  for _,child in ipairs(object:GetDescendants())do parent.DescendantAdded:Fire(child)end
  parent=parent.Parent
 end
end
local function absolute(o)
 local size=o.Size;local parent=o.Parent
 local px,py=parent and parent.AbsoluteSize.X or 0,parent and parent.AbsoluteSize.Y or 0
 local value={X=px*size.X.Scale+size.X.Offset,Y=py*size.Y.Scale+size.Y.Offset}
 local old=o.AbsoluteSize
 rawget(o,"data").AbsoluteSize=value
 if old.X~=value.X or old.Y~=value.Y then
  o:GetPropertyChangedSignal("AbsoluteSize"):Fire()
  for _,child in ipairs(o:GetChildren())do absolute(child)end
 end
end
local function relayout(parent)
 if not parent then return end
 local layout = parent:FindFirstChildOfClass("UIListLayout")
 if not layout then return end

 local pad = parent:FindFirstChildOfClass("UIPadding")
 local top = pad and pad.PaddingTop and pad.PaddingTop.Offset or 0
 local bottom = pad and pad.PaddingBottom and pad.PaddingBottom.Offset or 0
 local gap = layout.Padding and layout.Padding.Offset or 0
 local contentHeight, count = 0, 0
 for _, child in ipairs(parent:GetChildren()) do
  if child:IsA("GuiObject") and child.Visible then
   if count > 0 then contentHeight += gap end
   child.Position = UDim2.fromOffset(0, top + contentHeight)
   contentHeight += child.AbsoluteSize.Y
   count += 1
  end
 end
 local previous = layout.AbsoluteContentSize
 if not previous or previous.Y ~= contentHeight then
  layout.AbsoluteContentSize = Vector2.new(0, contentHeight)
 end
 if parent.AutomaticCanvasSize == "Y" then
  parent.AbsoluteCanvasSize = Vector2.new(0, math.max(parent.AbsoluteSize.Y, top + contentHeight + bottom))
 end
end

local Instance={}
function Instance.new(class)
 local data={ClassName=class,Name=class,Visible=true,Size=UDim2.new(0,100,0,20),Position=UDim2.new(0,0,0,0),AbsoluteSize={X=100,Y=20},ZIndex=1,Text="",TextSize=13,Font="Semibold",TextColor3={1,1,1},AncestryChanged=signal(),Destroying=signal(),MouseButton1Click=signal(),DescendantAdded=signal()}
 local o={data=data,signals={},children={}}
 data.MouseEnter=signal();data.MouseLeave=signal()
 data.ChildAdded=signal();data.ChildRemoved=signal()
 data.MouseButton1Down=signal();data.FocusLost=signal()
 return setmetatable(o,{__index=function(self,k)
  if methods[k]or data[k]~=nil then return methods[k]or data[k]end
  for _,child in ipairs(self.children)do if child.Name==k then return child end end
 end,__newindex=function(self,k,v)
  local old=data[k];if old==v then return end
  if k=="Parent"then
   if old then for i,child in ipairs(old.children)do if child==self then table.remove(old.children,i);break end end end
   data[k]=v
   if v then table.insert(v.children,self)end
   absolute(self);ancestry(self)
   if old then old.ChildRemoved:Fire(self);relayout(old) end
   if v then v.ChildAdded:Fire(self);descendantsAdded(v,self);relayout(v) end
  else data[k]=v end
  if k == "Size" then
   absolute(self)
   relayout(self)
   relayout(self.Parent)
  elseif k == "Visible" then
   relayout(self.Parent)
  end
  local sig=self.signals[k];if sig then sig:Fire()end
 end})
end
local guiClasses = { Frame=true, ScrollingFrame=true, TextLabel=true, TextButton=true, TextBox=true, ImageLabel=true, ImageButton=true }
function methods:IsA(class)return self.ClassName == class or class == "GuiObject" and guiClasses[self.ClassName] == true end
function methods:FindFirstChildOfClass(class)
 for _, child in ipairs(self.children) do
  if child.ClassName == class then return child end
 end
end
function methods:GetPropertyChangedSignal(k)if not self.signals[k]then self.signals[k]=signal()end;return self.signals[k]end
function methods:GetChildren()return table.clone(self.children)end
function methods:GetDescendants()local a={};for _,x in ipairs(self.children)do table.insert(a,x);for _,y in ipairs(x:GetDescendants())do table.insert(a,y)end end;return a end
function methods:Clone()
 local clone=Instance.new(self.ClassName)
 for k,v in pairs(self.data)do
  if k~="Parent"and k~="ClassName"and not(type(v)=="table"and v.listeners)then clone[k]=v end
 end
 for _,child in ipairs(self:GetChildren())do child:Clone().Parent=clone end
 return clone
end
function methods:FindFirstChild(name)for _,x in ipairs(self.children)do if x.Name==name then return x end end end
function methods:Destroy()self.Destroying:Fire();for _,x in ipairs(self:GetChildren())do x:Destroy()end;self.Parent=nil end
local service={}
local measureCount=0
function service:GetTextSize(text,size,font,bounds)
 measureCount+=1
 local lines,width=0,0
 for line in string.gmatch(text.."\n","(.-)\n")do
  local measured=(utf8.len(line)or #line)*size*.56
  lines+=math.max(1,math.ceil(measured/bounds.X));width=math.max(width,math.min(bounds.X,measured))
 end
 return {X=width,Y=lines*(size+3)}
end
local function getService()return service end
local connections={Add=function(self,id,c)end}
local canceled={}
local threads={Cancel=function(self,id)table.insert(canceled,id)end}
local workspace={CurrentCamera={ViewportSize=Vector2.new(800,600)}}
local copied
local function setclipboard(s)copied=s end
local ui={}
'''
body=r'''
local passed={}
local function check(name,condition)assert(condition,name);table.insert(passed,name)end
local screen=Instance.new("ScreenGui");screen.Size=UDim2.fromOffset(800,600)
local box=Instance.new("Frame");box.Size=UDim2.fromOffset(260,500);box.Parent=screen
local function makeLabel(text,parent)
 local label=Instance.new("TextLabel");label.Text=text;label.Size=UDim2.new(1,0,0,17);label.Parent=parent;return label
end
local label=makeLabel("Field coverage: green = player inside; red = empty. Labels show current occupants.",box)
local binding=ui.ReadableRow(label,label,{minHeight=17});flush()
check("Long Vietnamese descriptions wrap and grow",label.Size.Y.Offset>30 and binding.visual.TextWrapped and binding.visual.Text==ui.viDictionary[label.Text])
local narrow=label.Size.Y.Offset;box.Size=UDim2.fromOffset(580,500);flush()
check("Widening the window reduces description height",label.Size.Y.Offset<narrow)
box.Size=UDim2.fromOffset(150,500);flush()
check("Narrowing the window reflows without cropping",binding.visual.Size.X.Offset<=150 and label.Size.Y.Offset>=narrow)
local raw=label.Text;label.Text="Preview works while farming is off. Stump visuals follow its trimmed idle footprint.";flush()
check("Dynamic text is translated without changing the raw value",label.Text~="" and label.Text~=binding.visual.Text and binding.visual.Text==ui.viDictionary[label.Text])
local switch=Instance.new("Frame");switch.Name="Switch";switch.Size=UDim2.new(1,0,0,20);switch.Parent=box
local title=makeLabel("Field Idle: Smileys & Combos Only",switch)
local sw=ui.ReadableRow(title,switch,{left=25,right=34,minHeight=25});flush()
check("Checkbox titles leave room for checkbox and help button",sw.visual.Position.X.Offset==25 and sw.visual.Size.X.Offset==91 and switch.Size.Y.Offset>25)
local callbacks=0
local help=ui.InlineHelp(switch,box,"test","Invisible collision borders prevent drifting out while gathering. They activate after entry and disappear during travel, combos and showers. Idle quadrants use their own borders; Stump follows its custom footprint.",function()callbacks+=1 end)
flush();local button=switch:FindFirstChild("Indicator")
check("Help starts closed in the same settings folder",not help.Visible and help.Parent==box)
button.MouseButton1Click:Fire();flush()
check("Help expands inline and stays visible",help.Visible and help.Size.Y.Offset>30 and button.Text=="−")
button.MouseButton1Click:Fire();flush()
check("Help closes without touching a setting callback",not help.Visible and button.Text=="?" and callbacks>=2)
local slider=Instance.new("Frame");slider.Size=UDim2.fromOffset(160,20);slider.Parent=box
local st=makeLabel("Minimum Time Left To Farm Precise (secs)",slider)
local sb=ui.ReadableRow(st,slider,{left=7,right=52});flush()
check("Long slider title reserves numeric value space",sb.visual.Size.X.Offset==101 and slider.Size.Y.Offset>20)
local function center(object)return object.Position.Y.Scale*object.Parent.AbsoluteSize.Y+object.Position.Y.Offset+object.Size.Y.Offset/2 end
local number=makeLabel("30",slider);number.Position=UDim2.new(1,-45,.5,-10);number.Size=UDim2.fromOffset(45,20)
check("Multiline slider caption and value share vertical centre",sb.visual.TextYAlignment=="Center" and math.abs(center(sb.visual)-center(number))<.01)
slider.Size=UDim2.fromOffset(400,slider.Size.Y.Offset);st.Text="Minimum Level";flush()
check("Single line slider caption aligns with the numeric value",math.abs(center(sb.visual)-center(number))<.01 and sb.visual.Text=="Level thấp nhất")
check("Help button is centred even on a wrapped switch row",math.abs(center(button)-switch.Size.Y.Offset/2)<.01)
for _,width in ipairs({80,85,90})do
 local nav=Instance.new("TextButton");nav.Text="        Webhook";nav.Size=UDim2.fromOffset(width,23);nav.Parent=box
 local nb=ui.ReadableRow(nav,nav,{left=27,right=3,minHeight=23,singleLine=true});flush()
 local bounds=service:GetTextSize(nb.visual.Text,nb.visual.TextSize,nb.visual.Font,Vector2.new(100000,100000))
 check("Webhook fits a single navigation row at width "..width,not nb.visual.TextWrapped and bounds.X<=nb.visual.Size.X.Offset and nav.Size.Y.Offset==23)
end
local action=Instance.new("TextButton");action.Text="Copy Stuck Report";action.Size=UDim2.fromOffset(91,20);action.Parent=box
local ab=ui.ReadableRow(action,action,{left=5,right=5});flush()
check("Action buttons retain API text and show Vietnamese",action.Text=="Copy Stuck Report" and ab.visual.Text=="Chép log khi bị đứng")
local wide=Instance.new("Frame");wide.Size=UDim2.fromOffset(400,20);wide.Parent=box;ui.ClampRowWidth(wide,box,400);flush()
check("Fixed-width controls shrink to fit their column",wide.Size.X.Offset==box.AbsoluteSize.X-12)
local popup=ui.ShowReadableNotice(screen,"test",string.rep("Mô tả dài cần đọc đủ. ",100));flush()
local scroll=popup:FindFirstChild("ScrollingFrame")
check("Long notices fit the screen and expose scrollable full text",popup.Size.X.Offset<=764 and popup.Size.Y.Offset<=530 and scroll.CanvasSize.Y.Offset>scroll.AbsoluteSize.Y)
check("Notice is not scheduled to vanish after four seconds",canceled[#canceled]=="Tooltip" and #queue==0)
local copy=popup:FindFirstChild("TextButton")
-- The first button is close; the second is copy.
for _,c in ipairs(popup:GetChildren())do if c:IsA("TextButton")and c.Text=="Chép mô tả"then c.MouseButton1Click:Fire()end end
check("Full descriptions can be copied",copied and string.find(copied,"Mô tả dài",1,true)~=nil)
label:Destroy();flush()
check("Destroyed rows release their layout bindings",ui.readableRows[label]==nil)
local same=makeLabel("Stable row",box);local layouts=0
local stable=ui.ReadableRow(same,same,{onLayout=function()layouts+=1 end});flush()
local beforeMeasure,beforeLayouts=measureCount,layouts
for _=1,20 do stable.Refresh();flush()end
check("Repeated identical refresh does not measure or scan folders",measureCount==beforeMeasure and layouts==beforeLayouts)
same.TextColor3=Color3.fromRGB(100,120,140);flush()
check("Colour change updates immediately without text measurement",stable.visual.TextColor3==same.TextColor3 and measureCount==beforeMeasure)
same.AncestryChanged:Fire();same:GetPropertyChangedSignal("AbsoluteSize"):Fire();flush()
check("Unchanged width and ancestry do not schedule text measurement",measureCount==beforeMeasure)
local copies=0;local owner={}
for _=1,100 do ui.QueueLayout(owner,function()copies+=1 end)end
flush();check("A burst of 100 folder refresh requests runs once",copies==1)
local firstHeight=ui.TextHeight("Shared measurement",200,"Semibold",13)
local saved=measureCount;ui.TextHeight("Shared measurement",200,"Semibold",13)
check("Shared font measurements are cached",measureCount==saved)
local view={enabled=true,worker=true,stopped=false,now=3601,privateId="private",mondo=true}
check("Hop status distinguishes an empty private ID",string.find(ui.MondoHopStatus({enabled=true,worker=true,now=3601,privateId="",mondo=true}),"PrivateServerId",1,true)~=nil)
view.mondo=false;check("Hop status distinguishes Mondo not detected",string.find(ui.MondoHopStatus(view),"chưa phát hiện",1,true)~=nil)
view.now=4600;check("Hop status distinguishes the time window",string.find(ui.MondoHopStatus(view),"ngoài khung",1,true)~=nil)
view.now=3601;view.session={hour=1,done=true}
check("Hop status distinguishes a completed hourly session",string.find(ui.MondoHopStatus(view),"đã kết thúc",1,true)~=nil)
view.session={hour=1,done=false};view.retrySeconds=9
local untouched=view.session.done
check("Hop status reports retries without changing the session",string.find(ui.MondoHopStatus(view),"9 giây",1,true)~=nil and view.session.done==untouched)
print("UI_CHECKS_PASSED",#passed)
'''
# Exercise the actual tab and folder implementations with their GUI templates.
a = source.index('\tui.AddTab = function(')
b = source.index('\n\tui.Modal = function(', a)
navigation = source[a:b]
a = source.index('\n', source.index('ImageLabel2.Parent = TextButton', source.index('uiParts.tabbutton =')))
b = source.index('\n\tdo\n\t\tlocal Frame8 = Instance.new("Frame")\n\t\tFrame8.Name = "Modal"', a)
templates = source[a:b]
def extract(first, after):
    start = source.index(first)
    return source[start:source.index(after, start)]


priority_methods = "\nlocal gatheringPriorities = {}\n" + "\n".join((
    extract("gatheringPriorities.defaults = {", "gatheringPriorities.flags = {"),
    extract("function gatheringPriorities:Rebuild()", "function gatheringPriorities:Allowed("),
    extract("function gatheringPriorities:RefreshMenu()", "function gatheringPriorities:PrecisionReady()"),
))
nav_setup = r'''
do
Enum.AutomaticSize = {Y = "Y"}
Enum.ScrollBarInset = {Always = "Always", None = "None"}
Enum.SortOrder = {LayoutOrder = "LayoutOrder"}
Enum.EasingStyle = {Linear = "Linear"}
Enum.EasingDirection = {In = "In"}
Enum.TextXAlignment.Center = "Center"
Enum.Font.SourceSans = "SourceSans"
local screen = Instance.new("ScreenGui")
screen.Size = UDim2.fromOffset(900, 600)
local ImageLabel = Instance.new("Frame")
ImageLabel.Size = UDim2.fromOffset(750, 400)
ImageLabel.Parent = screen
local ScrollingFrame = Instance.new("ScrollingFrame")
ScrollingFrame.Size = UDim2.fromOffset(90, 400)
ScrollingFrame.Parent = ImageLabel
local isDesktop = true
local activeTabButton, activeTabFrame, activeTabFrame2
local TweenInfo = {new = function() return {} end}
local pendingTweens = {}
local TweenService = {}
function TweenService:Create(object, _, values)
 return {Play = function()
  pendingTweens[object] = pendingTweens[object] or {}
  for property, value in pairs(values) do pendingTweens[object][property] = value end
 end}
end
local function finishTweens()
 local batch = pendingTweens
 pendingTweens = {}
 for object, values in pairs(batch) do
  for property, value in pairs(values) do
   if object.Parent then object[property] = value end
  end
 end
 flush()
end
local uiParts, fieldClones = {}, {}
local color_2, color_3, color_4, color_5, uicolor
local threadCount = 0
threads.Add = function(_, _, callback) task.defer(callback) end
task.wait = function() end
local saveCount = 0
local cfg = {prioritization = {enabled = false, order = {"Bubbles", "Bubbles", "Old Group", "Token Links"}}}
local function saveConfig() saveCount += 1 end
uiParts.tabbutton = Instance.new("TextButton")
uiParts.tabbutton.Size = UDim2.fromOffset(90, 23)
local icon = Instance.new("ImageLabel")
icon.Name = "TabIcon"
icon.Size = UDim2.fromOffset(12, 12)
icon.Parent = uiParts.tabbutton
ui.ObserveReadableRows(screen)
'''
nav_body='\nui.AddTab("A","",false,true);ui.AddTab("B","",true,false);ui.AddTab("C","",false,false)\nfor _,name in ipairs({"A","B","C"})do\n for i=1,30 do\n  local label=Instance.new("TextLabel");label.Text="Một mô tả cần xuống hàng cho mục "..name..i\n  label.Size=UDim2.new(1,-12,0,17);label.Parent=uiParts[name]\n  ui.ReadableRow(label,label,{minHeight=17})\n end\nend\nflush()\nlocal buttons={}\nfor _,button in ipairs(ScrollingFrame:GetChildren())do if button:IsA("TextButton")then buttons[string.gsub(button.Text,"^ +","")]=button end end\nfor _,name in ipairs({"B","C","A"})do buttons[name].MouseButton1Click:Fire();flush()end\nlocal nativeBefore,defersBefore=measureCount,deferredCount\nlocal treeEvents=0\nscreen.DescendantAdded:Connect(function()treeEvents+=1 end)\nfor _=1,10 do for _,name in ipairs({"B","C","A"})do buttons[name].MouseButton1Click:Fire();flush()end end\nlocal warmCalls=measureCount-nativeBefore\nlocal warmDefers=deferredCount-defersBefore\ncheck("Thirty warm switches do not remeasure text or enqueue layout",warmCalls==0 and warmDefers==0)\ncheck("Tab switches do not reparent GUI descendants",treeEvents==0)\ncheck("Leaving a two-column tab hides both columns",not uiParts.B.Visible and not uiParts.B2.Visible and uiParts.A.Visible)\n'
folder_body = r'''
-- Simulate a folder being opened just before deferred Vietnamese text measurement.
local tabA = ui.AddTab("Layout A", "", false, false)
local tabB = ui.AddTab("Layout B", "", true, false)
local movement = tabA.AddFolder("Movement")
local settings = tabA.AddFolder("Settings")
local movementFrame = movement.AddLabel("Short").Parent.Parent
local settingsFrame = settings.AddLabel("Short").Parent.Parent
movement.Toggle(true)
local note = movement.AddLabel("If your character is sliding or stuck on ledges change it")
local function lastRowEnd(frame)
 local bottom = frame.TextButton.AbsoluteSize.Y
 for _, row in ipairs(frame.Box:GetChildren()) do
  if row:IsA("GuiObject") and row.Visible then
   bottom = math.max(bottom, frame.Box.Position.Y.Offset + row.Position.Y.Offset + row.AbsoluteSize.Y)
  end
 end
 return bottom
end
flush()
local settledHeight = movementFrame.Size.Y.Offset
finishTweens()
check("Opening a folder cannot overwrite a later text reflow", movementFrame.Size.Y.Offset == settledHeight)
check("Last row stays above the next folder", lastRowEnd(movementFrame) <= movementFrame.Size.Y.Offset
 and lastRowEnd(movementFrame) + movementFrame.Position.Y.Offset < settingsFrame.Position.Y.Offset)

local heightAtFullWidth = movementFrame.Size.Y.Offset
ImageLabel.Size = UDim2.fromOffset(340, 400)
flush()
check("Narrower windows grow the folder along with wrapped text", movementFrame.Size.Y.Offset > heightAtFullWidth and note.Size.Y.Offset > 25)
check("Next folder stays below wrapped controls", lastRowEnd(movementFrame) + movementFrame.Position.Y.Offset < settingsFrame.Position.Y.Offset)
ImageLabel.Size = UDim2.fromOffset(750, 400)
flush()
check("Widening the window returns the folder to its former height", movementFrame.Size.Y.Offset == heightAtFullWidth)

local sw = movement.AddSwitch("Use Red Cannon", nil, nil, nil, {Tooltip = string.rep("Long movement help. ", 8)})
flush()
local help = movementFrame.Box.AtlasInlineHelp
local toggle = movementFrame.Box.Switch.Indicator
local beforeHelp = movementFrame.Size.Y.Offset
toggle.MouseButton1Click:Fire()
flush()
check("Inline help takes up space in the same folder", help.Visible and movementFrame.Size.Y.Offset > beforeHelp
 and lastRowEnd(movementFrame) <= movementFrame.Size.Y.Offset)
toggle.MouseButton1Click:Fire()
flush()
check("Hiding inline help returns its space", not help.Visible and movementFrame.Size.Y.Offset == beforeHelp)
sw.SetVisible(false)
flush()
check("Hiding a row removes its height and separation", movementFrame.Size.Y.Offset < beforeHelp)
sw.SetVisible(true)
flush()
check("Showing a row restores its place", movementFrame.Size.Y.Offset == beforeHelp)

local controls = tabB.AddFolder("Combat", true)
local bossTimers = tabB.AddFolder("Boss Timers", true)
local controlsFrame = controls.AddLabel("Demon Mask").Parent.Parent
local bossFrame = bossTimers.AddLabel("Mondo").Parent.Parent
local chosen
local config = { choice = "Option 1", speed = 45 }
local first = controls.AddDropdown("Star Saw Whitelist", {"Option 1", "Option 2"}, false,
 function(option) chosen = option end, config, "choice")
local second = controls.AddDropdown("Stingers Whitelist", {"Option 3"}, false)
local slider = controls.AddSlider("Walk Speed", nil, 30, 90, config, "speed", {Left = true})
controls.Toggle(true)
flush()
finishTweens()
local savesBeforeDropdown = saveCount
local dropdowns = {}
for _, child in ipairs(controlsFrame.Box:GetChildren()) do
 if child.Name == "Dropdown" then table.insert(dropdowns, child) end
end
local firstRow, secondRow = dropdowns[1], dropdowns[2]
local closedHeight = controlsFrame.Size.Y.Offset
first.Toggle(true)
second.Toggle(true)
flush()
finishTweens()
check("Two open dropdowns both reserve space in their column", firstRow.Box.Visible and secondRow.Box.Visible
 and controlsFrame.Size.Y.Offset > closedHeight + 55 and lastRowEnd(controlsFrame) <= controlsFrame.Size.Y.Offset
 and lastRowEnd(controlsFrame) + controlsFrame.Position.Y.Offset < bossFrame.Position.Y.Offset)
check("Opening dropdowns leaves settings and the other column alone", saveCount == savesBeforeDropdown
 and controlsFrame.Parent == uiParts["Layout B2"] and bossFrame.Parent == uiParts["Layout B2"] and uiParts["Layout B2"] ~= uiParts["Layout B"])
local tall = firstRow.Size.Y.Offset
for item = 1, 9 do first.Add("Extra option " .. item) end
flush()
check("Open list grows dynamically and scrolls beyond its height limit", firstRow.Size.Y.Offset > tall
 and firstRow.Box.Size.Y.Offset + firstRow.Size.Y.Offset == 160
 and firstRow.Box.Objects.CanvasSize.Y.Offset > 160 and lastRowEnd(controlsFrame) <= controlsFrame.Size.Y.Offset)
for item = 1, 9 do first.Remove("Extra option " .. item) end
flush()
check("Removing options shrinks an open dropdown", firstRow.Size.Y.Offset == tall)
for _, option in ipairs(firstRow.Box.Objects:GetChildren()) do
 if option.Text == "   Option 2" then option.MouseButton1Click:Fire() end
end
flush()
finishTweens()
check("Selecting closes only that dropdown and saves its value", not firstRow.Box.Visible and secondRow.Box.Visible
 and chosen == "Option 2" and config.choice == "Option 2" and saveCount == savesBeforeDropdown + 1)
controls.Toggle(false)
flush()
finishTweens()
check("Closing a folder hides its contents including open lists", not controlsFrame.Box.Visible
 and controlsFrame.Size.Y.Offset == controlsFrame.TextButton.Size.Y.Offset)
controls.Toggle(true)
flush()
check("Reopening keeps its open list fitted", secondRow.Box.Visible and lastRowEnd(controlsFrame) <= controlsFrame.Size.Y.Offset)

local sliderFrame = controlsFrame.Box.Slider
slider.Set(60)
finishTweens()
ImageLabel.Size = UDim2.fromOffset(465, 400)
flush()
check("Slider fill stays proportionate when the column narrows",
 math.abs(sliderFrame.Indicator.AbsoluteSize.X - sliderFrame.AbsoluteSize.X / 2) < .01 and config.speed == 60)

bossTimers.Toggle(true)
for i = 1, 24 do bossTimers.AddLabel("Timer " .. i) end
flush()
check("Both tab columns use their own scroll extent",
 uiParts["Layout B2"].AbsoluteCanvasSize.Y > uiParts["Layout B2"].AbsoluteSize.Y
 and bossFrame.Position.Y.Offset + bossFrame.AbsoluteSize.Y <= uiParts["Layout B2"].AbsoluteCanvasSize.Y
 and uiParts["Layout B"].AbsoluteCanvasSize.Y <= uiParts["Layout B"].AbsoluteSize.Y)

isDesktop = false
local mobile = ui.AddTab("Mobile", "", true, false)
local farming = mobile.AddFolder("Farming", true)
local farmFrame = farming.AddLabel("Tự dùng dụng cụ thu phấn").Parent.Parent
farming.Toggle(true, true)
flush()
check("Mobile keeps a single column and honours desktop-only open", farmFrame.Parent == uiParts.Mobile
 and uiParts.Mobile2 == nil and not farmFrame.Box.Visible)
farmFrame.TextButton.MouseButton1Click:Fire()
flush()
check("Mobile can still expand with enough room for the final row", farmFrame.Box.Visible and lastRowEnd(farmFrame) <= farmFrame.Size.Y.Offset)

isDesktop = true
local notices = 0
ui.Notify = function() notices += 1 end
gatheringPriorities:BuildMenu(ui.AddTab("Order Editor", "", true, false))
flush()
local order = cfg.prioritization
check("Opening the priority editor salvages a legacy partial order", #order.order == 18
 and order.order[1] == "Bubbles" and order.order[2] == "Token Links" and not order.enabled)
local editor = uiParts["Order Editor"].Folder.Box
local function priorityInput(placeholder)
 for _, row in ipairs(editor:GetChildren()) do
  local control = row:FindFirstChildOfClass("TextBox")
  if control and control.PlaceholderText == ui.VI(placeholder) then return control end
 end
 error("Missing priority input " .. placeholder)
end
local rankInput = priorityInput("Rank (1-18)")
local pasteInput = priorityInput("Paste Order (comma-separated)")
local options = editor.Dropdown.Box.Objects
for _, option in ipairs(options:GetChildren()) do
 if option.Text == "   Priority Tokens" then option.MouseButton1Click:Fire() end
end
local saves = saveCount
rankInput.Text = " 2 "
rankInput.FocusLost:Fire(true)
flush()
check("Entering a rank moves the selected group and activates Custom Order with one save",
 order.order[1] == "Bubbles" and order.order[2] == "Priority Tokens" and order.order[3] == "Token Links"
 and order.enabled and saveCount == saves + 1 and rankInput.Text == "")
check("The rank update refreshes the displayed order", gatheringPriorities.orderLabels[2].Text == "2. Priority Tokens")

local snapshot = order.order
saves = saveCount
for _, invalid in ipairs({"0", "19", "2.5"}) do
 rankInput.Text = invalid
 rankInput.FocusLost:Fire(true)
 assert(rankInput.Text == invalid, "Invalid rank should stay in the box for editing")
end
check("Invalid ranks warn and preserve the current order", notices == 3 and order.order == snapshot and saveCount == saves)

local missing = table.concat(order.order, ", ", 1, 17)
local duplicate = missing .. ", " .. order.order[1]
local unknown = missing .. ", Unknown Group"
for _, invalid in ipairs({missing, duplicate, unknown}) do
 pasteInput.Text = invalid
 pasteInput.FocusLost:Fire(true)
 assert(pasteInput.Text == invalid, "Invalid paste should stay in the box for editing")
end
check("Missing, duplicate and unknown group names leave the order and preset unchanged",
 notices == 6 and order.order == snapshot and saveCount == saves)

local wanted = {}
local input = {}
for index = #gatheringPriorities.defaults, 1, -1 do
 local name = gatheringPriorities.defaults[index]
 table.insert(wanted, name)
 table.insert(input, string.lower(name))
end
pasteInput.Text = " " .. table.concat(input, ", ") .. " "
pasteInput.FocusLost:Fire(true)
flush()
check("Pasting all groups accepts spaces and casing and saves the whole order once",
 #order.order == 18 and table.concat(order.order, ",") == table.concat(wanted, ",")
 and saveCount == saves + 1 and pasteInput.Text == "")
check("The category menu reflects the new positions at both ends",
 gatheringPriorities.orderLabels[1].Text == ("1. " .. wanted[1])
 and gatheringPriorities.orderLabels[18].Text == ("18. " .. wanted[18]))

local function clickPriorityButton(title)
 for _, button in ipairs(editor:GetChildren()) do
  if button:IsA("TextButton") and button.Text == title then
   -- The button callback runs immediately. Skip its mouse ripple in this fixture.
   local originalAdd = threads.Add
   threads.Add = function() end
   button.MouseButton1Click:Fire()
   threads.Add = originalAdd
   flush()
   return
  end
 end
 error("Missing priority button " .. title)
end
clickPriorityButton("Move Up")
check("Existing move controls work after a full-order paste", gatheringPriorities.rank["Priority Tokens"] == 7)
clickPriorityButton("Reset: Petals First")
check("Reset recovers the default order and leaves Custom Order on",
 table.concat(order.order, ",") == table.concat(gatheringPriorities.defaults, ",") and order.enabled)
end
'''

assert 'Nền DarkBotGen' not in source
body = body.replace('print("UI_CHECKS_PASSED",#passed)', '')
with tempfile.TemporaryDirectory(prefix="atlas-ui-") as tmp:
    path = Path(tmp) / "regression.luau"
    path.write_text(
        pre + helper + body + nav_setup + templates + navigation + priority_methods + nav_body + folder_body
        + '\nprint("UI_CHECKS_PASSED",#passed)\n',
        encoding="utf-8",
    )
    result = subprocess.run([args.luau, str(path)], capture_output=True, text=True, encoding="utf-8")
    print(result.stdout + result.stderr)
    if result.returncode:
        raise SystemExit(result.returncode)
