"""Build the manuscript .docx on the MDPI Healthcare template.

Usage: python build_docx.py TEMPLATE.dot MANUSCRIPT.md REFS.json OUT.docx

MANUSCRIPT.md lines:
  @type / @title / @authors / @affil / @corr / @keywords  front matter
  @highlight_q text            highlight question (bold lead-in)
  @highlight text              highlight bullet
  @abstract text               abstract paragraph
  # / ## / ###                 headings (numbers written in the text)
  - text                       bullet
  1) text                      numbered item
  FIG: path | caption          figure (caption starts with "Figure n.")
  TAB: csv | caption | footer  table from CSV (first row header)
  BACK: Label: text            back-matter paragraph (label in bold)
  blank line                   paragraph break; other lines are body text
Inline: **bold**, *italic*, ^sup^, ~sub~, citations [@key] or [@a; @b].
"""
import sys, re, json, copy, zipfile, shutil, os, csv
from lxml import etree
from PIL import Image

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
NS = {"w": W}
def q(t): return "{%s}%s" % (W, t)

tpl, md_path, refs_path, out = sys.argv[1:5]
work = out + ".d"
shutil.rmtree(work, ignore_errors=True)
zipfile.ZipFile(tpl).extractall(work)
doc_path = os.path.join(work, "word/document.xml")
tree = etree.parse(doc_path); root = tree.getroot(); body = root.find("w:body", NS)
kids = list(body)

def style_of(el):
    s = el.find(".//w:pStyle", NS); return s.get(q("val")) if s is not None else None

proto = {}
for el in kids:
    if el.tag == q("p"):
        st = style_of(el)
        if st and st not in proto:
            proto[st] = el
tbl_proto = [el for el in kids if el.tag == q("tbl") and "Title 1" in "".join(el.itertext())][0]
sect = body.find("w:sectPr", NS)
for _b in sect.findall("w:bidi", NS): sect.remove(_b)   # template section is flagged right-to-left; this paper is LTR
notes_para = [el for el in kids if style_of(el) == "MDPI63notes"][0]

# ---------------------------------------------------------------- citations
refs = json.load(open(refs_path))
order = []
def cite(m):
    keys = [k.strip().lstrip("@") for k in m.group(1).split(";")]
    nums = []
    for k in keys:
        if k not in refs: raise KeyError(k)
        if k not in order: order.append(k)
        nums.append(order.index(k) + 1)
    nums = sorted(set(nums)); parts = []; i = 0
    while i < len(nums):
        j = i
        while j + 1 < len(nums) and nums[j + 1] == nums[j] + 1: j += 1
        parts.append(str(nums[i]) if j == i else (f"{nums[i]},{nums[j]}" if j == i + 1 else f"{nums[i]}–{nums[j]}"))
        i = j + 1
    return "[" + ",".join(parts) + "]"
CITE = re.compile(r"\[(@[^\]]+)\]")

# ---------------------------------------------------------------- runs
TOK = re.compile(r"(\*\*.+?\*\*|\*.+?\*|\^.+?\^|~.+?~)")
def runs(text, base_bold=False):
    text = CITE.sub(cite, text)
    out = []
    for part in TOK.split(text):
        if not part: continue
        fmt = {}
        if part.startswith("**"): part, fmt = part[2:-2], {"b": 1}
        elif part.startswith("*"): part, fmt = part[1:-1], {"i": 1}
        elif part.startswith("^"): part, fmt = part[1:-1], {"sup": 1}
        elif part.startswith("~"): part, fmt = part[1:-1], {"sub": 1}
        r = etree.Element(q("r")); rpr = etree.SubElement(r, q("rPr"))
        if base_bold or fmt.get("b"): etree.SubElement(rpr, q("b"))
        if fmt.get("i"): etree.SubElement(rpr, q("i"))
        if fmt.get("sup"): etree.SubElement(rpr, q("vertAlign")).set(q("val"), "superscript")
        if fmt.get("sub"): etree.SubElement(rpr, q("vertAlign")).set(q("val"), "subscript")
        t = etree.SubElement(r, q("t")); t.text = part; t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
        out.append(r)
    return out

