def precision_at_k(retrieved_chunks, relevant_doc_ids, k=5):
    top_k = retrieved_chunks[:k]

    relevant = 0
    for chunk in top_k:
        if chunk["doc_id"] in relevant_doc_ids:
            relevant += 1

    return relevant / k