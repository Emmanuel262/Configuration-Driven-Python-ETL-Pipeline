# test_extractors.py
import pytest
from etl_pipeline.config import DatasetSpec
from etl_pipeline.extractors import CSVExtractor, InMemoryExtractor, JSONExtractor, ParquetExtractor, create_extractor
import pandas as pd
import pandas.testing as tm

def test_csv_extractor(tmp_path, mocker):
    # Create a temporary CSV file
    df = pd.DataFrame({"a": [1, 2], "b": [3, 4]})
    csv_path = tmp_path / "test.csv"
    df.to_csv(csv_path, index=False)

    extractor = CSVExtractor(str(csv_path))
    result = extractor.extract()
    tm.assert_frame_equal(result, df)


def test_csv_extractor_accepts_nested_read_kwargs(tmp_path):
    path = tmp_path / "data.psv"
    path.write_text("id|name\n1|test\n", encoding="utf-8")
    result = CSVExtractor(str(path), read_kwargs={"delimiter": "|"}).extract()
    assert result.to_dict("records") == [{"id": 1, "name": "test"}]


def test_api_extractor(mocker, sample_api_response):
    from etl_pipeline.extractors import APIExtractor

    config = {
        "url": "https://api.example.com/items",
        "method": "GET",
        "data_path": "data.items",
        "pagination": {"type": "none"},
    }

    # Mock requests.request
    mock_response = mocker.Mock()
    mock_response.json.return_value = sample_api_response
    mock_response.raise_for_status.return_value = None

    mocker.patch("requests.request", return_value=mock_response)

    extractor = APIExtractor(config)
    df = extractor.extract()

    expected = pd.DataFrame([{"id": 1, "name": "item1"}, {"id": 2, "name": "item2"}])
    tm.assert_frame_equal(df, expected)


def test_file_extractors_round_trip(tmp_path):
    expected = pd.DataFrame({"id": [1, 2], "name": ["a", "b"]})
    json_path, parquet_path = tmp_path / "data.json", tmp_path / "data.parquet"
    expected.to_json(json_path, orient="records")
    expected.to_parquet(parquet_path)
    tm.assert_frame_equal(JSONExtractor(str(json_path)).extract(), expected)
    tm.assert_frame_equal(ParquetExtractor(str(parquet_path)).extract(), expected)


def test_in_memory_extractor_copies_and_factory_accepts_records():
    source = pd.DataFrame({"id": [1]})
    extracted = InMemoryExtractor(source).extract()
    extracted.loc[0, "id"] = 99
    assert source.loc[0, "id"] == 1
    spec = DatasetSpec("memory", "in_memory", {"data": [{"id": 2}]})
    assert create_extractor(spec).extract().to_dict("records") == [{"id": 2}]


def test_api_page_pagination_honors_max_pages(mocker):
    from etl_pipeline.extractors import APIExtractor
    responses = [{"items": [{"id": 1}]}, {"items": [{"id": 2}]}]
    fetch = mocker.patch.object(APIExtractor, "_fetch_page", side_effect=responses)
    extractor = APIExtractor({"url": "https://example.test", "data_path": "items", "pagination": {"type": "page", "page_size": 1, "max_pages": 2}})
    assert extractor.extract()["id"].tolist() == [1, 2]
    assert fetch.call_count == 2


def test_api_cursor_and_offset_pagination(mocker):
    from etl_pipeline.extractors import APIExtractor

    cursor = APIExtractor({"url": "https://example.test", "data_path": "items", "pagination": {"type": "cursor", "cursor_path": "meta.next"}})
    cursor_fetch = mocker.patch.object(cursor, "_fetch_page", side_effect=[
        {"items": [{"id": 1}], "meta": {"next": "abc"}},
        {"items": [{"id": 2}], "meta": {"next": None}},
    ])
    assert cursor.extract()["id"].tolist() == [1, 2]
    assert cursor_fetch.call_args_list[1].args[1]["cursor"] == "abc"

    offset = APIExtractor({"url": "https://example.test", "data_path": "items", "pagination": {"type": "offset", "page_size": 2}})
    offset_fetch = mocker.patch.object(offset, "_fetch_page", side_effect=[
        {"items": [{"id": 1}, {"id": 2}]}, {"items": [{"id": 3}]},
    ])
    assert offset.extract()["id"].tolist() == [1, 2, 3]
    assert offset_fetch.call_args_list[1].args[1]["offset"] == 2


@pytest.mark.parametrize("auth,expected", [
    ({"type": "basic", "username": "u", "password": "p"}, ("u", "p")),
    ({"type": "bearer", "token": "secret"}, None),
    ({"type": "api_key", "key_name": "X-Key", "key_value": "secret", "in": "header"}, None),
    ({"type": "api_key", "key_name": "key", "key_value": "secret", "in": "query"}, None),
])
def test_api_authentication_modes(auth, expected):
    from etl_pipeline.extractors import APIExtractor
    extractor = APIExtractor({"url": "https://example.test", "auth": auth})
    assert extractor._prepare_auth() == expected
    if auth["type"] == "bearer":
        assert extractor.headers["Authorization"] == "Bearer secret"
    if auth["type"] == "api_key":
        target = extractor.headers if auth["in"] == "header" else extractor.params
        assert "secret" in target.values()


def test_api_rejects_invalid_configuration_and_pagination():
    from etl_pipeline.extractors import APIExtractor
    with pytest.raises(ValueError, match="url"):
        APIExtractor({})
    with pytest.raises(ValueError, match="Unsupported pagination"):
        APIExtractor({"url": "https://example.test", "pagination": {"type": "unknown"}}).extract()


def test_extractor_factory_rejects_unknown_source():
    spec = DatasetSpec("bad", "xml", {"path": "x"})
    with pytest.raises(ValueError, match="Unknown source_type"):
        create_extractor(spec)
