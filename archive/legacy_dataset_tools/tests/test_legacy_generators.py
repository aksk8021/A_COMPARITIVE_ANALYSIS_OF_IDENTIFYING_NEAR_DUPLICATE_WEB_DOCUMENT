"""Tests for the archived dataset-generation utilities."""
import importlib.util
from pathlib import Path

import pytest
import xlrd


ARCHIVE_ROOT = Path(__file__).resolve().parents[2]


def load_script(relative_path, module_name):
    path = ARCHIVE_ROOT / relative_path
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


renamer = load_script("dataset_utilities/rename_document_pages.py", "legacy_renamer")
custom = load_script("legacy_dataset_tools/dataset_generation/generate_custom_workbook.py", "legacy_custom_workbook")
flask_generator = load_script("legacy_dataset_tools/dataset_generation/generate_legacy_flask_routes.py", "legacy_flask_generator")
dataset_generator = load_script("legacy_dataset_tools/dataset_generation/generate_dataset_workbooks.py", "legacy_dataset_generator")


def test_renamer_plan_maps_pages_and_requires_all_sources(tmp_path):
    for page in (1, 2):
        (tmp_path / f"p{page}.html").write_text("document", encoding="utf-8")
    plan = renamer.build_rename_plan(tmp_path, 1, 2, 10)
    assert [(source.name, destination.name) for source, destination in plan] == [
        ("p1.html", "p11.html"), ("p2.html", "p12.html")
    ]


def test_renamer_plan_rejects_existing_destination(tmp_path):
    (tmp_path / "p1.html").touch()
    (tmp_path / "p11.html").touch()
    with pytest.raises(FileExistsError):
        renamer.build_rename_plan(tmp_path, 1, 1, 10)


def test_renamer_plan_rejects_overlapping_ranges(tmp_path):
    (tmp_path / "p1.html").touch()
    (tmp_path / "p2.html").touch()
    with pytest.raises(ValueError, match="must not overlap"):
        renamer.build_rename_plan(tmp_path, 1, 2, 1)


def test_custom_workbook_writes_sequential_urls(tmp_path):
    output = tmp_path / "custom.xls"
    urls = custom.create_workbook(output, "http://127.0.0.1:8000", 3)
    book = xlrd.open_workbook(str(output))
    sheet = book.sheet_by_index(0)
    assert urls == [f"http://127.0.0.1:8000/p{i}" for i in range(1, 4)]
    assert sheet.col_values(0) == ["links", *urls]


def test_custom_workbook_supports_explicit_repeated_urls(tmp_path):
    urls = custom.create_workbook(
        tmp_path / "repeat.xls", "http://127.0.0.1:8000", 3, repeat_url=True
    )
    assert urls == ["http://127.0.0.1:8000/p1"] * 3


def test_custom_workbook_refuses_overwrite(tmp_path):
    output = tmp_path / "custom.xls"
    output.touch()
    with pytest.raises(FileExistsError):
        custom.create_workbook(output, "http://example.com")


@pytest.mark.parametrize("url", [
    "ftp://example.com", "http:///missing-host", "http://example.com:bad",
    " http://example.com", "http://example.com/a b"
])
def test_custom_workbook_rejects_invalid_base_url(url):
    with pytest.raises(ValueError):
        custom.validate_base_url(url)


def test_legacy_flask_generator_creates_standalone_routes():
    source = flask_generator.render_app(2, 8080)
    assert '@app.route("/p1")' in source
    assert '@app.route("/p2")' in source
    assert "debug=False" in source
    assert "port=8080" in source


def test_legacy_flask_generator_validates_route_count_and_port():
    with pytest.raises(ValueError):
        flask_generator.render_app(0, 8000)
    with pytest.raises(ValueError):
        flask_generator.render_app(2, 70000)


def test_dataset_config_parser_preserves_original_ranges(tmp_path):
    config = tmp_path / "config.txt"
    config.write_text("sample 1 1 4 5 7\n", encoding="utf-8")
    parsed = dataset_generator.parse_config(config)
    name, urls = dataset_generator.generate_urls(
        parsed[0], "http://127.0.0.1:8000"
    )
    assert name == "sample"
    assert urls == [
        "http://127.0.0.1:8000/p1",
        "http://127.0.0.1:8000/p2",
        "http://127.0.0.1:8000/p3",
        "http://127.0.0.1:8000/p5",
        "http://127.0.0.1:8000/p6",
    ]


def test_dataset_config_parser_reports_bad_line(tmp_path):
    config = tmp_path / "config.txt"
    config.write_text("broken 1 1\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Line 1"):
        dataset_generator.parse_config(config)


def test_dataset_workbook_refuses_overwrite(tmp_path):
    output = tmp_path / "sample.xls"
    output.touch()
    with pytest.raises(FileExistsError):
        dataset_generator.write_workbook(output, ["http://example.com/p1"])
