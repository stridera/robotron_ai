"""startwave.py - start-wave support for the MAME lab (stdlib only).

The MAME gym's Lua server (`~/Code/robotron-rl/mame_gym/robotron_server.lua`, outside this
repo) can only load the wave-1 boot state. This module builds a patched copy of that server
(by exact string substitution, so a changed original fails loudly instead of silently) that
adds two things, both off unless asked for:

* a WARP after the wave-1 reset: when MAME_RL_START_WAVE=N is set, the server waits until the
  game is in play on wave 1, then pokes the game's own wave-clear inputs and lets the ROM run
  its normal wave-clear -> next-wave code until the wave counter reads N, and only then
  replies to the reset. What is poked, and why this is authentic, is in docs/MAME_LAB.md
  ("Start-wave episodes").
* a PEEK command (cmd 5: [5, addr_hi, addr_lo, n] -> n raw bytes, no emulation advance), used
  by the authenticity dumps (`mame_lab_pkg.py --dump-wave-state`).

Without MAME_RL_START_WAVE the patched server behaves exactly like the original (no pokes,
same frame sequence); the lab does not even use it unless a new flag is given.
"""
import os

CMD_PEEK = 5

# ROM / RAM cells (robomame.asm; see docs/MAME_LAB.md). All six "enemies on screen" counters
# are what the game's wave-clear task ($2A73) adds up: cur_grunts $BE68, cur_brains $BE6E,
# cur_sphereoids $BE6F, cur_quarks $BE70, cur_tanks $BE71 and the enforcer count $ED.
P1_WAVE = 0xBDED
P1_MEN = 0xBDEC
CLEAR_COUNTERS = (0xBE68, 0xBE6E, 0xBE6F, 0xBE70, 0xBE71, 0x00ED)

# (anchor in the original Lua, replacement). The anchor must occur exactly once.
_DECLS = '''local settle = 0
-- ---- lab patch (tools/mamelab/startwave.py): start-wave warp + peek --------------------
local START_WAVE = tonumber(os.getenv("MAME_RL_START_WAVE"))
local START_MEN  = tonumber(os.getenv("MAME_RL_START_MEN"))     -- $BDEC value to poke (nil = leave)
local WARP_SETTLE_FRAMES = 20     -- frames of uninterrupted play on wave 1 before the poke
local WARP_TIMEOUT_FRAMES = 1800  -- 30 s of game time; give up and reply anyway (python rejects)
local START_PHASE = (os.getenv("MAME_RL_START_PHASE") ~= "0")   -- randomise the next-free-man threshold (see below)
local warp_pending, warp_f, warp_stable, warp_poked = false, 0, 0, false

local function bcd_read(a, n)      -- n bytes of packed BCD, big endian -> integer
    local v = 0
    for i = 0, n - 1 do
        local b = mem:read_u8(a + i)
        v = v * 100 + (b >> 4) * 10 + (b & 15)
    end
    return v
end

local function bcd_write(a, n, v)
    for i = n - 1, 0, -1 do
        local d = v % 100
        v = (v - d) // 100
        mem:write_u8(a + i, (d // 10) * 16 + d % 10)
    end
end
'''

