"""Fills the compliance database: the app's own schema, three made-up articles per regulation, vectors from the stand-in's rule."""
import hashlib, re, sys, psycopg
def vec(t):
    v = [0.0] * 1536
    for w in re.findall(r"\w+", t.lower()): v[int(hashlib.md5(w.encode()).hexdigest(), 16) % 1536] += 1.0
    v[0] += 0.01; return v
T = {"MiCA": "Les offreurs de crypto-actifs publient un livre blanc", "DORA": "Les entités financières notifient les incidents TIC", "AI Act": "Les fournisseurs de systèmes d'IA à haut risque documentent", "GDPR": "Le responsable du traitement protège les données personnelles"}
with psycopg.connect(sys.argv[1]) as c:
    c.execute(open(sys.argv[2]).read())
    for reg, text in T.items():
        for n in (1, 2, 3):
            body = f"{text}, obligation numéro {n} du règlement {reg}."; bc = f"{reg} > Article {n}"
            i = c.execute("INSERT INTO articles (regulation_name,title_number,chapter_number,article_number,article_title,breadcrumb,content,valid_from,source_url) VALUES (%s,1,1,%s,%s,%s,%s,'2024-01-01','https://example.test') RETURNING id", (reg, str(n), f"Titre {n}", bc, body)).fetchone()[0]
            c.execute("INSERT INTO article_chunks (article_id,regulation_name,title_number,chapter_number,article_number,article_title,breadcrumb,chunk_index,chunk_total,content,valid_from,source_url,embedding) VALUES (%s,%s,1,1,%s,%s,%s,0,1,%s,'2024-01-01','https://example.test',%s)", (i, reg, str(n), f"Titre {n}", bc, body, vec(body)))
