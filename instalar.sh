#!/bin/bash
set -eu
cd "$(dirname "$0")"
python3 -c 'import tkinter' || { echo "Instala python3-tk antes de continuar."; exit 1; }
home="${XDG_DATA_HOME:-$HOME/.local/share}"
app="$home/wuolahnt"
mkdir -p "$app" "$home/applications" "$home/icons/hicolor/256x256/apps"
cp apuntes.py logo.png icon.png iniciar.sh LEEME.md "$app/"
chmod +x "$app/iniciar.sh"
bash "$app/iniciar.sh" --help >/dev/null
cp icon.png "$home/icons/hicolor/256x256/apps/wuolahnt.png"
cat > "$home/applications/wuolahnt.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Wuolahn't
Comment=Limpia tus apuntes PDF de Wuolah
Exec="$app/iniciar.sh"
Icon=$app/icon.png
StartupWMClass=Wuolahnt
Terminal=false
Categories=Office;
Keywords=PDF;Wuolah;Apuntes;
EOF
if command -v update-desktop-database >/dev/null; then
    update-desktop-database "$home/applications" || true
fi
echo "Instalación terminada. Busca Wuolahn't en el menú de aplicaciones."
