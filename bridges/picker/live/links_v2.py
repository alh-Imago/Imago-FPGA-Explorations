"""links_v2.py (bridges, picker, live): the ways to a chip of joined wirefabs with lines (wirefab-stack, gen_stack_v2): the Kintex card, or the whole chip in simulation. The session (session_v1.py) works with it as with a bridge alone: settings and reports are changed over between the names {group, channel} of the chip and the numbers the session knows.
On connecting, the PC loads the tables of the wirefabs; the chip does not keep them without power."""
import hashlib, os, shutil, subprocess, sys, tempfile, time
import links_v1 as L1
from links_v1 import NoLink, CORE
H = os.path.dirname(os.path.abspath(__file__)); K = os.path.normpath(os.path.join(H, "../../../wirefab-stack/builds")); sys.path[:0] = [os.path.join(K, "wfstk2/build"), os.path.join(K, "wfstk1/card"), os.path.join(K, "wfstk1/build")]
sys.path[:0] = [os.path.join(K, "wfstk3/build"), os.path.join(K, "wfstk3/card")]
import gen_stack_v2 as S2, gen_stack_v3 as S3
def rich(c): return "score" in c or "memory" in c                               # a chip of build wfstk3
def stack(c):
    if "copies" in c: sys.path.insert(0, os.path.join(K, "wfstk4/build")); import gen_stack_v4 as S4; return S4.Stack(c)      # a chip of build wfstk4
    return (S3 if rich(c) else S2).Stack(c)
class Lines:
    """what both ways share"""
    def start(s, st, scanner):
        import jtagport_v3 as jp, wfstk_card_v1 as W
        s.st = st; s.W = W; s.part = b""; s.sent = 0; own = jp.FastOpenOcdScanner; jp.FastOpenOcdScanner = lambda *a: scanner
        class Chip(W.Chip):
            PAUSE = s.PAUSE
            def poll(c): c.p.timeout = 0.0; c.p.exchange(); W.Chip.poll(c)
        s.score = s.mem = None
        if "copies" in st.c: raise NoLink("the live page does not know the splitter yet (build wfstk4)")
        try:
            s.chip = Chip(st.c); sh = s.chip.g.sc.sh
            if rich(st.c):
                import score_setup_v1 as SS
                if s.name != "card": SS.WAIT = lambda t: s.clocks(1000000 if t > 0.25 else 50000)
                else: SS.WAIT = time.sleep
                if st.sgroup is not None: s.score = SS.Score(sh)
                s.chip.setup()
                if s.score: s.score.table(s.chip, st.jobs)
                s.chip.put(b"T\7"); s.mem = SS.Memory(sh, st.rows); s.chip.on = (1 << len(st.c["stages"]) + 1) - 1; s.chip.put(b"E" + bytes([s.chip.on]))
            else: s.chip.setup()
        except W.Fail as e: raise NoLink(str(e))
        finally: jp.FastOpenOcdScanner = own
        s.s = jp.JtagSerial("jtag", timeout=0.0, scanner=W.View(sh, 0x22 if rich(st.c) else 0x02)); s.chip.rec = []
    def write(s, b):
        b = bytes(b)
        if len(b) == 5 and b[0] == 75: b = b"".join(bytes([75, k, a, v & 255, v >> 8]) for k, a, v in s.st.setting(b[1], b[2], b[3] | b[4] << 8))
        s.s.write(b); s.s.flush()
    def read(s):
        b = s.s.read(1); s.s.exchange(); b = s.part + b + s.s.read(s.s.in_waiting); s.part = b[len(b) & ~1:]; o = b""
        try:
            for k, x in zip(b[0::2], b[1::2]): o += bytes(s.st.pair(k, x))
        except KeyError: raise NoLink("a report names a buffer and a channel that do not belong together")
        return o
    def word(s, w): s.chip.put(b"D" + w.to_bytes(4, "big"))
    def memory(s):
        """takes the full blocks out of the chip's memory; True if there was one"""
        try: return s.mem is not None and s.mem.take()
        except s.W.Fail as e: raise NoLink(str(e))
    def words(s): s.chip.poll(); r, s.chip.rec = s.chip.rec, []; return r
