import smtplib
import tempfile

import requests
import psycopg2
import schedule
import time
import pytz
import os
from dotenv import load_dotenv
from datetime import datetime, timedelta, timezone
from loguru import logger
from mail import send_email_with_attachment
from typing import Dict, List


# Загрузка переменных окружения
load_dotenv()

# Конфигурация SMTP сервера
smtp_server = 'smtp.mail.ru'
smtp_port = 587
smtp_username = os.getenv("smtp_username")
smtp_password = os.getenv("smtp_password")
sender_email = os.getenv("sender_email")
receiver_email_2 = os.getenv("receiver_email_2")
receiver_email = os.getenv("receiver_email")
subject = 'OZON'
body = '...'
file_path = 'output.pdf'

# Логирование в файл debug.log
logger.add("debug.log", format="{time} {level} {message}", level="DEBUG")

# Подключение к базе данных PostgreSQL
connection = psycopg2.connect(dbname=os.getenv("DB_NAME"),
                              user=os.getenv("DB_USER"),
                              password=os.getenv("DB_PASSWORD"),
                              host=os.getenv("DB_HOST"))
cursor = connection.cursor()
logger.debug("Подключение к базе данных установлено.")

# Настройка часового пояса Москвы
moscow_tz = pytz.timezone('Europe/Moscow')

# Получение текущей даты и времени
now = datetime.now(moscow_tz)
today_start = moscow_tz.localize(datetime(now.year, now.month, now.day))
yesterday_start = today_start - timedelta(days=1)
current_year = datetime.now().year

# URL и заголовки для API OZON
url = "https://api-seller.ozon.ru/v3/posting/fbs/list"
headers_ozon = {
    "Client-Id": os.getenv("Client-Id"),
    "Api-Key": os.getenv("Api-Key")
}
headers_ms = {
    'Authorization': f'Bearer {os.getenv("moysklad_token")}',
}

json = {
    "id": "38368472"
}

logger.info("Скрипт начал работу.")

# ИД складов на МС
ozon_voskresensk = '3503a185-d653-11ef-0a80-0e8a001f84ca'
ozon_saransk = 'e69a00f1-f7ff-11ef-0a80-09af0016f1c2'
ms_osn = 'e3843376-3913-11ee-0a80-05e8001ae96d'
ms_saransk = '5ddb5c92-e542-11ef-0a80-0338000b7aff'


def make_retrying_request(url_api, headers=None, json_data=None, params=None, method=1, max_retries=5, retry_delay=30):
    """
    Выполняет запрос с повторными попытками.

    url - URL для запроса
    headers - Заголовки, default - None
    json_data - Тело запроса в виде словаря, default - None
    method - Тип запроса. 1 - post, 2 - get, 3 - put, 4 - patch, default - 1
    max_retries - Максимальное количество попыток, default - 5
    retry_delay - Задержка между попытками (в секундах), default - 30
    """
    for attempt in range(max_retries):
        try:
            if method == 1:
                r = requests.post(url_api, headers=headers, json=json_data, params=params)
            elif method == 2:
                r = requests.get(url_api, headers=headers, json=json_data, params=params)
            elif method == 3:
                r = requests.put(url_api, headers=headers, json=json_data, params=params)
            elif method == 4:
                r = requests.patch(url_api, headers=headers, json=json_data, params=params)
            # logger.debug(f"[{url_api}] Ответ от API (статус): {r.status_code}")
            # logger.debug(f'Содержимое ответа: {r.text}')

            if 200 <= r.status_code < 300:
                return r
            else:
                logger.error(f"[{url_api}] {r.status_code} — {r.text}")
                if attempt < max_retries - 1:
                    logger.info(
                        f"Повторная попытка через {retry_delay} сек. Попытка {attempt + 2}/{max_retries}")
                    time.sleep(retry_delay)

        except requests.exceptions.RequestException as e:
            logger.error(f"[{url_api}] Ошибка сети: {e}")
            if attempt < max_retries - 1:
                logger.info(
                    f"Повторная попытка через {retry_delay} сек. Попытка {attempt + 2}/{max_retries}")
                time.sleep(retry_delay)
            continue

    logger.critical(f"[{url_api}] Не удалось получить ответ 200 после {max_retries} попыток.")


