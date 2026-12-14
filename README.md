# Wuolahn't para Linux

Descomprime el ZIP y abre una terminal dentro de Wuolahnt. En Debian o Ubuntu instala los requisitos y después ejecuta el instalador con tu usuario habitual.

```bash
sudo apt install python3 python3-tk python3-venv
bash instalar.sh
```

Busca **Wuolahn't** en el menú de aplicaciones. También puedes abrir la ventana sin instalar el acceso del menú con `bash iniciar.sh`. En otras distribuciones necesitas Python 3.10 o posterior, Tkinter y venv. El instalador descarga tkinterdnd2 y PyMuPDF en un entorno virtual si faltan. Para actualizar, ejecuta de nuevo instalar.sh desde la carpeta nueva con la aplicación cerrada. Tus PDF se procesan localmente.

## Arrastrar y soltar

Suelta un PDF en la ventana para revisarlo. También puedes usar Abrir PDF. Pulsa Conservar para recuperar una página marcada para eliminar. Desmarca Ver resultado y arrastra sobre la vista original para recortar manualmente. Pulsa Guardar para elegir el destino.

Suelta una carpeta o usa Abrir carpeta. Se incluyen todos los PDF de esa carpeta cuyo nombre empieza por wuolah seguido de un separador, sin distinguir mayúsculas. Se excluyen subcarpetas y enlaces simbólicos. También puedes soltar varios PDF explícitos o varias carpetas. Revisa la lista y pulsa Limpiar todos. El lote elimina la primera página de cada PDF. Un doble clic sobre un error muestra el motivo.

- Guardar en «limpio» crea la subcarpeta junto a cada original. Si un nombre está ocupado añade un número.
- Sustituir originales pide confirmación y no deja copia de seguridad. Quita los prefijos wuolah-free-, wuolah-premium- y wuolah- en la misma carpeta, igual que al guardar una copia. Si el destino existe, conserva el original. En discos sin soporte para enlaces duros puede fallar el cambio de nombre. Usa limpio en ese caso. Los archivos sin prefijo de Wuolah mantienen su nombre. Evita procesarlos dos veces porque se quitaría otra página.

**Restaurar** recupera el contenido previo cuando reconoce las capas de Wuolah. **Recortar** limita la zona visible y deja los datos ocultos en el PDF. La detección de anuncios completos combina imagen, enlace y cantidad de texto. Revisa el resultado, especialmente en documentos escaneados, de una sola página o con formatos nuevos. No hay OCR. Pueden perderse enlaces, anotaciones, formularios y marcadores. No se admiten archivos con contraseña.

## Terminal

Desde la carpeta descomprimida puedes ejecutar los siguientes ejemplos.

```bash
bash iniciar.sh --simular ~/Descargas
bash iniciar.sh ~/Descargas
bash iniciar.sh --conservar-portada -o ~/Documentos "archivo.pdf"
```

Sin destino explícito, las copias se guardan en limpio junto a los originales. La opción --sustituir reemplaza sin confirmación en terminal. Se incluye pruebas.py para ejecutar con el intérprete que tenga PyMuPDF y la ruta al PDF original wuolah-free-chuletaexamenmpi.pdf como argumento.

## Desinstalación

En la carpeta de datos de tu usuario (normalmente ~/.local/share), elimina la carpeta wuolahnt, el acceso applications/wuolahnt.desktop y el icono icons/hicolor/256x256/apps/wuolahnt.png. Los documentos se guardan por separado.
