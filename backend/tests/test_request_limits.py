from starlette.testclient import TestClient
from app.request_limits import RequestBodyLimit


async def echo(scope, receive, send):
    while True:
        message = await receive()
        if not message.get('more_body'):
            break
    await send({'type': 'http.response.start', 'status': 200, 'headers': []})
    await send({'type': 'http.response.body', 'body': b'ok'})


def test_declared_body_limit():
    client = TestClient(RequestBodyLimit(echo, max_bytes=4))
    assert client.post('/', content=b'1234').status_code == 200
    assert client.post('/', content=b'12345').status_code == 413


def test_actual_body_limit():
    client = TestClient(RequestBodyLimit(echo, max_bytes=4))
    assert client.post('/', content=b'12345', headers={'content-length': '2'}).status_code == 413
