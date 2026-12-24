"""Extrai dados locais, sem executar macros, resolver vínculos ou renderizar código de diagrama."""
import base64
import html
import io
import re
import shutil
import subprocess
import urllib.parse
import zipfile
import zlib

from lxml import etree
from PIL import Image, ImageOps
import pypdfium2 as pdfium

CHARS = 12000
MAX_XML = 12 * 1024 * 1024
Image.MAX_IMAGE_PIXELS = 24_000_000


def xml(data):
    if len(data) > MAX_XML:
        raise ValueError("XML muito grande")
    parser = etree.XMLParser(load_dtd=False, resolve_entities=False, no_network=True)
    root = etree.fromstring(data, parser)
    if root.getroottree().docinfo.doctype:
        raise ValueError("DTD não permitido")
    return root


def archive(data):
    z = zipfile.ZipFile(io.BytesIO(data))
    entries = z.infolist()
    if (len(entries) > 1500 or sum(f.file_size for f in entries) > 64 * 1024 * 1024
            or len(z.namelist()) != len(set(z.namelist()))
            or any(f.flag_bits & 1 or f.filename.lower().endswith("vbaproject.bin") for f in entries)):
        raise ValueError("Pacote incompatível")
    return z


def blocks(text):
    return [text[i:i + CHARS] for i in range(0, len(text), CHARS)] or [""]


def word(z):
    """Lê o texto em ordem e somente figuras vinculadas nas partes analisadas."""
    names = ["word/document.xml"] + sorted(n for n in z.namelist()
        if re.fullmatch(r"word/(?:header\d+|footer\d+|footnotes|endnotes)\.xml", n))
    lines, media = [], []
    for name in names:
        root = xml(z.read(name))
        ns = {"w": etree.QName(root).namespace}
        lines.append("[" + name + "]")
        links = {}
        rels = "word/_rels/" + name.split("/")[1] + ".rels"
        if rels in z.namelist():
            for rel in xml(z.read(rels)):
                if rel.get("TargetMode", "Internal") != "Internal" or not rel.get("Type", "").endswith("/image"):
                    continue
                target = urllib.parse.unquote(rel.get("Target", ""))
                if target.startswith("media/"):
                    target = "word/" + target
                target = target.lstrip("/")
                if re.fullmatch("word/media/[^/]+", target) and target in z.namelist():
                    links[rel.get("Id")] = target
        for p in root.xpath("//w:p[not(ancestor::w:del)]", namespaces=ns):
            runs = p.xpath('.//w:t[not(ancestor::w:del)]/text()', namespaces=ns)
            text = "".join(runs).strip()
            if text:
                cell = p.xpath('ancestor::w:tc[1]', namespaces=ns)
                if cell:
                    row = cell[0].getparent()
                    i = len(row.xpath("preceding-sibling::w:tr", namespaces=ns)) + 1
                    j = len(cell[0].xpath("preceding-sibling::w:tc", namespaces=ns)) + 1
                    text = f"[linha {i}, célula {j}] {text}"
                lines.append(text)
            for alt in p.xpath('.//*[local-name()="docPr"]/@descr'):
                lines.append("[Descrição de figura] " + alt)
            for ref in p.xpath('.//*[local-name()="blip" or local-name()="svgBlip" or local-name()="imagedata"]'):
                images = [links[rid] for rid in ref.attrib.values() if rid in links]
                if not images:
                    lines.append("[Imagem externa ou indisponível]")
                for img in images:
                    if img not in media:
                        media.append(img)
                    lines.append("[Figura " + img + "]")
    return blocks("\n".join(lines)), media


def drawio(data):
    root = xml(data)
    diagrams = root.findall("diagram") if root.tag == "mxfile" else [root]
    result = []
    if len(diagrams) > 100:
        raise ValueError("Excesso de folhas")
    for page in diagrams:
        graph = page if page.tag == "mxGraphModel" else page.find("mxGraphModel")
        if graph is None:
            payload = base64.b64decode((page.text or "").strip(), validate=True)
            stream = zlib.decompressobj(-15)
            expanded = stream.decompress(payload, MAX_XML)
            if not stream.eof:
                raise ValueError("Diagrama incompleto")
            graph = xml(urllib.parse.unquote_to_bytes(expanded))
        lines = ["Folha " + page.get("name", "1")]
        for cell in graph.iter("mxCell"):
            parent = cell.getparent()
            label = cell.get("value") or parent.get("label", "")
            label = html.unescape(re.sub("<[^>]*>", " ", label)).strip()
            key = cell.get("id") or parent.get("id", "?")
            if cell.get("edge") == "1":
                lines.append(f"Ligação {key} [{cell.get('source', '?')} -> {cell.get('target', '?')}] {label} {cell.get('style', '')[:180]}")
            elif label or cell.get("vertex") == "1":
                lines.append(f"Nó {key} [grupo {cell.get('parent','?')}] {label} {cell.get('style','')[:160]}")
        result.extend(blocks("\n".join(lines)))
        if len(result) > 300:
            raise ValueError("Diagrama muito grande")
    return result


