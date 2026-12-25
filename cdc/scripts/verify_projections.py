import argparse
import json
import os
import sys
from contextlib import ExitStack

import psycopg
from elasticsearch.helpers import scan

from common import ROOT, load_env

sys.path.insert(0, str(ROOT / "practice03-storage"))
from load_data import TARGETS, build_projections, connect_targets, credentials, read_postgres


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cdc", action="store_true", help="Проверить также индексы таблиц и смещения Redis Sink")
    args = parser.parse_args()
    os.environ.update({**load_env(ROOT / ".env"), **os.environ})
    config = credentials()
    source = read_postgres(config["pg"])
    expected = build_projections(source)
    stats = {}

    with ExitStack() as stack:
        clients = connect_targets(stack, TARGETS, config)
        redis = clients["redis"]
        keys = set(redis.scan_iter())
        cards = expected["redis"]
        offsets = keys - cards.keys()
        if args.cdc:
            expected_offsets = {
                f"com.redis.kafka.connect.sink.offset.practice03_student_cards_{operation}.0"
                for operation in ("upsert", "delete")
            }
            assert offsets == expected_offsets, "Набор служебных ключей Redis Sink отличается"
            for key in offsets:
                assert redis.type(key) == "string"
                checkpoint = json.loads(redis.get(key))
                assert key.endswith(f'{checkpoint["topic"]}.{checkpoint["partition"]}')
                assert checkpoint["offset"] >= 0
        else:
            assert not offsets, "Найдены лишние ключи после загрузки ПР3"
        assert keys - offsets == cards.keys(), "Набор зачёток отличается от PostgreSQL"
        with redis.pipeline(transaction=False) as pipe:
            for key in cards:
                pipe.hgetall(key)
            assert dict(zip(cards, pipe.execute(), strict=True)) == cards, "Поля карточек отличаются"
        stats["redis"] = {"student_cards": len(cards), "connector_checkpoints": len(offsets)}

        es = clients["elasticsearch"]
        index = "practice03_materials"
        materials = {row["_id"]: row["_source"] for row in scan(es, index=index)}
        assert materials == {str(row["id"]): row for row in expected["es_materials"]}
        mapping = json.loads((ROOT / "practice03-storage/materials-index.json").read_text())["mappings"]
        assert es.indices.get_mapping(index=index)[index]["mappings"] == mapping
        ids = sorted(materials, key=int)[:2]
        assert [doc["_source"] for doc in es.mget(index=index, ids=ids)["docs"]] == [materials[id_] for id_ in ids]
        stats["elasticsearch"] = {
            "materials": len(materials),
            "search_integrity": {
                field: es.count(index=index, query={"match": {field: "целостность"}})["count"]
                for field in ("title", "content_text")
            },
        }
        if args.cdc:
            counts = {name: len(rows) for name, rows in source.items() if name not in ("lecture_materials", "visits")}
            with psycopg.connect(**config["pg"]) as conn:
                counts["attendance"] = conn.execute("SELECT count(*) FROM practice03.attendance").fetchone()[0]
            indices = es.indices.get(index="cdc.practice03.*")
            tables = {name.removeprefix("cdc.practice03."): es.count(index=name)["count"] for name in indices}
            assert tables == counts, (tables, counts)
            stats["elasticsearch"]["table_indices"] = tables

        mongo = clients["mongodb"].practice03
        universities = list(mongo.universities.find().sort("_id", 1))
        assert universities == expected["mongo_universities"]
        assert "courses" not in mongo.list_collection_names()
        group_count = sum(
            len(specialty["groups"])
            for university in universities
            for institute in university["institutes"]
            for department in institute["departments"]
            for specialty in department["specialties"]
        )
        stats["mongodb"] = {"universities": len(universities), "groups": group_count}

        with clients["neo4j"].session(database="neo4j") as session:
            nodes = session.run("MATCH (n:Practice03) RETURN labels(n), properties(n)").values()
            actual_nodes = {(label, row["id"]): row for labels, row in nodes for label in labels
                            if label in expected["nodes"]}
            expected_nodes = {(label, row["id"]): row for label, rows in expected["nodes"].items() for row in rows}
            assert len(nodes) == len(expected_nodes), (len(nodes), len(expected_nodes))
            assert actual_nodes.keys() == expected_nodes.keys()
            for key, row in expected_nodes.items():
                actual = actual_nodes[key]
                different = [field for field in actual.keys() | row.keys() if actual.get(field) != row.get(field)]
                assert actual == row, (key, different)
            edges = session.run(
                "MATCH (a:Practice03)-[r]->(b:Practice03) RETURN a.id, type(r), b.id, properties(r)"
            ).values()
        expected_edges = [[edge["source_id"], kind, edge["target_id"], edge["properties"]]
                          for (kind, _, _), rows in expected["edges"].items() for edge in rows]
        assert sorted(edges, key=lambda row: row[:3]) == sorted(expected_edges, key=lambda row: row[:3])
        stats["neo4j"] = {"nodes": len(nodes), "relationships": len(edges)}

    print(json.dumps(stats, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
