#!/bin/bash
# Fetch Anton (SIL OFL 1.1) as TTF from the Google Fonts CSS API into assets/fonts/.
# Inter is expected from the system (Debian/Ubuntu: apt-get install fonts-inter) at /usr/share/fonts/opentype/inter/.
set -e
cd "$(dirname "$0")/.."
mkdir -p assets/fonts
url=$(curl -sS "https://fonts.googleapis.com/css?family=Anton" | grep -o 'https://[^)]*\.ttf' | head -1)
curl -sS -o assets/fonts/Anton.ttf "$url"
file assets/fonts/Anton.ttf
