from __future__ import annotations

import re

from .models import TaskRequest

_WORD_TO_NUMBER = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
}


class TaskParser:
    @staticmethod
    def normalize_city(city: str) -> str:
        cleaned = city.strip()
        cleaned = re.sub(r"\s+", " ", cleaned)
        return cleaned

    @classmethod
    def normalize_cities(cls, raw_inputs: list[str]) -> list[str]:
        seen: set[str] = set()
        cleaned: list[str] = []
        for item in raw_inputs:
            city = cls.normalize_city(item)
            lowered = city.lower()
            if city and lowered not in seen:
                seen.add(lowered)
                cleaned.append(city)
        return cleaned

    @classmethod
    def parse(cls, text: str) -> TaskRequest:
        lower = text.lower()
        request = TaskRequest()

        if "fahrenheit" in lower or " in f" in lower:
            request.unit = "F"
        elif "celsius" in lower or " in c" in lower:
            request.unit = "C"

        if "only canadian cities" in lower or "canadian cities" in lower:
            request.only_country_filter = "CA"
            request.country_code = "CA"
        elif "only us cities" in lower or "american cities" in lower:
            request.only_country_filter = "US"
            request.country_code = "US"

        warmest_match = re.search(r"warmest\s+(\d+|one|two|three|four|five)", lower)
        coldest_match = re.search(r"coldest\s+(\d+|one|two|three|four|five)", lower)
        if warmest_match:
            request.sort_desc = True
            request.top_n = cls._parse_number(warmest_match.group(1))
        elif coldest_match:
            request.sort_desc = False
            request.top_n = cls._parse_number(coldest_match.group(1))

        min_match = re.search(r"(?:above|over|greater than)\s+(-?\d+(?:\.\d+)?)\s*([cf])?", lower)
        if min_match:
            value = float(min_match.group(1))
            unit = (min_match.group(2) or "c").upper()
            request.min_temp_c = value if unit == "C" else (value - 32.0) * 5.0 / 9.0

        block_match = re.search(r"\bfor\b(.+)", text, flags=re.IGNORECASE)
        block = block_match.group(1) if block_match else text
        block = re.sub(
            r"\b(in fahrenheit|in celsius|only canadian cities|only us cities|warmest .*|coldest .*|above .*|over .*|greater than .*)\b",
            "",
            block,
            flags=re.IGNORECASE,
        )

        pieces = re.split(r",|\band\b|;", block, flags=re.IGNORECASE)
        candidates: list[str] = []
        for piece in pieces:
            piece = piece.strip(" .")
            if not piece:
                continue
            if len(piece.split()) > 5:
                continue
            if re.search(r"\b(get|give|show|check|temperature|temperatures|cities|city)\b", piece, flags=re.IGNORECASE):
                continue
            candidates.append(piece)

        request.cities = cls.normalize_cities(candidates)
        return request

    @staticmethod
    def _parse_number(token: str) -> int:
        return int(token) if token.isdigit() else _WORD_TO_NUMBER[token]
