import argparse
import json
import os

from elasticsearch import Elasticsearch

from common import ROOT, load_env


def init_elasticsearch(es_url, reset=False):
    name = "practice03_materials"
    with Elasticsearch(es_url) as client:
        if reset:
            indices = client.indices.get(index=f"{name},cdc.practice03.*", ignore_unavailable=True)
            for index in indices:
                client.indices.delete(index=index)
        if not client.indices.exists(index=name):
            config = json.loads((ROOT / "practice03-storage/materials-index.json").read_text(encoding="utf-8"))
            client.indices.create(index=name, **config)
    print("Elasticsearch: practice03_materials index ready (Russian analyzer).")


def init_redis(env, reset=False):
    if not reset:
        print("Redis: skipped reset (pass --reset to flush DB 3).")
        return
    import redis

    r = redis.Redis(
        host="127.0.0.1",
        port=int(env.get("PRACTICE03_REDIS_PORT", "6379")),
        password=env["PRACTICE03_REDIS_PASSWORD"],
        db=int(env.get("PRACTICE03_REDIS_DB", "3")),
    )
    r.flushdb()
    r.close()
    print("Redis: flushed DB 3 for clean Initial Snapshot.")


def init_neo4j(env, reset=False):
    from neo4j import GraphDatabase

    driver = GraphDatabase.driver(
        f"bolt://127.0.0.1:{env.get('PRACTICE03_NEO4J_PORT', '7687')}",
        auth=(env.get("PRACTICE03_NEO4J_USER", "neo4j"), env["PRACTICE03_NEO4J_PASSWORD"]),
    )
    labels = ("Department", "Specialty", "Course", "Lecture", "Student", "Group", "Schedule")
    with driver.session(database="neo4j") as session:
        if reset:
            session.run("MATCH (n:Practice03) DETACH DELETE n").consume()
        for label in labels:
            session.run(
                f"CREATE CONSTRAINT practice03_{label.lower()}_id_unique IF NOT EXISTS "
                f"FOR (n:Practice03{label}) REQUIRE n.id IS UNIQUE"
            ).consume()
    driver.close()
    print("Neo4j: Practice03 constraints ready" + (" (graph cleared)." if reset else "."))


def init_mongo(env, reset=False):
    from pymongo import MongoClient

    client = MongoClient(
        host="127.0.0.1",
        port=int(env.get("PRACTICE03_MONGO_PORT", "27017")),
        username=env.get("PRACTICE03_MONGO_USER", "admin"),
        password=env["PRACTICE03_MONGO_PASSWORD"],
        authSource="admin",
    )
    db = client["practice03"]
    if reset:
        db.universities.delete_many({})
        db.departments_cdc.delete_many({})
        db.drop_collection("courses")
    client.close()
    print("MongoDB: practice03.universities ready" + (" (collections cleared)." if reset else "."))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--reset", action="store_true", help="Clear target storage data before Initial Snapshot")
    parser.add_argument("--only", choices=("es", "redis", "neo4j", "mongo"))
    args = parser.parse_args()

    env = {**load_env(ROOT / ".env"), **load_env(ROOT / "cdc/.env"), **os.environ}
    es_url = f"http://127.0.0.1:{env.get('PRACTICE03_ES_PORT', '9200')}"

    targets = [args.only] if args.only else ["es", "redis", "neo4j", "mongo"]
    if "es" in targets:
        init_elasticsearch(es_url, reset=args.reset)
    if "redis" in targets:
        init_redis(env, reset=args.reset)
    if "neo4j" in targets:
        init_neo4j(env, reset=args.reset)
    if "mongo" in targets:
        init_mongo(env, reset=args.reset)


if __name__ == "__main__":
    main()
