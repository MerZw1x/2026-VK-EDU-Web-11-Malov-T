from urllib.parse import parse_qsl

from pathlib import Path

SAMPLE_FILE = Path(__file__).resolve().parent / "static" / "sample.html"

def application(environ, start_response):
    if environ["PATH_INFO"] == "/sample.html":
        start_response("200 OK", [("Content-Type", "text/html; charset=utf-8")])
        return [SAMPLE_FILE.read_bytes()]

    get_params = parse_qsl(environ.get("QUERY_STRING", ""))

    length = int(environ.get("CONTENT_LENGTH") or "0")
    body = environ["wsgi.input"].read(length).decode("utf-8")

    post_params = []
    if environ["REQUEST_METHOD"] == "POST":
        post_params = parse_qsl(body)
    
    response = f"GET: {get_params}\nPOST: {post_params}\n"
    start_response("200 OK", [("Content-Type", "text/plain")])
    return [response.encode("utf-8")]