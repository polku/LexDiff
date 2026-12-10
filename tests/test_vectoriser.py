from datetime import date
import io
from importlib.util import find_spec
import json
import unittest

from vectoriser import chunks_for, local_embeddings, vectorise
from test_multicode import CIVIL


class EmbeddingsServer:
    def __init__(self):
        self.count=0

    def open(self, request, timeout):
        assert request.full_url=="http://127.0.0.1:1234/v1/embeddings"
        payload=json.loads(request.data)
        self.count+=len(payload["input"])
        # L’ordre de réponse peut différer de l’ordre demandé.
        data=[{"index":i,"embedding":[3.0,4.0]} for i in range(len(payload["input"]))]
        return io.BytesIO(json.dumps({"data":data[::-1]}).encode())


class Vectorisation(unittest.TestCase):
    @unittest.skipUnless(find_spec('numpy'), 'NumPy optionnel')
    def test_batch_and_norm_on_non_energy_text(self):
        backend=EmbeddingsServer()
        active=dict(id="LEGIARTI000000000001",code=CIVIL,numero="1",debut="2010-01-01",
                    fin=None,etat="VIGUEUR",section="",fragments=["Les lois sont exécutoires. "*30])
        expired=dict(active,id="LEGIARTI000000000002",fin="2020-01-01")
        ids,m=vectorise([active,expired],date(2026,1,1),"mock",batch=2,width=300,client=backend)
        self.assertEqual(list(ids),[active["id"]])
        self.assertEqual(backend.count,len(chunks_for(active,300)))
        self.assertGreater(backend.count,1)
        self.assertAlmostEqual(m[0,0],.6)
        self.assertAlmostEqual(m[0,1],.8)

    def test_refuse_missing_embedding(self):
        class Broken:
            def open(self,*_args,**_kwargs):
                return io.BytesIO(b'{"data":[]}')
        with self.assertRaises(ValueError):
            local_embeddings(["texte"],"mock",1234,Broken())

if __name__=="__main__":
    unittest.main()
