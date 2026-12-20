"""Krita painting assistants (perspective rulers) for a page, from each panel's Blender camera.

Krita's scripting API cannot add assistants, so they are written into the saved .kra the way Krita
itself stores them (Krita 5.2: `maindoc.xml` lists them under <IMAGE><assistants>, each one is an XML
file at `<image name>/assistants/<file>`). Every panel gets a *local* vanishing-point assistant per
axis of the set: it only snaps strokes inside that panel's frame, so ten panels with ten cameras do
not fight. Pure Python (zipfile + ElementTree), no Krita import: it runs after the document is saved
and closed, and is tested without Krita.
"""
from __future__ import annotations

import os
import shutil
import tempfile
import zipfile
from xml.sax.saxutils import quoteattr

# axis colours: x red, y green, z (verticals) blue, so the artist sees which ruler is which
AXIS_COLOUR = {"x": "200,60,60,255", "y": "60,160,60,255", "z": "60,90,210,255"}
KIND = "vanishing point"


def assistant_xml(vp, rect, first_id, colour):
    """One local vanishing-point assistant: handle 0 is the point, handles 1-2 the corners of the
    panel it applies to (page pixels)."""
    x, y, w, h = rect
    pts = [(vp[0], vp[1]), (x, y), (x + w, y + h)]
    handles = "".join('<handle id="%d" x="%.3f" y="%.3f"/>' % (first_id + i, px, py) for i, (px, py) in enumerate(pts))
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<assistant type=%s active="1" useCustomColor="1" customColor=%s locked="0" '
            'editorWidgetOffset_X="0.000" editorWidgetOffset_Y="0.000">'
            '<angleDensity value="15"/><isLocal value="1"/>'
            '<handles>%s</handles></assistant>\n') % (quoteattr(KIND), quoteattr(colour), handles)


def page_assistants(panels):
    """[(filename, xml)] for a page's panels: [{"rect": [x, y, w, h], "vanishing": [{"axis", "x", "y"}]}].
    Handle ids are unique across the page (Krita shares handles with equal ids)."""
    out, next_id = [], 0
    for p in panels:
        rect = p.get("rect")
        if not rect:
            continue
        for v in p.get("vanishing") or []:
            name = "%s%d.assistant" % (KIND, len(out))
            out.append((name, assistant_xml((float(v["x"]), float(v["y"])), rect, next_id,
                                            AXIS_COLOUR.get(v.get("axis"), "120,120,120,255"))))
            next_id += 3
    return out


def add_to_kra(kra_path, panels):
    """Write the panels' perspective assistants into a saved .kra. Returns how many were added."""
    items = page_assistants(panels)
    if not items:
        return 0
    with zipfile.ZipFile(kra_path) as z:
        entries = [(i, z.read(i.filename)) for i in z.infolist()]
    main = next(data for i, data in entries if i.filename == "maindoc.xml").decode("utf-8")
    start = main.index("<IMAGE ")
    tag_end = main.index(">", start)
    image_tag = main[start:tag_end]
    name = image_tag.split(' name="', 1)[1].split('"', 1)[0]
    listing = "<assistants>%s</assistants>" % "".join(
        '<assistant type=%s filename=%s/>' % (quoteattr(KIND), quoteattr(fn)) for fn, _ in items)
    close = main.index("</IMAGE>", tag_end)
    main = main[:close] + listing + "\n " + main[close:]
    fd, tmp = tempfile.mkstemp(suffix=".kra", dir=os.path.dirname(os.path.abspath(kra_path)))
    os.close(fd)
    with zipfile.ZipFile(tmp, "w") as out:
        for info, data in entries:
            if info.filename == "maindoc.xml":
                data = main.encode("utf-8")
            elif "/assistants/" in info.filename:
                continue  # replaced below
            # the mimetype entry stays first and uncompressed (Krita checks it)
            out.writestr(info, data, compress_type=zipfile.ZIP_STORED if info.filename == "mimetype" else zipfile.ZIP_DEFLATED)
        for fn, xml in items:
            out.writestr("%s/assistants/%s" % (name, fn), xml.encode("utf-8"), compress_type=zipfile.ZIP_DEFLATED)
    shutil.move(tmp, kra_path)
    return len(items)
