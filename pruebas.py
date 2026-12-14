"""Prueba de integración con el ejemplo de MPI."""
import sys
import tempfile
from pathlib import Path
from apuntes import analyze, inspect_file, export, Plan, DROP, RESTORE, KEEP, CROP, pdf

def compact(p):
    return "".join(p.get_text().split())

with tempfile.TemporaryDirectory() as folder, inspect_file(Path(sys.argv[1])) as src:
    plans = [analyze(p) for p in src]
    assert [i+1 for i,a in enumerate(plans) if a.action == DROP] == [1,7]
    assert sum(a.action==RESTORE for a in plans)==8
    first = export(src,plans,folder)
    assert first.name=="chuletaexamenmpi.pdf"
    data = first.read_bytes()
    second = export(src,plans,folder)
    assert first.read_bytes()==data and second.name=="chuletaexamenmpi (2).pdf"
    with pdf.open(str(first)) as out:
        assert len(out)==8
        for p,n in zip(out,[1,2,3,4,5,7,8,9]):
            t = compact(p)
            assert len(t)>600 and compact(src[n]).startswith(t) and t.endswith(str(p.number+1))
            assert not p.get_links() and not p.get_image_info()
            assert analyze(p).action == (KEEP if p.number else DROP)
    manual = [Plan(KEEP,""), Plan(CROP,"",clip=pdf.Rect(85,120,580,770))]
    with pdf.open(str(export(src,manual,folder))) as out:
        assert len(out)==2 and out[1].rect.width==495
    try:
        export(src,[Plan(DROP,"")],folder)
    except ValueError:
        pass
    else:
        raise AssertionError("Se permitió una salida vacía")
print("Pruebas superadas")
