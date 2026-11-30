from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer


def build_pdf(start, end, doctors, days, entries, institution, service_label="Специјалистичка служба"):
    regular = next(p for p in [r'C:\Windows\Fonts\arial.ttf','/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'] if Path(p).is_file())
    bold = next((p for p in [r'C:\Windows\Fonts\arialbd.ttf','/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'] if Path(p).is_file()), regular)
    pdfmetrics.registerFont(TTFont('PortalPDF',regular))
    pdfmetrics.registerFont(TTFont('PortalPDFBold',bold))
    buf=BytesIO(); paper=landscape(A4)
    doc=SimpleDocTemplate(buf,pagesize=paper,leftMargin=30,rightMargin=30,topMargin=24,bottomMargin=22,title='Распоред рада — '+service_label)
    navy=colors.HexColor('#18354B'); line=colors.HexColor('#DCE5EB')
    normal=ParagraphStyle('cell',fontName='PortalPDF',fontSize=8,leading=11,alignment=TA_CENTER,textColor=navy)
    name=ParagraphStyle('name',parent=normal,fontName='PortalPDFBold',alignment=TA_LEFT)
    head=ParagraphStyle('head',parent=normal,fontName='PortalPDFBold',fontSize=9.5,leading=13,textColor=colors.white)
    subtitle=ParagraphStyle('subtitle',parent=normal,fontSize=9,leading=13,textColor=colors.HexColor('#5D7080'))
    title=ParagraphStyle('title',parent=normal,fontName='PortalPDFBold',fontSize=17,leading=22)
    fmt=lambda d:f'{d[8:10]}.{d[5:7]}.{d[:4]}.'
    story=[Paragraph(escape(institution),subtitle),Spacer(1,4),Paragraph('РАСПОРЕД РАДА ЛЕКАРА',title),Spacer(1,3),Paragraph(escape(service_label),subtitle),Spacer(1,7),Paragraph(f'{fmt(start)} — {fmt(end)}',normal),Spacer(1,16)]
    rows=[[Paragraph('ЛЕКАР / САРАДНИК',head)]+[Paragraph(f'{escape(label)}<br/><font size="8">{fmt(day)}</font>',head) for day,label in days]]
    for doctor in doctors:
        label=escape(doctor['ime'])
        if doctor['zvanje']:
            label += '<br/><font name="PortalPDF" size="7.5" color="#5D7080">'+escape(doctor['zvanje'])+'</font>'
        row=[Paragraph(label,name)]
        for day,_ in days:
            e=entries.get((doctor['id'],day)); shift=(e['smena'] or '') if e else ''; duty=(e['detalj1'] or '') if e else ''
            col='#B42332' if shift in ('Не ради','Празник') else '#147A4A'
            parts=[f'<font color="{col}">{escape(shift)}</font>'] if shift else []
            if duty: parts.append(escape(duty))
            row.append(Paragraph('<br/>'.join(parts),normal))
        rows.append(row)
    if not doctors: rows.append([Paragraph('Нема запослених',name)]+['']*5)
    available=doc.width-12
    table=Table(rows,colWidths=[167]+[(available-167)/5]*5,repeatRows=1,hAlign='CENTER')
    table.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),navy),('VALIGN',(0,0),(-1,-1),'MIDDLE'),('ALIGN',(0,0),(-1,-1),'CENTER'),('TOPPADDING',(0,0),(-1,-1),7),('BOTTOMPADDING',(0,0),(-1,-1),7),('LEFTPADDING',(0,0),(-1,-1),8),('RIGHTPADDING',(0,0),(-1,-1),8),('GRID',(0,0),(-1,-1),.45,line),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,colors.HexColor('#F4F8FA')])]))
    story.append(table); doc.build(story); buf.seek(0); return buf