def para(style, text="", bold_lead=None):
    p = copy.deepcopy(proto[style])
    for ch in list(p):
        if ch.tag != q("pPr"): p.remove(ch)
    if bold_lead:
        for r in runs(bold_lead, base_bold=True): p.append(r)
    for r in runs(text): p.append(r)
    return p

def set_text(el, text, bold_lead=None):
    for ch in list(el):
        if ch.tag != q("pPr"): el.remove(ch)
    if bold_lead:
        for r in runs(bold_lead, base_bold=True): el.append(r)
    for r in runs(text): el.append(r)

# ---------------------------------------------------------------- images
rels_path = os.path.join(work, "word/_rels/document.xml.rels")
rels = etree.parse(rels_path); rid_n = [100]
def add_image(path):
    rid_n[0] += 1; rid = f"rIdFig{rid_n[0]}"; name = f"fig{rid_n[0]}.png"
    shutil.copy(path, os.path.join(work, "word/media", name))
    rel = etree.SubElement(rels.getroot(), "{http://schemas.openxmlformats.org/package/2006/relationships}Relationship")
    rel.set("Id", rid); rel.set("Type", R + "/image"); rel.set("Target", "media/" + name)
    im = Image.open(path); wpx, hpx = im.size
    dpi = (im.info.get("dpi") or (400, 400))[0] or 400
    win = wpx / dpi; add_image.wide = win > 5.45
    cx = int(min(win, 7.2) * 914400); cy = int(cx * hpx / wpx)   # native width; wide figures span the full text block
    xml = f'''<w:r xmlns:w="{W}" xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
 xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"
 xmlns:r="{R}"><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="{cx}" cy="{cy}"/>
<wp:docPr id="{rid_n[0]}" name="Figure {rid_n[0]}"/><a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">
<pic:pic><pic:nvPicPr><pic:cNvPr id="{rid_n[0]}" name="{name}"/><pic:cNvPicPr/></pic:nvPicPr><pic:blipFill><a:blip r:embed="{rid}"/>
<a:stretch><a:fillRect/></a:stretch></pic:blipFill><pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>
<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r>'''
    return etree.fromstring(xml)

def figure(path, caption):
    p = copy.deepcopy(proto["MDPI52figure"])
    for ch in list(p):
        if ch.tag != q("pPr"): p.remove(ch)
    p.append(add_image(path))
    if add_image.wide:   # MDPI places wide figures across the full text block, from the left margin
        ppr = p.find("w:pPr", NS)
        for x in ppr.findall("w:ind", NS) + ppr.findall("w:jc", NS): ppr.remove(x)
        ind = etree.SubElement(ppr, q("ind")); ind.set(q("left"), "0"); ind.set(q("firstLine"), "0")
        jc = etree.SubElement(ppr, q("jc")); jc.set(q("val"), "center")
        order = ["pStyle","keepNext","keepLines","pageBreakBefore","framePr","widowControl","numPr","suppressLineNumbers","pBdr","shd","tabs","suppressAutoHyphens","kinsoku","wordWrap","overflowPunct","topLinePunct","autoSpaceDE","autoSpaceDN","bidi","adjustRightInd","snapToGrid","spacing","ind","contextualSpacing","mirrorIndents","suppressOverlap","jc","textDirection","textAlignment","textboxTightWrap","outlineLvl","divId","cnfStyle","rPr","sectPr","pPrChange"]
        kids_ = sorted(list(ppr), key=lambda e: order.index(etree.QName(e).localname) if etree.QName(e).localname in order else 99)
        for e in kids_: ppr.remove(e)
        for e in kids_: ppr.append(e)
    m = re.match(r"(Figure \w+\.)\s*(.*)", caption)
    return [p, para("MDPI51figurecaption", m.group(2), bold_lead=m.group(1) + " ")]

