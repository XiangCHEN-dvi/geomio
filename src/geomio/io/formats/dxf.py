from io import StringIO

import numpy as np

from ...geometry import Drawing, DrawingRecord


def read_dxf(path):
    import ezdxf
    from ezdxf.lldxf.tagger import ascii_tags_loader, tag_compiler

    doc = ezdxf.readfile(path)
    stream = StringIO()
    doc.write(stream)
    stream.seek(0)
    records = []
    kind = None
    codes = []
    values = []
    for tag in tag_compiler(ascii_tags_loader(stream)):
        if tag.code == 0:
            if kind is not None:
                records.append(
                    DrawingRecord(kind, np.array(codes, dtype=np.int32), values)
                )
            kind = tag.value
            codes, values = [], []
        else:
            codes.append(tag.code)
            values.append(tag.value)
    if kind is not None:
        records.append(DrawingRecord(kind, np.array(codes, dtype=np.int32), values))
    return Drawing(records)


def drawing_document(obj):
    import ezdxf
    from ezdxf.lldxf.types import DXFBinaryTag, DXFTag, DXFVertex

    stream = StringIO()
    for record in obj.records:
        stream.write(DXFTag(0, record.kind).dxfstr())
        for code, value in zip(record.codes, record.values):
            cls = (
                DXFVertex
                if isinstance(value, np.ndarray)
                else DXFBinaryTag
                if isinstance(value, bytes)
                else DXFTag
            )
            stream.write(cls(int(code), value).dxfstr())
    stream.seek(0)
    return ezdxf.read(stream)


def write_dxf(obj, path):
    import ezdxf

    if isinstance(obj, Drawing):
        doc = drawing_document(obj)
    else:
        doc = ezdxf.new()
        space = doc.modelspace()
        for i, j in obj.cells:
            space.add_line(obj.vertices[i], obj.vertices[j])
    doc.saveas(path)
