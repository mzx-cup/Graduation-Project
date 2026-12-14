import sqlite3

import pytest
from fastapi import HTTPException
from backend import library


@pytest.fixture
def corpus(monkeypatch, tmp_path):
    dbfile = tmp_path / "library.db"
    monkeypatch.setattr(library, "INDEX", dbfile)
    db = sqlite3.connect(dbfile)
    db.executescript("""
        CREATE TABLE documents(id TEXT, path TEXT, title TEXT, pages INTEGER, indexed INTEGER);
        CREATE VIRTUAL TABLE passages USING fts5(doc UNINDEXED,page UNINDEXED,body,tokenize='trigram');
        INSERT INTO documents VALUES ('a','../outside.pdf','年鉴',10,9);
        INSERT INTO passages VALUES ('a',5,'农村居民人均可支配收入');
        INSERT INTO passages VALUES ('a',5,'农村居民人均可支配收入');
    """)
    db.close()


def test_page_dedup_and_path_boundary(corpus):
    r = library.search("农村居民")
    assert (r.indexed,r.pages,len(r.matches),r.matches[0].page)==(9,10,1,5)
    with pytest.raises(HTTPException):
        library.pdf("a")
    with pytest.raises(HTTPException):
        library.search("收入")


def test_no_evidence_and_offline_fallback(corpus,monkeypatch):
    def unavailable(*args, **kwargs):
        raise RuntimeError()
    monkeypatch.setattr(library.local_ai, "generate", unavailable)
    assert "没有匹配" in library.ask(library.Question(question="不存在")).answer
    result = library.ask(library.Question(question="农村居民"))
    assert "不可用" in result.answer and result.matches[0].page == 5
