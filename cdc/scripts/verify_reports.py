import argparse
import json
import os
from collections import Counter
from urllib.error import HTTPError
from urllib.request import urlopen

from common import ROOT, gateway_get, gateway_token, load_env, reports


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--save", action="store_true", help="Записать контрольные ответы после загрузки ПР3")
    args = parser.parse_args()
    url = os.environ.get("GATEWAY_URL", "http://127.0.0.1:8000")
    credentials = load_env(ROOT / "gateway/.env")
    token = gateway_token(url, credentials)
    current = reports(url, token)
    attendance = current["lab01"]["students"]
    classes = current["lab02"]["classes"]
    hours = current["lab03"]["students"]
    assert [row["attendance_percent"] for row in attendance] == [25] * 5 + [50] * 5
    assert Counter(row["listener_count"] for row in classes) == {25: 66, 75: 4, 100: 8}
    assert len(hours) == 145
    assert sum(row["planned_hours"] for row in hours) == 2320
    assert sum(row["attended_hours"] for row in hours) == 1210

    for status, request in [
        (401, lambda: gateway_token(url, {**credentials, "AUTH_PASSWORD": credentials["AUTH_PASSWORD"] + "x"})),
        (401, lambda: urlopen(url + "/reports/classrooms", timeout=10)),
        (401, lambda: gateway_get(url, token + "x", "/reports/hours", {"group_code": "X"})),
        (422, lambda: gateway_get(url, token, "/reports/attendance", {})),
        (422, lambda: gateway_get(url, token, "/reports/attendance", {
            "term": "курс", "date_from": "2026-09-10", "date_to": "2026-09-01",
        })),
        (422, lambda: gateway_get(url, token, "/reports/classrooms", {"academic_year": 2026, "semester": 5})),
        (422, lambda: gateway_get(url, token, "/reports/classrooms", {"course_id": 17, "academic_year": 2026, "semester": 0})),
        (422, lambda: gateway_get(url, token, "/reports/hours", {"group_code": " "})),
    ]:
        try:
            request()
        except HTTPError as error:
            assert error.code == status, error
        else:
            raise AssertionError(f"Ожидался HTTP {status}")
    assert gateway_get(url, token, "/reports/hours", {"group_code": "X"})["students"] == []
    print("ЛР1-3: 10 студентов, 78 проведений (курс 17), 145 строк. Проверены JWT, параметры и неизвестная группа.")

    baseline = ROOT / "results/labs.json"
    if args.save:
        baseline.parent.mkdir(exist_ok=True)
        baseline.write_text(json.dumps(current, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("Записаны контрольные ответы ЛР1-3.")
    else:
        expected = json.loads(baseline.read_text(encoding="utf-8"))
        for lab, result in current.items():
            assert expected[lab] == result, f"Ответ {lab} отличается от контрольного"
        print("Все три ответа совпали с контрольными.")


if __name__ == "__main__":
    main()
