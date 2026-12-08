"""Offline test of the recorder's "expect" action: serves a tiny local page, records two beats against it
(one figure present, one absent) and checks that exactly the absent one is reported. No Snowflake sign-in needed.
Usage: python3 test_expect.py   (needs playwright installed in a recording folder; pass its path as argv[1])"""
import functools, http.server, json, os, shutil, socketserver, subprocess, sys, tempfile, threading

S = os.path.dirname(os.path.abspath(__file__))
rec_dir = sys.argv[1] if len(sys.argv) > 1 else os.getcwd()
nm = os.path.join(rec_dir, "node_modules")
if not os.path.isdir(os.path.join(nm, "playwright")):
    sys.exit(f"playwright not found in {nm}; pass a recording folder that has it installed")

d = tempfile.mkdtemp()
open(os.path.join(d, "index.html"), "w", encoding="utf-8").write(
    '<html><head><meta charset="utf-8"></head><body><h1>Hello demo</h1><p>Revenu par visiteur 18,20 €</p></body></html>')


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


handler = functools.partial(Quiet, directory=d)
srv = socketserver.TCPServer(("127.0.0.1", 0), handler)
port = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()

v = "t"
json.dump({"app_url": f"http://127.0.0.1:{port}", "ready_text": "Hello demo", "title": "t"}, open(os.path.join(d, "recording.config.json"), "w"))
json.dump({"cookies": [], "origins": []}, open(os.path.join(d, "auth.json"), "w"))
json.dump([{"step": 1, "title": "t", "beats": [
    {"say": "x", "actions": [{"do": "navigate", "path": "/"}, {"do": "expect", "text": "18,20 €"}], "gap": 0.1},
    {"say": "y", "actions": [{"do": "expect", "text": "18,09 €", "timeout": 2000}], "gap": 0.1}]}], open(os.path.join(d, f"steps.{v}.json"), "w"))
os.makedirs(os.path.join(d, "out", v))
json.dump([{"id": f"s01_b0{i}", "step": 1, "beat": i, "file": "", "seconds": 0.3, "text": "x"} for i in (1, 2)],
          open(os.path.join(d, "out", v, "durations.json"), "w"))
os.symlink(nm, os.path.join(d, "node_modules"))
shutil.copy(os.path.join(S, "record.mjs"), d)
try:
    r = subprocess.run(["node", "record.mjs", v], cwd=d, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=300)
    out = r.stdout + r.stderr
    print("\n".join(l for l in out.splitlines() if "!" in l or "failed actions" in l))
    ok = "failed actions: 1" in out and '"18,09 €" but it is not on screen' in out and '"18,20 €" but' not in out
    print("SELF-TEST", "PASS" if ok else "FAIL")
    if not ok:
        print(out[-1200:])
finally:
    srv.shutdown()
    shutil.rmtree(d, ignore_errors=True)
sys.exit(0 if ok else 1)