def saving_req_files(url_api, filename, data, sending=False):
    """
    Функция для отправки запроса на апи, сохранения файла-результата, опционально - отправление этого файла на Email
    url_api - урл запроса
    filename - имя сохраняемого файла
    data - тело запроса
    sending - если True - отправляет сохраненный файл по электронной почте
    """
    time.sleep(15)
    # logger.debug(f'Функция saving_req_files запустилась, запрос на {url_api}')
    r = make_retrying_request(url_api=url_api, headers=headers_ozon, json_data=data, method=1)
    if r:
        try:
            with open(filename, "wb") as file:
                file.write(r.content)
                logger.info(f'Файл {filename} сохранен')
        except IOError as e:
            logger.error(f'Ошибка сохранения файла {filename}: {e}')
    else:
        logger.error(f'ОШИБКА запроса: {url_api}' + '\n' + str(r.text) + f'\n {r.status_code}')

    if sending:
        try:
            # logger.debug(f'Команда на отправку сообщения, файл {filename}')
            # logger.debug(f'Адресаты: {receiver_email}, {receiver_email_2}')
            send_email_with_attachment(smtp_server, smtp_port, smtp_username, smtp_password,
                                       sender_email, receiver_email, subject, body, filename, receiver_email_2)
        except smtplib.SMTPException as e:
            logger.error(f'Ошибка отправления сообщения {filename}: {e}')
    else:
        logger.debug('Отправка сообщения не требуется')


def packaging2deliver():
    # logger.debug("Функция packaging2deliver запустилась.")

    # Формирование JSON запроса для получения списка отправлений
    json_pakaging = {
        "dir": "ASC",
        "filter": {
            "since": f"{current_year}-01-01T00:00:00Z",
            "to": f"{current_year}-12-31T23:59:59Z",
            "status": "awaiting_packaging",
        },
        "limit": 1000,
        "offset": 0,
    }

    # Отправка запроса к API OZON
    r = make_retrying_request(url_api='https://api-seller.ozon.ru/v3/posting/fbs/list', headers=headers_ozon,
                          json_data=json_pakaging, method=1)

    posting_numbers = []

    # Обработка каждого отправления
    for number in r.json()['result']['postings']:
        logger.debug(f"Обработка отправления: {number['posting_number']}")

        try:
            shipment_date = datetime.strptime(number['shipment_date'][:-1], '%Y-%m-%dT%H:%M:%S').replace(
                tzinfo=timezone.utc)
        except ValueError:
            print(f"Некорректный формат даты: {number['shipment_date']}")
            continue

        if yesterday_start <= shipment_date:  # if shipment_date <= yesterday_end: , if today_start <= shipment_date:
            _json = {
                "packages": [
                    {
                        "products": []
                    }
                ],
                "posting_number": number['posting_number'],
                "with": {
                    "additional_data": True
                }
            }

            # Добавление продуктов в отправление
            for product in number['products']:
                logger.debug(f"Добавление продукта: SKU={product['sku']}, количество={product['quantity']}")

                _json['packages'][0]['products'].append({
                    "product_id": product['sku'],
                    "quantity": product['quantity']
                })

            posting_numbers.append(_json)
    logger.debug(f'Список отправлений в статусе "awaiting_packaging": {posting_numbers}')
    if posting_numbers == []:
        logger.error("Список отправлений пуст")
        return False

    # Отправка заказов на сборку
    for json_number in posting_numbers:

        r = requests.post('https://api-seller.ozon.ru/v4/posting/fbs/ship', headers=headers_ozon,
                          json=json_number)

        if r:
            logger.info(f'Заказ {str(json_number)} УСПЕШНО СОБРАН!\n')
        else:
            try:
                error_message = r.json().get('message', '')
            except requests.exceptions.JSONDecodeError:
                error_message = ''

            logger.error(
                f"Заказ {json_number} НЕ БЫЛ СОБРАН. Статус: {r.status_code}, Причина: {error_message}.\n")


