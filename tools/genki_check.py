"""Check the Shin Getter name gate on the CPU of a muted project test emulator.

Run after booting a disc: py -3.11 tools/genki_check.py --apply
The fixture constructs a player record in scratch RAM. The game itself writes
the name and difficulty and compares the saved name through its original BIOS call.
"""
import argparse
import struct

import difficulty
import gdbdbg


def check():
    d = gdbdbg.Dbg()
    g = d.g
    g.s.settimeout(40)
    arena = gdbdbg.SCRATCH
    state, handle, save, name = [arena + i for i in (0, 0x90, 0x100, 0x340)]
    end_init = arena + 0x380
    match, miss = 0x80055240, 0x80055384
    pending = difficulty.resident()[1]['pending_easy']
    def word(value):
        return struct.pack('<I', value)
    def resume():
        g.s.sendall(b'$c#63')
        g._recv_packet()
        return d.regs()
    active = {d.bp}
    def breakpoint(address, enabled=True):
        g.cmd(f'{"Z" if enabled else "z"}0,{address:x},4')
        if enabled:
            active.add(address)
        else:
            active.discard(address)
    snapshot = None
    try:
        breakpoint(d.bp, False)
        breakpoint(gdbdbg.DRAWSYNC)
        while True:
            regs = resume()
            if regs[37] == gdbdbg.DRAWSYNC and regs[32] & 5:
                break
        breakpoint(gdbdbg.DRAWSYNC, False)
        key = 'げんき'.encode('cp932')
        assert g.read(0x80082E90, 7) == key + b'\0'
        snapshot = g.read(arena, 0x400), g.read(pending, 4)
        for stop in (end_init, match, miss):
            breakpoint(stop)
        for easy in (False, True):
            for sex in (0, 1):
                for spelling in ('げんき', 'げん', 'げんきん', 'Fine'):
                    typed = spelling.encode('cp932') + b'\0'
                    g.write(arena, bytes(0x400))
                    g.write(state + 0x84, word(handle))
                    g.write(handle, word(save))
                    g.write(save, struct.pack('<H', 0x1A70))
                    g.write(pending, word(0x8000 if easy else 0))
                    g.write(name, typed)
                    # The saved copy of the player record begins at +0xB0.
                    for reg, val in [(4, save+0xB0), (5, name), (6, sex),
                                     (7, 2), (29, arena+0x400), (31, end_init),
                                     (37, 0x8005D674)]:
                        d.setreg(reg, val)
                    assert resume()[37] == end_init
                    assert g.read(save+0xB4, len(typed)) == typed
                    assert int.from_bytes(g.read(save+0xB0, 2), 'little') == (2 | sex*4 | easy*0x8000)
                    d.setreg(16, state)
                    d.setreg(37, 0x80055214)
                    assert resume()[37] == (match if spelling == 'げんき' else miss)
        print('PASS: 16 native name-gate cases across both protagonist choices and difficulties.')
    finally:
        for stop in list(active):
            breakpoint(stop, False)
        if snapshot:
            g.write(arena, snapshot[0])
            g.write(pending, snapshot[1])
            for reg in [*range(1,32),33,34,37]:
                d.setreg(reg, regs[reg])
        d.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    if parser.parse_args().apply:
        check()
    else:
        print('Dry run. Boot the muted project emulator and pass --apply to check the name gate.')
