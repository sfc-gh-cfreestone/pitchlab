"""Self-test for the shared pronunciation module: every language pack works without any project rules, English is unchanged,
and languages without a pack never get English words.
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
    ("de", "Umsatz 4,8 Mio. € und 1.234.800 Kunden", "4 Komma 8 Millionen Euro und 1234800 Kunden"),
    ("de", "70-80 % B2B, ±2", "70 bis 80 % B2B, plus minus 2"),
    ("es", "Ingresos de 4,8 M€, 200–300 al mes", "4 coma 8 millones de euros, 200 a 300 al mes"),
    ("it", "Fatturato 94,0 M€", "94 milioni di euro"),
    ("pt", "Receita de €4,8M", "4 vírgula 8 milhões de euros"),
    ("nl", "Omzet 4,8 mln € en 10-20 %", "4 komma 8 miljoen euro en 10 tot 20 %"),
    ("pl", "Przychód 4,8 mln zł i 1 234 800 klientów, 70-80 %", "4 przecinek 8 milionów złotych i 1234800 klientów, 70 do 80 %"),
    ("sv", "Intäkter 4,8 milj. kr och 10-20 %, 5 kronor", "4 komma 8 miljoner kronor och 10 till 20 %, 5 kronor"),
    ("da", "Omsætning 4,8 mio. kr. og 1.234.800 kunder", "4 komma 8 millioner kroner og 1234800 kunder"),
    ("no", "Inntekter 4,8 mill. kr, 10-20 %", "4 komma 8 millioner kroner, 10 til 20 %"),
    ("fi", "Liikevaihto 4,8 milj. € ja 70–80 %", "4 pilkku 8 miljoonaa euroa ja 70–80 %"),
    ("tr", "Gelir ₺4,8M ve 1.234.800 müşteri, 70-80 %, −28 %", "4 virgül 8 milyon lira ve 1234800 müşteri, 70 ile 80 %, eksi 28 %"),
    ("de", "Ein 5 MB Export", "Ein 5 MB Export"),
    ("he", "\u200fהכנסות של ₪4.8M, 70-80%, −28%", "הכנסות של 4.8 מיליון שקלים, 70 עד 80%, מינוס 28%"),
    ("he", "ההוצאה ירדה ב−28%", "ירדה במינוס 28%"),
    ("ar", "إيرادات 4.8M $ و 70-80%", "إيرادات 4.8 مليون دولار و 70 إلى 80%"),
    ("ja", "売上 $4.8M 200–300", "売上 $4.8M 200–300"),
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
rows = p.audit([("s01", "נציג את Snowflake ואת Dynamic Tables.", True, "he")])
ok &= {"Snowflake", "Dynamic", "Tables"} <= {r[1] for r in rows["NAME"]}  # English terms in Hebrew narration are flagged
assert p.lang_of("nb-NO-PernilleNeural") == "no" and p.lang_of("he-IL-HilaNeural") == "he" and p.lang_of("ar-SA-HamedNeural") == "ar"
print("SELF-TEST", "PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
