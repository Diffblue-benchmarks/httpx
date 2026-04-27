from __future__ import annotations

import os
import tempfile

import pytest

import httpx
from httpx._auth import (
    Auth,
    BasicAuth,
    DigestAuth,
    FunctionAuth,
    NetRCAuth,
    _DigestAuthChallenge,
)
from httpx._exceptions import ProtocolError
from httpx._models import Request, Response


# --- Helpers ---


def make_request(method="GET", url="https://example.com/") -> Request:
    return Request(method, url)


def make_response(status_code=200, headers=None) -> Response:
    return Response(status_code, headers=headers)


# --- Auth base class ---


def test_auth_flow_yields_request():
    auth = Auth()
    request = make_request()
    flow = auth.auth_flow(request)
    yielded = next(flow)
    assert yielded is request
    with pytest.raises(StopIteration):
        next(flow)


def test_sync_auth_flow_basic():
    auth = Auth()
    request = make_request()
    flow = auth.sync_auth_flow(request)
    req = next(flow)
    assert req is request
    response = make_response(200)
    with pytest.raises(StopIteration):
        flow.send(response)


def test_sync_auth_flow_requires_request_body(mocker):
    auth = Auth()
    auth.requires_request_body = True
    request = make_request()
    mocker.patch.object(request, "read", return_value=None)
    flow = auth.sync_auth_flow(request)
    req = next(flow)
    request.read.assert_called_once()
    assert req is request
    response = make_response(200)
    with pytest.raises(StopIteration):
        flow.send(response)


def test_sync_auth_flow_requires_response_body(mocker):
    auth = Auth()
    auth.requires_response_body = True
    request = make_request()
    flow = auth.sync_auth_flow(request)
    req = next(flow)
    response = make_response(200)
    mocker.patch.object(response, "read", return_value=None)
    with pytest.raises(StopIteration):
        flow.send(response)
    response.read.assert_called_once()


@pytest.mark.anyio
async def test_async_auth_flow_basic():
    auth = Auth()
    request = make_request()
    flow = auth.async_auth_flow(request)
    req = await flow.__anext__()
    assert req is request
    response = make_response(200)
    with pytest.raises(StopAsyncIteration):
        await flow.asend(response)


@pytest.mark.anyio
async def test_async_auth_flow_requires_request_body(mocker):
    auth = Auth()
    auth.requires_request_body = True
    request = make_request()
    mocker.patch.object(request, "aread", return_value=None)
    flow = auth.async_auth_flow(request)
    req = await flow.__anext__()
    request.aread.assert_called_once()
    assert req is request
    response = make_response(200)
    with pytest.raises(StopAsyncIteration):
        await flow.asend(response)


@pytest.mark.anyio
async def test_async_auth_flow_requires_response_body(mocker):
    auth = Auth()
    auth.requires_response_body = True
    request = make_request()
    flow = auth.async_auth_flow(request)
    req = await flow.__anext__()
    response = make_response(200)
    mocker.patch.object(response, "aread", return_value=None)
    with pytest.raises(StopAsyncIteration):
        await flow.asend(response)
    response.aread.assert_called_once()


# --- FunctionAuth ---


def test_function_auth_init():
    func = lambda r: r
    auth = FunctionAuth(func)
    assert auth._func is func


def test_function_auth_flow():
    def add_header(request: Request) -> Request:
        request.headers["X-Custom"] = "value"
        return request

    auth = FunctionAuth(add_header)
    request = make_request()
    flow = auth.auth_flow(request)
    req = next(flow)
    assert req.headers["X-Custom"] == "value"
    with pytest.raises(StopIteration):
        next(flow)


# --- BasicAuth ---


def test_basic_auth_init():
    auth = BasicAuth("user", "pass")
    assert auth._auth_header.startswith("Basic ")


def test_basic_auth_flow():
    auth = BasicAuth("user", "pass")
    request = make_request()
    flow = auth.auth_flow(request)
    req = next(flow)
    assert "Authorization" in req.headers
    assert req.headers["Authorization"].startswith("Basic ")
    with pytest.raises(StopIteration):
        next(flow)


def test_basic_auth_build_auth_header_string():
    auth = BasicAuth("user", "pass")
    header = auth._build_auth_header("user", "pass")
    import base64
    expected = "Basic " + base64.b64encode(b"user:pass").decode()
    assert header == expected


def test_basic_auth_build_auth_header_bytes():
    auth = BasicAuth(b"user", b"pass")
    header = auth._build_auth_header(b"user", b"pass")
    import base64
    expected = "Basic " + base64.b64encode(b"user:pass").decode()
    assert header == expected


# --- NetRCAuth ---


