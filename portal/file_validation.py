"""Conservative format screening; not malware detection."""
import io
import zipfile
import xml.etree.ElementTree as ET


def valid_document(extension, content):
    if not content:
        return False
    if extension == 'pdf':
        return content.startswith(b'%PDF-') and b'%%EOF' in content[-2048:]
    if extension in ('jpg', 'jpeg'):
        return content.startswith(b'\xff\xd8\xff') and content.endswith(b'\xff\xd9')
    if extension == 'png':
        return content.startswith(b'\x89PNG\r\n\x1a\n') and content.endswith(b'IEND\xaeB`\x82')
    if extension == 'txt':
        try:
            return all(c.isprintable() or c in '\r\n\t' for c in content.decode('utf-8-sig'))
        except UnicodeError:
            return False
    if extension in ('doc', 'xls', 'ppt'):
        return content.startswith(bytes.fromhex('d0cf11e0a1b11ae1'))
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as z:
            entries = z.infolist()
            if len(entries) > 10000 or sum(e.file_size for e in entries) > 100 * 1024 * 1024:
                return False
            names = set(z.namelist())
            if extension in ('odt', 'ods'):
                expected = 'text' if extension == 'odt' else 'spreadsheet'
                return 'content.xml' in names and z.getinfo('mimetype').file_size < 256 and z.read('mimetype') == ('application/vnd.oasis.opendocument.' + expected).encode()
            parts = {'docx':'word/document.xml','xlsx':'xl/workbook.xml','pptx':'ppt/presentation.xml'}
            return extension in parts and '[Content_Types].xml' in names and parts[extension] in names and not any(n.lower().endswith('vbaproject.bin') for n in names)
    except (KeyError, ValueError, OSError, zipfile.BadZipFile, RuntimeError):
        return False