def process_postings(postings_list, store_id, warehouse_name):
    if not postings_list:
        logger.info(f"Нет отправлений для склада {warehouse_name}")
        return [], None

    logger.info(f"Начало обработки отправлений для склада {warehouse_name}")

    data = {
        "organization": {
            "meta": {
                "href": "https://api.moysklad.ru/api/remap/1.2/entity/organization/e381fed3-3913-11ee-0a80-05e8001ae96b",
                "type": "organization",
                "mediaType": "application/json"
            }
        },
        "agent": {
            "meta": {
                "href": "https://api.moysklad.ru/api/remap/1.2/entity/counterparty/61e7630d-77c2-11ee-0a80-144700081876",
                "type": "counterparty",
                "mediaType": "application/json"
            }
        },
        "store": {
            "meta": {
                "href": f"https://api.moysklad.ru/api/remap/1.2/entity/store/{store_id}",
                "type": "store",
                "mediaType": "application/json"
            }
        },
        "positions": [],
        "moment": datetime.now(moscow_tz).strftime('%Y-%m-%d %H:%M:%S')
    }

    posting_numbers = [posting['posting_number'] for posting in postings_list]
    logger.debug(f'Номера отправлений: {posting_numbers}')
    positions = []

    for number in postings_list:
        try:
            shipment_date = datetime.strptime(number['shipment_date'][:-1], '%Y-%m-%dT%H:%M:%S').replace(tzinfo=moscow_tz)
        except ValueError:
            print(f"Некорректный формат даты: {number['shipment_date']}")
            continue

        if yesterday_start <= shipment_date:
            for j in number['products']:
                cursor.execute("""SELECT link FROM products WHERE article = %s""", (j["offer_id"],))
                p = cursor.fetchall()

                cursor.execute("""SELECT link FROM bundles WHERE article = %s""", (j["offer_id"],))
                b = cursor.fetchall()

                if p:
                    positions.append({
                        "quantity": int(j['quantity']),
                        "price": float(j['price']) * 100,
                        "assortment": {
                            "meta": {
                                "href": (p + b)[0][0],
                                "type": "product",
                                "mediaType": "application/json"
                            }
                        },
                    })
                elif b:
                    positions.append({
                        "quantity": int(j['quantity']),
                        "price": float(j['price']),
                        "assortment": {
                            "meta": {
                                "href": (p + b)[0][0],
                                "type": "bundle",
                                "mediaType": "application/json"
                            }
                        },
                    })

    # Обновление цен для всех собранных позиций
    for k, position in enumerate(positions):
        logger.info(f"Обновление цены для позиции: {position}")

        cursor.execute(
            """SELECT value FROM sale_price WHERE link = %s""",
            (position["assortment"]["meta"]["href"],)
        )
        sale_price_fetch = cursor.fetchall()

        if sale_price_fetch:
            positions[k]["price"] = sale_price_fetch[0][0]

    # Формируем данные заказа
    data['positions'] = positions
    # logger.debug(f'Данные для создания заказа в МойСклад: {data}')
    logger.info(f"Количество позиций для заказа: {len(positions)}")
    logger.info(f"Количество отправлений {warehouse_name}: {len(posting_numbers)}")

    # Создание заказа в МойСклад
    customerorder_response_json = requests.post(
        'https://api.moysklad.ru/api/remap/1.2/entity/customerorder',
        headers=headers_ms, json=data
    )

    logger.debug(f"Ответ от МойСклад при создании заказа: {customerorder_response_json}")
    if customerorder_response_json.status_code == 200:
        customerorder_data = customerorder_response_json.json()
        uuid = customerorder_data['meta']['href'].split('/')[-1]
    else:
        logger.error(f"Ошибка при создании заказа: {customerorder_response_json.status_code}, {customerorder_response_json.text}")
        customerorder_data = None
        uuid = None

    # Генерация этикеток
    r = make_retrying_request(
        url_api="https://api-seller.ozon.ru/v2/posting/fbs/package-label/create",
        headers=headers_ozon,
        json_data={"posting_number": posting_numbers}, method=1
    )

    task_id = None
    if r:
        logger.debug(f'Ответ для получения ид задачи для этикеток: {r.text}')
        for i in r.json()['result']['tasks']:
            if i['task_type'] == 'small_label':
                task_id = i['task_id']
                break

        logger.debug(f"ID задачи для создания этикеток: {task_id}")

    if task_id:
        logger.debug('Вошел в if task_id')
        time.sleep(15)
        r = make_retrying_request(
            url_api="https://api-seller.ozon.ru/v1/posting/fbs/package-label/get",
            headers=headers_ozon,
            json_data={'task_id': task_id}, method=1
        )
        logger.debug(f'Получение статуса создания этикеток: {r.text}')

        if r.json()['result'].get('status') == 'completed':
            file_url = r.json()['result']['file_url']
            logger.debug(f'file_url этикеток: {file_url}')
            response = make_retrying_request(url_api=file_url, method=2)
            file_name = file_url.split("/")[-1]

            # Сохранение файла этикеток
            with open(file_name, "wb") as f:
                f.write(response.content)

            try:
                # Отправка файла этикеток по email
                logger.debug(f'Адресаты: {receiver_email}, {receiver_email_2}')
                logger.debug(f'Название файла этикеток: {file_name}')
                send_email_with_attachment(
                    smtp_server, smtp_port, smtp_username, smtp_password,
                    sender_email, receiver_email, subject, body, file_name,
                    receiver_email_2
                )
            except Exception as e:
                logger.error(f"Ошибка при отправке файла с этикетками: {e}")

    return positions, uuid