def test_netrc_auth_init_with_file():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".netrc", delete=False) as f:
        f.write("machine example.com login testuser password testpass\n")
        netrc_path = f.name
    try:
        auth = NetRCAuth(netrc_path)
        assert auth._netrc_info is not None
    finally:
        os.unlink(netrc_path)


def test_netrc_auth_flow_with_credentials():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".netrc", delete=False) as f:
        f.write("machine example.com login testuser password testpass\n")
        netrc_path = f.name
    try:
        auth = NetRCAuth(netrc_path)
        request = make_request("GET", "https://example.com/path")
        flow = auth.auth_flow(request)
        req = next(flow)
        assert "Authorization" in req.headers
        assert req.headers["Authorization"].startswith("Basic ")
        with pytest.raises(StopIteration):
            next(flow)
    finally:
        os.unlink(netrc_path)


def test_netrc_auth_flow_no_credentials():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".netrc", delete=False) as f:
        f.write("machine other.com login testuser password testpass\n")
        netrc_path = f.name
    try:
        auth = NetRCAuth(netrc_path)
        request = make_request("GET", "https://example.com/path")
        flow = auth.auth_flow(request)
        req = next(flow)
        assert "Authorization" not in req.headers
        with pytest.raises(StopIteration):
            next(flow)
    finally:
        os.unlink(netrc_path)


def test_netrc_auth_build_auth_header():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".netrc", delete=False) as f:
        f.write("machine example.com login testuser password testpass\n")
        netrc_path = f.name
    try:
        auth = NetRCAuth(netrc_path)
        header = auth._build_auth_header("user", "pass")
        import base64
        expected = "Basic " + base64.b64encode(b"user:pass").decode()
        assert header == expected
    finally:
        os.unlink(netrc_path)


# --- DigestAuth ---


def test_digest_auth_init():
    auth = DigestAuth("user", "pass")
    assert auth._username == b"user"
    assert auth._password == b"pass"
    assert auth._last_challenge is None
    assert auth._nonce_count == 1


def _make_digest_challenge(
    realm=b"testrealm@host.com",
    nonce=b"dcd98b7102dd2f0e8b11d0f600bfb0c093",
    algorithm="MD5",
    opaque=None,
    qop=b"auth",
):
    return _DigestAuthChallenge(
        realm=realm,
        nonce=nonce,
        algorithm=algorithm,
        opaque=opaque,
        qop=qop,
    )


def test_digest_auth_flow_initial_request():
    auth = DigestAuth("user", "pass")
    request = make_request()
    flow = auth.auth_flow(request)
    req = next(flow)
    # First request has no auth header (no last_challenge)
    assert "Authorization" not in req.headers


def test_digest_auth_flow_200_response():
    auth = DigestAuth("user", "pass")
    request = make_request()
    flow = auth.auth_flow(request)
    next(flow)
    response = make_response(200)
    with pytest.raises(StopIteration):
        flow.send(response)


def test_digest_auth_flow_401_digest_challenge():
    auth = DigestAuth("user", "pass")
    request = make_request("GET", "https://example.com/protected")
    flow = auth.auth_flow(request)
    next(flow)

    www_auth = 'Digest realm="testrealm@host.com",nonce="abc123",opaque="xyz",qop="auth"'
    response = Response(
        401,
        headers={"www-authenticate": www_auth},
        request=request,
    )
    req2 = flow.send(response)
    assert "Authorization" in req2.headers
    assert req2.headers["Authorization"].startswith("Digest ")


def test_digest_auth_flow_401_no_digest_header():
    auth = DigestAuth("user", "pass")
    request = make_request()
    flow = auth.auth_flow(request)
    next(flow)

    response = make_response(
        401,
        headers={"www-authenticate": "Basic realm=test"},
    )
    with pytest.raises(StopIteration):
        flow.send(response)


def test_digest_auth_flow_with_last_challenge():
    auth = DigestAuth("user", "pass")
    auth._last_challenge = _make_digest_challenge()
    request = make_request("GET", "https://example.com/protected")
    flow = auth.auth_flow(request)
    req = next(flow)
    assert "Authorization" in req.headers
    assert req.headers["Authorization"].startswith("Digest ")


def test_digest_auth_parse_challenge_basic():
    auth = DigestAuth("user", "pass")
    request = make_request()
    response = make_response(401)
    auth_header = 'Digest realm="testrealm@host.com",nonce="abc123",opaque="xyz",qop="auth"'
    challenge = auth._parse_challenge(request, response, auth_header)
    assert challenge.realm == b"testrealm@host.com"
    assert challenge.nonce == b"abc123"
    assert challenge.opaque == b"xyz"
    assert challenge.qop == b"auth"
    assert challenge.algorithm == "MD5"


