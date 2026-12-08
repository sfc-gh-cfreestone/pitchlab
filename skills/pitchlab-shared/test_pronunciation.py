"""Self-test for the shared pronunciation module: French built-ins work without any project rules, English is unchanged.
Usage: python3 test_pronunciation.py (exit 1 on failure)."""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pronunciation as p  # noqa: E402

CASES = [
    ("fr", "Je vous montre 1 234 800 clients : +4 200 000 € de marge.", "1234800 clients : +4200000 €"),
    ("fr", "Votre objectif : 150 M€ cette année, 94,0 M€ engagés.", "150 millions d'euros cette année, 94 millions d'euros engagés"),
    ("fr", "62,4 M€ de CA à risque.", "62 virgule 4 millions d'euros"),
    ("fr", "l'IA prévoit −28 % de demande", "moins 28 %"),
    ("fr", "on estime l'abandon à 70-80 %.", "70 à 80 %"),
    ("fr", "la requête CL-2026-0181 part chez Danone", "CL 2026 0181"),
    ("fr", "un chiffre d'affaires de 90 Md€", "90 milliards d'euros"),
    ("en", "Quotes are 200–300 a month, worth £4.8M.", "200 to 300 a month, worth 4.8 million pounds"),
    ("en", "Job JOB-2026-0334 runs on the live production line.", "JOB 2026 0334 runs on the lyve production"),
]
ok = True
for lang, text, expect in CASES:
    got = p.speakable(text, [], lang)
    hit = expect in got
    ok &= hit
    print(("ok  " if hit else "FAIL"), lang, "|", got)
assert p.lang_of("fr-FR-VivienneMultilingualNeural") == "fr" and p.lang_of("en-US-AndrewMultilingualNeural") == "en" and p.lang_of("") == "en"
rows = p.audit([("s01", "We read the record.", True, "fr")])
ok &= not rows["HETERONYM"]  # English heteronym list never runs on French text
print("SELF-TEST", "PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