# def get_product_info(product_href: str) -> dict:
#     """Получает артикул и название товара"""
#     try:
#         response = make_retrying_request(url_api=product_href, headers=headers_ms, method=2)
#         response.raise_for_status()
#         product_data = response.json()
#         return {
#             "code": product_data.get("code", "N/A"),
#             "article": product_data.get("article", "N/A"),
#             "name": product_data.get("name", "Без названия")
#         }
#     except Exception as e:
#         logger.error(f"Ошибка получения данных товара: {str(e)}")
#         return {"code": "N/A", "article": "N/A", "name": "Ошибка загрузки"}


def process_missing_items(missing_products: list, warehouse: str) -> dict:
    logger.debug('Запущена функция process_missing_items')
    """Формирует структуру для email с группировкой по типам"""
    result = {
        "warehouse": warehouse,
        "products": [],
        "bundles": []
    }

    for item in missing_products:
        position_id = item.get("id")
        if not position_id:
            logger.warning(f"Пропущен элемент без ID: {item}")
            continue

        try:
            # Получаем информацию о товаре по API
            response = requests.get(
                f"https://api.moysklad.ru/api/remap/1.2/entity/product/{position_id}",
                headers=headers_ms
            )
            response.raise_for_status()
            product_data = response.json()

            entry = {
                "article": product_data.get("article", "N/A"),
                "name": product_data.get("name", "Без названия"),
                "requested": item.get("requested", 0),
                "available": item.get("available", 0),
                "id": position_id
            }

            if item.get("type") == "product":
                result["products"].append(entry)
            else:
                result["bundles"].append(entry)

            logger.debug(f'Обработан товар: {entry}')

        except requests.exceptions.RequestException as e:
            logger.error(f"Ошибка при запросе информации о товаре {position_id}: {str(e)}")
            # Добавляем базовую информацию, даже если запрос не удался
            result["products"].append({
                "article": "Ошибка",
                "name": f"Товар ID: {position_id}",
                "requested": item.get("requested", 0),
                "available": item.get("available", 0),
                "id": position_id
            })

    logger.debug(f'Итоговые данные для отчета: {result}')
    return result

def get_order_positions(order_id: str) -> list:
    """Функция для получения позиций из заказа
    Args:
        order_id - UUID заказа, извлекается из meta-href при создании заказа на МС.
    Returns:
        Список позиций из указанного заказа
        """
    url = f"https://api.moysklad.ru/api/remap/1.2/entity/customerorder/{order_id}/positions"
    response = make_retrying_request(url_api=url, headers=headers_ms, method=2)
    response.raise_for_status()
    return response.json().get("rows", [])


def check_stock(store_id: str, product_ids: list) -> dict:
    """Функция для запроса отсутствующих товаров на складе для создания перемещения
    *Ограничение не более 200 ИД позиций, т.к. МС Апи имеет ограничение 8кб для передачи параметров урл.
    Args:
        store_id: UUID склада, по которому будет производиться фильтрация
        product_ids: Список ID позиций, по которым будет производиться фильтрация
    Returns:

    """
    stocks = {}
    chunk_size = 200

    for i in range(0, len(product_ids), chunk_size):
        chunk = product_ids[i:i + chunk_size]
        ids_filter = ",".join(chunk)
        url = f"https://api.moysklad.ru/api/remap/1.2/report/stock/all/current?filter=storeId={store_id}&filter=assortmentId={ids_filter}"

        response = make_retrying_request(url_api=url, headers=headers_ms, method=2)
        response.raise_for_status()

        for item in response.json():
            stocks[item["assortmentId"]] = item["stock"]

    return stocks


def get_bundle_components(bundle_id: str) -> list:
    """Функция для получения компонентов комплекта"""
    url = f"https://api.moysklad.ru/api/remap/1.2/entity/bundle/{bundle_id}?expand=components"
    response = make_retrying_request(url_api=url, headers=headers_ms, method=2)
    response.raise_for_status()
    return response.json().get("components", {}).get("rows", [])

def get_position_price(order_id: str, position_id: str) -> float:
    """Функция для получения цены позиции в заказе"""
    url = f"https://api.moysklad.ru/api/remap/1.2/entity/customerorder/{order_id}/positions/{position_id}"
    response = make_retrying_request(url_api=url, headers=headers_ms, method=2)
    response.raise_for_status()
    return response.json().get("price", 0)

