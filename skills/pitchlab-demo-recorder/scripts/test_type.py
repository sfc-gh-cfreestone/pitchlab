"""Offline test of the recorder's "type" action and "optional" flag: serves a tiny local page with an input (found by placeholder) and a
textarea (filled with "paste"), copies what is typed into visible text, and checks both copies appear (via "expect").
No Snowflake sign-in needed.
Usage: python3 test_type.py <recording folder with playwright installed>"""
import functools, http.server, json, os, shutil, socketserver, subprocess, sys, tempfile, threading

S = os.path.dirname(os.path.abspath(__file__))
rec_dir = sys.argv[1] if len(sys.argv) > 1 else os.getcwd()
nm = os.path.join(rec_dir, "node_modules")
if not os.path.isdir(os.path.join(nm, "playwright")):
    sys.exit(f"playwright not found in {nm}; pass a recording folder that has it installed")

d = tempfile.mkdtemp()
open(os.path.join(d, "index.html"), "w", encoding="utf-8").write(
    '<html><head><meta charset="utf-8"></head><body><h1>Hello demo</h1>'
    '<p style="display:none">Lead ready</p><p>Lead ready</p>'
    '<input placeholder="e.g. EVRI, Transport for London" oninput="document.getElementById(\'a\').textContent=\'Name: \'+this.value">'
    '<textarea placeholder="Paste your notes here" oninput="document.getElementById(\'b\').textContent=\'Notes: \'+this.value"></textarea>'
    '<p id="a"></p><p id="b"></p></body></html>')


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


srv = socketserver.TCPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=d))
port = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()

v = "t"
json.dump({"app_url": f"http://127.0.0.1:{port}", "ready_text": "Hello demo", "title": "t"},
          open(os.path.join(d, "recording.config.json"), "w"))
json.dump({"cookies": [], "origins": []}, open(os.path.join(d, "auth.json"), "w"))
json.dump([{"step": 1, "title": "t", "beats": [
    {"say": "x", "actions": [{"do": "navigate", "path": "/"},
                             {"do": "waitText", "text": "Lead ready", "timeout": 3000},  # a hidden copy comes first
                             {"do": "waitText", "any": ["Never shown", "Hello demo"], "timeout": 3000},
                             {"do": "type", "placeholder": "e.g. EVRI", "value": "ASDA"},
                             {"do": "expect", "text": "Name: ASDA"}], "gap": 0.1},
    {"say": "y", "actions": [{"do": "click", "role": "button", "text": "Generate anyway", "optional": True},
                             {"do": "type", "placeholder": "Paste your notes", "value": "Fresh food waste is the top cost issue.", "paste": True},
                             {"do": "expect", "text": "Notes: Fresh food waste is the top cost issue."}], "gap": 0.1}]}],
          open(os.path.join(d, f"steps.{v}.json"), "w"))
os.makedirs(os.path.join(d, "out", v))
json.dump([{"id": f"s01_b0{i}", "step": 1, "beat": i, "file": "", "seconds": 0.3, "text": "x"} for i in (1, 2)],
          open(os.path.join(d, "out", v, "durations.json"), "w"))
os.symlink(nm, os.path.join(d, "node_modules"))
shutil.copy(os.path.join(S, "record.mjs"), d)
try:
    r = subprocess.run(["node", "record.mjs", v], cwd=d, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=300)
    out = r.stdout + r.stderr
    ok = "failed actions: 0" in out
    print(out[-1500:])
    print("SELF-TEST", "PASS" if ok else "FAIL")
    sys.exit(0 if ok else 1)
finally:
    srv.shutdown()
    shutil.rmtree(d, ignore_errors=True)
