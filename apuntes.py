#!/usr/bin/env python3
"""Limpieza local de apuntes de Wuolah."""
import argparse
import os
import re
import sys
import tempfile
import shutil
from pathlib import Path
from dataclasses import dataclass
try:
    import pymupdf as pdf
except ImportError:
    import fitz as pdf

KEEP, DROP, RESTORE, CROP = "Conservar", "Eliminar", "Restaurar", "Recortar"
TRACK = re.compile(r"^https?://(?:[\w-]+\.)*(?:wlh\.es|wuolah\.(?:com|es))/", re.I)
PREFIX = re.compile(r"^wuolah[ _.-]+(?:(?:free|premium)(?:[ _.-]+|$))?", re.I)


@dataclass
class Plan:
    action: str
    reason: str
    streams: tuple = ()
    clip: object = None


def analyze(p):
    if p.number == 0:
        return Plan(DROP, "Portada")
    links = [a["from"] for a in p.get_links() if TRACK.match(a.get("uri") or "")]
    text = p.get_text()
    known = bool(links) or "Queda permitida la impresión en su totalidad" in text
    if not known:
        return Plan(KEEP, "Sin patrón reconocido")
    rect = p.rect
    area = rect.get_area()
    images = [(pdf.Rect(i["bbox"]) * p.rotation_matrix) & rect for i in p.get_image_info()]
    if (any((r & rect).get_area() > .83 * area for r in links)
            and any(r.get_area() > .83 * area for r in images)
            and sum(c.isalnum() for c in text) < 15):
        return Plan(DROP, "Anuncio completo")
    # pdf-lib anida el contenido previo entre dos flujos q y Q independientes.
    doc = p.parent
    ids = p.get_contents()
    if len(ids) >= 5:
        for i, x in enumerate(ids[:40]):
            if doc.xref_stream(x).strip() != b"q" or i < 1:
                continue
            if not all(re.fullmatch(rb"q\s+(?:[-+0-9.eE]+\s+){6}cm", doc.xref_stream(k).strip())
                       for k in ids[:i]):
                break
            depth = 1
            for j in range(i+1, len(ids)):
                op = doc.xref_stream(ids[j]).strip()
                depth += int(op == b"q") - int(op == b"Q")
                if not depth:
                    original = tuple(ids[i+1:j])
                    tail = b" ".join(doc.xref_stream(k)[:2048] for k in ids[j+1:])
                    if (original and any(doc.xref_stream(k).strip() for k in original)
                            and (b"/Inter" in tail or b"/Image-" in tail)):
                        return Plan(RESTORE, "Capas de Wuolah", original)
                    break
            break
    # Si el PDF se ha reescrito, buscar franjas periféricas clicables.
    clip = pdf.Rect(rect)
    w, h = rect.width, rect.height
    if not p.rotation:
        for r in images:
            if not any((r & l).get_area() > .65*r.get_area() for l in links):
                continue
            if r.width > .62*w and .035*h < r.height < .25*h:
                if r.y0 < .03*h:
                    clip.y0 = max(clip.y0, r.y1)
                elif r.y1 > .97*h:
                    clip.y1 = min(clip.y1, r.y0)
            if r.height > .62*h and .035*w < r.width < .25*w:
                if r.x0 < .03*w:
                    clip.x0 = max(clip.x0, r.x1)
                elif r.x1 > .97*w:
                    clip.x1 = min(clip.x1, r.x0)
        for r in links:
            if r.width > .7*w and r.y0 > .88*h and r.height > .012*h:
                clip.y1 = min(clip.y1, r.y0)
    if clip != rect:
        return Plan(CROP, "Revisar márgenes", clip=clip)
    return Plan(KEEP, "Revisar formato")


