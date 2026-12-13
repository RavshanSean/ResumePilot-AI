"""Low-cost defenses before parsing untrusted resume uploads.

This is *not* malware scanning or parser sandboxing. An isolated parser worker
with resource limits and an AV engine is still required before production.
"""
from pathlib import PurePosixPath
import io
import stat
import zipfile

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_MEMBERS = 2048
MAX_MEMBER_UNCOMPRESSED = 16 * 1024 * 1024
MAX_ARCHIVE_UNCOMPRESSED = 64 * 1024 * 1024
MAX_RATIO = 200
FORBIDDEN_PARTS = (
    'vbaproject.bin', 'vbadata.xml',
)
FORBIDDEN_FOLDERS = ('activex', 'embeddings')


def _validate_structure(filename: str, data: bytes) -> None:
    if (not isinstance(filename, str) or not filename or len(filename) > 255
            or '\x00' in filename or '/' in filename or '\\' in filename
            or filename in {'.', '..'}):
        raise ValueError('Invalid resume filename.')
    extension = PurePosixPath(filename).suffix.lower()
    if extension not in {'.pdf', '.docx'}:
        raise ValueError('Only PDF and DOCX files are supported.')
    if not isinstance(data, bytes) or not 0 < len(data) <= MAX_UPLOAD_BYTES:
        raise ValueError('Files must be nonempty and no larger than 10 MB.')
    if extension == '.pdf':
        if not data.startswith(b'%PDF-'):
            raise ValueError('Unable to read PDF. File contents do not match the PDF extension.')
        return
    if not data.startswith(b'PK\x03\x04'):
        raise ValueError('File contents do not match the DOCX extension.')
    try:
        with zipfile.ZipFile(io.BytesIO(data), 'r') as archive:
            members = archive.infolist()
            if not members or len(members) > MAX_MEMBERS:
                raise ValueError('Invalid or excessive DOCX archive entries.')
            seen = set()
            total = 0
            for item in members:
                name = item.filename
                path = PurePosixPath(name)
                # Reject duplicate ZIP entries, traversal, Windows paths, symlinks
                # and archive members with outsize decompression requirements.
                if (not name or '\\' in name or '\x00' in name or
                        path.is_absolute() or any(part in ('', '.', '..') for part in name.rstrip('/').split('/')) or
                        name in seen):
                    raise ValueError('Unsafe DOCX archive member.')
                seen.add(name)
                if item.flag_bits & 0x1 or item.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
                    raise ValueError('Unsupported DOCX archive encryption or compression.')
                mode = item.external_attr >> 16
                if stat.S_IFMT(mode) == stat.S_IFLNK:
                    raise ValueError('DOCX archive links are not permitted.')
                lower = name.lower().rstrip('/')
                parts = lower.split('/')
                if (parts[-1] in FORBIDDEN_PARTS or
                        any(part in FORBIDDEN_FOLDERS for part in parts) or
                        lower.endswith(('.bin', '.exe', '.dll', '.js', '.vbs', '.ps1', '.bat'))):
                    raise ValueError('Embedded executable content is not supported in DOCX.')
                if item.file_size > MAX_MEMBER_UNCOMPRESSED:
                    raise ValueError('DOCX archive member exceeds decompression limit.')
                total += item.file_size
                if total > MAX_ARCHIVE_UNCOMPRESSED:
                    raise ValueError('DOCX archive exceeds decompression limit.')
                if (item.file_size > 1024 * 1024 and
                        item.file_size / max(item.compress_size, 1) > MAX_RATIO):
                    raise ValueError('DOCX archive has excessive compression ratio.')
            if '[Content_Types].xml' not in seen or 'word/document.xml' not in seen:
                raise ValueError('DOCX is missing required document parts.')
    except (zipfile.BadZipFile, zipfile.LargeZipFile, OSError, OverflowError) as exc:
        raise ValueError('Invalid DOCX archive.') from exc


def validate_resume_upload(filename: str, data: bytes) -> None:
    _validate_structure(filename, data)
    from app.malware_scanner import scan_resume
    scan_resume(data)
