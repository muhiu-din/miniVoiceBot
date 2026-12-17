import math
import unicodedata

from collections import Counter


# ============================
# TOKENIZATION
# ============================

def tokenize(text: str):

    text = unicodedata.normalize(
        "NFKC",
        text
    ).casefold()

    tokens = []

    current = []

    for char in text:

        category = unicodedata.category(char)

        if category[0] in ("L", "M", "N"):

            current.append(char)

        elif current:

            tokens.append(
                "".join(current)
            )

            current = []

    if current:

        tokens.append(
            "".join(current)
        )

    return tokens


# ============================
# BM25 INDEX
# ============================

class BM25:

    def __init__(

        self,

        documents,

        k1=1.5,

        b=0.75

    ):

        if k1 <= 0:

            raise ValueError("k1 must be positive")

        if not 0 <= b <= 1:

            raise ValueError("b must be between 0 and 1")


        self.documents = documents

        self.k1 = k1

        self.b = b


        # Tokenize every document

        self.corpus = [

            tokenize(document["content"])

            for document in documents

        ]


        self.N = len(self.corpus)


        # Document lengths

        self.doc_lengths = [

            len(tokens)

            for tokens in self.corpus

        ]


        self.avgdl = (

            sum(self.doc_lengths) / self.N

            if self.N

            else 0

        )


        # Term frequency for each document

        self.term_frequencies = [

            Counter(tokens)

            for tokens in self.corpus

        ]


        # Document frequency

        self.document_frequency = Counter()


        for tokens in self.corpus:

            self.document_frequency.update(
                set(tokens)
            )


        # Calculate IDF values

        self.idf = {}


        for term, frequency in (
            self.document_frequency.items()
        ):

            self.idf[term] = math.log(

                1 + (

                    self.N - frequency + 0.5

                ) / (

                    frequency + 0.5

                )
            )


    # ============================
    # CALCULATE DOCUMENT SCORE
    # ============================

    def score_document(

        self,

        query_tokens,

        document_index

    ):

        if self.avgdl == 0:

            return 0.0


        score = 0.0


        doc_length = self.doc_lengths[
            document_index
        ]


        frequencies = self.term_frequencies[
            document_index
        ]


        for term in query_tokens:

            tf = frequencies.get(term, 0)


            if tf == 0:

                continue


            idf = self.idf.get(term, 0)


            numerator = tf * (
                self.k1 + 1
            )


            denominator = tf + self.k1 * (

                1 - self.b

                + self.b * (

                    doc_length / self.avgdl

                )
            )


            score += idf * (
                numerator / denominator
            )


        return score


    # ============================
    # SEARCH
    # ============================

    def search(

        self,

        query,

        top_k=5

    ):

        if top_k <= 0:

            return []


        query_tokens = list(
            dict.fromkeys(tokenize(query))
        )


        if not query_tokens:

            return []


        results = []


        for index, document in enumerate(
            self.documents
        ):

            score = self.score_document(

                query_tokens,

                index
            )


            if score > 0:

                results.append({

                    **document,

                    "bm25_score": score

                })


        results.sort(

            key=lambda item: (

                -item["bm25_score"],

                item["id"]

            )

        )


        return results[:top_k]