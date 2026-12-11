# Проверка API через curl

Запустите оба сервиса по инструкции в корневом `README.md`. Для проверки
можно также открыть `http://localhost:8000/docs` и `http://localhost:8001/docs`.

## ToDo

```bash
curl -i -X POST http://localhost:8000/items \
  -H 'Content-Type: application/json' \
  -d '{"title":"Изучить FastAPI","description":"Сделать задание"}'
```

Подставьте `id` из ответа создания:

```bash
ITEM_ID=1
curl -i http://localhost:8000/items
curl -i "http://localhost:8000/items/$ITEM_ID"
curl -i -X PUT "http://localhost:8000/items/$ITEM_ID" \
  -H 'Content-Type: application/json' \
  -d '{"title":"Изучить FastAPI","description":"Готово","completed":true}'
```

Для проверки тома перезапустите контейнер `todo` командой `docker restart todo`
и снова выполните `GET /items/{item_id}`. После этого удалите задачу:

```bash
curl -i "http://localhost:8000/items/$ITEM_ID"
curl -i -X DELETE "http://localhost:8000/items/$ITEM_ID"
```

## Short URL

```bash
curl -i -X POST http://localhost:8001/shorten \
  -H 'Content-Type: application/json' \
  -d '{"url":"https://example.com/some/long/path"}'
```

Подставьте `short_id` из ответа создания:

```bash
SHORT_ID=полученный_идентификатор
curl -i "http://localhost:8001/$SHORT_ID"
curl -i "http://localhost:8001/stats/$SHORT_ID"
```

Перезапустите контейнер `shorturl` командой `docker restart shorturl` и
повторите запрос статистики:

```bash
curl -i "http://localhost:8001/stats/$SHORT_ID"
```
