import pytest

from httpx._status_codes import codes


def test_codes_new_creates_instance_with_phrase():
    assert codes.OK.phrase == "OK"
    assert codes.NOT_FOUND.phrase == "Not Found"
    assert codes.INTERNAL_SERVER_ERROR.phrase == "Internal Server Error"


def test_codes_new_value():
    assert codes.OK._value_ == 200
    assert codes.NOT_FOUND._value_ == 404


def test_codes_str_returns_value_string():
    assert str(codes.OK) == "200"
    assert str(codes.NOT_FOUND) == "404"
    assert str(codes.INTERNAL_SERVER_ERROR) == "500"


def test_get_reason_phrase_known_code():
    assert codes.get_reason_phrase(200) == "OK"
    assert codes.get_reason_phrase(404) == "Not Found"
    assert codes.get_reason_phrase(500) == "Internal Server Error"


def test_get_reason_phrase_unknown_code():
    assert codes.get_reason_phrase(999) == ""
    assert codes.get_reason_phrase(0) == ""


def test_is_informational_true():
    assert codes.is_informational(100) is True
    assert codes.is_informational(150) is True
    assert codes.is_informational(199) is True


def test_is_informational_false():
    assert codes.is_informational(200) is False
    assert codes.is_informational(99) is False


def test_is_success_true():
    assert codes.is_success(200) is True
    assert codes.is_success(201) is True
    assert codes.is_success(299) is True


def test_is_success_false():
    assert codes.is_success(300) is False
    assert codes.is_success(199) is False


def test_is_redirect_true():
    assert codes.is_redirect(300) is True
    assert codes.is_redirect(301) is True
    assert codes.is_redirect(399) is True


def test_is_redirect_false():
    assert codes.is_redirect(400) is False
    assert codes.is_redirect(299) is False


def test_is_client_error_true():
    assert codes.is_client_error(400) is True
    assert codes.is_client_error(404) is True
    assert codes.is_client_error(499) is True


def test_is_client_error_false():
    assert codes.is_client_error(500) is False
    assert codes.is_client_error(399) is False


def test_is_server_error_true():
    assert codes.is_server_error(500) is True
    assert codes.is_server_error(503) is True
    assert codes.is_server_error(599) is True


def test_is_server_error_false():
    assert codes.is_server_error(600) is False
    assert codes.is_server_error(499) is False


def test_is_error_true_client_error():
    assert codes.is_error(400) is True
    assert codes.is_error(404) is True
    assert codes.is_error(499) is True


def test_is_error_true_server_error():
    assert codes.is_error(500) is True
    assert codes.is_error(503) is True
    assert codes.is_error(599) is True


def test_is_error_false():
    assert codes.is_error(200) is False
    assert codes.is_error(301) is False
    assert codes.is_error(600) is False
