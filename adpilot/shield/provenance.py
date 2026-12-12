"""Machine-readable marking of AI-generated media (EU AI Act Art. 50(2)).

Every image or video AdPilot generates with a generative model is marked with the IPTC
Digital Source Type in an embedded XMP packet — the marking IPTC recommends and that
Meta, Pinterest, LinkedIn and Google read to apply their own "AI info" labels:

* ``trainedAlgorithmicMedia`` — created by a generative model (an AI photo or video);
* ``compositeSynthetic`` — a composite with at least one generative-AI element (an AI
  photo with AdPilot's designed headline/logo/CTA layer on top).

Formats: PNG (``iTXt`` chunk ``XML:com.adobe.xmp``), JPEG (APP1 XMP segment) and
MP4/MOV (top-level ``uuid`` box BE7ACFCB-97A9-42E8-9C71-999491E3AFAC). Existing XMP is
replaced, never duplicated. Anything else is returned unchanged.

C2PA: when the optional ``c2pa-python`` package is installed AND a signing certificate
is configured (``ADPILOT_C2PA_CERT_FILE`` PEM chain, ``ADPILOT_C2PA_KEY_FILE`` PEM key,
optional ``ADPILOT_C2PA_ALG`` [ES256], ``ADPILOT_C2PA_TSA_URL``), a signed C2PA
manifest with a ``c2pa.created`` action carrying the same digital source type is added
as well. Without both, only XMP is written (``c2pa_status()`` says why). Signing
failures never block generation: the XMP-marked bytes are returned.
"""
from __future__ import annotations

import base64
import logging
import os
import re
import struct
import zlib
from datetime import datetime, timezone
from typing import Optional, Union
from xml.sax.saxutils import escape

_log = logging.getLogger("adpilot.shield.provenance")

IPTC_DST = "http://cv.iptc.org/newscodes/digitalsourcetype/"
SOURCES = ("trainedAlgorithmicMedia", "compositeSynthetic", "compositeWithTrainedAlgorithmicMedia")
XMP_UUID = bytes.fromhex("BE7ACFCB97A942E89C71999491E3AFAC")
_PNG_SIG = b"\x89PNG\r\n\x1a\n"
_JPEG_XMP_NS = b"http://ns.adobe.com/xap/1.0/\x00"
_PNG_XMP_KEY = b"XML:com.adobe.xmp"
_MAX_BYTES = 512 * 1024 * 1024


def xmp_packet(source: str = "trainedAlgorithmicMedia", *, generator: str = "AdPilot",
               description: str = "") -> bytes:
    if source not in SOURCES:
        raise ValueError(f"unknown digital source type {source!r}")
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    desc = description or ("Created with generative AI" if source == "trainedAlgorithmicMedia"
                           else "Contains elements created with generative AI")
    xml = (
        '<?xpacket begin="﻿" id="W5M0MpCehiHzreSzNTczkc9d"?>\n'
        '<x:xmpmeta xmlns:x="adobe:ns:meta/">\n'
        ' <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">\n'
        '  <rdf:Description rdf:about=""\n'
        '    xmlns:Iptc4xmpExt="http://iptc.org/std/Iptc4xmpExt/2008-02-29/"\n'
        '    xmlns:xmp="http://ns.adobe.com/xap/1.0/"\n'
        '    xmlns:dc="http://purl.org/dc/elements/1.1/"\n'
        f'    Iptc4xmpExt:DigitalSourceType="{IPTC_DST}{source}"\n'
        f'    xmp:CreatorTool="{escape(generator[:80], {chr(34): "&quot;"})}"\n'
        f'    xmp:CreateDate="{now}">\n'
        f'   <dc:description><rdf:Alt><rdf:li xml:lang="x-default">{escape(desc[:300])}</rdf:li>'
        '</rdf:Alt></dc:description>\n'
        '  </rdf:Description>\n'
        ' </rdf:RDF>\n'
        '</x:xmpmeta>\n'
        '<?xpacket end="w"?>'
    )
    return xml.encode("utf-8")


