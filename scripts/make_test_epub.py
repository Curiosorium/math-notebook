"""Write a synthetic two-chapter EPUB fixture; contains no private book content."""

import argparse
from pathlib import Path
from zipfile import ZIP_STORED, ZipFile

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("destination", type=Path)
args = parser.parse_args()
if args.destination.exists():
    parser.error("Destination already exists; choose a new test filename")
with ZipFile(args.destination, "w") as book:
    book.writestr("mimetype", "application/epub+zip", compress_type=ZIP_STORED)
    book.writestr(
        "META-INF/container.xml",
        """<?xml version="1.0"?><container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>""",
    )
    book.writestr(
        "OEBPS/content.opf",
        """<?xml version="1.0"?><package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="id"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:identifier id="id">mathnb-synthetic</dc:identifier><dc:title>Synthetic Test Book</dc:title><dc:language>en</dc:language><meta property="dcterms:modified">2026-10-22T00:00:00Z</meta></metadata><manifest><item id="one" href="one.xhtml" media-type="application/xhtml+xml"/><item id="two" href="two.xhtml" media-type="application/xhtml+xml"/><item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/></manifest><spine><itemref idref="one"/><itemref idref="two"/></spine></package>""",
    )
    for key, title in (("one", "One"), ("two", "Two")):
        book.writestr(
            f"OEBPS/{key}.xhtml",
            f"""<?xml version="1.0"?><html xmlns="http://www.w3.org/1999/xhtml"><head><title>Chapter {title}</title></head><body><h1>Synthetic Chapter {title}</h1><p>No private content.</p></body></html>""",
        )
    book.writestr(
        "OEBPS/nav.xhtml",
        """<?xml version="1.0"?><html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops"><head><title>Contents</title></head><body><nav epub:type="toc"><ol><li><a href="one.xhtml">One</a></li><li><a href="two.xhtml">Two</a></li></ol></nav></body></html>""",
    )
print(args.destination)
