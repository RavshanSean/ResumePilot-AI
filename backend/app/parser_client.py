import os, socket, struct, json, time
from pathlib import Path

def _remote_extract(filename,data,worker=False):
    from app.upload_security import validate_resume_upload
    validate_resume_upload(filename,data)
    if os.getenv('RESUMEPILOT_PARSER_MODE')=='test' and os.getenv('PYTEST_CURRENT_TEST'):
        from app.parser_logic import parse_resume, extract_text
        return (extract_text if worker else parse_resume)(filename,data)
    deadline=time.monotonic()+25
    try:
        with socket.create_connection(('resume-parser',8090),timeout=5) as sock:
            def remaining():
                left=deadline-time.monotonic()
                if left<=0: raise TimeoutError()
                sock.settimeout(left)
            def read(n):
                out=bytearray()
                while len(out)<n:
                    remaining()
                    part=sock.recv(min(65536,n-len(out)))
                    if not part: raise OSError('Incomplete response')
                    out.extend(part)
                return bytes(out)
            payload=(b'w' if worker else b'm')+(b'p' if Path(filename).suffix.lower()=='.pdf' else b'd')+data
            remaining()
            sock.sendall(struct.pack('!I',len(payload))+payload)
            n=struct.unpack('!I',read(4))[0]
            if not 0<n<=1300000: raise ValueError('Invalid parser response')
            result=json.loads(read(n))
            text=result.get('text')
            if not isinstance(text,str) or not text.strip() or len(text)>100000: raise ValueError('Invalid parser result')
            return text
    except (OSError,ValueError,AttributeError):
        raise ValueError('Unable to read this document. Secure parser unavailable or document invalid.') from None


def remote_extract(*args, **kwargs):
    from app.operational_metrics import record
    try:
        result = _remote_extract(*args, **kwargs)
    except ValueError as exc:
        outcome = {
            "Document rejected by malware protection.": "blocked",
            "Document security signatures are outdated.": "stale_signatures",
            "Document security scan unavailable. Try again later.": "unavailable",
        }.get(str(exc), "failed")
        record("document_parser", outcome)
        raise
    record("document_parser", "success")
    return result
