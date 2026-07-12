class EmbeddingVectorCountMismatchError(ValueError):
    pass


def validate_embedding_vector_count(*, expected: int, actual: int) -> None:
    if actual != expected:
        raise EmbeddingVectorCountMismatchError(
            f"embedding_vector_count_mismatch: expected={expected} actual={actual}"
        )
