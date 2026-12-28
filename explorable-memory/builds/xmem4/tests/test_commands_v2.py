"""Types the everyday commands (card, erase, log, stop, runs, at, show) against one simulated board that keeps running between them."""
import contextlib, io, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)) + "/../card")
import xmem_host_v3 as x
port = x.SimPort(); x.SimPort = lambda: port; answer = [""]; __builtins__.input = lambda *a: answer[0]
def run(*a):
    sys.argv = ["x", *a, "--sim"]; o = io.StringIO(); code = 0
    with contextlib.redirect_stdout(o):
        try: x.main()
        except SystemExit as e: code = e.code
    print("$ %s  ->  %s\n%s" % (" ".join(a), code, "\n".join("   " + l for l in o.getvalue().splitlines()[:9]))); return code, o.getvalue()
assert run("card")[0] == 3
assert "not been made ready" in str(run("log")[0])
answer[0] = "yes"; assert run("erase")[0] == "Nothing was written."; assert run("card")[0] == 3
answer[0] = "ERASE"; assert run("erase")[0] == 0; assert run("card")[0] == 0
assert run("log")[0] == 0; port.sleep(3); assert "logging now" in run("log")[0]; assert "logging now" in str(run("erase")[0])
c, o = run("stop"); assert c == 0 and " 0 rows lost" in o
c, o = run("runs"); assert c == 0 and len(o.splitlines()) == 2
c, o = run("at", "1", "1.5"); assert c == 0 and o.count("sensor") == 8
E = x.own_sensors(1500); W = x.wanted(E, 1500)
assert 'sensor 7   nothing stored by then' in o
for l in o.splitlines()[:7]: f = l.split(); s = int(f[1]); assert W[s][-1] == (round(float(f[4]) * 1000), int(f[2])), l
assert run("show", "1", "0")[0] == 0; assert "runs 1 to 1" in run("at", "2", "1")[0]
c, o = run("speed", "0.02"); assert c == 0 and "RESULT" in o
port.p.kill(); print("PASS")