# ---------------------------------------------------------------- tables
def table(csv_path, caption, footer):
    rows = list(csv.reader(open(csv_path, encoding="utf-8")))
    t = copy.deepcopy(tbl_proto)
    trs = t.findall("w:tr", NS); hdr_proto, body_proto = trs[0], trs[-1]
    for tr in trs: t.remove(tr)
    ncol = len(rows[0])
    total = sum(int(g.get(q("w"))) for g in t.find("w:tblGrid", NS))
    if ncol >= 7:   # wide tables span the full text block from the left margin, as MDPI allows
        total = 10466
        tp = t.find("w:tblPr", NS)
        tp.find("w:tblW", NS).set(q("w"), str(total))
        ti = tp.find("w:tblInd", NS)
        if ti is not None: ti.set(q("w"), "0")
    import math
    need = [max(max(len(w) for r in rows for w in (str(r[i]).split() or [""])) + 1.0, 0.62 * max(len(str(r[i])) for r in rows[1:]), 0.45 * len(rows[0][i])) for i in range(ncol)]
    need = [max(n, 4) for n in need]
    widths = [int(total * n / sum(need)) for n in need]
    if os.path.exists(csv_path + ".widths"):   # optional relative column widths, one comma-separated line
        need = [float(x) for x in open(csv_path + ".widths").read().split(",")]
        widths = [int(total * n / sum(need)) for n in need]
    grid = t.find("w:tblGrid", NS)
    for g in list(grid): grid.remove(g)
    for wv in widths: etree.SubElement(grid, q("gridCol")).set(q("w"), str(wv))
    def mkrow(protorow, cells, last=False):
        tr = copy.deepcopy(protorow); tcs = tr.findall("w:tc", NS)
        tc0 = tcs[0] if not last else tcs[0]
        for tc in tcs: tr.remove(tc)
        for i, txt in enumerate(cells):
            tc = copy.deepcopy(tc0)
            tcw = tc.find("w:tcPr/w:tcW", NS)
            if tcw is not None: tcw.set(q("w"), str(widths[i])); tcw.set(q("type"), "dxa")
            ps = tc.findall("w:p", NS)
            for extra in ps[1:]: tc.remove(extra)
            set_text(ps[0], txt, bold_lead=None)
            tr.append(tc)
        return tr
    t.append(mkrow(hdr_proto, rows[0]))
    for r in rows[1:]:
        t.append(mkrow(trs[1] if len(trs) > 2 else body_proto, r))
    # last row keeps the bottom rule of the template's last row
    t.remove(t.findall("w:tr", NS)[-1]); t.append(mkrow(body_proto, rows[-1]))
    m = re.match(r"(Table \w+\.)\s*(.*)", caption)
    cap = para("MDPI41tablecaption", m.group(2), bold_lead=m.group(1) + " ")
    _ppr = cap.find("w:pPr", NS); _kn = etree.Element(q("keepNext")); _ppr.insert(1 if _ppr.find("w:pStyle", NS) is not None else 0, _kn)
    for _tr in t.findall("w:tr", NS)[:-1]:   # keep the table's rows together with the caption where they fit
        for _p in _tr.iter(q("p")):
            _pp = _p.find("w:pPr", NS)
            if _pp is not None and _pp.find("w:keepNext", NS) is None: _pp.insert(1 if _pp.find("w:pStyle", NS) is not None else 0, etree.Element(q("keepNext")))
    out_ = [cap, t]
    if footer: out_.append(para("MDPI43tablefooter", footer))
    return out_

# ---------------------------------------------------------------- front matter
lines = open(md_path, encoding="utf-8").read().splitlines()
front = {}; hq = []; abstract = []; content = []
for ln in lines:
    if ln.startswith("@"):
        k, _, v = ln.partition(" ")
        if k == "@highlight_q": hq.append(("q", v))
        elif k == "@highlight": hq.append(("b", v))
        elif k == "@abstract": abstract.append(v)
        else: front[k[1:]] = v
    else:
        content.append(ln)