def process_order_move(order_id: str, source_store_id: str, target_store_id: str) -> dict:
    """Функция для создания перемещения между складами (товары и комплекты)"""
    try:
        # 1. Получаем данные заказа
        order_url = f"https://api.moysklad.ru/api/remap/1.2/entity/customerorder/{order_id}"
        order_response = make_retrying_request(url_api=order_url, headers=headers_ms, method=2)
        order_response.raise_for_status()
        order_data = order_response.json()
        if "organization" not in order_data:
            return {"success": False, "error": "В заказе не указана организация"}
        # 2. Получаем позиции заказа
        positions = get_order_positions(order_id)
        # 3. Формируем метаданные
        organization_meta = order_data["organization"]
        source_store_meta = {
            "meta": {
                "href": f"https://api.moysklad.ru/api/remap/1.2/entity/store/{source_store_id}",
                "type": "store",
                "mediaType": "application/json"
            }
        }
        target_store_meta = {
            "meta": {
                "href": f"https://api.moysklad.ru/api/remap/1.2/entity/store/{target_store_id}",
                "type": "store",
                "mediaType": "application/json"
            }
        }
        # 4. Разделяем позиции на товары и комплекты
        products = [pos for pos in positions if pos["assortment"]["meta"]["type"] == "product"]
        bundles = [pos for pos in positions if pos["assortment"]["meta"]["type"] == "bundle"]
        # 5. Собираем все ID товаров (и из продуктов, и из комплектов)
        product_ids = [pos["assortment"]["meta"]["href"].split("/")[-1] for pos in products]
        # Добавляем ID товаров из комплектов
        bundle_product_ids = []
        for bundle in bundles:
            bundle_id = bundle["assortment"]["meta"]["href"].split("/")[-1]
            components = get_bundle_components(bundle_id)
            bundle_product_ids.extend([comp["assortment"]["meta"]["href"].split("/")[-1] for comp in components])
        # Объединяем все ID товаров и проверяем остатки
        all_product_ids = product_ids + bundle_product_ids
        stocks = check_stock(source_store_id, all_product_ids) if all_product_ids else {}
        # 6. Формируем списки позиций
        available_positions = []
        missing_products = []
        # Обрабатываем товары
        for pos in products:
            product_id = pos["assortment"]["meta"]["href"].split("/")[-1]
            quantity = pos["quantity"]
            stock = stocks.get(product_id, 0)
            if stock > 0:
                position_data = {
                    "assortment": {
                        "meta": pos["assortment"]["meta"]
                    },
                    "quantity": min(quantity, stock),
                    "price": pos["price"]
                }
                available_positions.append(position_data)
            else:
                missing_products.append({
                    "id": product_id,
                    "type": "product",
                    "requested": quantity,
                    "available": stock
                })
        # Обрабатываем комплекты (добавляем их компоненты)
        for pos in bundles:
            bundle_id = pos["assortment"]["meta"]["href"].split("/")[-1]
            bundle_quantity = pos["quantity"]
            bundle_price = pos.get("price", 0)
            components = get_bundle_components(bundle_id)
            # Получаем цену позиции комплекта в заказе
            position_price = get_position_price(order_id, pos["id"])
            # Распределяем цену комплекта между компонентами
            total_components = sum(comp["quantity"] for comp in components) if components else 1
            price_per_component = position_price / total_components if total_components > 0 else 0
            for component in components:
                product_id = component["assortment"]["meta"]["href"].split("/")[-1]
                component_quantity = component["quantity"] * bundle_quantity
                stock = stocks.get(product_id, 0)
                if stock > 0:
                    position_data = {
                        "assortment": {
                            "meta": component["assortment"]["meta"]
                        },
                        "quantity": min(component_quantity, stock),
                        "price": price_per_component
                    }
                    available_positions.append(position_data)
                else:
                    missing_products.append({
                        "id": product_id,
                        "type": "product (from bundle)",
                        "requested": component_quantity,
                        "available": stock
                    })
        # 7. Создаем перемещение
        logger.debug(f'Список отсутствующих товаров при move: {missing_products}')
        if not available_positions:
            return {
                "success": False,
                "error": "Нет доступных товаров для перемещения",
                "missing": missing_products
            }
        move_data = {
            "organization": organization_meta,
            "sourceStore": source_store_meta,
            "targetStore": target_store_meta,
            "customerOrder": {
                "meta": {
                    "href": f"https://api.moysklad.ru/api/remap/1.2/entity/customerorder/{order_id}",
                    "type": "customerorder",
                    "mediaType": "application/json"
                }
            },
            "positions": available_positions,
            "state": {
                "meta": {
                    "href": "https://api.moysklad.ru/api/remap/1.2/entity/customerorder/metadata/states/bc99e52e-115c-11f0-0a80-002000104636",
                    "type": "state"
                }
            }
        }
        # 8. Отправляем запрос
        response = make_retrying_request(url_api="https://api.moysklad.ru/api/remap/1.2/entity/move",
            json_data=move_data,
            headers=headers_ms
        )
        response.raise_for_status()
        # 9. Обновляем статус заказа на "перемещен"
        change_json = {
            "state": {
                "meta": {
                    "href": "https://api.moysklad.ru/api/remap/1.2/entity/customerorder/metadata/states/9bd7ed0c-d714-11ef-0a80-11f5002c38e0",
                    "type": "state",
                    "mediaType": "application/json"
                }
            }
        }
        put_response = make_retrying_request(url_api=f'https://api.moysklad.ru/api/remap/1.2/entity/customerorder/{order_id}', headers=headers_ms,
                                    json_data=change_json, method=3)

        if missing_products:
            if source_store_id == ms_osn:
                warehouse_info = "Основной склад"
            elif source_store_id == ms_saransk:
                warehouse_info = "Склад Саранск"
            structured_data = process_missing_items(missing_products, warehouse_info)

            # Формируем текстовое представление для email
            email_text = f"Отчет по складу: {structured_data['warehouse']}\n\n"

            if structured_data["products"]:
                email_text += "Отсутствующие товары:\n"
                for product in structured_data["products"]:
                    email_text += (f"Артикул: {product['article']} | "
                                   f"Название: {product['name']} | "
                                   f"Нужно: {product['requested']} | "
                                   f"В наличии: {product['available']}\n")

            if structured_data["bundles"]:
                email_text += "\nОтсутствующие компоненты комплектов:\n"
                for bundle in structured_data["bundles"]:
                    email_text += (f"Артикул: {bundle['article']} | "
                                   f"Название: {bundle['name']} | "
                                   f"Нужно: {bundle['requested']} | "
                                   f"В наличии: {bundle['available']}\n")

            logger.debug(f'Отсутствующие товары для перемещения: {email_text}')
            send_email_with_attachment(smtp_server, smtp_port, smtp_username, smtp_password,
                                       sender_email, receiver_email,
                                       f'Ozon: Отсутствующие товары на складе {warehouse_info}', email_text, None,
            receiver_email_2)

        report = {
            "success": True,
            "moved_count": len(available_positions),
            "missing": missing_products,
            "move_id": response.json()["id"],
            "bundles_processed": len(bundles)
        }
        logger.debug(f'Отсутствующие товары: {report}')
        return report

    except requests.exceptions.HTTPError as e:
        error_msg = f"HTTP Error: {e.response.text}"
        logger.error(error_msg)
        return {"success": False, "error": error_msg}
    except Exception as e:
        error_msg = f"Error in process_order_move: {str(e)}"
        logger.error(error_msg)
        return {"success": False, "error": error_msg}


