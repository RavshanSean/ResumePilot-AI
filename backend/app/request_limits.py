"""Optional ASGI request body limit; counts streamed bytes as well as declared length."""
from starlette.responses import JSONResponse


class BodyTooLarge(Exception):
    pass


class RequestBodyLimit:
    def __init__(self, app, max_bytes=320 * 1024 * 1024):
        if type(max_bytes) is not int or max_bytes < 1:
            raise ValueError('Invalid body limit.')
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http':
            return await self.app(scope, receive, send)
        async def reject():
            await JSONResponse({'detail': 'Request too large.'}, status_code=413)(scope, receive, send)
        lengths = [v for k, v in scope.get('headers', []) if k.lower() == b'content-length']
        if lengths:
            raw = lengths[0]
            if len(lengths) != 1 or not raw.isdigit() or len(raw) > 20 or int(raw) > self.max_bytes:
                return await reject()
        total = 0
        started = False
        async def bounded_receive():
            nonlocal total
            message = await receive()
            if message['type'] == 'http.request':
                total += len(message.get('body', b''))
                if total > self.max_bytes:
                    raise BodyTooLarge()
            return message
        async def tracked_send(message):
            nonlocal started
            if message['type'] == 'http.response.start':
                started = True
            await send(message)
        try:
            await self.app(scope, bounded_receive, tracked_send)
        except BodyTooLarge:
            if started:
                raise
            await reject()