def vector(data, visio=False):
    root = xml(data)
    parts = []
    if visio:
        for shape in root.xpath('//*[local-name()="Shape"]'):
            labels = ["".join(t.itertext()) for t in shape.xpath('./*[local-name()="Text"]')]
            parts.append(f"Nó {shape.get('ID')} {shape.get('NameU','')} " + " ".join(labels))
        for edge in root.xpath('//*[local-name()="Connect"]'):
            parts.append(f"Conector {edge.get('FromSheet')} {edge.get('FromCell')} ligado a {edge.get('ToSheet')}")
    else:
        for item in root.xpath('//*[local-name()="text" or local-name()="title" or local-name()="desc"]'):
            parts.append(f"[{item.get('x','?')}, {item.get('y','?')}] " + "".join(item.itertext()))
    return blocks("\n".join(parts))


def bitmap(data):
    with Image.open(io.BytesIO(data), formats=["PNG", "JPEG", "WEBP"]) as im:
        if im.width * im.height > Image.MAX_IMAGE_PIXELS:
            raise ValueError("Imagem muito grande")
        im = ImageOps.exif_transpose(im)
        im.thumbnail((2200, 2200))
        rgba = im.convert("RGBA")
        output = Image.new("RGB", im.size, "white")
        output.paste(rgba, mask=rgba.getchannel("A"))
        return output


def visual(image, mode, report):
    buf = io.BytesIO()
    image.save(buf, "PNG")
    if mode == "visual":
        report["imagem"] = base64.b64encode(buf.getvalue()).decode("ascii")
        return
    if not shutil.which("tesseract"):
        report["avisos"].append("OCR indisponível. Solicite modo visual com modelo multimodal ou transcrição.")
        return
    for lang in ["por", "eng"]:
        proc = subprocess.run(["tesseract", "stdin", "stdout", "-l", lang], input=buf.getvalue(),
                              capture_output=True, timeout=20, check=False)
        if proc.returncode == 0:
            report["texto"] += "\n[OCR " + lang + "] " + proc.stdout.decode("utf-8", "replace")
            report["avisos"].append("OCR pode errar rótulos. Confirme setas, agrupamentos e fronteiras visualmente.")
            return
    report["avisos"].append("OCR sem resultado. Use modo visual.")


def extract(filename, data, number, mode):
    ext = filename.rsplit(".", 1)[-1].lower()
    report = {"arquivo": filename, "parte": number, "total": 1, "texto": "", "avisos": []}
    if type(number) is not int or not 1 <= number <= 10000 or mode not in ("texto", "visual"):
        raise ValueError("Parâmetros inválidos")
    i = number - 1
    image = None
    parts = None
    if ext == "pdf":
        with pdfium.PdfDocument(data) as doc:
            report["total"] = len(doc)
            page = doc[i]
            try:
                text = page.get_textpage()
                report["texto"] = text.get_text_bounded()
                text.close()
                if mode == "visual" or len(report["texto"].strip()) < 40:
                    scale = min(2.5, 2100 / max(page.get_size()))
                    image = page.render(scale=scale).to_pil().convert("RGB")
            finally:
                page.close()
            report["avisos"].append("O texto do PDF não comprova a topologia. Use modo visual nas páginas com figuras.")
    elif ext == "docx":
        with archive(data) as z:
            parts, media = word(z)
            report["total"] = len(parts) + len(media)
            report["partesTexto"] = len(parts)
            if i >= len(parts):
                name = media[i - len(parts)]
                report["figura"] = name
                if name.lower().endswith(".svg"):
                    report["texto"] = "".join(vector(z.read(name)))
                    report["avisos"].append("SVG em texto. Solicite PNG para conferir a topologia.")
                elif name.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
                    image = bitmap(z.read(name))
                else:
                    report["avisos"].append("Figura não decodificada. Solicite exportação em PNG ou PDF.")
            else:
                report["texto"] = parts[i]
            parts = None
            report["avisos"].append("DOCX por blocos e figuras, sem paginação. Confira SmartArt e objetos incorporados em PDF.")
    elif ext == "doc":
        if not shutil.which("antiword"):
            raise RuntimeError("Para .doc legado instale antiword ou converta para DOCX.")
        proc = subprocess.run(["antiword", "-"], input=data, timeout=15, capture_output=True, check=True)
        parts = blocks(proc.stdout.decode("utf-8", "replace"))
        report["avisos"].append("DOC legado apenas em texto. Exporte diagramas em PNG ou PDF.")
    elif ext in ("png", "jpg", "jpeg", "webp"):
        if i:
            raise ValueError("Imagem única")
        image = bitmap(data)
    elif ext == "drawio":
        parts = drawio(data)
    elif ext == "vsdx":
        with archive(data) as z:
            names = sorted(n for n in z.namelist() if re.fullmatch(r"visio/pages/page\d+\.xml", n))
            parts = [f"[{name}]\n{piece}" for name in names for piece in vector(z.read(name), True)]
    elif ext == "svg":
        parts = vector(data)
        report["avisos"].append("SVG apenas em texto e posições. Exporte em PNG para interpretar setas e fronteiras.")
    elif ext in ("mmd", "mermaid", "puml", "plantuml"):
        parts = blocks(data.decode("utf-8-sig"))
    else:
        raise ValueError("Formato inválido")
    if parts is not None:
        report["total"], report["texto"] = len(parts), parts[i]
    if image is not None:
        visual(image, mode, report)
    if len(report["texto"]) > CHARS:
        report["texto"] = report["texto"][:CHARS]
        report["avisos"].append("Texto parcial. Confira a página visualmente ou solicite o trecho faltante.")
    if not report["texto"].strip() and "imagem" not in report:
        report["avisos"].append("Sem conteúdo legível nesta parte. Registre a lacuna.")
    return report
