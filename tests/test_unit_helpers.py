from scripts.lib.common import madb_local_id, plain_value
from scripts.normalize.build_issue_master import to_int, ymd


def test_madb_local_id_namespace_independent():
    assert madb_local_id("https://mediaarts-db.bunka.go.jp/id/C119459") == "C119459"
    assert madb_local_id("https://mediaarts-db.artmuseums.go.jp/id/C119459") == "C119459"
    assert madb_local_id({"@id": "https://x/id/M1"}) == "M1"


def test_plain_value_reading_split():
    main, reading = plain_value(["週刊少年ジャンプ", {"@language": "ja-hrkt", "@value": "シュウカンショウネンジャンプ"}])
    assert main == "週刊少年ジャンプ" and reading == "シュウカンショウネンジャンプ"


def test_ymd_precision_never_invents_parts():
    assert ymd("1968", "8", "1") == ("1968-08-01", "day")
    assert ymd("1968", "8", None) == ("1968-08", "month")
    assert ymd("1968", None, None) == ("1968", "year")
    assert ymd(None, None, None) == (None, "unknown")


def test_to_int():
    assert to_int("03") == 3 and to_int(None) is None and to_int("x") is None
