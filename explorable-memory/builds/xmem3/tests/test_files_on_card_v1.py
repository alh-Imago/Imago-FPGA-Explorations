"""'card' and 'erase' on an SD card that has a partition table, as one from a camera or PC would (no Verilog)."""
import contextlib, io, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)) + "/../card")
import xmem_host_v2 as x
mbr = bytearray(512); mbr[446+4] = 0x0C; mbr[454:458] = (8192).to_bytes(4, "little"); mbr[458:462] = (31116288).to_bytes(4, "little"); mbr[510:512] = b"\x55\xaa"
class Fake:
    S = {0: bytes(mbr)}; writes = []
    def __init__(s, p): pass
    def version(s): return "20261228", 24
    def wake(s): return dict(ready=1, logging=0)
    def read_sector(s, n): return s.S.get(n, b"\0" * 512)
    def write_sector(s, n, q): s.S[n] = q; s.writes.append(n)
x.Card = Fake; x.SimPort = lambda: None; ans = ["no"]; __builtins__.input = lambda *a: ans[0]
def run(c):
    sys.argv = ["x", c, "--sim"]; o = io.StringIO(); code = 0
    with contextlib.redirect_stdout(o):
        try: x.main()
        except SystemExit as e: code = e.code
    return code, o.getvalue()
c, o = run("card"); print(o); assert c == 3 and "type 0c, 15.9 GB" in o
assert run("erase")[0] == "Nothing was written." and not Fake.writes
ans[0] = "ERASE"; assert run("erase")[0] == 0 and Fake.writes == [65536]; assert run("card")[0] == 0; print("PASS")
