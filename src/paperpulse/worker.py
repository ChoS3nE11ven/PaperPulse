"""Child process entrypoint for the pinned Paperfind API."""
import os, sys, functools
from pathlib import Path


def offline(event, args):
    if event in {"socket.connect", "socket.getaddrinfo", "socket.sendto"}:
        raise RuntimeError("Network disabled during local retrieval")


def run():
    sys.addaudithook(offline)
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from paperpulse.support import read, save
    from paperpulse.ranking import shortlist
    from paperpulse.encoder import LocalMiniLM
    from paperfind import embeddings
    from paperfind.config import load_config

    Path("offline.env").touch()
    load_config("offline.env")
    encoder = LocalMiniLM(Path(os.environ["EMBEDDING_MODEL"]))
    # The following overrides exist only in this isolated child process.
    embeddings.get_embeddings = lambda: encoder
    from paperfind import vectorstore

    vectorstore.get_vector_store = functools.lru_cache(maxsize=4)(vectorstore.get_vector_store)
    from paperfind.fetchers.zotero import db as zdb
    from paperfind.fetchers import db
    from paperfind.fetchers.zotero.sync import embed_all
    from paperfind.fetchers.vector import upsert_vectors_for_dois
    from paperfind.search.recommend import get_recommendations
    import numpy as np

    config, groups, library, docs, profile = read("input.json")
    zdb.init_db()
    lib = zdb.get_or_create_library("offline", "user")
    mapping = zdb.upsert_collections(lib, groups)
    for row in library:
        zdb.upsert_item(lib, {"data": row}, mapping)
    conn = db.init_db()
    try:
        for aid, d in docs.items():
            db.upsert_work(
                conn,
                dict(
                    title=d["title"],
                    abstract=d["abstract"],
                    created_date=d["created_date"],
                    doi="arxiv:" + aid,
                    authors="",
                    type="preprint",
                    source="arxiv",
                ),
            )
        conn.commit()
    finally:
        conn.close()
    embed_all()
    upsert_vectors_for_dois(["arxiv:" + aid for aid in docs], raise_on_error=True)
    refs = {x["title"]: (x["title"] + " " + x.get("abstractNote", "")).strip() for x in library}
    texts = {aid: d["title"] + " " + d["abstract"] for aid, d in docs.items()}
    vectors = dict(zip(texts, np.asarray(encoder.embed_documents(list(texts.values())))))
    ref_vectors = dict(zip(refs, np.asarray(encoder.embed_documents(list(refs.values())))))
    anchors = {}
    available = {g["data"]["name"] for g in groups}
    for area, settings in config["areas"].items():
        for name in settings["collections"]:
            if name not in available:
                continue
            for doi, (_, doc, anchor) in get_recommendations(
                k=24,
                collection=name,
                max_age_days=None,
                exclude_dois=set(),
                rerank=False,
                keywords=None,
            ):
                aid = doi.removeprefix("arxiv:")
                if aid not in vectors or anchor not in ref_vectors:
                    continue
                cosine = float(vectors[aid] @ ref_vectors[anchor])
                if aid not in anchors or cosine > anchors[aid][0]:
                    anchors[aid] = (cosine, area)
    if not anchors and not config["focus"]:
        raise RuntimeError("No semantic anchors from Paperfind")
    hits = shortlist(config, docs, profile, anchors, lambda x, y: float(vectors[x] @ vectors[y]))
    save("hits.json", hits)


if __name__ == "__main__":
    run()
