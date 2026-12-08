#!/bin/bash
# Export every slide of a deck to PNG, then rasterize with PyMuPDF.
#
# Renderer, in order of preference:
#   1. Microsoft PowerPoint (best fidelity). PowerPoint is sandboxed, so the deck is copied into its
#      container folder and the PDF is written there.
#   2. LibreOffice, headless (if PowerPoint is not installed). Fonts and some effects can differ slightly.
#   3. A PDF the user exported themselves (Keynote: File > Export To > PDF; Google Slides: File > Download > PDF).
#      Pass the .pdf instead of the .pptx.
# Keynote is not driven by script: its AppleScript export hangs on imported PPTX files (AppleEvent timeout).
#
# Usage: export_pngs.sh <deck.pptx | deck.pdf> <out_dir> <python_with_pymupdf> [dpi]
# Writes <out_dir>/slide_01.png ... and prints the slide count.
set -euo pipefail

IN="$1"
OUT="$2"
PY="$3"
DPI="${4:-150}"
mkdir -p "$OUT"
PDF=""
CLEANUP=()

case "${IN##*.}" in
  pdf|PDF)
    PDF="$IN"
    echo "renderer: supplied PDF" >&2
    ;;
  *)
    if [ -d "/Applications/Microsoft PowerPoint.app" ]; then
      echo "renderer: Microsoft PowerPoint" >&2
      SANDBOX="$HOME/Library/Containers/com.microsoft.Powerpoint/Data"
      STEM="narrated_deck_export_$$"
      if cp "$IN" "$SANDBOX/$STEM.pptx" 2>/dev/null; then
        SRCDECK="$SANDBOX/$STEM.pptx"; PDF="$SANDBOX/$STEM.pdf"
        CLEANUP+=("$SANDBOX/$STEM.pptx" "$SANDBOX/$STEM.pdf")
      else
        # macOS privacy settings can block writing into PowerPoint's container folder:
        # open the deck where it is and save the PDF next to it instead.
        echo "container folder not writable; exporting next to the deck" >&2
        SRCDECK="$(cd "$(dirname "$IN")" && pwd)/$(basename "$IN")"
        PDF="${SRCDECK%.*}.export_$$.pdf"
        CLEANUP+=("$PDF")
      fi
      osascript <<EOF
with timeout of 600 seconds
tell application "Microsoft PowerPoint"
  open (POSIX file "$SRCDECK")
  delay 5
  save active presentation in (POSIX file "$PDF") as save as PDF
  close active presentation saving no
end tell
end timeout
EOF
      for i in $(seq 1 30); do [ -s "$PDF" ] && break; sleep 2; done
    else
      SOFFICE="$(command -v soffice || true)"
      [ -z "$SOFFICE" ] && [ -x "/Applications/LibreOffice.app/Contents/MacOS/soffice" ] && SOFFICE="/Applications/LibreOffice.app/Contents/MacOS/soffice"
      if [ -z "$SOFFICE" ]; then
        echo "No PowerPoint or LibreOffice found. Either run:" >&2
        echo "  python3 $(cd "$(dirname "$0")/../.." && pwd)/pitchlab-shared/setup_check.py slides --with-libreoffice" >&2
        echo "or export the deck to PDF yourself (Keynote: File > Export To > PDF; Google Slides: File > Download > PDF)" >&2
        echo "and rerun this script with the .pdf instead of the .pptx." >&2
        exit 3
      fi
      echo "renderer: LibreOffice ($SOFFICE); check one slide for font differences" >&2
      TMP="$(mktemp -d)"
      "$SOFFICE" --headless --norestore --convert-to pdf --outdir "$TMP" "$IN" < /dev/null > /dev/null
      PDF="$TMP/$(basename "${IN%.*}").pdf"
      CLEANUP+=("$TMP")
    fi
    ;;
esac

[ -f "$PDF" ] || { echo "PDF export failed: $PDF not found" >&2; exit 4; }

"$PY" - "$PDF" "$OUT" "$DPI" <<'EOF'
import sys
import pymupdf

pdf, out, dpi = sys.argv[1], sys.argv[2], int(sys.argv[3])
doc = pymupdf.open(pdf)
for i, page in enumerate(doc, 1):
    page.get_pixmap(dpi=dpi).save(f'{out}/slide_{i:02d}.png')
print(doc.page_count)
EOF

for f in "${CLEANUP[@]:-}"; do [ -n "$f" ] && rm -rf "$f"; done