class CardLink(Lines):
    name = "card"; PAUSE = 0.02
    def __init__(s, st):
        if not CORE: raise NoLink("the folder s-core of the core repository was not found; set CORE to it")
        import jtagport_v3 as jp
        s.t0 = time.monotonic(); s.sc = jp.FastOpenOcdScanner("jtag")
        try: s.start(st, s.sc)
        except BaseException: s.sc.close(); raise
    def now(s): return time.monotonic() - s.t0
    def close(s): s.sc.close()
class SimLink(Lines):
    name = "simulated chip"; tap = "sim"; PAUSE = 0.0; CH = {0x02: 1, 0x03: 2, 0x22: 3, 0x23: 4}
    def __init__(s, st, say=lambda t: None, exe=None):
        if not CORE: raise NoLink("the folder s-core of the core repository was not found; set CORE to it")
        exe = exe or s.compile(st, say); s.p = subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1); s.clk = 0; s.ch = 2; s.step = 300; s.clocks(200000 if rich(st.c) else 1000); say("loading the tables of the wirefabs")
        try: s.start(st, s)
        except BaseException: s.close(); raise
        s.step = 2000                                                            # from here on: 40 us of chip time for each look
    @staticmethod
    def compile(st, say):
        if not shutil.which("verilator"): raise NoLink("the simulated chip needs Verilator 5 and a C++ compiler; with nix: nix shell nixpkgs#verilator nixpkgs#gcc nixpkgs#gnumake -c python3 live_v3.py ...")
        base = os.environ.get("PICKER_SIM") or os.path.expanduser("~/.imago-picker/sim"); os.makedirs(base, exist_ok=True); W = tempfile.mkdtemp(dir=base); src = os.path.join(W, "src"); T = os.path.join(K, "wfstk3/tests" if rich(st.c) else "wfstk2/tests")
        try:
            names = st.write(src); [shutil.copy(f, src) for f in st.files()]; S2.V1.gather(src); F = [os.path.join(T, "bscane2_dpi_v1.v")] + sorted(os.path.join(src, f) for f in os.listdir(src) if f.endswith(".v"))
            h = hashlib.sha256(b"".join(open(f, "rb").read() for f in F + [os.path.join(T, "sim_main_v1.cpp")])).hexdigest()[:16]; D = os.path.join(base, "%s_%s" % (st.name, h)); exe = os.path.join(D, "obj/Vsimtop")
            if os.path.exists(exe): return exe
            say("making the simulated chip: once for each design, about 4 minutes")
            p = subprocess.run(["verilator", "-DTOP=%s_top" % st.name, "--cc", "--exe", "--build", "-j", "0", "-O3", "--x-assign", "0", "--x-initial", "0", "--noassert", "-CFLAGS", "-O2", "-Wno-fatal", "-Wno-lint", "-Wno-style", "-Wno-MULTIDRIVEN", "--top-module", "simtop", "--Mdir", os.path.join(W, "obj"), "-I" + src] + F + [os.path.join(T, "sim_main_v1.cpp")], capture_output=True, text=True)
            if p.returncode: raise NoLink("the design does not compile:\n" + p.stderr[-1500:])
            shutil.rmtree(D, ignore_errors=True); os.rename(W, D); return exe
        finally: shutil.rmtree(W, ignore_errors=True)
    def ask(s, t):
        try: s.p.stdin.write(t + "\n"); s.p.stdin.flush(); a = s.p.stdout.readline().strip()
        except OSError: a = ""
        if not a: raise NoLink("the simulation ended")
        return a
    def clocks(s, n): s.clk = int(s.ask("t %d" % n).split()[1])
    def cmd(s, c): s.ch = s.CH[int(c.split()[-1], 16)]; return ""
    def scan(s, width, value): s.clocks(s.step); return int(s.ask("s %d %d %x" % (s.ch, width, value)), 16)
    def now(s): return s.clk / 50e6
    def close(s):
        if s.p.poll() is None:
            try: s.p.stdin.write("q\n"); s.p.stdin.flush(); s.p.wait(5)
            except (OSError, subprocess.TimeoutExpired): s.p.kill()
