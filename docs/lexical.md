# Lexical fingerprints

Method `s73.lexical/1` computes descriptive statistics separately for each
edition in canonical catalogue order. The existing public loaders verify
the published corpora and manifests. The [pending scoped record](../releases/v0.10.0-lexical-scope.json)
pins both SHA-256 identities, edition revisions and licences.

Torres Amat (Spanish, es-torres-amat-1884 1.0.0, v0.8.0, CC0) has
35,807 numbered records. WEBC (English, revision 2026-12-07, v0.3.0,
public-domain wording; World English Bible is a trademark of eBible.org)
has 35,408 numbered records including 29 empty records. Its 139 structural
units are excluded. Headings and notes never enter the calculation.

Normalize each verse to NFC, use Unicode default lowercase, then NFC again.
A token starts with a Unicode letter and continues with letters or combining
marks. Punctuation, hyphens, apostrophes, numbers, whitespace and other
characters separate tokens. Accents remain. Verse boundaries separate tokens.
No stemming, translation or stopword list is applied.

Each book reports token count, distinct forms and 100 × distinct / tokens
(zero for an empty book). The percentage is length-biased and usually falls
as book length increases. The eight most frequent forms are ranked by
descending count, with ascending UTF-16 code-unit order for ties. Each form
reports its count and 1,000 × count / book tokens.

Distinctiveness uses the ratio (book count / book tokens) divided by
((rest-of-edition count + 1) / (rest-of-edition tokens + 1)). The pseudocount
avoids division by zero for forms absent elsewhere. Keep only forms with
at least three occurrences in the book and ratio greater than one; rank by
descending ratio, using exact integer cross-products for ordering and the
same tie rule. Display up to eight. Display decimals are rounded to two
places. Scores depend on edition and book length; they have no semantic
interpretation or cross-language comparability.

Frequency maps remain internal and reusable. The static public page displays
compact derived facts and ranked forms only. Derived factual statistics
are CC0 where permitted; implementation code is Apache-2.0. Dot's scope
approval and publication review are pending.

Run the invented test from `web/` with
`node --experimental-strip-types test/lexical.mjs`. The existing pinned
public build and `npm test` verify every book against the raw source records.
