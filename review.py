"""Evidence selection, local PDF rendering and portable research exports."""
import csv
import io
import re
import threading
import zipfile

import pdfplumber

from core import retrieve, terms

_RENDER = threading.Lock()
FIELDS = {
    "Methods": "method methods proposed architecture approach trained algorithm",
    "Data": "dataset datasets participants samples cohort benchmark images",
    "Results": "results achieved accuracy improvement performance findings",
    "Limitations": "limitations limitation limited future challenges constraints",
}


def matrix(papers, focus):
    table, evidence = [], []
    for key, rows in papers.items():
        record = {"Paper": rows[0][0] + " · " + key[:6]}
        for field, query in {**FIELDS, **({"Focus": focus} if focus.strip() else {})}.items():
            matches = retrieve(query, rows)
            if not matches:
                record[field] = "No keyword match"
                continue
            hit = matches[0]
            if hit not in evidence:
                evidence.append(hit)
            sentences = re.split(r"(?<=[.!?]) +", hit[2])
            best = max(sentences, key=lambda s: len(set(terms(s)) & set(terms(query))))
            record[field] = f"[{evidence.index(hit)+1}] p. {hit[1]} · {best[:350]}"
        table.append(record)
    return table, evidence


def render(data, number, passage="", zoom=110):
    # PDFium is not thread-safe across Streamlit sessions.
    with _RENDER, pdfplumber.open(io.BytesIO(data), pages=[number]) as pdf:
        page = pdf.pages[0]
        img = page.to_image(resolution=min(zoom, 2200*72/max(page.width, page.height)))
        words = page.extract_words()
        tokens = [w["text"].casefold() for w in words]
        target = passage.casefold().split()
        size = min(6, len(target))
        if size:
            for i, word in enumerate(tokens):
                if word != target[0] or tokens[i:i+size] != target[:size]:
                    continue
                for box, token in zip(words[i:], target):
                    if box["text"].casefold() != token:
                        break
                    img.draw_rect(box, fill=(255, 207, 0, 95), stroke_width=0)
                return img.annotated, True
        return img.annotated, False


def csv_export(table):
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(table[0])
    for row in table:
        writer.writerow(["'" + v if v.lstrip().startswith(("=", "+", "-", "@")) else v
                         for v in row.values()])
    return buf.getvalue().encode("utf-8-sig")


def escape(value):
    special = {"~": r"\textasciitilde{}", "^": r"\textasciicircum{}",
               "\\": r"\textbackslash{}"}
    return "".join(special.get(c, "\\"+c if c in "&%$#_{}" else c) for c in value)


def project(table, refs):
    lines = [r"\documentclass{article}", r"\usepackage[T1]{fontenc}",
             r"\begin{document}", r"\section*{Literature review}",
             "Automatically selected excerpts. Check each PDF page before citing."]
    for row, key in zip(table, refs, strict=True):
        lines.append(r"\subsection*{" + escape(row["Paper"]) + "}")
        lines.append(r"\cite{rv" + key[:10] + "}")
        for field, value in list(row.items())[1:]:
            lines.append(r"\par\textbf{" + field + "} " + escape(value))
    lines.extend([r"\bibliographystyle{plain}", r"\bibliography{references}", r"\end{document}"])
    result = io.BytesIO()
    with zipfile.ZipFile(result, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("main.tex", "\n".join(lines))
        archive.writestr("references.bib", "\n\n".join(refs.values()))
    return result.getvalue()
