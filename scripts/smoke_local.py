"""Real HTTP smoke checks. Run against a local disposable, no-key backend."""
import io
import os
import time

import httpx
from reportlab.pdfgen import canvas
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle
from reportlab.lib import colors
from docx import Document
from pptx import Presentation
from openpyxl import Workbook

BASE = os.getenv("ASKMYDATA_SMOKE_URL", "http://127.0.0.1:8765/api/v1")
c = httpx.Client(base_url=BASE, timeout=30, trust_env=False)
def call(method, route, expected=200, **kwargs):
    start = time.monotonic()
    r = c.request(method, route, **kwargs)
    print(f"{method} {route}: {r.status_code} ({time.monotonic()-start:.3f}s)")
    assert r.status_code == expected, r.text[:300]
    return r.json()
def blob(writer):
    b=io.BytesIO()
    writer.save(b)
    return b.getvalue()
def pdf(text):
    b=io.BytesIO()
    p=canvas.Canvas(b)
    if text:
        p.drawString(60, 700, text)
    else:
        p.rect(60,600,100,100)
    p.showPage();p.save()
    return b.getvalue()
def study(name, data, expected=201):
    return call("POST", "/study/upload", expected, files={"file": (name, data)})
doc=Document();doc.add_heading("Binary logic", 1);doc.add_paragraph("Digital logic uses discrete binary values.")
prs=Presentation();slide=prs.slides.add_slide(prs.slide_layouts[1]);slide.shapes.title.text="Digital electronics";slide.placeholders[1].text="A BJT switch operates in cutoff and saturation."
for name,data in [("notes.pdf",pdf("Digital electronics represents discrete binary values 0 and 1.")),("short.pdf",pdf("BJT")),("notes.pptx",blob(prs)),("notes.docx",blob(doc)),("notes.txt",b"Moore's Law concerns the transistor count doubling approximately every two years."),("notes.md",b"# BJT switch\nA transistor in cut-off is off; at saturation it is on.")]:
    d=study(name,data)
    assert d["chunks"], name
    result=call("POST",f"/study/{d['id']}/generate",json={"tab":"summary"})
    assert result["basic_mode"]
    if name != "short.pdf":
        assert result["data"]["sections"]
res=study("scan.pdf",pdf(""),400)
assert res["detail"]["code"]=="STUDY_SCANNED"
d=study("questions.txt",b"Q1. Explain the logic states of a digital system.")
res=call("POST",f"/study/{d['id']}/generate",json={"tab":"revision_questions"})
assert res["basic_mode"] and "Source question only" in res["data"]["items"][0]["model_answer"]
wb=Workbook();ws=wb.active;ws.title="Sales";ws.append(["category","amount"]);ws.append(["A",12]);ws2=wb.create_sheet("Customers");ws2.append(["id","name"]);ws2.append([1,"A"])
for files in [[("files",("sales.csv",b"category,amount\nA,12\nB,8\n"))],[("files",("big.csv",("category,amount\n"+"A,12\n"*37183).encode()))],[("files",("multi.xlsx",blob(wb)))],[("files",("one.csv",b"id,amount\n1,12\n")),("files",("two.csv",b"id,name\n1,A\n"))]]:
    ds=call("POST","/datasets/upload",201,files=files)
    r=call("POST",f"/datasets/{ds['id']}/ask",json={"question":"How many rows are in this dataset?"})
    assert r["status"] == "answer" and r["answered_without_ai"] and r["rows"], r
b=io.BytesIO();table=Table([["Category","Amount"],["A","12"],["B","8"]]);table.setStyle(TableStyle([("GRID",(0,0),(-1,-1),1,colors.black)]));SimpleDocTemplate(b).build([table])
preview=call("POST","/datasets/pdf/preview",files={"file":("sales.pdf",b.getvalue())})
assert preview["tables"]
table=preview["tables"][0]
ds=call("POST","/datasets/pdf/confirm",201,json={"name":"Sales PDF","tables":[{"table_name":table["table_name"],"include":True,"first_row_is_header":True,"rows":table["rows"]}]})
assert ds["id"]
print("Real HTTP upload and no-key smoke checks passed.")
