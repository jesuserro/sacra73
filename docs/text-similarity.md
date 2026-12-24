# Textual similarity (s73.sim.text/1)

The Spanish-first public Atlas heatmap starts with Torres Amat and can switch
to WEBC. Each matrix presents 73 books in canonical order, with 5,329 cells,
73 diagonal entries and 2,628 unordered distinct pairs. Comparisons stay
within the selected edition. The structural Atlas has its own separate method.

One entire book is one document. Use only its numbered-verse wording from
the pinned public witness. Reuse the [Unicode v1 tokenizer](lexical.md):
NFC, lowercase and NFC again, keeping accents. A token starts with a Unicode
letter and continues with letters or combining marks. Keep surface forms
and function words, with no stemming, translation or stopword list.
Empty numbered verses contribute zero tokens. WEBC's 139 structural units
are excluded.

For a token present in a document, its weight is
`(1 + ln(count)) × (ln((1 + 73) / (1 + df)) + 1)`.
Here `df` is the number of books containing that token in the same edition.
An absent token has zero weight. L2-normalize each nonempty vector and take
the dot product. Compute each unordered pair once and mirror it to guarantee
symmetry. Nonempty self-similarity is exactly 1. A tokenless document scores
zero against any document, including itself. Clamp floating-point deviations
at the endpoints of [0, 1]. Keep the full computed cosine in HTML and scale by
100, rounding to one decimal, only for the display.

Normalization reduces direct effects of token volume. Length still affects
which words are observed and how often rare forms appear. Function words
still affect the vectors even though IDF reduces the weight of broadly shared
words. Scores describe lexical overlap under this weighting and carry no
probabilistic, semantic or theological interpretation.

Astro computes both matrices offline at build time. The page carries aggregate
scores, edition/source metadata and links to the existing native readers.
The [pending scope record](../releases/v0.10.1-text-similarity-scope.json) binds
the exact witness and manifest checksums, source licences, and aggregate
scope. Factual results are CC0-1.0 where permitted. Code is Apache-2.0.