# --------------------------------------------------------------------------- #
# Format writers
# --------------------------------------------------------------------------- #
def _png_chunks(data: bytes):
    pos = 8
    while pos + 8 <= len(data):
        length = struct.unpack(">I", data[pos:pos + 4])[0]
        ctype = data[pos + 4:pos + 8]
        end = pos + 12 + length
        if end > len(data):
            raise ValueError("truncated PNG")
        yield ctype, data[pos:end], data[pos + 8:pos + 8 + length]
        pos = end
        if ctype == b"IEND":
            return


def _png_chunk(ctype: bytes, payload: bytes) -> bytes:
    return struct.pack(">I", len(payload)) + ctype + payload + struct.pack(">I", zlib.crc32(ctype + payload) & 0xFFFFFFFF)


def mark_png(data: bytes, xmp: bytes) -> bytes:
    itxt = _png_chunk(b"iTXt", _PNG_XMP_KEY + b"\x00\x00\x00" + b"\x00" + b"\x00" + xmp)
    out = [_PNG_SIG]
    for ctype, raw, payload in _png_chunks(data):
        if ctype == b"iTXt" and payload.startswith(_PNG_XMP_KEY + b"\x00"):
            continue                                    # replace an existing XMP packet
        out.append(raw)
        if ctype == b"IHDR":
            out.append(itxt)
    return b"".join(out)


def mark_jpeg(data: bytes, xmp: bytes) -> bytes:
    if len(xmp) + len(_JPEG_XMP_NS) + 2 > 0xFFFF:
        raise ValueError("XMP packet too large for one APP1 segment")
    seg = b"\xff\xe1" + struct.pack(">H", len(xmp) + len(_JPEG_XMP_NS) + 2) + _JPEG_XMP_NS + xmp
    pos, head = 2, [data[:2]]
    inserted = False
    while pos + 4 <= len(data) and data[pos] == 0xFF:
        marker = data[pos + 1]
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            head.append(data[pos:pos + 2])
            pos += 2
            continue
        if marker == 0xDA or not (0xE0 <= marker <= 0xEF):   # first non-APPn segment
            break
        length = struct.unpack(">H", data[pos + 2:pos + 4])[0]
        seg_raw = data[pos:pos + 2 + length]
        if marker == 0xE1 and seg_raw[4:4 + len(_JPEG_XMP_NS)] == _JPEG_XMP_NS:
            pos += 2 + length                                 # drop the old XMP
            continue
        head.append(seg_raw)
        pos += 2 + length
        if marker == 0xE0 and not inserted:                   # keep JFIF APP0 first
            head.append(seg)
            inserted = True
    if not inserted:
        head.insert(1, seg)
    return b"".join(head) + data[pos:]


def _bmff_boxes(data: bytes):
    pos = 0
    while pos + 8 <= len(data):
        size, btype = struct.unpack(">I4s", data[pos:pos + 8])
        hdr = 8
        if size == 1:
            if pos + 16 > len(data):
                raise ValueError("truncated box")
            size = struct.unpack(">Q", data[pos + 8:pos + 16])[0]
            hdr = 16
        elif size == 0:
            size = len(data) - pos
        if size < hdr or pos + size > len(data):
            raise ValueError("malformed box")
        yield btype, pos, size, hdr
        pos += size
    if pos != len(data):
        raise ValueError("trailing bytes")


def mark_mp4(data: bytes, xmp: bytes) -> bytes:
    """Append a top-level XMP ``uuid`` box (existing ones are dropped). Appending at the
    end never moves ``mdat``, so the ``moov`` chunk offsets stay valid."""
    boxes = list(_bmff_boxes(data))
    if not boxes or boxes[0][0] != b"ftyp":
        raise ValueError("not an ISO BMFF file")
    keep = []
    for btype, pos, size, hdr in boxes:
        if btype == b"uuid" and data[pos + hdr:pos + hdr + 16] == XMP_UUID:
            if pos + size != len(data):
                raise ValueError("XMP box is not last; refusing to move boxes")
            continue
        keep.append(data[pos:pos + size])
    box = struct.pack(">I", 8 + 16 + len(xmp)) + b"uuid" + XMP_UUID + xmp
    return b"".join(keep) + box


