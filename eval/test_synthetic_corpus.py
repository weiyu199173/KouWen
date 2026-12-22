from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import json
import unittest

from build_synthetic_corpus import DOMAINS, make

class Corpus(unittest.TestCase):
    def test_reproducible_and_split(self):
        with TemporaryDirectory() as d:
            base=Path(d)
            counts={"train":24,"holdout":12}
            summary=make(base/"a",counts)
            self.assertEqual(summary,make(base/"b",counts))
            identifiers={}
            for split,n in counts.items():
                raw=(base/"a"/f"{split}.jsonl").read_bytes()
                self.assertEqual(hashlib.sha256(raw).hexdigest(),summary[split]["sha256"])
                rows=[json.loads(z) for z in raw.splitlines()]
                identifiers[split]={r["id"] for r in rows}
                self.assertEqual(len(identifiers[split]),n)
                for row in rows:
                    msg=row["messages"]
                    self.assertEqual([m["role"] for m in msg],["system","user","assistant"])
                    opposite="holdout" if split=="train" else "train"
                    self.assertFalse(any(name in msg[1]["content"] for name in DOMAINS[opposite]))
                    answer=msg[-1]["content"]
                    if row["kind"]=="abstention": self.assertEqual(answer,"资料未说明")
                    if row["kind"]=="quoted-text": self.assertEqual(answer,"北门")
                    if row["kind"]=="json": self.assertEqual(set(json.loads(answer)),{"team","color"})
            self.assertTrue(identifiers["train"].isdisjoint(identifiers["holdout"]))
