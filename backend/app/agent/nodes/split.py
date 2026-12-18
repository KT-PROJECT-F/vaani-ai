"""Split a message into distinct service requests.

Emergency urgency is clause-local: clauses are separated by punctuation or
common English, Telugu, and Hindi conjunctions. Every service mentioned in a
clause containing an emergency keyword is marked emergency. Other services
receive the message's non-emergency urgency (today or flexible).
"""

import re
from dataclasses import dataclass

from app.agent.nodes.extract import (
    EMERGENCY_WORDS,
    SERVICE_KEYWORDS,
    TODAY_WORDS,
    contains_any,
    rule_based_extract,
)
from app.agent.schemas import ServiceRequest, ServiceType

# Split clauses at punctuation or common conjunctions.
CLAUSE_SEPARATOR = re.compile(
    r"\s+(?:and|but|while|whereas|మరియు|కానీ|और|लेकिन)\s+|[,;.!?।]+",
    re.IGNORECASE,
)


@dataclass
class _ServiceData:
    """Store information collected for one distinct service."""

    first_position: int
    problems: list[str]
    emergency: bool = False


def _keyword_matches(text: str) -> list[tuple[int, int, ServiceType]]:
    """Find keyword matches, preferring longer overlapping matches."""
    lowered = text.lower()
    candidates: list[tuple[int, int, ServiceType]] = []

    for service, keywords in SERVICE_KEYWORDS:
        for keyword in keywords:
            word = keyword.lower()

            if word.isascii():
                pattern = re.compile(rf"\b{re.escape(word)}(s|es|ing|ed)?\b")
                for match in pattern.finditer(lowered):
                    candidates.append((match.start(), match.end(), service))
            else:
                start = 0
                while True:
                    position = lowered.find(word, start)

                    if position == -1:
                        break

                    candidates.append((position, position + len(word), service))
                    start = position + 1

    # Earlier positions first; longer matches win when spans overlap.
    candidates.sort(key=lambda item: (item[0], -(item[1] - item[0])))

    selected: list[tuple[int, int, ServiceType]] = []

    for candidate in candidates:
        start, end, _ = candidate

        overlaps = any(
            start < selected_end and end > selected_start
            for selected_start, selected_end, _ in selected
        )

        if not overlaps:
            selected.append(candidate)

    return selected


def _clauses(text: str) -> list[tuple[int, int, str]]:
    """Return clause start, end, and text while preserving positions."""
    result: list[tuple[int, int, str]] = []
    start = 0

    for separator in CLAUSE_SEPARATOR.finditer(text):
        end = separator.start()
        clause = text[start:end].strip()

        if clause:
            result.append((start, end, clause))

        start = separator.end()

    clause = text[start:].strip()

    if clause:
        result.append((start, len(text), clause))

    return result


def split_services(text: str) -> list[ServiceRequest]:
    """Return one request per distinct service in message order.

    City, area, and time window are copied from the whole-message extractor.

    Emergency urgency is assigned only to services mentioned in a clause
    containing an emergency keyword. If multiple services occur in the same
    emergency clause, all of them are marked emergency. Services in other
    clauses retain the whole message's non-emergency urgency (today or
    flexible).
    """
    base_request = rule_based_extract(text)
    matches = _keyword_matches(text)

    # Preserve the original extractor result for zero or one service.
    distinct_services = {service for _, _, service in matches}

    if len(distinct_services) <= 1:
        return [base_request]

    clauses = _clauses(text)

    # Preserve first occurrence order and collect each service's clauses.
    service_data: dict[ServiceType, _ServiceData] = {}

    for match_start, _, service in matches:
        clause = next(
            (
                (start, end, content)
                for start, end, content in clauses
                if start <= match_start < end
            ),
            None,
        )

        if clause is None:
            continue

        _, _, content = clause

        if service not in service_data:
            service_data[service] = _ServiceData(
                first_position=match_start,
                problems=[],
            )

        data = service_data[service]

        if content not in data.problems:
            data.problems.append(content)

        if contains_any(content.lower(), EMERGENCY_WORDS):
            data.emergency = True

    # Determine non-emergency urgency from the complete message.
    normal_urgency = "today" if contains_any(text.lower(), TODAY_WORDS) else "flexible"

    requests: list[ServiceRequest] = []

    for service, data in sorted(
        service_data.items(),
        key=lambda item: item[1].first_position,
    ):
        requests.append(
            ServiceRequest(
                service=service,
                problem="; ".join(data.problems),
                urgency=("emergency" if data.emergency else normal_urgency),
                city=base_request.city,
                area=base_request.area,
                time_window=base_request.time_window,
            )
        )

    return requests or [base_request]
