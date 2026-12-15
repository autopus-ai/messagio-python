"""XLSX downloads: bounded, framed exactly as declared, and structurally checked.

The archive must be the six canonical parts, each CRC-checked, expanded to at most 32 MiB,
with the four fixed manifest documents byte-identical to the export contract and both
worksheets in the canonical inline-string frame. Cell-level reconciliation of rows against the
query (performed by the Java SDK) is not repeated here.
"""

from __future__ import annotations

import io
import zipfile

from .results import protocol
from ..core.transport import Transport
from ..core.errors import HttpError, ProtocolError
from .models import Download

MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
COMPRESSED_LIMIT = 8 * 1024 * 1024
EXPANDED_LIMIT = 32 * 1024 * 1024
_XML = '<?xml version="1.0" encoding="UTF-8"?>'
_SHEET = "application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"
MANIFEST = {
    "[Content_Types].xml": _XML + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
    '<Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" '
    'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
    f'<Override PartName="/xl/worksheets/sheet1.xml" ContentType="{_SHEET}"/>'
    f'<Override PartName="/xl/worksheets/sheet2.xml" ContentType="{_SHEET}"/></Types>',
    "_rels/.rels": _XML + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
    'officeDocument" Target="xl/workbook.xml"/></Relationships>',
    "xl/workbook.xml": _XML + '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
    'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
    '<sheet name="Messages" sheetId="1" r:id="rId1"/><sheet name="Metadata" sheetId="2" r:id="rId2"/>'
    '</sheets></workbook>',
    "xl/_rels/workbook.xml.rels": _XML + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/'
    'relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
    'relationships/worksheet" Target="worksheets/sheet1.xml"/><Relationship Id="rId2" '
    'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
    'Target="worksheets/sheet2.xml"/></Relationships>',
}
SHEETS = ("xl/worksheets/sheet1.xml", "xl/worksheets/sheet2.xml")
_SHEET_PREFIX = _XML + '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'
_SHEET_SUFFIX = "</sheetData></worksheet>"


def parts(content: bytes, wallet: bool, credential: str) -> dict:
    """The validated parts of one workbook, or ProtocolError."""
    try:
        archive = zipfile.ZipFile(io.BytesIO(content))
        infos = archive.infolist()
        names = [info.filename for info in infos]
        protocol(len(names) == 6 and set(names) == set(MANIFEST) | set(SHEETS))
        protocol(sum(info.file_size for info in infos) <= EXPANDED_LIMIT)
        protocol(all(info.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED) for info in infos))
        values = {info.filename: archive.read(info).decode("utf-8") for info in infos}
    except (zipfile.BadZipFile, zipfile.LargeZipFile, UnicodeError, ValueError, EOFError, OSError, KeyError):
        raise ProtocolError() from None
    for name, xml in MANIFEST.items():
        if wallet and name == "xl/workbook.xml":
            xml = xml.replace('name="Messages"', 'name="Ledger"')
        protocol(values[name] == xml)
    for name in SHEETS:
        protocol(values[name].startswith(_SHEET_PREFIX) and values[name].endswith(_SHEET_SUFFIX))
        protocol('<row r="1">' in values[name] or name == SHEETS[1])
    protocol(all(credential not in value for value in values.values()))
    return values


def download(transport: Transport, credential: str, url: str, filename: str) -> Download:
    response = transport.request(url, "GET", limit=COMPRESSED_LIMIT)
    if response.status != 200:
        raise HttpError(response.status)
    headers = response.headers
    protocol(headers.get("content-type") == MIME
             and headers.get("content-disposition") == f'attachment; filename="{filename}"'
             and headers.get("cache-control") == "no-store"
             and headers.get("x-content-type-options") == "nosniff"
             and headers.get("content-length") == str(len(response.body)))
    parts(response.body, filename == "wallet-ledger.xlsx", credential)
    return Download(response.body, filename, MIME)