set_text(kids[0], front["type"]); set_text(kids[1], front["title"]); set_text(kids[2], front["authors"])
set_text(kids[4], front["affil"])
body.remove(kids[5])
set_text(kids[6], front["corr"], bold_lead="Correspondence: ")
# LibreOffice loops laying out the page-anchored editor table when it precedes the
# affiliation lines; anchoring it after the correspondence line keeps the same page position.
body.remove(kids[3]); kids[6].addnext(kids[3])
# highlights block: kids 7 (heading) .. 14
for el in kids[8:15]: body.remove(el)
anchor = kids[7]; prev = anchor
for kind, txt in hq:
    el = para("MDPI31text", "", bold_lead=txt) if kind == "q" else para("MDPI38bullet", txt)
    prev.addnext(el); prev = el
set_text(kids[16], abstract[0], bold_lead=None)
prev = kids[16]
for a in abstract[1:]:
    el = para("MDPI17abstract", a); prev.addnext(el); prev = el
set_text(kids[17], front["keywords"], bold_lead="Keywords: ")
# remove everything after the line (kids[18]) up to sectPr
for el in kids[19:]:
    if el is not sect: body.remove(el)

# ---------------------------------------------------------------- body
blocks = []; buf = []
def flush():
    if buf:
        blocks.append(para("MDPI31text", " ".join(buf))); buf.clear()
prev_kind = None
for ln in content:
    s = ln.rstrip()
    if not s: flush(); continue
    if s.startswith("### "): flush(); blocks.append(para("MDPI23heading3", s[4:])); continue
    if s.startswith("## "): flush(); blocks.append(para("MDPI22heading2", s[3:])); continue
    if s.startswith("# "): flush(); blocks.append(para("MDPI21heading1", s[2:])); continue
    if s.startswith("- "): flush(); blocks.append(para("MDPI38bullet", s[2:])); continue
    if re.match(r"\d+\) ", s): flush(); blocks.append(para("MDPI37itemize", s.split(") ", 1)[1])); continue
    if s.startswith("FIG: "):
        flush(); pth, cap = [x.strip() for x in s[5:].split("|", 1)]; blocks += figure(pth, cap); continue
    if s.startswith("TAB: "):
        flush(); parts = [x.strip() for x in s[5:].split("|")]; blocks += table(parts[0], parts[1], parts[2] if len(parts) > 2 else ""); continue
    if s.startswith("BACK: "):
        flush(); lab, _, txt = s[6:].partition(": "); blocks.append(para("MDPI62backmatter", txt, bold_lead=lab + ": ")); continue
    buf.append(s)
flush()
# references
blocks.append(para("MDPI21heading1", "References"))
for k in order:
    blocks.append(para("MDPI81references", refs[k]))
blocks.append(copy.deepcopy(notes_para))
for b in blocks:
    sect.addprevious(b)

tree.write(doc_path, xml_declaration=True, encoding="UTF-8", standalone=True)
rels.write(rels_path, xml_declaration=True, encoding="UTF-8", standalone=True)
ct = os.path.join(work, "[Content_Types].xml")
s = open(ct, encoding="utf-8").read().replace("template.main+xml", "document.main+xml")
if 'Extension="png"' not in s:
    s = s.replace("<Types ", "<Types ", 1).replace("</Types>", '<Default Extension="png" ContentType="image/png"/></Types>')
open(ct, "w", encoding="utf-8").write(s)
if os.path.exists(out): os.remove(out)
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for dp, dn, fn in os.walk(work):
        for f in fn:
            full = os.path.join(dp, f); z.write(full, os.path.relpath(full, work))
shutil.rmtree(work)
unused = [k for k in refs if k not in order]
print("references cited:", len(order), "| defined but not cited:", unused)
