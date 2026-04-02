from domain.models import ParsedCandidateData, TextChunk
from ingestion.parser import build_chunks as parser_build_chunks


def build_chunks(parsed: ParsedCandidateData) -> list[TextChunk]:
    return parser_build_chunks(parsed)