def generating_report_missing_items(store_id, warehouse_name, positions, customerorder_data):
    """
    Функция для формирования отчета отсутствующих товаров на складах
    store_id - id склада, для которого нужно сформировать отчет
    warehouse_name - наименование склада
    positions - позиции
    customerorder_data - ответ от МойСклад API после создания заказа для склада
    """
    if positions or customerorder_data is None:
        logger.error(f"positions or customerorder_data is NONE {warehouse_name}")
        return
    data = {
        "organization": {
            "meta": {
                "href": "https://api.moysklad.ru/api/remap/1.2/entity/organization/e381fed3-3913-11ee-0a80-05e8001ae96b ",
                "type": "organization",
                "mediaType": "application/json"
            }
        },
        "agent": {
            "meta": {
                "href": "https://api.moysklad.ru/api/remap/1.2/entity/counterparty/61e7630d-77c2-11ee-0a80-144700081876 ",
                "type": "counterparty",
                "mediaType": "application/json"
            }
        },
        "store": {
            "meta": {
                "href": f"https://api.moysklad.ru/api/remap/1.2/entity/store/{store_id}",
                "type": "store",
                "mediaType": "application/json"
            }
        },
        "positions": [],
        "moment": datetime.now(moscow_tz).strftime('%Y-%m-%d %H:%M:%S')
    }
    demand_positions = []
    report_mail = f"Эти товары отсутствуют на складе {warehouse_name}:\n"
    iter = 1

    for item in positions:
        cursor.execute(
            """SELECT name FROM assortment WHERE link = %s AND quantity = 0""",
            (item["assortment"]["meta"]["href"],)
        )
        curr = cursor.fetchall()
        logger.debug(f"Отчет об отсутствующих товарах {curr}")

        if not curr:  # cursor.fetchall():
            demand_positions.append(item)
        else:
            report_mail += f"{iter}){curr[0][0]}\n"
            iter += 1

    quantity = ('len', len(positions), len(demand_positions))
    logger.debug(f'Количество отсутствующих товаров: {quantity}')
    # logger.debug(f'demand_positions: {demand_positions}')

    data['positions'] = demand_positions

    # logger.debug(f'Данные отправления для создания отгрузки в МойСклад: {data}')

    # Создание отгрузки в МойСклад
    response = requests.post("https://api.moysklad.ru/api/remap/1.2/entity/demand", headers=headers_ms, json=data)
    # logger.debug(f"Отгрузка в МойСклад {response.text}")

    if response.status_code != 200:
        logger.error(f"{response.json()}")
        return

    json_demand = {
        "customerOrder": {
            "meta": {
                "href": customerorder_data['meta']['href'],
                "type": "customerorder"
            }
        }
    }

    response1 = requests.put(response.json()['meta']['href'], headers=headers_ms, json=json_demand)
    # logger.debug(f"Изменения {response1.text}")
    if len(positions) != len(demand_positions):
        logger.debug(f'Адресаты: {receiver_email}, {receiver_email_2}')
        send_email_with_attachment(smtp_server, smtp_port, smtp_username, smtp_password,
                                   sender_email, receiver_email, f"OZON ОТГРУЗКА {warehouse_name}", report_mail, None,
                                   receiver_email_2)
        return

    # Изменение статуса заказа в МойСклад
    response_state = requests.put(
        customerorder_data['meta']['href'],
        headers=headers_ms,
        json={
            "state": {
                "meta": {
                    "href": "https://api.moysklad.ru/api/remap/1.2/entity/customerorder/metadata/states/e3be57d0-3913-11ee-0a80-05e8001ae99a",
                    "type": "state"
                }
            }
        }
    )
    logger.debug(f"Изменения на МойСклад {response_state.text}")