def sniff(data: bytes) -> str:
    if data[:8] == _PNG_SIG:
        return "image/png"
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if len(data) > 12 and data[4:8] == b"ftyp":
        return "video/mp4"
    return ""


def mark_bytes(data: bytes, *, source: str = "trainedAlgorithmicMedia", generator: str = "AdPilot",
               description: str = "", sign: bool = True) -> bytes:
    """``data`` with the AI marking embedded; unchanged for unknown formats or on error."""
    if not data or len(data) > _MAX_BYTES:
        return data
    xmp = xmp_packet(source, generator=generator, description=description)
    mime = sniff(data)
    try:
        if mime == "image/png":
            out = mark_png(data, xmp)
        elif mime == "image/jpeg":
            out = mark_jpeg(data, xmp)
        elif mime == "video/mp4":
            out = mark_mp4(data, xmp)
        else:
            return data
    except Exception as e:
        _log.warning("could not embed AI marking (%s): %s", mime, e)
        return data
    return c2pa_sign(out, mime, source) if sign else out


_DATA_URI = re.compile(r"^data:(image/(?:png|jpeg)|video/mp4);base64,", re.I)


def mark_media(media: Union[bytes, str, None], **kw) -> Union[bytes, str, None]:
    """Mark bytes or a ``data:`` URI; returns the same type it was given."""
    if isinstance(media, (bytes, bytearray)):
        return mark_bytes(bytes(media), **kw)
    if isinstance(media, str):
        m = _DATA_URI.match(media)
        if not m:
            return media
        try:
            raw = base64.b64decode(media[m.end():], validate=False)
        except Exception:
            return media
        marked = mark_bytes(raw, **kw)
        mime = sniff(marked) or m.group(1)
        return f"data:{mime};base64," + base64.b64encode(marked).decode("ascii")
    return media


_DST_RE = re.compile(rb'DigitalSourceType\s*=\s*"' + re.escape(IPTC_DST.encode()) + rb'([A-Za-z]+)"')
_DST_EL = re.compile(rb"<Iptc4xmpExt:DigitalSourceType[^>]*>\s*" + re.escape(IPTC_DST.encode()) + rb"([A-Za-z]+)")


def digital_source_type(data: bytes) -> Optional[str]:
    """The IPTC digital source type embedded in ``data`` (None when unmarked)."""
    if not data:
        return None
    m = _DST_RE.search(data) or _DST_EL.search(data)
    return m.group(1).decode("ascii") if m else None


# --------------------------------------------------------------------------- #
# Provenance records for text and API/MCP responses (Art. 50(2) for generated text)
# --------------------------------------------------------------------------- #
# Generated ad copy has no file to embed metadata in, so the marking travels WITH the
# text: every creative in an API/MCP response and in an export carries this record.
# ``digitalSourceType`` uses the same IPTC vocabulary as the media marking above, so
# one reader understands both. Published captions are left unchanged unless the brand
# opts in to a visible label (shield/ai_label.py).
GENERATOR = "AdPilot"
TEXT_SOURCE = "trainedAlgorithmicMedia"         # copy written by a generative model
MEDIA_SOURCE = "compositeSynthetic"             # a creative/video with generated elements


def _iso(created) -> str:
    if isinstance(created, datetime):
        dt = created if created.tzinfo else created.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if isinstance(created, str) and created.strip():
        return created.strip()[:40]
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def record(content: str = "text", *, ai_generated: bool = True, source: str = TEXT_SOURCE,
           created=None, embedded: str = "") -> dict:
    """A machine-readable provenance record: ``{"ai_generated", "digitalSourceType",
    "digitalSourceTypeUri", "generator", "created", "content"}`` (plus ``embedded`` when
    the same marking is also written into the file, e.g. ``"IPTC XMP"``).
    ``digitalSourceType`` is ``None`` for content no generative model made."""
    if ai_generated and source not in SOURCES:
        raise ValueError(f"unknown digital source type {source!r}")
    out = {"ai_generated": bool(ai_generated),
           "digitalSourceType": source if ai_generated else None,
           "digitalSourceTypeUri": (IPTC_DST + source) if ai_generated else None,
           "generator": GENERATOR, "created": _iso(created), "content": content}
    if embedded and ai_generated:
        out["embedded"] = embedded
    return out


