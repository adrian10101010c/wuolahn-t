import subprocess,sys,tempfile
from pathlib import Path
from apuntes import dropped_files,pdf
data=Path(sys.argv[1]).read_bytes()
with tempfile.TemporaryDirectory() as d:
    folder=Path(d)/"Mis apuntes"
    folder.mkdir()
    for name in ["wuolah-free-a.pdf","Wuolah-Premium-B.PDF","wuolah_premium-c d.pdf","wuolah-premium-examen.pdf","normal.pdf"]:
        (folder/name).write_bytes(data)
    bad=folder/"wuolah-free-0.pdf"
    bad.write_bytes(b"bad")
    assert len(dropped_files([folder.as_uri(),str(bad)]))==5
    def run(*opts):
        p=subprocess.run([sys.executable,str(Path(__file__).with_name("apuntes.py")),*opts,str(folder)],capture_output=True,text=True)
        print(p.stdout.count("Guardado en"),p.stderr)
        assert p.returncode==1
    run()
    names=['a.pdf','B.pdf','c d.pdf','examen.pdf']
    for name in names:
        with pdf.open(str(folder/"limpio"/name)) as doc:
            assert len(doc)==8
    (folder/"a.pdf").write_bytes(b"existing")
    run("--sustituir")
    for name in names[1:]:
        with pdf.open(str(folder/name)) as doc:
            assert len(doc)==8
    assert (folder/"a.pdf").read_bytes()==b"existing"
    assert (folder/"wuolah-free-a.pdf").read_bytes()==data
    assert (folder/"normal.pdf").read_bytes()==data
    assert bad.read_bytes()==b"bad"
    assert not (folder/"Wuolah-Premium-B.PDF").exists()
    for prefix in ("wuolah-premium-", "wuolah-free-", "wuolah-"):
        from apuntes import inspect_file,save_result,analyze
        original=folder/(prefix+"Guía de clase.pdf")
        original.write_bytes(data)
        with inspect_file(original) as src:
            plans=[analyze(p) for p in src]
            for replace in (False,True):
                result=save_result(src,plans,replace)
                assert result.name=="Guía de clase.pdf"
                assert result.exists() and original.exists()!=replace
                result.unlink()
print("Lote e individual correctos")
