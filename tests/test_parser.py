from weather_agent.parser import TaskParser


def test_parse_basic_command() -> None:
    request = TaskParser.parse(
        "Get me temperatures for Vancouver, Toronto, Tokyo, and Paris in Fahrenheit and give me the warmest three"
    )
    assert request.unit == "F"
    assert request.sort_desc is True
    assert request.top_n == 3
    assert request.cities == ["Vancouver", "Toronto", "Tokyo", "Paris"]


def test_parse_country_filter_and_min_temp() -> None:
    request = TaskParser.parse(
        "Get me temperatures for Vancouver, Seattle, and Calgary in Celsius, only Canadian cities, above 5 C"
    )
    assert request.unit == "C"
    assert request.country_code == "CA"
    assert request.only_country_filter == "CA"
    assert request.min_temp_c == 5.0
