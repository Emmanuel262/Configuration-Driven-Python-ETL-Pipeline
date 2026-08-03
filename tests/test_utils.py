import pytest

from etl_pipeline.utils import retry_on_exception


def test_retry_decorator_retries_then_succeeds(mocker):
    sleep = mocker.patch("etl_pipeline.utils.time.sleep")
    calls = iter([RuntimeError("temporary"), "ok"])

    @retry_on_exception(max_retries=2, delay=0.25, backoff=2)
    def operation():
        result = next(calls)
        if isinstance(result, Exception):
            raise result
        return result

    assert operation() == "ok"
    sleep.assert_called_once_with(0.25)


def test_retry_decorator_raises_last_error(mocker):
    mocker.patch("etl_pipeline.utils.time.sleep")

    @retry_on_exception(max_retries=2, delay=0)
    def operation():
        raise ValueError("permanent")

    with pytest.raises(ValueError, match="permanent"):
        operation()
