"""links_v1.py (bridges, picker, live): the two ways to reach a design: the Kintex card over its JTAG cable, or the same whole chip in simulation (Verilator 5). Both speak through jtagport_v3 of the core repository, so session_v1.py sees no difference."""
import hashlib, os, shutil, subprocess, sys, tempfile, time
H = os.path.dirname(os.path.abspath(__file__)); B = os.path.join(H, "..")
CORE = os.environ.get("CORE") or next((p for p in (os.path.expanduser("~/Imago-Unicell-score/s-core"), "/home/claude/imago-unicell/s-core") if os.path.isdir(p)), ""); sys.path.insert(0, CORE)
class NoLink(Exception): pass
class Port:
    def open(s, scanner): import jtagport_v3 as jp; s.s = jp.JtagSerial("jtag", timeout=0.0, scanner=scanner)
    def write(s, b): s.s.write(bytes(b)); s.s.flush()
    def read(s): b = s.s.read(1); s.s.exchange(); return b + s.s.read(s.s.in_waiting)
class CardLink(Port):
    name = "card"
    def __init__(s, d):
        if not CORE: raise NoLink("the folder s-core of the core repository was not found; set CORE to it")
        import jtagport_v3 as jp
        sc = jp.FastOpenOcdScanner("jtag"); sc.cmd("irscan %s 0x23" % sc.tap); s.open(sc); s.t0 = time.monotonic()
    def now(s): return time.monotonic() - s.t0
    def close(s): s.s.close()
class SimLink(Port):
    name = "simulated chip"; tap = "sim"
    def __init__(s, d, texts=None, say=lambda t: None):
        """texts: {file: Verilog} in place of the generated files, for tests with planted faults"""
        if not CORE: raise NoLink("the folder s-core of the core repository was not found; set CORE to it")
        if not shutil.which("verilator"): raise NoLink("the simulated chip needs Verilator 5 and a C++ compiler; with nix: nix shell nixpkgs#verilator nixpkgs#gcc nixpkgs#gnumake -c python3 live_v1.py ...")
        T = {"%s_bridge.v" % d.name: d.bridge(), "%s_bench.v" % d.name: d.bench(), "%s_top.v" % d.name: d.top()}; T.update(texts or {}); F = [os.path.join(B, "tests/bscane2_dpi_v1.v"), os.path.join(CORE, "fpga/jtag_link_v2.v")] + [os.path.join(B, "blocks", f) for f in d.files()]; main = os.path.join(B, "tests/sim_main_v1.cpp")
        h = hashlib.sha256("".join([T[k] for k in sorted(T)] + [open(f).read() for f in F + [main]]).encode()).hexdigest()[:16]; base = os.environ.get("PICKER_SIM") or os.path.expanduser("~/.imago-picker/sim"); D = os.path.join(base, "%s_%s" % (d.name, h))
        if not os.path.exists(os.path.join(D, "Vsimtop")):
            say("making the simulated chip (once for each design, about a minute)"); os.makedirs(base, exist_ok=True); W = tempfile.mkdtemp(dir=base)
            for f, t in T.items(): open(os.path.join(W, f), "w").write(t)
            p = subprocess.run(["verilator", "-DTOP=%s_top" % d.name, "--cc", "--exe", "--build", "-j", "0", "-O3", "--x-assign", "0", "--x-initial", "0", "--noassert", "-CFLAGS", "-O2", "-Wno-fatal", "-Wno-lint", "-Wno-style", "--top-module", "simtop", "--Mdir", W] + F + [os.path.join(W, f) for f in T] + [main], capture_output=True, text=True)
            if p.returncode: shutil.rmtree(W); raise NoLink("the design does not compile:\n" + p.stderr[-1500:])
            shutil.rmtree(D, ignore_errors=True); os.rename(W, D)
        s.p = subprocess.Popen([os.path.join(D, "Vsimtop")], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1); s.clk = 0; s.hz = d.clock; s.clocks(1000); s.open(s)
    def ask(s, t):
        s.p.stdin.write(t + "\n"); s.p.stdin.flush(); a = s.p.stdout.readline().strip()
        if not a: raise NoLink("the simulation ended")
        return a
    def clocks(s, n): s.clk = int(s.ask("t %d" % n).split()[1])
    def cmd(s, c): return ""
    def scan(s, width, value): s.clocks(20000); return int(s.ask("s 4 %d %x" % (width, value)), 16)
    def now(s): return s.clk / s.hz
    def close(s):
        if s.p.poll() is None:
            try: s.p.stdin.write("q\n"); s.p.stdin.flush(); s.p.wait(5)
            except (OSError, subprocess.TimeoutExpired): s.p.kill()
