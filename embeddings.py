"""Corpus-trained LSA, persisted as little-endian vectors. No pickle or network."""
import json
import numpy as np
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction import DictVectorizer
from sklearn.feature_extraction.text import TfidfTransformer
from threadpoolctl import threadpool_limits

def rebuild(c):
    rows = c.execute('SELECT id,vec FROM chunks ORDER BY id').fetchall()
    docs = [{k:n for k,n in json.loads(row['vec']).items() if ' ' not in k} for row in rows]
    dictionary = DictVectorizer()
    counts = dictionary.fit_transform(docs)
    weights = TfidfTransformer(sublinear_tf=True)
    matrix = weights.fit_transform(counts)
    dims = min(32, len(rows)-1, matrix.shape[1]-1)
    model = TruncatedSVD(dims, random_state=42, n_iter=7)
    with threadpool_limits(limits=1):
        vectors = model.fit_transform(matrix)
    vectors /= np.maximum(np.linalg.norm(vectors,axis=1,keepdims=True),1e-12)
    # Preweight the basis so a query only needs log counts and normalization.
    basis = (model.components_.T * weights.idf_[:,None]).astype('<f4')
    c.execute('DELETE FROM terms')
    c.execute('DELETE FROM embeddings')
    c.executemany('INSERT INTO terms VALUES(?,?)',
                  ((k,basis[i].tobytes()) for k,i in dictionary.vocabulary_.items()))
    c.executemany('INSERT INTO embeddings VALUES(?,?)',
                  ((r['id'],v.astype('<f4').tobytes()) for r,v in zip(rows,vectors)))

def similarities(c, rows, counts):
    if not counts or not rows:
        return {}
    terms = list(counts)
    sql = 'SELECT term,v FROM terms WHERE term IN (' + ','.join('?' for _ in terms) + ')'
    parts = [np.frombuffer(v,'<f4').astype(float)*(1+np.log(counts[t]))
             for t,v in c.execute(sql,terms)]
    if not parts:
        return {}
    q = np.sum(parts,axis=0)
    length = np.linalg.norm(q)
    if length < 1e-10:
        return {}
    q /= length
    return {r['id']:round(float(np.dot(q,np.frombuffer(r['dense'],'<f4'))),4) for r in rows}

def export(c):
    def table(name):
        return {k:np.frombuffer(v,'<f4').astype(float).round(8).tolist()
                for k,v in c.execute('SELECT * FROM '+name)}
    return dict(terms=table('terms'),vectors=table('embeddings'))
