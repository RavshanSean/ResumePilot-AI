import json, struct, socketserver, socket
from parser_logic import parse_resume, extract_text

def read(sock,n):
    out=bytearray()
    while len(out)<n:
        part=sock.recv(min(65536,n-len(out)))
        if not part: raise ValueError('Incomplete request')
        out.extend(part)
    return bytes(out)
class Handler(socketserver.BaseRequestHandler):
    def handle(self):
        self.request.settimeout(15)
        try:
            n=struct.unpack('!I',read(self.request,4))[0]
            if not 2<=n<=10*1024*1024+2: raise ValueError('Invalid size')
            raw=read(self.request,n)
            mode,kind=raw[:1],raw[1:2]
            if mode not in (b'm',b'w') or kind not in (b'p',b'd'): raise ValueError('Invalid request')
            fn=parse_resume if mode==b'm' else extract_text
            result={'text':fn('resume.pdf' if kind==b'p' else 'resume.docx',raw[2:])}
        except Exception:
            result={'error':'Unable to read this document.'}
        payload=json.dumps(result,ensure_ascii=False).encode()
        self.request.sendall(struct.pack('!I',len(payload))+payload)
class Server(socketserver.ForkingMixIn,socketserver.TCPServer):
    max_children=2
    allow_reuse_address=True
    def service_actions(self):
        super().service_actions()
if __name__=='__main__':
    import signal
    old=Handler.handle
    def bounded(self):
        signal.alarm(20)
        try: old(self)
        finally: signal.alarm(0)
    Handler.handle=bounded
    with Server(('0.0.0.0',8090),Handler) as server: server.serve_forever()