def my_function():
    logger.debug("Функция my_function запустилась.")

    # Вызов функции для обработки заказов
    packaging2deliver()

    # Формирование JSON запроса для получения списка отправлений
    json = {
        "dir": "ASC",
        "filter": {
            "since": f"{current_year}-01-01T00:00:00Z",
            "to": f"{current_year}-12-31T23:59:59Z",
            "status": "awaiting_deliver",
        },
        "limit": 1000,
        "offset": 0,
    }

    # Отправка запроса к API OZON
    time.sleep(60)
    r = make_retrying_request(url_api=url, headers=headers_ozon, json_data=json, method=1)

    warehouse_1_postings = []
    warehouse_2_postings = []

    # Обработка полученных отправлений
    for i in r.json()['result']['postings']:
        if i['delivery_method']['warehouse_id'] == 23972814397000:
            warehouse_1_postings.append(i)
        elif i['delivery_method']['warehouse_id'] == 1020005000119007:
            warehouse_2_postings.append(i)

    logger.debug(
        f'Количество полученных отправлений со статусом "awaiting_deliver" для склада Воскресенск: {len(warehouse_1_postings)}')
    logger.debug(
        f'Количество полученных отправлений со статусом "awaiting_deliver" для склада Саранск: {len(warehouse_2_postings)}')
    # Обработка для склада Воскресенск
    if warehouse_1_postings:
        try:
            result_vos = process_postings(
                warehouse_1_postings,
                store_id='e3843376-3913-11ee-0a80-05e8001ae96d',
                warehouse_name="Воскресенск"
            )
            if result_vos is None:
                logger.error("Функция process_postings вернула None для склада Воскресенск")
                positions_voskresensk = []
                uuid_voskresensk = None
            else:
                positions_voskresensk, uuid_voskresensk = result_vos
        except Exception as e:
            logger.error(f"Ошибка при обработке склада Воскресенск: {e}")
            positions_voskresensk = []
            uuid_voskresensk = None

    # Обработка для склада Саранск
    if warehouse_2_postings:
        try:
            result_sar = process_postings(
                warehouse_2_postings,
                store_id='5ddb5c92-e542-11ef-0a80-0338000b7aff',
                warehouse_name="Саранск"
            )
            if result_sar is None:
                logger.error("Функция process_postings вернула None для склада Саранск")
                positions_saransk = []
                uuid_saransk = None
            else:
                positions_saransk, uuid_saransk = result_sar
        except Exception as e:
            logger.error(f"Ошибка при обработке склада Саранск: {e}")
            positions_saransk = []
            uuid_saransk = None

    # Создание акта приема-передачи склад Воскресенск
    departure_date_now = datetime.now(moscow_tz)
    formatted_ddn = departure_date_now.strftime('%Y-%m-%dT%H:%M:%SZ')
    json_document = {
        "delivery_method_id": 23972814397000,
        "departure_date": formatted_ddn
    }

    r = make_retrying_request(url_api="https://api-seller.ozon.ru/v2/posting/fbs/act/create", headers=headers_ozon,
                          json_data=json_document, method=1)

    if r:
        document_id = r.json()['result']['id']
    else:
        logger.error(
            f'315: ОШИБКА https://api-seller.ozon.ru/v2/posting/fbs/act/create \n+ {r.text} +\n {r.status_code}')
        return

    # Создание акта приема-передачи склад Саранск
    json_document_1 = {
        "containers_count": 1,
        "delivery_method_id": 1020005000119007,
        "departure_date": formatted_ddn
    }

    r = make_retrying_request(url_api="https://api-seller.ozon.ru/v2/posting/fbs/act/create", headers=headers_ozon,
                          json_data=json_document_1, method=1)

    if r:
        document_id_1 = r.json()['result']['id']
    else:
        logger.error(
            f'315: ОШИБКА https://api-seller.ozon.ru/v2/posting/fbs/act/create \n+ {r.text} +\n {r.status_code}')
        return

    # Получение штрих-кода акта Воскресенск
    json_barcode = {
        "id": document_id
    }
    saving_req_files(url_api='https://api-seller.ozon.ru/v2/posting/fbs/act/get-barcode',
                     filename='barcode_act_voskresensk.png',
                     data=json_barcode, sending=True)

    # Получение штрих-кода акта Саранск
    json_barcode_1 = {
        "id": document_id_1
    }
    saving_req_files(url_api='https://api-seller.ozon.ru/v2/posting/fbs/act/get-barcode',
                     filename='barcode_act_saransk.png',
                     data=json_barcode_1, sending=True)

    # Получение PDF версии акта Воскресенск
    pdf_act_json = {
        "id": document_id,
        "doc_type": "act_of_acceptance"
    }
    saving_req_files(url_api='https://api-seller.ozon.ru/v2/posting/fbs/digital/act/get-pdf',
                     filename='act_voskresensk.pdf',
                     data=pdf_act_json, sending=True)

    # Получение PDF версии акта Саранск
    pdf_act_json_1 = {
        "id": document_id_1,
        "doc_type": "act_of_acceptance"
    }
    saving_req_files(url_api='https://api-seller.ozon.ru/v2/posting/fbs/digital/act/get-pdf',
                     filename='act_saransk.pdf',
                     data=pdf_act_json_1, sending=True)

    # Создание перемещений для складов и отправка недостающих позиций на email
    logger.debug(f'uuid_voskresensk: {uuid_voskresensk}')
    logger.debug(f'uuid_saransk: {uuid_saransk}')
    time.sleep(10)
    move_voskresensk = process_order_move(uuid_voskresensk, ms_osn, ozon_voskresensk)  # Перемещение Основной-Озон Воскресенск
    time.sleep(10)
    move_saransk = process_order_move(uuid_saransk, ms_saransk, ozon_saransk)  # Перемещение Саранск-Озон Саранск
    logger.debug(f'move_voskresensk: {move_voskresensk}')
    logger.debug(f'move_saransk: {move_saransk}')

    logger.debug('Скрипт закончил работу!')

    # # Формирование отчета об отсутствующих товарах
    # if positions_voskresensk and customerorder_voskresensk:
    #     generating_report_missing_items('e3843376-3913-11ee-0a80-05e8001ae96d', 'Воскресенск', positions_voskresensk, customerorder_voskresensk)
    # else:
    #     logger.info('Для склада Воскресенск невозможно сформировать отчет об отсутствующих товарах.')
    # if positions_saransk and customerorder_saransk:
    #     generating_report_missing_items('5ddb5c92-e542-11ef-0a80-0338000b7aff', 'Саранск', positions_saransk, customerorder_saransk)
    # else:
    #     logger.info('Для склада Саранск невозможно сформировать отчет об отсутствующих товарах.')


def job():
    try:
        now = datetime.now(moscow_tz)
        if now.hour == 8 and now.minute == 0:
            logger.debug("Время 8:00, запуск работы алгоритма.")
            my_function()
    except Exception as e:
        logger.error(f"ОШИБКА job: {e}")


# Планировщик задач
schedule.every().seconds.do(job)

while True:
    schedule.run_pending()
    time.sleep(30)
