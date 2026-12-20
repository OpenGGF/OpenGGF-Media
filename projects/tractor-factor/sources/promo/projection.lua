-- Local, real-time playback telemetry from mpv's no-device outputs.
local mp = require 'mp'
local t0 = nil
local frames = 0
local desync = 0
local last = -1
local dropped, decoder, count = 0, 0, 0
mp.register_event("file-loaded", function()
    t0 = mp.get_time()
end)
mp.observe_property("time-pos", "number", function(_, position)
    if position == nil then return end
    frames = math.max(frames, mp.get_property_number("estimated-frame-number",0))
    if position > last then count=count+1 end
    last=position
    desync = math.max(desync,math.abs(mp.get_property_number("avsync",0)))
    dropped=math.max(dropped,mp.get_property_number("frame-drop-count",0))
    decoder=math.max(decoder,mp.get_property_number("decoder-frame-drop-count",0))
end)
mp.register_event("end-file", function(ev)
    if not t0 then return end
    local elapsed=mp.get_time()-t0
    mp.msg.info(string.format("ROADWORTHY reason=%s seconds=%.3f last=%.4f observations=%d estimated_frame=%d dropped=%d decoder=%d peak_av=%.4f", ev.reason,elapsed,last,count,frames,dropped,decoder,desync))
end)