def page_copy(src, n, plan):
    tmp = pdf.open()
    tmp.insert_pdf(src, from_page=n, to_page=n, links=False, annots=False)
    p = tmp[0]
    if plan.action == RESTORE:
        before = src[n].get_contents()
        after = p.get_contents()
        if len(before) != len(after):
            raise ValueError(f"No se pudo restaurar la página {n+1}")
        ids = dict(zip(before, after))
        tmp.xref_set_key(p.xref, "Contents", "["+" ".join(f"{ids[x]} 0 R" for x in plan.streams)+"]")
        p = tmp.reload_page(p)
        if not p.get_bboxlog():
            raise ValueError(f"La página {n+1} quedaría vacía. Elige Conservar.")
        p.clean_contents()
    elif plan.action == CROP:
        box = plan.clip * p.derotation_matrix
        offset = p.cropbox.tl
        p.set_cropbox(box + (offset.x, offset.y, offset.x, offset.y))
    return tmp


def export(src, plans, folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    name = PREFIX.sub("", Path(src.name).stem).strip() or "apuntes"
    with pdf.open() as out:
        for i, plan in enumerate(plans):
            if plan.action == DROP:
                continue
            if plan.action == KEEP:
                out.insert_pdf(src, from_page=i, to_page=i)
            else:
                with page_copy(src, i, plan) as one:
                    out.insert_pdf(one)
        if not len(out):
            raise ValueError("Selecciona al menos una página para conservar.")
        with tempfile.TemporaryDirectory(dir=folder) as temp:
            path = Path(temp)/"copia.pdf"
            out.save(str(path), garbage=4, deflate=True)
            with pdf.open(str(path)) as check:
                if len(check) != len(out):
                    raise ValueError("No se pudo verificar la copia.")
            index = 1
            while True:
                dest = folder / (name + (f" ({index})" if index > 1 else "") + ".pdf")
                try:
                    handle = dest.open("xb")
                except FileExistsError:
                    index += 1
                    continue
                try:
                    with handle, path.open("rb") as f:
                        shutil.copyfileobj(f, handle)
                except BaseException:
                    dest.unlink()
                    raise
                return dest


def inspect_file(path):
    doc = pdf.open(str(path))
    if not doc.is_pdf or doc.needs_pass:
        doc.close()
        raise ValueError("Se necesita un PDF sin contraseña.")
    doc.original_stat = Path(path).stat()
    return doc


def save_result(src, plans, replace=False, output=None):
    original = Path(src.name)
    if not replace:
        return export(src, plans, output or original.parent/"limpio")
    if original.is_symlink() or not original.is_file():
        raise ValueError("Solo se pueden sustituir archivos normales.")
    with tempfile.TemporaryDirectory(dir=original.parent) as tmp:
        staged = export(src, plans, tmp)
        with pdf.open(str(staged)) as check:
            for page in check:
                page.get_pixmap(matrix=pdf.Matrix(.15,.15))
        old = src.original_stat
        now = original.stat()
        if (not os.path.samestat(old, now) or old.st_mtime_ns != now.st_mtime_ns
                or old.st_size != now.st_size or original.is_symlink()):
            raise ValueError("El original ha cambiado. Vuelve a abrirlo.")
        staged.chmod(old.st_mode & 0o777)
        dest = original.with_name(staged.name) if PREFIX.match(original.stem) else original
        if dest == original:
            os.replace(staged, original)
        else:
            try:
                os.link(staged, dest)
            except FileExistsError:
                raise ValueError(f"Ya existe {dest.name}. Se conserva el original.")
            original.unlink()
        return dest


def candidates(folder):
    return sorted((f for f in folder.iterdir() if f.suffix.lower()==".pdf"
                   and PREFIX.match(f.stem)
                   and f.is_file() and not f.is_symlink()),
                  key=lambda f:f.name.casefold())


def dropped_files(paths):
    from urllib.parse import urlsplit, unquote
    files = []
    for item in paths:
        if item.startswith("file://"):
            item = unquote(urlsplit(item).path)
        path = Path(item).absolute()
        if path.is_dir():
            files.extend(candidates(path))
        elif path.is_file() and path.suffix.lower()==".pdf":
            files.append(path)
    return list(dict.fromkeys(files))


def gui():
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
    try:
        from tkinterdnd2 import TkinterDnD, DND_FILES
        root = TkinterDnD.Tk(className="Wuolahnt",baseName="wuolahnt")
        dnd = True
    except (ImportError,RuntimeError,tk.TclError):
        root = tk._default_root or tk.Tk(className="Wuolahnt",baseName="wuolahnt")
        dnd = False
    root.tk.call("tk","appname","Wuolahn't")
    root.iconname("Wuolahn't")
    root.title("Wuolahn't · Limpiador de PDF")
    root.geometry("1060x730")
    root.minsize(760, 510)
    style = ttk.Style()
    style.theme_use("clam")
    bg, ink, green = "#f4f6f7", "#182d39", "#006c60"
    root.configure(bg=bg)
    style.configure(".", font=("DejaVu Sans", 10), background=bg, foreground=ink)
    style.configure("TButton", padding=8)
    style.configure("Main.TButton", background=green, foreground="white", borderwidth=0)
    style.map("Main.TButton", background=[("active", "#00564e"), ("disabled", "#819591")])
    style.configure("Treeview", rowheight=31, fieldbackground="white", background="white")
    style.map("Treeview", background=[("selected", green)], foreground=[("selected", "white")])
    top = ttk.Frame(root, padding=16)
    top.pack(fill="x")
    assets = Path(__file__).resolve().parent
    root.logo = tk.PhotoImage(file=str(assets/"logo.png"))
    root.icon = tk.PhotoImage(file=str(assets/"icon.png"))
    root.icons = [root.icon] + [root.icon.subsample(n) for n in (2,4,8,16)]
    root.iconphoto(True,*root.icons)
    ttk.Label(top,image=root.logo).pack(side="left")
    title = ttk.Label(top, text="Arrastra PDF o carpetas aquí" if dnd else "Arrastre inactivo · usa Abrir")

    bottom = ttk.Frame(root, padding=14)
    bottom.pack(side="bottom", fill="x")
    status = ttk.Label(bottom, text="Elige un archivo o una carpeta.")
    status.pack(side="left")
    body = ttk.Frame(root, padding=(16,0,16,0))
    body.pack(fill="both", expand=True)
    side = ttk.Frame(body)
    side.pack(side="left", fill="y", padx=(0,14))
    actions = ttk.Frame(side)
    actions.pack(side="bottom", fill="x", pady=(8,0))
    table = ttk.Treeview(side, columns=("n","action","why"), show="headings", selectmode="browse")
    for col, label, size in zip(table["columns"], ("Pág.", "Acción", "Detección"), (48,100,159)):
        table.heading(col, text=label)
        table.column(col, width=size, anchor="center", stretch=False)
    scroll = ttk.Scrollbar(side, command=table.yview)
    table.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right",fill="y")
    table.pack(fill="both",expand=True)
    view = tk.Canvas(body, bg="#dfe6e9", highlightthickness=0)
    view.pack(expand=True,fill="both")
    doc = None
    plans = []
    preview = tk.BooleanVar(value=True)
    current = None
    drag = None

    def draw(event=None):
        nonlocal current
        current = None
        view.delete("all")
        w,h = view.winfo_width(),view.winfo_height()
        if not table.selection():
            view.create_text(w/2,h/2,text="Arrastra aquí un PDF\no una carpeta para limpiar varios archivos.",fill="#526975")
            return
        i = int(table.selection()[0])
        plan = plans[i]
        clean = preview.get() and plan.action in (RESTORE,CROP)
        copy = None
        try:
            copy = page_copy(doc,i,plan) if clean else None
            p = copy[0] if clean else doc[i]
            scale = max(.01,min((w-24)/p.rect.width,(h-56)/p.rect.height))
            pix = p.get_pixmap(matrix=pdf.Matrix(scale,scale),alpha=False)
            view.img = tk.PhotoImage(data=pix.tobytes("ppm"),format="PPM")
            x,y = (w-pix.width)/2,(h-pix.height+30)/2
            view.create_image(x,y,image=view.img,anchor="nw")
            current = (x,y,scale,p.rect,i) if not clean else None
            label = "Resultado" if clean else "Original · Arrastra para delimitar el recorte"
            if plan.action == DROP:
                label = "Se eliminará esta página"
            view.create_text(w/2,18,text=label,fill="#a83127" if plan.action==DROP else ink)
        except Exception as exc:
            view.create_text(w/2,h/2,text=str(exc),width=max(100,w-40))
            save.config(state="disabled")
        finally:
            if copy is not None:
                copy.close()

    def refresh(i):
        plan = plans[i]
        table.item(str(i), values=(i+1,plan.action,plan.reason))
        count = sum(p.action!=DROP for p in plans)
        status.config(text=f"Se guardarán {count} de {len(plans)} páginas.")
        save.config(state="normal" if count else "disabled")
        draw()

    def change(action):
        if table.selection():
            i = int(table.selection()[0])
            plans[i] = analyze(doc[i]) if action is None else Plan(action,"Manual")
            preview.set(True)
            refresh(i)

    def start(e):
        nonlocal drag
        drag = (e.x,e.y) if current else None

    def move(e):
        if drag:
            view.delete("box")
            view.create_rectangle(*drag,e.x,e.y,outline=green,width=2,tags="box")

    def end(e):
        nonlocal drag
        if drag and current:
            x,y,s,r,i = current
            box = pdf.Rect((drag[0]-x)/s,(drag[1]-y)/s,(e.x-x)/s,(e.y-y)/s)
            box.normalize()
            box &= r
            if box.width>25 and box.height>25:
                plans[i] = Plan(CROP, "Manual",clip=box)
                preview.set(True)
            refresh(i)
        drag = None

    def open_pdf(path=None):
        nonlocal doc,plans
        path = path or filedialog.askopenfilename(filetypes=[("PDF","*.pdf *.PDF")])
        if not path:
            return
        try:
            root.config(cursor="watch")
            root.update_idletasks()
            new = inspect_file(path)
            choices = [analyze(p) for p in new]
            if doc is not None:
                doc.close()
            doc,plans = new,choices
            title.config(text=Path(path).name[:40])
            table.delete(*table.get_children())
            for i,a in enumerate(plans):
                table.insert("", "end", iid=str(i),values=(i+1,a.action,a.reason))
            i = next((i for i,a in enumerate(plans) if a.action!=DROP),0)
            preview.set(True)
            table.selection_set(str(i))
            table.focus(str(i))
            refresh(i)
        except Exception as exc:
            messagebox.showerror("No se pudo abrir",str(exc))
        finally:
            root.config(cursor="")

    def modes(parent):
        choice = tk.BooleanVar(master=parent,value=False)
        row = ttk.Frame(parent)
        row.pack(fill="x",pady=6)
        for label,value in [("Guardar en «limpio»",False),("Sustituir originales",True)]:
            ttk.Radiobutton(row,text=label,variable=choice,value=value).pack(side="left",padx=8)
        return choice,row

    def confirm(parent,n):
        return messagebox.askyesno("Sustituir originales",
            f"Se sustituirán {n} PDF sin copia de seguridad. Se quitarán los prefijos de Wuolah. "
            "Si el nombre de destino ya existe, se omitirá ese archivo. ¿Continuar?",
            parent=parent,default="no",icon="warning")

    def write():
        dialog = tk.Toplevel(root,class_="Wuolahnt")
        dialog.title("Wuolahn't · Guardar PDF")
        dialog.transient(root)
        dialog.grab_set()
        ttk.Label(dialog,text=Path(doc.name).name,padding=14,wraplength=460).pack()
        choice,_ = modes(dialog)
        def apply():
            replace = choice.get()
            if replace and not confirm(dialog,1):
                return
            dialog.destroy()
            try:
                path = save_result(doc,plans,replace)
                if replace:
                    save.config(state="disabled")
                    status.config(text="Archivo sustituido. Abre otro PDF para continuar.")
                    table.delete(*table.get_children())
                    doc.close()
                    title.config(text=path.name[:32])
                    draw()
                messagebox.showinfo("PDF guardado",str(path))
            except Exception as exc:
                messagebox.showerror("No se pudo guardar",str(exc))
        ttk.Button(dialog,text="Guardar",command=apply,style="Main.TButton").pack(pady=12)

    def folder_dialog(files=None):
        import subprocess
        if files is None:
            folder = filedialog.askdirectory(title="Carpeta con PDF de Wuolah")
            if not folder:
                return
            try:
                files = candidates(Path(folder))
            except OSError as exc:
                return messagebox.showerror("Carpeta inaccesible",str(exc))
        if not files:
            return messagebox.showinfo("Sin coincidencias","No se encontraron PDF de Wuolah.")
        win = tk.Toplevel(root,class_="Wuolahnt")
        win.title("Wuolahn't · Limpiar carpeta")
        win.geometry("740x470")
        win.transient(root)
        win.grab_set()
        box = ttk.Frame(win,padding=18)
        box.pack(fill="both",expand=True)
        ttk.Label(box,text=f"{len(files)} PDF",font=("DejaVu Sans",16,"bold")).pack(anchor="w")
        ttk.Label(box,text="Se quitará la primera página de cada PDF y se aplicará la detección automática.").pack(anchor="w",pady=6)
        choice,options = modes(box)
        bar = ttk.Frame(box)
        bar.pack(side="bottom",fill="x",pady=8)
        progress = ttk.Progressbar(box,maximum=len(files))
        progress.pack(side="bottom",fill="x",pady=10)
        listing = ttk.Treeview(box,columns=("name","state"),show="headings",selectmode="extended")
        listing.heading("name",text="Original")
        listing.heading("state",text="Resultado")
        scroll = ttk.Scrollbar(box,command=listing.yview)
        listing.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right",fill="y")
        listing.pack(fill="both",expand=True)
        errors = {}
        for i,path in enumerate(files):
            listing.insert("", "end",iid=str(i),values=(path.name,"Pendiente"))
        def details(event):
            row = listing.identify_row(event.y)
            if row in errors:
                messagebox.showerror("Error",errors[row],parent=win)
        listing.bind("<Double-1>",details)
        info = ttk.Label(bar,text="Se procesará toda la lista.")
        info.pack(side="left",padx=10)
        stopped = False
        def stop():
            nonlocal stopped
            stopped = True
            button.config(text="Terminando…",state="disabled")
        def step(i):
            if stopped or i == len(files):
                info.config(text=f"{i-len(errors)} correctos · {len(errors)} errores · {len(files)-i} pendientes")
                button.config(text="Cerrar",state="normal",command=win.destroy)
                win.protocol("WM_DELETE_WINDOW",win.destroy)
                return
            row = str(i)
            listing.see(row)
            listing.set(row,"state","Procesando…")
            info.config(text=f"Procesando {i+1} de {len(files)}")
            log = tempfile.TemporaryFile()
            try:
                proc = subprocess.Popen([sys.executable,str(Path(__file__).resolve()),*(["--sustituir"] if choice.get() else []),"--",str(files[i])],
                                        stdout=log,stderr=subprocess.STDOUT)
            except OSError as exc:
                log.close()
                errors[row] = str(exc)
                listing.set(row,"state","Error · doble clic para ver")
                progress.config(value=i+1)
                return win.after(1,step,i+1)
            def poll():
                if proc.poll() is None:
                    return win.after(90,poll)
                log.seek(0)
                result = log.read().decode(errors="replace").strip()
                log.close()
                if proc.returncode:
                    errors[row] = result[-800:]
                    msg = "Error · doble clic para ver"
                else:
                    msg = Path(result.split("Guardado en ")[-1]).name
                listing.set(row,"state",msg)
                progress.config(value=i+1)
                win.after(1,step,i+1)
            win.after(90,poll)
        def start_batch():
            if choice.get() and not confirm(win,len(files)):
                return
            button.config(text="Detener tras este PDF",command=stop)
            win.protocol("WM_DELETE_WINDOW",stop)
            for widget in options.winfo_children():
                widget.config(state="disabled")
            step(0)
        button = ttk.Button(bar,text="Limpiar todos",style="Main.TButton",command=start_batch)
        button.pack(side="right")

    ttk.Button(top,text="Abrir carpeta…",command=folder_dialog,style="Main.TButton").pack(side="right",padx=8)
    ttk.Button(top,text="Abrir PDF…",command=open_pdf).pack(side="right")
    title.pack(side="left", padx=14)
    save = ttk.Button(bottom,text="Guardar…",command=write,style="Main.TButton",state="disabled")
    save.pack(side="right")
    for label,action in (("Conservar",KEEP),("Eliminar",DROP),("Auto",None)):
        ttk.Button(actions,text=label,command=lambda a=action: change(a),width=9).pack(side="left",expand=True)
    ttk.Checkbutton(bottom,text="Ver resultado",variable=preview,command=draw).pack(side="right",padx=10)
    table.bind("<<TreeviewSelect>>",draw)
    view.bind("<Configure>",draw)
    view.bind("<Button-1>",start)
    view.bind("<B1-Motion>",move)
    view.bind("<ButtonRelease-1>",end)
    def drop(event):
        if root.grab_current() is not None:
            return "refuse_drop"
        try:
            items = root.tk.splitlist(event.data)
            paths = dropped_files(items)
            if len(items)==1 and len(paths)==1 and not Path(items[0]).is_dir() and not items[0].startswith("file://"):
                open_pdf(str(paths[0]))
            else:
                folder_dialog(paths)
            return "copy"
        except Exception as exc:
            messagebox.showerror("No se pudo abrir",str(exc))
            return "refuse_drop"
    if dnd:
        root.drop_target_register(DND_FILES)
        root.dnd_bind("<<Drop>>",drop)
    root.mainloop()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf",nargs="*",type=Path,help="Sin archivos abre la interfaz gráfica")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--sustituir",action="store_true",help="Reemplaza los originales sin pedir confirmación")
    modes.add_argument("-o","--salida",type=Path,help="Carpeta de destino")
    parser.add_argument("--conservar-portada",action="store_true")
    parser.add_argument("--simular",action="store_true",help="Analiza sin guardar")
    args = parser.parse_args()
    if not args.pdf:
        gui()
        return 0
    errors = 0
    for entry in args.pdf:
        try:
            paths = candidates(entry) if entry.is_dir() else [entry]
            if not paths:
                print("Sin PDF de Wuolah en",entry)
        except OSError as exc:
            print(exc,file=sys.stderr)
            errors += 1
            continue
        for path in paths:
            try:
                with inspect_file(path) as src:
                    plans = [analyze(p) for p in src]
                    if args.conservar_portada:
                        plans[0] = Plan(KEEP,"Manual")
                    print(path)
                    for i,a in enumerate(plans,1):
                        print(f"  {i:3}  {a.action:10}  {a.reason}")
                    if not args.simular:
                        print("Guardado en", save_result(src,plans,args.sustituir,args.salida))
            except Exception as exc:
                print(path,exc,file=sys.stderr)
                errors += 1
    return int(bool(errors))


if __name__ == "__main__":
    sys.exit(main())
