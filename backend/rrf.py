from collections import defaultdict


def reciprocal_rank_fusion(

    result_lists,

    k=60,

    top_k=5

):

    if k <= 0:

        raise ValueError(
            "k must be positive"
        )


    if top_k <= 0:

        return []


    scores = defaultdict(float)

    documents = {}


    for results in result_lists:


        seen = set()


        for rank, item in enumerate(

            results,

            start=1

        ):

            chunk_id = item["id"]


            if chunk_id in seen:

                continue


            seen.add(chunk_id)


            # Preserve original chunk

            if chunk_id not in documents:

                documents[chunk_id] = item.copy()


            # Preserve retrieval scores

            for key in (

                "bm25_score",

                "semantic_score"

            ):

                if key in item:

                    documents[chunk_id][key] = (
                        item[key]
                    )


            # Calculate RRF contribution

            scores[chunk_id] += (
                1 / (k + rank)
            )


    # Sort by combined score

    ranked_ids = sorted(

        scores,

        key=lambda chunk_id: (

            -scores[chunk_id],

            chunk_id

        )
    )


    fused_results = []


    for chunk_id in ranked_ids[:top_k]:


        item = documents[chunk_id].copy()


        item["rrf_score"] = scores[
            chunk_id
        ]


        fused_results.append(item)


    return fused_results