def variant_record(*, text_ai: bool, image_ai: bool, created=None) -> dict:
    """The record for one generated ad variant. The top level summarises the creative
    (``ai_generated`` when the copy or the picture was made by a generative model;
    ``digitalSourceType`` is the copy's when the copy is generated, else the picture's);
    ``text`` and ``media`` describe the copy and the picture on their own."""
    text = record("text", ai_generated=text_ai, created=created)
    media = record("image", ai_generated=image_ai, source=MEDIA_SOURCE, created=text["created"],
                   embedded="IPTC XMP" if image_ai else "")
    top = text if text_ai else (media if image_ai else text)
    out = {k: top[k] for k in ("ai_generated", "digitalSourceType", "digitalSourceTypeUri")}
    out.update(generator=GENERATOR, created=text["created"], content="creative", text=text, media=media)
    return out


def media_record(content: str = "video", *, created=None, source: str = MEDIA_SOURCE) -> dict:
    """The record for generated media whose file also carries the XMP marking."""
    return record(content, ai_generated=True, source=source, created=created, embedded="IPTC XMP")


# --------------------------------------------------------------------------- #
# Optional C2PA manifest (c2pa-python)
# --------------------------------------------------------------------------- #
def _c2pa_files() -> tuple[str, str]:
    return (os.environ.get("ADPILOT_C2PA_CERT_FILE", "").strip(),
            os.environ.get("ADPILOT_C2PA_KEY_FILE", "").strip())


def c2pa_status() -> dict:
    """Whether C2PA signing is active, and if not, why (for /diag and the studio)."""
    try:
        import c2pa  # noqa: F401
    except Exception:
        return {"enabled": False, "reason": "c2pa-python is not installed (XMP/IPTC marking only)"}
    cert, key = _c2pa_files()
    if not (cert and key):
        return {"enabled": False, "reason": "no C2PA signing certificate configured (XMP/IPTC marking only)"}
    if not (os.path.isfile(cert) and os.path.isfile(key)):
        return {"enabled": False, "reason": "C2PA certificate or key file not found"}
    return {"enabled": True, "reason": ""}


def c2pa_sign(data: bytes, mime: str, source: str) -> bytes:
    if not c2pa_status()["enabled"]:
        return data
    import io
    import json

    import c2pa

    cert_file, key_file = _c2pa_files()
    try:
        with open(cert_file, "rb") as f:
            cert = f.read()
        with open(key_file, "rb") as f:
            key = f.read()
        alg_name = (os.environ.get("ADPILOT_C2PA_ALG", "ES256") or "ES256").strip().upper()
        alg = getattr(c2pa.C2paSigningAlg, alg_name)
        tsa = os.environ.get("ADPILOT_C2PA_TSA_URL", "").strip()
        info = c2pa.C2paSignerInfo(alg=alg, sign_cert=cert, private_key=key,
                                   ta_url=tsa.encode() if tsa else None)
        manifest = {
            "claim_generator_info": [{"name": "AdPilot"}],
            "assertions": [{"label": "c2pa.actions", "data": {"actions": [
                {"action": "c2pa.created", "digitalSourceType": IPTC_DST + source}]}}],
        }
        src, dst = io.BytesIO(data), io.BytesIO()
        with c2pa.Signer.from_info(info) as signer, c2pa.Builder(json.dumps(manifest)) as builder:
            builder.sign(signer, mime, src, dst)
        signed = dst.getvalue()
        return signed or data
    except Exception as e:
        _log.warning("C2PA signing failed; keeping XMP marking only: %s", str(e)[:200])
        return data
