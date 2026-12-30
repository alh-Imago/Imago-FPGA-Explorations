#!/usr/bin/env python3
"""builder_v1.py SPEC.json [--test] [--no-load] [--no-open] [--again]: from the description of a chip of joined wirefabs with lines to the running design, in one go:
  1. checks the description   2. writes the Verilog   3. builds it with Vivado   4. ONLY if timing is met: loads it into the card (SRAM, never the flash)   5. opens the live page on the card
  --test      runs the card test before the page opens; if it fails, the page does not open
  --no-load   stops after the build          --no-open   does not open the page          --again   builds even if this version is built already
A version that is built already, with timing met, is not built again. Needs: Vivado (VIVADO_SETTINGS = path of settings64.sh if it is not found), nix for openFPGALoader and OpenOCD, the core repository.
What it does with programs: it starts Vivado, openFPGALoader and OpenOCD and nothing else, and deletes nothing but the old result of the same design."""
import glob, json, os, shutil, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, "live")]
import steps_v1 as ST, links_v2 as L
class Stop(Exception): pass
def say(t): print("\n== " + t, flush=True)
def run(cmd, what, cwd=None):
    try: rc = subprocess.run(cmd, cwd=cwd).returncode
    except OSError as e: raise Stop("%s can not be started: %s" % (what, e))
    except KeyboardInterrupt: raise Stop("%s stopped by hand" % what)
    return rc
def vivado():
    f = [os.environ["VIVADO_SETTINGS"]] if os.environ.get("VIVADO_SETTINGS") else sorted(glob.glob("/media/*/*/Xilinx/*/Vivado/settings64.sh")) + sorted(glob.glob("/opt/Xilinx/*/Vivado/settings64.sh")) + sorted(glob.glob("/tools/Xilinx/*/Vivado/settings64.sh"))
    f = [x for x in f if os.path.isfile(x)]
    if not f: raise Stop("Vivado was not found. Is the disk with Xilinx mounted? Otherwise set VIVADO_SETTINGS to the path of settings64.sh")
    return f[-1]
def nix(package, cmd): 
    if not shutil.which("nix"): raise Stop("nix was not found; it is needed for %s" % cmd[0])
    return ["nix", "shell", "nixpkgs#" + package, "-c"] + cmd
def main():
    a = sys.argv[1:]; f = [x for x in a if x[0] != "-"]
    if len(f) != 1 or set(a) - set(f) - {"--test", "--no-load", "--no-open", "--again"}: print(__doc__); return 2
    spec = os.path.abspath(f[0])
    try:
        say("1. the description")
        try: st = L.S2.Stack(json.load(open(spec)))
        except (L.S2.Wrong, OSError, ValueError) as e: raise Stop("not possible: %s" % e)
        [print("   %-12s %-7s %s" % (x["step"], x["state"], x["text"])) for x in ST.steps(st)]; t = ST.timing(st); have = t and t[0] and t[2] == ST.mark(st); bit = os.path.join(ST.out(st.name), st.name + ".bit")
        if have and "--again" not in a: say("2, 3. this version is built already: %s" % t[1])
        else:
            say("2. the Verilog"); src = os.path.join(ST.DATA(), st.name, "verilog"); shutil.rmtree(src, ignore_errors=True)
            if run([sys.executable, os.path.join(ST.STACK, "build/gen_stack_v2.py"), spec, src], "the generator"): raise Stop("the Verilog could not be written")
            v = vivado(); say("3. Vivado (%s). This takes a while" % v); d = os.path.join(ST.DATA(), st.name, "vivado"); os.makedirs(d, exist_ok=True); [os.remove(x) for x in (bit, os.path.join(ST.out(st.name), "timing_result.txt")) if os.path.exists(x)]
            run(["bash", "-c", 'source "$1" && shift && exec vivado "$@"', "bash", v, "-mode", "batch", "-source", os.path.join(ST.STACK, "build/run_vivado_v2.tcl"), "-tclargs", src, st.name], "Vivado", d); t = ST.timing(st)
            if not t or t[2] != ST.mark(st): raise Stop("the build did not come to an end. Look at the messages of Vivado above; its log is in %s" % d)
            if not t[0]: raise Stop("TIMING IS NOT MET: %s. Nothing is loaded. The design must be made smaller or slower" % t[1])
            say("timing is met: %s" % t[1])
        if "--no-load" in a: return 0
        say("4. loading it into the card (SRAM only)")
        if run(nix("openfpgaloader", ["openFPGALoader", "-c", "ft232", bit]), "openFPGALoader"): raise Stop("it could not be loaded. Is the card on, and its cable in?")
        core = L.CORE or None
        if "--test" in a:
            say("the card test")
            if run(nix("openocd", ["python3", os.path.join(ST.STACK, "card/wfstk2_card_v1.py"), spec]), "the card test", core): raise Stop("the card test failed; see above")
        if "--no-open" in a: return 0
        say("5. the live page"); return run(nix("openocd", ["python3", os.path.join(HERE, "live_v3.py"), spec, "--card"]), "the live page", core)
    except Stop as e: print("\nSTOPPED: %s" % e, flush=True); return 1
if __name__ == "__main__": sys.exit(main())
