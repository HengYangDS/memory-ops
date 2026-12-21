"""Daily duplicate audit for Hindsight conversation memory (read-only). Owner:
the 软件供应链 session's daily check.

Claude Code sometimes continues a session under a new id and copies the old transcript into the new
file; the memory
plugin then stores the copied history again as `conversation:<new id>` (vectorize-io/hindsight#6960;
five times on
2026-11-26 alone, found late because only the known cases were checked). This audit reads the whole
store instead: it
flags every conversation document whose first fact was created in the last N hours and whose facts
repeat, word for
word, the facts of another conversation document in the same bank.

Exit 0 and one line when nothing is flagged; exit 2 and one line per flagged document otherwise.
Each line gives what
decides whether deleting the copy is worth it: its facts still pending consolidation (deleting those
saves model time)
and the observations already built on it (deleting would also delete those and queue their other
sources again).
Prints counts and 8-character document id prefixes only, never memory content. Remove when the
plugin skips copied
history (#6937 covers forks only).

Usage: python3 -I duplicate_audit.py [hours=24]
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hsdb  # noqa: E402  (read-only SQL against Hindsight's own database)

MIN_SAME = 20  # same-text facts; the smallest copy seen (11-26) repeated 24
MIN_SHARE = 0.3  # of the new document's facts


def main() -> int:
    hours = int(sys.argv[1]) if len(sys.argv) > 1 else 24
    rows = hsdb.db(f"""
        WITH c AS (SELECT id, bank_id, document_id, text, created_at, consolidated_at,
                          consolidation_failed_at
                   FROM public.memory_units
                   WHERE document_id LIKE 'conversation:%'
                     AND fact_type IN ('world', 'experience')),
        starts AS (SELECT bank_id, document_id, min(created_at) AS started FROM c GROUP BY 1, 2),
        new_docs AS (SELECT bank_id, document_id, started FROM starts
                     WHERE started > now() - interval '{hours} hours'),
        -- only an earlier document counts as the original, so a pair is flagged once, on its copy
        pairs AS (SELECT a.bank_id, a.document_id, a.id, a.consolidated_at,
                         a.consolidation_failed_at,
                         (SELECT b.document_id FROM c b JOIN starts s USING (bank_id, document_id)
                           WHERE b.bank_id = a.bank_id AND b.text = a.text
                             AND b.document_id <> a.document_id
                             AND s.started < n.started LIMIT 1) AS other
                  FROM c a JOIN new_docs n USING (bank_id, document_id))
        SELECT bank_id, left(split_part(document_id, ':', 2), 8) AS doc, count(*) AS facts,
               count(other) AS same, left(split_part(max(other), ':', 2), 8) AS other_doc,
               count(*) FILTER (WHERE consolidated_at IS NULL
                                 AND consolidation_failed_at IS NULL) AS pending,
               (SELECT count(*) FROM public.memory_units o
                 WHERE o.bank_id = p.bank_id AND o.fact_type = 'observation'
                   AND o.source_memory_ids && array_agg(p.id)) AS observations,
               (SELECT count(DISTINCT document_id) FROM new_docs) AS new_docs
        FROM pairs p GROUP BY bank_id, document_id ORDER BY same DESC""")
    flagged = [r for r in rows if r["same"] >= MIN_SAME and r["same"] >= MIN_SHARE * r["facts"]]
    for r in flagged:
        print(
            f"DUP  {r['bank_id']}: conversation:{r['doc']}… {r['facts']} facts, "
            f"{r['same']} with the same text as "
            f"conversation:{r['other_doc']}…; {r['pending']} pending, "
            f"{r['observations']} observations built on it"
        )
    new = rows[0]["new_docs"] if rows else 0
    if not flagged:
        print(
            f"ok   duplicates: {new} conversation documents started in {hours} h, "
            "none repeats another"
        )
    return 2 if flagged else 0


if __name__ == "__main__":
    sys.exit(main())
