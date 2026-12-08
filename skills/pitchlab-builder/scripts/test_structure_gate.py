"""Self-test for the 3.2.1 structure gate: a tagged business script must pass, and pitchlab-demo-recorder's
extract_script.py must still parse tagged steps. Usage: python3 test_structure_gate.py (exit 1 on failure)."""
import os, subprocess, sys, tempfile
_SKILLS = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # folder holding the PitchLab skills

CHECK = os.path.join(_SKILLS, "pitchlab-builder/scripts/check_scripts.py")
EXTRACT = os.path.join(_SKILLS, "pitchlab-demo-recorder/scripts/extract_script.py")


def step(n, say, extra=""):
    return (f'<div class="demo-step"{extra}>\n<div class="step-header">Step {n}: t</div>\n'
            f'<div class="screen-action"><strong>ON SCREEN:</strong> x <em>[CLICK: Go]</em></div>\n'
            f'<div class="narration"><strong>SAY:</strong> "{say}"</div>\n<div class="timing">[Duration: ~1 min]</div>\n</div>\n')


body = (step(1, "Who they are. They make things.", ' data-kind="overview"')
        + step(2, "Where they work. <span class=\"glossary\">OEM: the brand that sells the finished product.</span>", ' data-kind="overview"')
        + step(3, "First use case, for the CFO.", ' data-kind="uc-intro" data-uc="UC1"')
        + step(4, "Here is the result on screen.")
        + step(5, "Second use case, for quality.", ' data-kind="uc-intro" data-uc="UC2"')
        + step(6, "And the second result."))
ok = True
with tempfile.TemporaryDirectory() as d:
    os.makedirs(os.path.join(d, "demo_scripts"))
    open(os.path.join(d, "BUILD_PLAN.md"), "w").write("| UC | Page |\n|---|---|\n| UC1 | /a |\n| UC2 | /b |\n")
    path = os.path.join(d, "demo_scripts", "demo_script_business.html")
    open(path, "w").write(f"<html><body>{body}</body></html>")
    r = subprocess.run([sys.executable, CHECK, "--structure-only"], cwd=d, capture_output=True, text=True)
    print(r.stdout.strip())
    ok &= r.returncode == 0 and "business: PASS" in r.stdout
    # drop one intro: must fail and name the missing use case
    open(path, "w").write(f"<html><body>{body.replace(' data-kind=\"uc-intro\" data-uc=\"UC2\"', '')}</body></html>")
    r = subprocess.run([sys.executable, CHECK, "--structure-only"], cwd=d, capture_output=True, text=True)
    ok &= r.returncode == 1 and "UC2" in r.stdout
    print("missing-intro case:", "fails as expected" if r.returncode == 1 else "DID NOT FAIL")
    open(path, "w").write(f"<html><body>{body}</body></html>")
    # executive: needs one leading overview step (company framing), nothing else
    exe = os.path.join(d, "demo_scripts", "demo_script_executive.html")
    open(exe, "w").write("<html><body>" + step(1, "Who they are, in two sentences.", ' data-kind="overview"') + step(2, "The result.") + "</body></html>")
    r = subprocess.run([sys.executable, CHECK, "--structure-only"], cwd=d, capture_output=True, text=True)
    ok &= r.returncode == 0 and "executive: PASS" in r.stdout
    open(exe, "w").write("<html><body>" + step(1, "Straight into the screen.") + "</body></html>")
    r = subprocess.run([sys.executable, CHECK, "--structure-only"], cwd=d, capture_output=True, text=True)
    ok &= r.returncode == 1 and "executive: FAIL" in r.stdout
    print("executive framing:", "pass and fail cases behave" if ok else "WRONG")
    os.remove(exe)
    out = os.path.join(d, "draft.json")
    r = subprocess.run([sys.executable, EXTRACT, path, out], capture_output=True, text=True)
    print("recorder parse:", r.stdout.strip())
    ok &= r.returncode == 0 and r.stdout.startswith("6 steps")
print("SELF-TEST", "PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
