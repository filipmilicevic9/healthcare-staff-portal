import unittest
import io
import zipfile
from portal.file_validation import valid_document

class FileValidationTests(unittest.TestCase):
    def test_signatures(self):
        self.assertFalse(valid_document('pdf', b'<html>fake</html>'))
        self.assertTrue(valid_document('pdf', b'%PDF-1.7\n%%EOF'))
        self.assertFalse(valid_document('png', b'not png'))
        self.assertTrue(valid_document('txt', 'tekst'.encode()))
        self.assertFalse(valid_document('txt', b'\x00'))
    def test_office_container(self):
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, 'w') as z:
            z.writestr('[Content_Types].xml', '<Types/>')
            z.writestr('word/document.xml', '<document/>')
        self.assertTrue(valid_document('docx', stream.getvalue()))
        self.assertFalse(valid_document('xlsx', stream.getvalue()))