_WARP_FUNCS = '''-- ---- lab patch: warp state machine (runs one step per frame while state == "warp") -----
local function warp_begin()
    state = "warp"; warp_f = 0; warp_stable = 0; warp_poked = false
end

local function warp_tick()
    warp_f = warp_f + 1
    local wave = mem:read_u8(0xBDED)
    local gs = mem:read_u8(0x9859)
    if not warp_poked then
        -- wait until the game is in normal play on wave 1 (game_state 0, wave counter 1)
        if gs == 0 and wave == 1 then warp_stable = warp_stable + 1 else warp_stable = 0 end
        if warp_stable >= WARP_SETTLE_FRAMES then
            -- the game's own wave-clear task ($2A8D) advances the wave when no enemies
            -- remain: it does INC $BDED, then JSR $2B7C (the ROM's per-wave table lookup).
            mem:write_u8(0xBDED, START_WAVE - 1)
            if START_MEN then mem:write_u8(0xBDEC, START_MEN) end
            if START_PHASE then
                -- extra men come every 25,000 points ($BDE8-$BDEB = score needed for the next one, 4 BCD bytes).
                -- A natural game reaches wave N with a score at a random place between two thresholds; here the
                -- score is about 0, so put the next threshold a random 25..25,000 points (multiples of 25) ahead.
                rng_seed = (rng_seed * 1103515245 + 12345) % 2147483648
                bcd_write(0xBDE8, 4, bcd_read(0xBDE4, 4) + (math.floor(rng_seed / 128) % 1000 + 1) * 25)
            end
            for _, a in ipairs({0xBE68, 0xBE6E, 0xBE6F, 0xBE70, 0xBE71, 0x00ED}) do
                mem:write_u8(a, 0)
            end
            warp_poked = true
        end
    elseif wave == START_WAVE then
        checkpoint()                 -- reply to the reset; the wave transition is just starting
        return
    end
    if warp_f > WARP_TIMEOUT_FRAMES then checkpoint() end
end

'''


def _once(src, anchor, repl, what):
    n = src.count(anchor)
    if n != 1:
        raise RuntimeError(f"startwave patch: anchor for {what} found {n} times in the server Lua "
                           f"(expected 1); the original robotron_server.lua changed")
    return src.replace(anchor, repl)


def patch_server_lua(src):
    """Return the patched server source (see module docstring)."""
    src = _once(src, "local settle = 0\n", _DECLS, "declarations")
    src = _once(src, "        pending_reseed = RESEED and (idx == 0)   -- poke AFTER load settles (load is async)\n",
                "        pending_reseed = RESEED and (idx == 0)   -- poke AFTER load settles (load is async)\n"
                "        warp_pending = (START_WAVE ~= nil) and (idx == 0)\n", "reset hook")
    src = _once(src, "    elseif c == CMD_SAVE then\n",
                "    elseif c == 5 then\n"
                "        local a, n, t = b2 * 256 + b3, skip, {}\n"
                "        for i = 0, n - 1 do t[#t + 1] = string.char(mem:read_u8(a + i)) end\n"
                "        sock:write(table.concat(t))\n"
                "        return read_and_dispatch()\n"
                "    elseif c == CMD_SAVE then\n", "peek command")
    src = _once(src, "            checkpoint()  -- send loaded-state obs, read next\n",
                "            if warp_pending then\n"
                "                warp_pending = false\n"
                "                warp_begin()\n"
                "            else\n"
                "                checkpoint()  -- send loaded-state obs, read next\n"
                "            end\n", "loading hook")
    src = _once(src, "emu.register_frame_done(function()\n",
                _WARP_FUNCS + "emu.register_frame_done(function()\n", "warp functions")
    src = _once(src, '    elseif state == "loading" then\n',
                '    elseif state == "warp" then\n'
                '        warp_tick()\n'
                '        return\n'
                '    elseif state == "loading" then\n', "frame hook")
    return src


def write_patched_server(orig_path, dest_path):
    with open(orig_path) as f:
        src = f.read()
    with open(dest_path, "w") as f:
        f.write(patch_server_lua(src))
    return dest_path


def peek(bridge, addr, n):
    """Read n (<= 255) bytes of 6809 memory from a running patched server. Does not advance emulation."""
    assert 0 < n <= 255
    bridge._sock.sendall(bytes([CMD_PEEK, (addr >> 8) & 0xFF, addr & 0xFF, n]))
    return bridge._recv_exact(n)


def start_env(start_wave, start_lives=None):
    """Env vars the patched server reads. start_lives is the header value `lives` ($BDEC)
    wanted while playing the first wave (None = whatever the game has)."""
    e = {}
    if start_wave:
        e["MAME_RL_START_WAVE"] = str(int(start_wave))
        if start_lives is not None:
            e["MAME_RL_START_MEN"] = str(int(start_lives))
    return e
