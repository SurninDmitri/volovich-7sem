# Общий стенд CDC для ЛР4 и ЛР5

Проект Compose `architecture-labs-cdc` подключён к сети `architecture-labs_default` из ПР1. PostgreSQL, файлы материалов, Redis, Elasticsearch, Neo4j и MongoDB общие с ПР3 и сервисами ЛР1-3. Команды ниже выполняются из корня репозитория.

## Первый запуск после загрузки ПР3

Сначала по [инструкции проекта](../README.md) запустите СУБД, загрузите данные ПР3 во все хранилища и запустите шлюз и три сервиса отчётов. Скопируйте `cdc/.env.example` в `cdc/.env`, если файл ещё не создан. Пароли, база и пользователи должны совпадать с настройками СУБД. Внутри сети PostgreSQL доступен как `postgres:5432`, с хоста как `127.0.0.1:5433`. Не добавляйте файлы `.env` в Git.

Следующие команды рассчитаны на пустое состояние Kafka, Kafka Connect и репликации. До очистки проекций сравните ответы API с [эталоном](../results/labs.json). Ключ `--reset` удаляет индексы `practice03_materials` и `cdc.practice03.*`, содержимое Redis DB 3, узлы `:Practice03` со связями и документы `practice03.universities` и `practice03.departments_cdc`. Также удаляется старая коллекция `practice03.courses`, если она осталась от предыдущей версии. PostgreSQL и файлы материалов остаются на месте.

```bash
PY=practice02-crud/.venv/bin/python
"$PY" cdc/scripts/verify_reports.py
docker exec -i practice01-postgres sh -c 'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' \
  < cdc/postgres/01-cdc-setup.sql
"$PY" cdc/scripts/init_targets.py --reset
docker compose --env-file cdc/.env -f cdc/compose.yml up -d --build --wait
"$PY" cdc/scripts/register_connectors.py --stage all
```

Скрипт SQL оставляет FULL только у `students` и возвращает `lectures` к DEFAULT даже при повторном применении.

Команда регистрации отправляет настройки в Kafka Connect. Она завершается до заполнения проекций. При поэтапной демонстрации вместо `--stage all` сначала используйте `--stage lab4`, затем `--stage lab5`. Вторая команда добавляет три целевых коннектора к уже запущенному источнику. Отдельно включать пример Stream Reactor из файла `04c` не требуется. Повтор той же команды обновляет конфигурации с теми же именами. Если клиент завершился по тайм-ауту, проверьте список коннекторов и повторите регистрацию.

## Обновление работающего стенда

Этот вариант подходит, если уже работает `mongodb-universities-sink` и иерархия в `universities` совпадает с PostgreSQL. Примените `01-cdc-setup.sql` и обновите конфигурацию MongoDB **вместе с JAR**. Обработчику нужен параметр `hierarchy.connection.uri` для чтения сохранённой иерархии. Оба URI берутся из одних переменных `cdc/.env`. Не публикуйте конфигурацию с подставленными паролями.

```bash
docker exec -i practice01-postgres sh -c 'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' \
  < cdc/postgres/01-cdc-setup.sql
practice02-crud/.venv/bin/python cdc/scripts/register_connectors.py --files 07-mongodb-universities.json
docker compose --env-file cdc/.env -f cdc/compose.yml up -d --no-deps --build --wait connect
```

Для обновления с сохранением проекций и смещений пропустите `init_targets.py --reset`. Перед проверкой восстановления убедитесь, что проекции уже совпадают с PostgreSQL.

## Готовность и проверка

[Kafka UI](http://127.0.0.1:8086) показывает топики, сообщения и группы потребителей. Проверьте 12 топиков `cdc.practice03.*`, поток материалов и поток записи карточек. Топик удаления карточек может оставаться пустым до первого удаления или смены номера. Дождитесь обработки снимка. У каждого из восьми коннекторов и его задачи должен быть статус `RUNNING`, у потребителей снимка должно исчезнуть отставание. Проверка проекций отдельно сверяет карточки студентов и два строковых ключа смещений штатного Redis Sink. Карточки, материалы с текстами файлов, граф и иерархия университета сверяются с проекциями из PostgreSQL. Для 11 индексов таблиц скрипт сравнивает число документов с числом строк PostgreSQL. Дополнительные запросы приведены в [руководстве по защите](DEFENSE_GUIDE.md).

```bash
curl -fsS 'http://127.0.0.1:8083/connectors?expand=status' | python3 -m json.tool
PY=practice02-crud/.venv/bin/python
"$PY" cdc/scripts/verify_projections.py --cdc
"$PY" cdc/scripts/verify_reports.py
"$PY" cdc/scripts/verify_lab4.py
"$PY" cdc/scripts/verify_lab5.py
```

При сравнении с исходными ответами не используйте `--save`. Проверки вносят временные изменения в учебную базу, поэтому запускайте их по очереди. ЛР5 также перезапускает три коннектора. Перезапуск задач через REST сохраняет статические поля JVM.

## Восстановление после перезапуска Connect

Дождитесь сохранения смещений после тестов. Перезапустите весь контейнер и проверьте, что у всех восьми коннекторов и их задач снова статус `RUNNING`. Сохраните тома Kafka и MongoDB. Повторно регистрировать коннекторы или очищать проекции не нужно.

```bash
docker restart -t 60 cdc-connect
```

Когда REST API снова доступен, проверьте статусы и запустите ЛР5 до других изменений оргструктуры.

```bash
curl -fsS 'http://127.0.0.1:8083/connectors?expand=status' | python3 -m json.tool
PY=practice02-crud/.venv/bin/python
"$PY" cdc/scripts/verify_lab5.py
"$PY" cdc/scripts/verify_projections.py --cdc
"$PY" cdc/scripts/verify_reports.py
```

Первое изменение в ЛР5 переименовывает кафедру курса 17 в PostgreSQL. Обработчик загружает сохранённую иерархию из MongoDB. В ответе ЛР2 меняется только `course.department`. Блок `finally` возвращает исходное название. После обработки изменений скрипты сверяют полную иерархию и все три ответа API.

Для штатного перезапуска всего стенда CDC с сохранением томов можно выполнить следующие команды.

```bash
docker compose --env-file cdc/.env -f cdc/compose.yml stop
docker compose --env-file cdc/.env -f cdc/compose.yml up -d --wait
```

После перезапуска Debezium продолжает работу с сохранённой позиции. Очистка целевых баз сама по себе не запускает Initial Snapshot. Для нового снимка с нуля нужно согласованно пересоздать состояние репликации, Kafka и проекций. Перед удалением сети ПР1 выполните `down` для Compose-проектов CDC, шлюза и ЛР1-3. Иначе при создании сети с тем же именем старые контейнеры могут сохранить ссылку на удалённую сеть. При длительном простое источника следите за местом на диске PostgreSQL, поскольку слот удерживает WAL.

## Материалы

- [Отчёт ЛР4](reports/report_lab04.md)
- [Отчёт ЛР5](reports/report_lab05.md)
- [C4, DFD и последовательности CDC](../diagrams/cdc-diagrams.md)
- [Журнал решений](WORKLOG.md)
- [Контрольные ответы API](../results/labs.json)
- [Протокол проверок](../results/verification.json)
