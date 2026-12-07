from app.retrieval import RetrievedChunk, rrf_fuse


def _chunk(chunk_id: int) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=chunk_id, path=f"p{chunk_id}.md", title="t", heading="h", text="x", similarity=0.0,
    )


def test_rrf_fuse_ranks_item_present_in_both_lists_first():
    a, b, c, d = (_chunk(i) for i in (1, 2, 3, 4))

    fused = rrf_fuse([a, b, c], [c, d])

    assert fused[0].chunk_id == c.chunk_id
