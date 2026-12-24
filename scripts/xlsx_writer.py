"""Minimal .xlsx writer (stdlib zipfile only) — an .xlsx is just a zip of XML parts, so no
library is needed to produce one either. Used for fix-list.xlsx when openpyxl is absent.

Usage: from xlsx_writer import write_xlsx
       write_xlsx('fix-list.xlsx', ['date','amount','note'], [['2026-01-05',1000,'ok']], sheet='Fix list')
"""
import datetime
import math
import re
import zipfile

ILLEGAL_XML = re.compile('[^\t\n\r\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]')
MAX_CELL_TEXT = 32767  # Excel reports a corrupt file above this
TEXT, HEADER, WHOLE, DECIMAL, DATE, DATETIME = range(6)  # positions in cellXfs below

def esc(s):
    s = ILLEGAL_XML.sub('', str(s))
    return s.replace('&','&amp;').replace('<','&lt;').replace('>','&gt;').replace('"','&quot;')

def sheet_name(name):
    """Excel allows 31 characters, none of []:*?/\\, and no apostrophe at either end."""
    name = re.sub(r'[\[\]:*?/\\]', '-', ILLEGAL_XML.sub('', str(name)))
    return name.strip().strip("'")[:31].rstrip("' ") or 'Sheet1'

def as_date(v):
    """Return a date/datetime for date objects and 'YYYY-MM-DD' text, else None."""
    if isinstance(v, str) and re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', v):
        try:
            v = datetime.date.fromisoformat(v)
        except ValueError:
            return None
    # Excel's day numbers are off by one before March 1900.
    return v if isinstance(v, datetime.date) and v.year > 1900 else None

def serial(d):
    days = d.toordinal() - datetime.date(1899, 12, 30).toordinal()
    if isinstance(d, datetime.datetime):
        return days + (d.hour * 3600 + d.minute * 60 + d.second) / 86400
    return days

def write_xlsx(path, headers, rows, sheet='Fix list'):
    """Numbers and dates become real Excel numbers and dates; NaN and infinity become blank."""
    def cell(ref, v, header=False):
        if v is None or v=='': return ''
        if isinstance(v,(int,float)) and not isinstance(v,bool):
            if not math.isfinite(v): return ''
            style = HEADER if header else WHOLE if v == int(v) else DECIMAL
            return f'<c r="{ref}" s="{style}"><v>{v}</v></c>'
        day = None if header else as_date(v)
        if day is not None:
            style = DATETIME if isinstance(day, datetime.datetime) else DATE
            return f'<c r="{ref}" s="{style}"><v>{serial(day)}</v></c>'
        text = esc(str(v)[:MAX_CELL_TEXT])
        return f'<c r="{ref}" t="inlineStr" s="{HEADER if header else TEXT}"><is><t xml:space="preserve">{text}</t></is></c>'
    def colname(i):
        s=''
        while True:
            s=chr(65+i%26)+s; i=i//26-1
            if i<0: break
        return s
    xml=['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
         '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>']
    xml.append('<row r="1">'+''.join(cell(f'{colname(i)}1',h,header=True) for i,h in enumerate(headers))+'</row>')
    for r,row in enumerate(rows, start=2):
        xml.append(f'<row r="{r}">'+''.join(cell(f'{colname(i)}{r}',v) for i,v in enumerate(row))+'</row>')
    xml.append('</sheetData></worksheet>')
    sheetxml=''.join(xml)
    styles='''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
<numFmts count="4"><numFmt numFmtId="164" formatCode="#,##0"/><numFmt numFmtId="165" formatCode="#,##0.00"/><numFmt numFmtId="166" formatCode="yyyy-mm-dd"/><numFmt numFmtId="167" formatCode="yyyy-mm-dd hh:mm"/></numFmts>
<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><name val="Calibri"/></font></fonts>
<fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills>
<borders count="1"><border/></borders>
<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
<cellXfs count="6">
<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>
<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/>
<xf numFmtId="164" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>
<xf numFmtId="165" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>
<xf numFmtId="166" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>
<xf numFmtId="167" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>
</cellXfs>
<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>
</styleSheet>'''
    ct='''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>
</Types>'''
    rels='''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>
</Relationships>'''
    wb=f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
<sheets><sheet name="{esc(sheet_name(sheet))}" sheetId="1" r:id="rId1"/></sheets></workbook>'''
    wbrels='''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>
<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
</Relationships>'''
    with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml',ct)
        z.writestr('_rels/.rels',rels)
        z.writestr('xl/workbook.xml',wb)
        z.writestr('xl/_rels/workbook.xml.rels',wbrels)
        z.writestr('xl/styles.xml',styles)
        z.writestr('xl/worksheets/sheet1.xml',sheetxml)