def test_digest_auth_parse_challenge_no_opaque_no_qop():
    auth = DigestAuth("user", "pass")
    request = make_request()
    response = make_response(401)
    auth_header = 'Digest realm="testrealm@host.com",nonce="abc123"'
    challenge = auth._parse_challenge(request, response, auth_header)
    assert challenge.realm == b"testrealm@host.com"
    assert challenge.nonce == b"abc123"
    assert challenge.opaque is None
    assert challenge.qop is None


def test_digest_auth_parse_challenge_missing_realm():
    auth = DigestAuth("user", "pass")
    request = make_request()
    response = make_response(401)
    auth_header = 'Digest nonce="abc123"'
    with pytest.raises(ProtocolError):
        auth._parse_challenge(request, response, auth_header)


def test_digest_auth_parse_challenge_sha256():
    auth = DigestAuth("user", "pass")
    request = make_request()
    response = make_response(401)
    auth_header = 'Digest realm="testrealm",nonce="abc123",algorithm=SHA-256'
    challenge = auth._parse_challenge(request, response, auth_header)
    assert challenge.algorithm == "SHA-256"


def test_digest_auth_build_auth_header_md5_with_qop():
    auth = DigestAuth("user", "pass")
    request = make_request("GET", "https://example.com/protected")
    challenge = _make_digest_challenge(qop=b"auth")
    header = auth._build_auth_header(request, challenge)
    assert header.startswith("Digest ")
    assert "qop=auth" in header
    assert "nc=" in header
    assert "cnonce=" in header


def test_digest_auth_build_auth_header_md5_no_qop():
    auth = DigestAuth("user", "pass")
    request = make_request("GET", "https://example.com/protected")
    challenge = _make_digest_challenge(qop=None)
    header = auth._build_auth_header(request, challenge)
    assert header.startswith("Digest ")
    assert "qop" not in header


def test_digest_auth_build_auth_header_with_opaque():
    auth = DigestAuth("user", "pass")
    request = make_request("GET", "https://example.com/protected")
    challenge = _make_digest_challenge(opaque=b"someopaque")
    header = auth._build_auth_header(request, challenge)
    assert 'opaque="someopaque"' in header


def test_digest_auth_build_auth_header_sess_algorithm():
    auth = DigestAuth("user", "pass")
    request = make_request("GET", "https://example.com/protected")
    challenge = _make_digest_challenge(algorithm="MD5-SESS")
    header = auth._build_auth_header(request, challenge)
    assert header.startswith("Digest ")


def test_digest_get_client_nonce():
    auth = DigestAuth("user", "pass")
    nonce = auth._get_client_nonce(1, b"servernonce")
    assert isinstance(nonce, bytes)
    assert len(nonce) == 16


def test_digest_get_header_value_quoted():
    auth = DigestAuth("user", "pass")
    fields = {"username": b"user", "realm": b"testrealm"}
    result = auth._get_header_value(fields)
    assert 'username="user"' in result
    assert 'realm="testrealm"' in result


def test_digest_get_header_value_non_quoted():
    auth = DigestAuth("user", "pass")
    fields = {"algorithm": b"MD5", "qop": b"auth", "nc": b"00000001"}
    result = auth._get_header_value(fields)
    assert "algorithm=MD5" in result
    assert "qop=auth" in result
    assert "nc=00000001" in result


def test_digest_get_header_value_comma_separated():
    auth = DigestAuth("user", "pass")
    fields = {"username": b"user", "realm": b"testrealm"}
    result = auth._get_header_value(fields)
    assert ", " in result


def test_digest_resolve_qop_none():
    auth = DigestAuth("user", "pass")
    request = make_request()
    result = auth._resolve_qop(None, request=request)
    assert result is None


def test_digest_resolve_qop_auth():
    auth = DigestAuth("user", "pass")
    request = make_request()
    result = auth._resolve_qop(b"auth", request=request)
    assert result == b"auth"


def test_digest_resolve_qop_auth_int_raises():
    auth = DigestAuth("user", "pass")
    request = make_request()
    with pytest.raises(NotImplementedError):
        auth._resolve_qop(b"auth-int", request=request)


def test_digest_resolve_qop_unknown_raises():
    auth = DigestAuth("user", "pass")
    request = make_request()
    with pytest.raises(ProtocolError):
        auth._resolve_qop(b"unknown-qop", request=request)


def test_digest_resolve_qop_multiple_with_auth():
    auth = DigestAuth("user", "pass")
    request = make_request()
    result = auth._resolve_qop(b"auth, auth-int", request=request)
    assert result == b"auth"
