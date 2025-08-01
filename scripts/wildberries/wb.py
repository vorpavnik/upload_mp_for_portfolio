import requests
from pprint import pprint
import psycopg2
import schedule
from datetime import datetime, timedelta
import pytz
import time
from PIL import Image as PILImage
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Image, Paragraph
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
import inspect
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
import base64
import io
from mail import send_email_with_attachment
from loguru import logger

smtp_server = "smtp.mail.ru"
smtp_port = 587
smtp_username = "filkina_messenger@mail.ru"
smtp_password = "nibpSrDpF2efKQT1DbsE"
sender_email = "filkina_messenger@mail.ru"
receiver_email_2 = "fill-gramota@mail.ru"
receiver_email = "fil.sklad@mail.ru"
subject = "WILDBERRIES"
body = "..."
file_path = "output.pdf"

supplyId_1_1 = None
supplyId_1_2 = None

headers = {
    "Authorization": "eyJhbGciOiJFUzI1NiIsImtpZCI6IjIwMjUwMTIwdjEiLCJ0eXAiOiJKV1QifQ.eyJlbnQiOjEsImV4cCI6MTc1NDcxMTUxMiwiaWQiOiIwMTk0ZTExYy0zZjQyLTdkMTgtODEwMy0xZTgwYmU5ZTgyYzEiLCJpaWQiOjYxMDYxNDY3LCJvaWQiOjMwNjIwLCJzIjo3OTM0LCJzaWQiOiIwM2YwODlkYi1lMTkxLTU4YzMtYTkxNC1jMzUzOGUxMGJmNzEiLCJ0IjpmYWxzZSwidWlkIjo2MTA2MTQ2N30.prZMB-rTRLzn2hsAtabnNFU8uur_pemaF7_xsHFZ1PSD5vvPCFDbXoSLvqPy7Y6K9KMGUskJ_5KakMEyGnKneQ",
}

headers_ms = {
    "Authorization": f"Bearer dcd546f6585b24fb6ab19f251f5dfd970ae7727e",
}

logger.add("debug.log", format="{time} {level} {message}", level="DEBUG")

# connection = psycopg2.connect(dbname="filkinadb", user="filkinuser", password="filkinpassword", host="77.232.128.47")
# cursor = connection.cursor()


moscow_tz = pytz.timezone('Europe/Moscow')

now = datetime.now(moscow_tz)

# UUID складов для МойСкладAPI
ms_osn = 'e3843376-3913-11ee-0a80-05e8001ae96d'
ms_saransk = '5ddb5c92-e542-11ef-0a80-0338000b7aff'
wb_vosk = '2f568a94-d653-11ef-0a80-0c97001f2141'
wb_saransk = 'dc5ba391-f7ff-11ef-0a80-0856001724c6'

# https://marketplace-api.wildberries.ru/api/v3/warehouses
# 'Склад Саранск' 1310836
# 'Электросталь' 673453

# Склад Вайлдберис Воскресенск https://api.moysklad.ru/api/remap/1.2/entity/store/2f568a94-d653-11ef-0a80-0c97001f2141
# Склад Озон Воскресенск https://api.moysklad.ru/api/remap/1.2/entity/store/3503a185-d653-11ef-0a80-0e8a001f84ca
# Склад Яндекс Воскресенск https://api.moysklad.ru/api/remap/1.2/entity/store/40989c9c-d653-11ef-0a80-16cd001ee8df
# Южные ворота https://api.moysklad.ru/api/remap/1.2/entity/store/4589822b-666f-11ee-0a80-06990043e9cc
# Склад Саранск https://api.moysklad.ru/api/remap/1.2/entity/store/5ddb5c92-e542-11ef-0a80-0338000b7aff
# Склад Вайлдберис Саранск https://api.moysklad.ru/api/remap/1.2/entity/store/dc5ba391-f7ff-11ef-0a80-0856001724c6
# Основной склад https://api.moysklad.ru/api/remap/1.2/entity/store/e3843376-3913-11ee-0a80-05e8001ae96d
# Склад Озон Саранск https://api.moysklad.ru/api/remap/1.2/entity/store/e69a00f1-f7ff-11ef-0a80-09af0016f1c2
# Склад Яндекс Саранск https://api.moysklad.ru/api/remap/1.2/entity/store/ee26ceae-f7ff-11ef-0a80-0f670016d644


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


def get_function_info():
    frame = inspect.currentframe().f_back.f_back
    function_name = frame.f_code.co_name
    line_number = frame.f_lineno
    return function_name, line_number


def log_error_with_context(message):
    function_name, line_number = get_function_info()
    logger.error(f"{message} (Function: {function_name}, Line: {line_number})")


def get_all_cards(json):
    _cards = []
    r = make_retrying_request(
        url_api="https://content-api.wildberries.ru/content/v2/get/cards/list",
        headers=headers,
        json_data=json,
        method=1
    )
    # logger.debug(f'Ответ от wb при получении списка cards: {r.text}')
        # logger.debug(f'Ответ от wb при получении списка cards: {r.text}')
    if not r:
        logger.error(
            f"Ошибка запроса внутри get_all_cards"
        )
        return False
    try:

        while r.json()["cursor"] != {"nmID": 0, "total": 0}:
            _cards += r.json()["cards"]
            json["settings"]["cursor"] = {
                "updatedAt": r.json()["cursor"]["updatedAt"],
                "nmID": r.json()["cursor"]["nmID"],
                "limit": 100,
            }
            r = make_retrying_request(
                url_api="https://content-api.wildberries.ru/content/v2/get/cards/list",
                headers=headers,
                json_data=json,
                method=1
            )
            # logger.debug(f'Ответ от wb при получении списка cards в цикле: {r.text}') # ниже
            """
            {"nmID":149734857,"imtID":126854897,"nmUUID":"018c08c3-791c-7814-b88a-6ab7a450c085","subjectID":1559,"subjectName":"Значки","vendorCode":"ZNMET00337","brand":"Филькина грамота","title":"Значок Гонец золотые пятки","description":"Диаметр значка 56 мм. Сувенир, выполненный в шуточной форме, отлично подойдет, чтобы выразить свои чувства близким или друзьям. Оригинальный подарок поднимет настроение и расскажет награждаемому о ваших теплых чувствах к нему. Металлический значок можно использовать для торжественного награждения. Подойдет в качестве отличного, веселого и недорогого подарка для различных праздников коллегам, друзьям и близким. Такой необычный подарок обязательно понравится маме, сестре, дочке, бабушке или тете, а так же такой презент можно преподнести и мужчине, дедушке, папе, брату или сыну. Значок подарочный может стать дополнением к подарку на юбилей, свадьбу, день рождения, годовщину, 8 марта, 14 февраля, 23 февраля, новый год или любое другое торжество. Всем будет приятно получить поздравительный значок в шуточной форме и никто не останется равнодушным к теплым словам и искреннему поздравлению. Имеется широкая линейка наградных значков на металле, на множество событий и праздников (значок с днем свадьбы, на юбилей, самой активной участнице торжества, самой счастливой паре, самому азартному, смелому, меткому, умному, значок супермена, фотографу, любитель пива, просто богиня, начальник года, мужчина года, с днем рождения, женщина года, королеве бизнеса, бизнесвумен, бухгалтеру, водителю, военному, летчику, менеджеру, моряку, садоводу, глава семьи, детские, выпускникам школы, выпускникам детского сада","needKiz":false,"photos":[{"big":"https://basket-10.wbbasket.ru/vol1497/part149734/149734857/images/big/1.webp","c246x328":"https://basket-10.wbbasket.ru/vol1497/part149734/149734857/images/c246x328/1.webp","c516x688":"https://basket-10.wbbasket.ru/vol1497/part149734/149734857/images/c516x688/1.webp","hq":"https://basket-10.wbbasket.ru/vol1497/part149734/149734857/images/hq/1.webp","square":"https://basket-10.wbbasket.ru/vol1497/part149734/149734857/images/square/1.webp","tm":"https://basket-10.wbbasket.ru/vol1497/part149734/149734857/images/tm/1.webp"},{"big":"https://basket-10.wbbasket.ru/vol1497/part149734/149734857/images/big/2.webp","c246x328":"https://basket-10.wbbasket.ru/vol1497/part149734/149734857/images/c246x328/2.webp","c516x688":"https://basket-10.wbbasket.ru/vol1497/part149734/149734857/images/c516x688/2.webp","hq":"https://basket-10.wbbasket.ru/vol1497/part149734/149734857/images/hq/2.webp","square":"https://basket-10.wbbasket.ru/vol1497/part149734/149734857/images/square/2.webp","tm":"https://basket-10.wbbasket.ru/vol1497/part149734/149734857/images/tm/2.webp"}],"dimensions":{"width":9,"height":1,"length":16,"weightBrutto":0.01,"isValid":true},"characteristics":[{"id":204557,"name":"Пол","value":["Мужской"]},{"id":11369,"name":"Покрытие","value":["Пластик","ламинация 90 микрон"]},{"id":12,"name":"Рисунок","value":["надпись"]},{"id":59615,"name":"Повод","value":["день рождения","свадьба","юбилей"]},{"id":15001405,"name":"Ставка НДС","value":["Без НДС"]},{"id":59611,"name":"Назначение подарка","value":["Подарок","Сувенир","Презент"]},{"id":378533,"name":"Комплектация","value":["Значок 1 шт."]},{"id":837,"name":"Вид замка","value":["булавка"]},{"id":145848,"name":"Состав бижутерии","value":["металл"]},{"id":179792,"name":"Количество предметов в упаковке","value":["1 шт."]},{"id":14177451,"name":"Страна производства","value":["Россия"]},{"id":14177449,"name":"Цвет","value":["желтый","оранжево-красный","оранжевый"]}],"sizes":[{"chrtID":251207095,"techSize":"0","wbSize":"","skus":["4627128099295"]}],"createdAt":"2023-03-02T07:39:04.908567Z","updatedAt":"2025-03-25T05:25:12.713127Z"}
            """
            if not r:
                time.sleep(10)
                continue
    except requests.exceptions.JSONDecodeError:
        logger.error(f"requests.exceptions.JSONDecodeError {r.status_code} {r.text}")
        return False
    cards = {}
    for card in _cards:
        color = ""
        cards[card["vendorCode"]] = []

        for param in card["characteristics"]:
            if param["name"] == "Цвет":

                if type(param["value"]) is list:
                    color = " ".join(param["value"])
                else:
                    color = str(param["value"])
                break

        try:
            cards[card["vendorCode"]].append(card["photos"][0]["big"])
            cards[card["vendorCode"]].append(card["brand"])
            cards[card["vendorCode"]].append(card["title"])
            cards[card["vendorCode"]].append(card["sizes"][0]["techSize"])
            cards[card["vendorCode"]].append(color)
            cards[card["vendorCode"]].append(card["vendorCode"])
        except Exception as e:
            logger.error(f" get_all_cards - {e} {card}")
    # logger.debug(f'cards: {cards}')
    return cards


def create_data_for_list(supplyId, warehouse=1):
    if warehouse == 1:
        wh_name = 'Электросталь'
    elif warehouse == 2:
        wh_name = 'Саранск'
    today = datetime.now(moscow_tz)
    url = "https://marketplace-api.wildberries.ru/api/v3/supplies"
    logger.debug(f'Начало сбора данных для создания листа подбора и стикеров для склада {wh_name}')
    r = make_retrying_request(url_api=url, headers=headers, params={"limit": 1000, "next": 0}, method=2)
    json = {
        "limit": 1000,
        "next": 0,
        "dateFrom": round(today.timestamp() - 86400 * 15),
        "dateTo": round(today.timestamp()),
    }
    # logger.debug(f'Данные отправки для получения заказов {wh_name}: {json}') # {'limit': 1000, 'next': 0, 'dateFrom': 1748926853, 'dateTo': 1750222853}

    r = make_retrying_request(
        url_api="https://marketplace-api.wildberries.ru/api/v3/orders",
        headers=headers,
        params=json,
        method=2
    )
    # logger.debug(f'Заказы для склада {wh_name} {r.text}')

    orders = []
    while r.json() != {"orders": [], "next": 0}:
        pagination = r.json()["next"]
        orders += r.json()["orders"]

        json["next"] = pagination

        r = make_retrying_request(
            url_api="https://marketplace-api.wildberries.ru/api/v3/orders",
            headers=headers,
            params=json,
            method=2
        )
        # logger.debug(f'Ответ от wb при v3/orders в цикле: {r.text}') # {"orders":[{"address":null,"scanPrice":1250,"comment":"","deliveryType":"fbs","supplyId":"WB-GI-163103950","orderUid":"17230720_17615360110059166","article":"КнК-150-ПП-1","colorCode":"","rid":"17615360110059166.0.0","createdAt":"2025-06-17T12:25:36Z","offices":["Москва_Восток"],"skus":["4657802556400"],"id":3514980088,"warehouseId":673453,"nmId":180548455,"chrtId":298376881,"price":38100,"convertedPrice":38100,"currencyCode":643,"convertedCurrencyCode":643,"cargoType":1,"isZeroOrder":false,"options":{"isB2B":false}}]

    filtered_orders = []
    articles = {}
    for i in orders:
        if i["supplyId"] == supplyId:

            filtered_orders.append(i["id"])
            articles[i["id"]] = i["article"]

    pdf_data = [
        [
            "№ задания",
            "Фото",
            "Бренд",
            "Наименование",
            "Размер",
            "Цвет",
            "Артикул продавца",
            "Стикер",
        ]
    ]
    data = {"settings": {"cursor": {"limit": 100}, "filter": {"withPhoto": -1}}}
    base64_list_images = []
    all_cards = get_all_cards(data)
    if not all_cards or all_cards is None:
        time.sleep(20)
        all_cards = get_all_cards(data)

    if filtered_orders == []:
        logger.error("НЕТ ДАННЫХ ДЛЯ СОЗДАНИЯ PDF для склада {wh_name}")

        return False

    if len(filtered_orders) > 100:
        while len(filtered_orders) > 100:

            r = make_retrying_request(
                url_api="https://marketplace-api.wildberries.ru/api/v3/orders/stickers",
                headers=headers,
                params={"type": "png", "width": 58, "height": 40},
                json_data={"orders": filtered_orders[:100]},
                method=1
            )
            # logger.debug(f'Ответ от orders/stickers: {r.text}')
            filtered_orders = filtered_orders[100:]

            for i in r.json()["stickers"]:

                base64_list_images.append(i["file"])
                try:
                    pdf_data.append(
                        [i["orderId"]]
                        + all_cards[articles[i["orderId"]]]
                        + [i["partA"] + " " + i["partB"]]
                    )
                except KeyError:
                    logger.error(
                        f"ОШИБКА - ТОВАРА ДЛЯ СКЛАДА {wh_name} С АРТИКУЛОМ {articles[i['orderId']]} НЕ СУЩЕСТВУЕТ НА WILDBERRIES!"
                    )

    # else:
    r = make_retrying_request(
        url_api="https://marketplace-api.wildberries.ru/api/v3/orders/stickers",
        headers=headers,
        params={"type": "png", "width": 58, "height": 40},
        json_data={"orders": filtered_orders},
        method=1
    )
    # logger.debug(f'Ответ от orders/stickers после цикла: {r.text}')
    logger.debug(f'filtered_orders {wh_name}: {filtered_orders}')
    for i in r.json()["stickers"]:

        base64_list_images.append(i["file"])
        logger.debug(f'Данные articles[i["orderId"]]: {articles[i["orderId"]]}') # articles[i["orderId"]]: КнК-150-ПП-1
        pprint(articles[i["orderId"]])
        try:
            pdf_data.append(
                [i["orderId"]]
                + all_cards[articles[i["orderId"]]]
                + [i["partA"] + " " + i["partB"]]
            )
        except KeyError:
            logger.error(
                f"ОШИБКА - ТОВАРА ДЛЯ СКЛАДА {wh_name} С АРТИКУЛОМ {articles[i['orderId']]} НЕ СУЩЕСТВУЕТ НА WILDBERRIES!"
            )
            # file.write(f"ОШИБКА - ТОВАРА С АРТИКУЛОМ {articles[i['orderId']]} НЕ СУЩЕСТВУЕТ НА WILDBERRIES \n")

    pprint(pdf_data)
    stickers = create_pdf_with_images(base64_list_images, "stickers.pdf")
    if stickers:
        send_email_with_attachment(
            smtp_server,
            smtp_port,
            smtp_username,
            smtp_password,
            sender_email,
            receiver_email,
            subject,
            body,
            "stickers.pdf",
            receiver_email_2,
            warehouse=warehouse,
        )

    return pdf_data


def compress_image(url):
    try:
        response = make_retrying_request(url_api=url, method=2)
        img = PILImage.open(io.BytesIO(response.content))
        img = img.convert("RGB")
        with io.BytesIO() as output:
            img.save(output, format="JPEG", quality=75)  # Adjust quality as needed
            return output.getvalue()
    except Exception as e:

        return None


def create_pdf(output_filename, data, warehouse=1):
    if warehouse == 1:
        wh_name = 'Электросталь'
    elif warehouse == 2:
        wh_name = 'Саранск'
    pdf = SimpleDocTemplate(output_filename, pagesize=letter)

    pdfmetrics.registerFont(TTFont("DejaVuSansCondensed", "DejaVuSansCondensed.ttf"))
    pdfmetrics.registerFont(
        TTFont("DejaVuSansCondensed-Bold", "DejaVuSansCondensed-Bold.ttf")
    )

    styles = getSampleStyleSheet()
    normal_style = styles["Normal"]
    bold_style = styles["Normal"].clone("DejaVuSansCondensed-Bold")
    bold_style.fontName = "DejaVuSansCondensed-Bold"

    table_data = []
    k = 0
    for row in data:
        table_row = []
        for j, value in enumerate(row):
            if j == 1 and isinstance(value, str) and value.startswith(("http://", "https://")):
                compressed_image = compress_image(value)
                if compressed_image:
                    try:
                        img = ImageReader(io.BytesIO(compressed_image))
                        img_width, img_height = img.getSize()
                        aspect_ratio = img_height / img_width
                        img_width = inch * 0.6
                        img_height = img_width * aspect_ratio
                        table_row.append(Image(io.BytesIO(compressed_image),
                                          width=img_width,
                                          height=img_height))
                    except Exception as e:
                        logger.error(f"Ошибка создания изображения: {str(e)}")
                        table_row.append("Ошибка изображения")
                else:
                    table_row.append("Не удалось загрузить")
            elif j == len(row) - 1 and k > 0:
                normal_text = value[:-4]
                bold_text = value[-4:]
                p_text = Paragraph(
                    f"{normal_text}<b>{bold_text}</b>", style=normal_style
                )
                table_row.append(p_text)
            else:
                if j in (2, 3, 5):
                    table_row.append(str("\n".join(value.split())))
                elif j == 6 and len(str(value)) > 11:
                    temp_value = str(value)
                    temp_value2 = [temp_value[:11], temp_value[11:]]
                    table_row.append(str("\n".join(temp_value2)))
                else:
                    table_row.append(str(value))
        k += 1
        table_data.append(table_row)

    table = Table(table_data, colWidths=[50, 75, 60, 100, 50, 80, 75, 75])
    style = TableStyle(
        [
            ("FONT", (0, 0), (-1, -1), "DejaVuSansCondensed", 8),
            ("FONT", (-1, 0), (-1, -1), "DejaVuSansCondensed-Bold", 8),
            ("GRID", (0, 0), (-1, -1), 1, colors.black),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("TEXT_WRAP", (0, 0), (-1, -1), True),
        ]
    )
    table.setStyle(style)

    pdf.build([table])
    logger.debug(f'PDF для склада {wh_name} создан! Отправление на e-mail...')
    send_email_with_attachment(
        smtp_server,
        smtp_port,
        smtp_username,
        smtp_password,
        sender_email,
        receiver_email,
        subject,
        body,
        output_filename,
        receiver_email_2,
        warehouse=warehouse,
    )


def create_order(supplyId=None, warehouse=1):
    if warehouse == 1:
        wh_name = 'Электросталь'
    elif warehouse == 2:
        wh_name = 'Саранск'
    today = datetime.now(moscow_tz)
    if supplyId is None:
        logger.error("order: supplyId is None")
    else:
        logger.debug(f'Начато создание заказа для склада {wh_name}')
        data = {
            "organization": {
                "meta": {
                    "href": "https://api.moysklad.ru/api/remap/1.2/entity/organization/e381fed3-3913-11ee-0a80-05e8001ae96b",
                    "type": "organization",
                    "mediaType": "application/json",
                }
            },
            "agent": {
                "meta": {
                    "href": "https://api.moysklad.ru/api/remap/1.2/entity/counterparty/6338f00e-77c9-11ee-0a80-0cfa0009f70e",
                    "type": "counterparty",
                    "mediaType": "application/json",
                }
            },
        }

        date = f"{today.day:02}.{today.month:02}.1"
        date_2 = f"{today.day:02}.{today.month:02}.2"
        logger.debug(f'date: {date}')
        logger.debug(f'date_2: {date_2}')
        # url = "https://marketplace-api.wildberries.ru/api/v3/supplies"
        # r = requests.get(url, headers=headers, params={'limit': 1000, 'next': 0})
        # supplyId = 'else'
        #
        # for i in r.json()['supplies']:
        #     if i['name'] == date and today.hour == 9 and today.minute == 0:
        #         supplyId = i['id']
        #         data['moment'] = f"{today.year}-{today.month:02}-{today.day:02} 09:00:00"
        #     elif i['name'] == date_2 and today.hour == 15 and today.minute == 0:
        #         supplyId = i['id']
        #         data['moment'] = f"{today.year}-{today.month:02}-{today.day:02} 15:00:00"
        # if supplyId == 'else':
        #     return
        json = {
            "limit": 1000,
            "next": 0,
            "dateFrom": round(today.timestamp() - 86400 * 15),
            "dateTo": round(today.timestamp()),
        }
        logger.debug(f'json для отправления на orders: {json}')
        data["positions"] = []
        r = make_retrying_request(
            url_api="https://marketplace-api.wildberries.ru/api/v3/orders",
            headers=headers,
            params=json,
            method=2
        )
        # logger.debug(f'Список заказов для склада {wh_name}: {r.text}')
        p = 0
        orders = []
        while r.json() != {"orders": [], "next": 0}:
            pagination = r.json()["next"]
            orders += r.json()["orders"]

            json["next"] = pagination

            r = make_retrying_request(
                url_api="https://marketplace-api.wildberries.ru/api/v3/orders",
                headers=headers,
                params=json,
                method=2
            )
            # logger.debug(f'Ответ от orders в цикле: {r.text}')

        customerorder = []
        for i in orders:
            if i["supplyId"] == supplyId:
                customerorder.append(
                    {"article": i["article"], "price": i["convertedPrice"]}
                )
        if customerorder == []:
            logger.error("order: customerorder == []")
            return False

        positions = []
        articles_notfound = ""
        connection = psycopg2.connect(
            dbname="filkinadb",
            user="filkinuser",
            password="filkinpassword",
            host="77.232.128.47",
        )
        cursor = connection.cursor()
        for i in customerorder:

            cursor.execute(f"""SELECT link FROM products WHERE article ='{i["article"]}'""")
            p = cursor.fetchall()
            logger.debug(f'Записи из бд P: {p}')

            cursor.execute(f"""SELECT link FROM bundles WHERE article ='{i["article"]}'""")
            b = cursor.fetchall()
            logger.debug(f'Записи из бд B: {b}')
            article = i["article"]

            try:
                (p + b)[0][0]
            except:
                articles_notfound += f"{article}\n"
                continue
            cursor.execute(f"""SELECT value FROM sale_price WHERE link='{(p + b)[0][0]}'""")
            value = cursor.fetchall()
            if p:
                positions.append(
                    {
                        "quantity": 1,
                        "price": value[0][0],
                        "assortment": {
                            "meta": {
                                "href": (p + b)[0][0],
                                "type": "product",
                                "mediaType": "application/json",
                            }
                        },
                    }
                )
            elif b:
                positions.append(
                    {
                        "quantity": 1,
                        "price": value[0][0],
                        "assortment": {
                            "meta": {
                                "href": (p + b)[0][0],
                                "type": "bundle",
                                "mediaType": "application/json",
                            }
                        },
                    }
                )
        if articles_notfound != "":
            send_email_with_attachment(
                smtp_server,
                smtp_port,
                smtp_username,
                smtp_password,
                sender_email,
                receiver_email,
                f"WILDBERRIES {supplyId}",
                f"Товары с данными артикулами на wb не были добавлены в заказ, так как их не существует на МС:\n{articles_notfound}",
                None,
                receiver_email_2,
                warehouse=1,
            )

        if positions == []:
            logger.error("order: positions == []")
            return False

        data["positions"] = positions
        data["store"] = {
            "meta": {
                "href": (
                    "https://api.moysklad.ru/api/remap/1.2/entity/store/e3843376-3913-11ee-0a80-05e8001ae96d"
                    if warehouse == 1
                    else "https://api.moysklad.ru/api/remap/1.2/entity/store/5ddb5c92-e542-11ef-0a80-0338000b7aff"
                ),
                "type": "store",
                "mediaType": "application/json",
            }
        }

        # logger.debug(f'Данные для отправления на мойсклад/customerorder для склада {wh_name}: {data}')
        response = make_retrying_request(
            url_api="https://api.moysklad.ru/api/remap/1.2/entity/customerorder",
            headers=headers_ms,
            json_data=data,
            method=1
        )

        # logger.debug(f'Ответ от Мойсклад/customerorder для склада {wh_name}: {response.text}')
        # ---------------------------------------------------------------------------
        move_positions = {}
        for position in positions:
            if position["assortment"]["meta"]["href"] not in move_positions:
                move_positions[position["assortment"]["meta"]["href"]] = {
                    "quantity": position["quantity"],
                    "price": position["price"],
                    "assortment": {
                        "meta": {
                            "href": position["assortment"]["meta"]["href"],
                            "mediaType": position["assortment"]["meta"]["mediaType"],
                            "type": position["assortment"]["meta"]["type"],
                        }
                    },
                }
            else:
                move_positions[position["assortment"]["meta"]["href"]][
                    "quantity"
                ] += position["quantity"]
        positions = [move_positions[position] for position in move_positions]
        move_positions = []
        for position in positions:
            if position["assortment"]["meta"]["type"] == "bundle":
                components = make_retrying_request(
                    f"{position['assortment']['meta']['href']}/components",
                    headers=headers_ms, method=2
                )
                if components.status_code != 200:
                    logger.error(
                        f"Ошибка при обработке товаров для перемещения: {components.status_code} {components.text}"
                    )
                    continue
                for row in components.json()["rows"]:
                    move_positions.append(
                        {"quantity": row["quantity"], "assortment": row["assortment"]}
                    )
            else:
                move_positions.append(position)
        move = make_retrying_request(
            url_api="https://api.moysklad.ru/api/remap/1.2/entity/move",
            headers=headers_ms,
            json_data={
                "organization": {
                    "meta": {
                        "href": "https://api.moysklad.ru/api/remap/1.2/entity/organization/e381fed3-3913-11ee-0a80-05e8001ae96b",
                        "metadataHref": "https://api.moysklad.ru/api/remap/1.2/entity/organization/metadata",
                        "type": "organization",
                        "mediaType": "application/json",
                    }
                },
                "targetStore": {
                    "meta": {
                        "href": (
                            "https://api.moysklad.ru/api/remap/1.2/entity/store/2f568a94-d653-11ef-0a80-0c97001f2141"
                            if warehouse == 1
                            else "https://api.moysklad.ru/api/remap/1.2/entity/store/dc5ba391-f7ff-11ef-0a80-0856001724c6"
                        ),
                        "metadataHref": "https://api.moysklad.ru/api/remap/1.2/entity/store/metadata",
                        "type": "store",
                        "mediaType": "application/json",
                    }
                },
                "sourceStore": {
                    "meta": {
                        "href": (
                            "https://api.moysklad.ru/api/remap/1.2/entity/store/e3843376-3913-11ee-0a80-05e8001ae96d"
                            if warehouse == 1
                            else "https://api.moysklad.ru/api/remap/1.2/entity/store/5ddb5c92-e542-11ef-0a80-0338000b7aff"
                        ),
                        "metadataHref": "https://api.moysklad.ru/api/remap/1.2/entity/store/metadata",
                        "type": "store",
                        "mediaType": "application/json",
                    }
                },
                "positions": move_positions,
            },
            method=1
        )
        logger.debug(f"move: {move.status_code}")
        if move.status_code in range(400, 600):
            logger.debug(f"move: {move.text}")
        else:
            logger.debug(f"Перемещение для {warehouse} склада успешно выполнено!")

        customerorder_response_json = response.json()
        cursor.close()
        connection.close()
        # demand_positions = []

        # report_mail = "Эти товары отсутствуют на Основном складе:\n"
        # iter = 1
        # for item in positions:
        #
        #     cursor.execute(
        #         f"""SELECT name FROM assortment WHERE link = '{item["assortment"]["meta"]["href"]}' and quantity = 0""")
        #     curr = cursor.fetchall()
        #     if not curr:
        #
        #         demand_positions.append(item)
        #     else:
        #         report_mail += f"{iter}){curr[0][0]}\n"
        #         iter += 1

        # data['store'] = {
        #     "meta": {
        #         "href": "https://api.moysklad.ru/api/remap/1.2/entity/store/e3843376-3913-11ee-0a80-05e8001ae96d",
        #         "type": "store",
        #         "mediaType": "application/json"
        #     }
        # }
        # data['positions'] = demand_positions

        # cursor.close()
        # connection.close()
        # response = requests.post("https://api.moysklad.ru/api/remap/1.2/entity/demand", headers=headers_ms, json=data)
        #
        # if response.status_code != 200:
        #     logger.error(f"{response.json()}")
        #     return
        # json_demand = {
        #     "customerOrder": {
        #         "meta": {
        #             "href": customerorder_response_json['meta']['href'],
        #             "type": "customerorder"
        #         }
        #     }
        # }
        # response1 = requests.put(response.json()['meta']['href'], headers=headers_ms, json=json_demand)

        # if len(positions) != len(demand_positions):
        #     send_email_with_attachment(smtp_server, smtp_port, smtp_username, smtp_password,
        #                                sender_email, receiver_email, f"WILDBERRIES ОТГРУЗКА {supplyId}", report_mail, None,
        #                                receiver_email_2)
        #     return
        # response_state = requests.put(
        #     customerorder_response_json['meta']['href'],
        #     headers=headers_ms,
        #     json={
        #         "state": {
        #             "meta": {
        #                 "href": "https://api.moysklad.ru/api/remap/1.2/entity/customerorder/metadata/states/e3be57d0-3913-11ee-0a80-05e8001ae99a",
        #                 "type": "state"
        #             }
        #         }
        #     }
        # )


def create_pdf_with_images(base64_qr_codes, output_file):
    # Создаем PDF файл
    pdf_canvas = canvas.Canvas(output_file, pagesize=letter)
    # Размеры страницы
    page_width, page_height = letter

    for base64_qr_code in base64_qr_codes:
        # print(f"{len(base64_qr_codes)=}")
        # Декодируем base64 QR-код
        qr_code_data = base64.b64decode(base64_qr_code)

        # Создаем объект ImageReader
        qr_code_reader = ImageReader(io.BytesIO(qr_code_data))

        # Поворачиваем канвас на -90 градусов (или 270 градусов) и перемещаем его для корректного расположения QR-кода
        # Для того чтобы QR-код был правильно ориентирован, необходимо использовать другой угол поворота
        pdf_canvas.saveState()
        pdf_canvas.translate(0, page_height)
        pdf_canvas.rotate(-90)  # Изменим угол поворота здесь

        # Размеры QR-кода адаптируем под размер страницы, учитывая поворот
        qr_width, qr_height = page_height, page_width

        # Рисуем QR-код на PDF, заполняя всю страницу
        pdf_canvas.drawImage(qr_code_reader, 0, 0, width=qr_width, height=qr_height)

        # Возвращаем канвас в исходное положение для следующего QR-кода
        pdf_canvas.restoreState()

        # Добавляем новую страницу перед рисованием следующего QR-кода
        pdf_canvas.showPage()

    try:
        pdf_canvas.save()
        return True
    except:
        return False


def create_supply(supplyNumber, warehouse=1):
    """
    Функция для создания новой поставки.
    """
    now = datetime.now(moscow_tz)

    if warehouse == 1:
        warehouseId = 673453
        wh_name = 'Электросталь'
    elif warehouse == 2:
        warehouseId = 1310836
        wh_name = 'Саранск'
    req_data = {"name": f"{now.day:02}.{now.month:02}.{2 - supplyNumber}"}
    logger.debug(f'Создание новой поставки для склада {wh_name}')
    r = make_retrying_request(
        url_api="https://marketplace-api.wildberries.ru/api/v3/supplies",
        headers=headers,
        json_data=req_data,
        method=1
    )
    logger.debug(f'Данные при создании поставки: {req_data}') # {'name': '18.06.1'}
    logger.debug(f'Ответ от WB API: {r.text}') # Ответ от supplies: {"id":"WB-GI-163197841"}

    supplyId = r.json()["id"]

    logger.info(f"ПОСТАВКА ДЛЯ СКЛАДА {wh_name} СОЗДАНА - {supplyId}") # ПОСТАВКА СОЗДАНА - WB-GI-163197841
    rightnow = datetime.now(moscow_tz)
    if supplyNumber == 0:
        datetime_1 = moscow_tz.localize(datetime(rightnow.year, rightnow.month, rightnow.day, rightnow.hour, rightnow.minute))
        datetime_2 = datetime_1 - timedelta(hours=7)
    elif supplyNumber == 1:
        datetime_1 = moscow_tz.localize(datetime(rightnow.year, rightnow.month, rightnow.day, rightnow.hour, rightnow.minute))
        datetime_2 = datetime_1 - timedelta(days=1) + timedelta(hours=7)

    logger.debug(f'datetime_1 {wh_name}: {datetime_1}')
    logger.debug(f'datetime_2 {wh_name}: {datetime_2}')
    r = make_retrying_request(
        url_api="https://marketplace-api.wildberries.ru/api/v3/orders/new", headers=headers, method=2
    )
    # logger.debug(f'Ответ при создании заказа для склада {wh_name}: {r.text}') # {"orders":[{"address":null,"userId":null,"salePrice":47500,"requiredMeta":[],"deliveryType":"fbs","comment":"","scanPrice":null,"orderUid":"ic71edf06a22ab8cb2443ac82398098c8","article":"ПС-110-4","colorCode":"","rid":"dk.ic71edf06a22ab8cb2443ac82398098c8.0.0","createdAt":"2025-06-17T13:28:41Z","offices":["Москва_Восток"],"skus":["4657802556509"],"id":3515243297,"warehouseId":673453,"nmId":180114883,"chrtId":297763467,"price":40300,"convertedPrice":40300,"currencyCode":643,"convertedCurrencyCode":643,"cargoType":1,"isZeroOrder":false,"options":{"isB2B":false}}]}
    new_orders = r.json()["orders"]
    logger.debug(f'Общее количество новых заказов: {len(new_orders)}')
    if not new_orders:
        logger.error('Новых заказов нет!')
        return False
    # logger.debug(f'Новые заказы: {new_orders}') # [{'address': None, 'userId': None, 'salePrice': 47500, 'requiredMeta': [], 'deliveryType': 'fbs', 'comment': '', 'scanPrice': None, 'orderUid': 'ic71edf06a22ab8cb2443ac82398098c8', 'article': 'ПС-110-4', 'colorCode': '', 'rid': 'dk.ic71edf06a22ab8cb2443ac82398098c8.0.0', 'createdAt': '2025-06-17T13:28:41Z', 'offices': ['Москва_Восток'], 'skus': ['4657802556509'], 'id': 3515243297, 'warehouseId': 673453, 'nmId': 180114883, 'chrtId': 297763467, 'price': 40300, 'convertedPrice': 40300, 'currencyCode': 643, 'convertedCurrencyCode': 643, 'cargoType': 1, 'isZeroOrder': False, 'options': {'isB2B': False}}]
    warehouse_orders = []
    for order in new_orders:
        if order["warehouseId"] == warehouseId:
            warehouse_orders.append(order)
    new_orders = warehouse_orders
    logger.debug(f'Отфильтрованные заказы для склада {wh_name}: {new_orders}')
    if not new_orders:
        logger.debug(f'Нет заказов для склада {wh_name}')
        return False
    flag_deliver = True
    for order in new_orders:
        date_string = order["createdAt"]
        logger.debug(f'date_string: {date_string}') # date_string: 2025-06-18T02:09:12Z
        orderId = order["id"]

        naive_datetime = datetime.strptime(date_string, "%Y-%m-%dT%H:%M:%SZ")
        utc_datetime = pytz.utc.localize(naive_datetime)
        datetime_object = utc_datetime.astimezone(moscow_tz)

        if datetime_2 <= datetime_object:
            logger.debug(f"СБОРОЧНОЕ ЗАДАНИЕ ДЛЯ СКЛАДА {wh_name} БЫЛО НАЙДЕНО!")

            r = make_retrying_request(
                url_api=f"https://marketplace-api.wildberries.ru/api/v3/supplies/{supplyId}/orders/{orderId}",
                headers=headers, method=4
            )
            # logger.debug(f'Ответ при изменении статуса заказа: {r.text}')
            if r:
                logger.info(f'Задание {orderId} закреплено за поставкой {supplyId}!')
            else:
                logger.error(
                    f"ОШИБКА ЗАДАНИЕ {orderId} НЕ БЫЛО ДОБАВЛЕНО В ПОСТАВКУ https://marketplace-api.wildberries.ru/api/v3/supplies/{supplyId}/orders/{orderId} {str(order)} {r.text} {r.status_code}"
                )

                flag_deliver = False

    if not flag_deliver:
        logger.error(f"ОШИБКА ЗАДАНИЕ ДЛЯ СКЛАДА {wh_name} НЕ БЫЛО ДОБАВЛЕНО В ПОСТАВКУ ИЛИ ЗАДАНИЙ НАЙДЕНО.")

    time.sleep(20)
    r = make_retrying_request(
        url_api=f"https://marketplace-api.wildberries.ru/api/v3/supplies/{supplyId}/deliver",
        headers=headers, method=4
    )
    # logger.debug(f'Ответ при переводе в доставку для склада {wh_name}: {r.text}')
    if not r:
        logger.error(
            f"ОШИБКА ПОСТАВКА ДЛЯ СКЛАДА {wh_name} НЕ БЫЛА ПЕРЕДАНА В ДОСТАВКУ https://marketplace-api.wildberries.ru/api/v3/supplies/{supplyId}/deliver {r.status_code} {r.text} ПОПЫТКА ЕЩЁ РАЗ ЧЕРЕЗ 10 СЕКУНД."
        )

        time.sleep(10)
        r = make_retrying_request(
            url_api=f"https://marketplace-api.wildberries.ru/api/v3/supplies/{supplyId}/deliver",
            headers=headers, method=4
        )
        if not r:
            return False
    logger.info(
        f"ошибок нет, поставка для склада {wh_name} {supplyId} {now.day:02}.{now.month:02}.{2 - supplyNumber}.{warehouse} была успешно передана в доставку, все сборочные задания успешно добавлены в поставку.)"
    ) # INFO ошибок нет, поставка WB-GI-162742224 16.06.1.1 была успешно передана в доставку, все сборочные задания успешно добавлены в поставку.)
    logger.info(f'create_supply для склада {wh_name} отработала, вернула id поставки: {supplyId}')
    return supplyId


def supply_barcode(supplyId, warehouse=1):
    if warehouse == 1:
        wh_name = 'Электросталь'
    elif warehouse == 2:
        wh_name = 'Саранск'
    r = make_retrying_request(
        url_api=f"https://marketplace-api.wildberries.ru/api/v3/supplies/{supplyId}/barcode",
        headers=headers,
        params={"type": "png"}, method=2
    )
    # logger.debug(f'Ответ при создании штрихкода: {r.text}')
    if not r:
        logger.error(
            f"ОШИБКА ПРИ ПОЛУЧЕНИИ PNG QR КОДА ПОСТАВКИ ПОСЛЕ 1 ПОВТОРНОЙ ПОПЫТКИ - {r.status_code} {r.text}"
        )
        return False
    logger.debug(f'Штрихкод для склада {wh_name} создан!')

    data = base64.b64decode(r.json()["file"])
    with open("barcode.png", "wb") as file:
        file.write(data)

    send_email_with_attachment(
        smtp_server,
        smtp_port,
        smtp_username,
        smtp_password,
        sender_email,
        receiver_email,
        subject,
        body,
        "barcode.png",
        receiver_email_2,
        warehouse=warehouse,
    )
    logger.debug(f'Штрихкод для склада {wh_name} отправлен на e-mail!')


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


def job():
    global supplyId_1_1, supplyId_1_2
    start = datetime.now()  # .replace(hour=15,minute=0)# - timedelta(days=1)
    if start.hour == 15 and start.minute == 0:
        logger.debug('Время 15:00. Запуск скрипта.')
        try:
            supplyId = create_supply(supplyNumber=0, warehouse=1)
            if supplyId:
                time.sleep(10)
                osn_uuid = create_order(supplyId=supplyId, warehouse=1)
                supply_barcode(supplyId=supplyId, warehouse=1)
                # process_order_move(osn_uuid, ms_osn, wb_vosk)
                try:
                    data = create_data_for_list(supplyId, warehouse=1)
                    if data:
                        create_pdf("list.pdf", data, warehouse=1)
                        logger.info("ВСЁ БЫЛО ОТПРАВЛЕНО ЭЛЕКТРОСТАЛЬ 15:00, ОШИБОК НЕТ.")
                    else:
                        logger.debug('create_data_for_list для Электростали ')
                        pass
                except Exception as e:
                    logger.error(f"Ошибка после Баркода ЭЛЕКТРОСТАЛЬ: {e}")
            else:
                logger.debug('create_supply для склада Электросталь вернул False')
                pass
            # ------------------------------------------------------------------
            supplyId = create_supply(supplyNumber=0, warehouse=2)
            if supplyId:
                time.sleep(10)
                sar_uuid = create_order(supplyId=supplyId, warehouse=2)
                supply_barcode(supplyId=supplyId, warehouse=2)
                # process_order_move(sar_uuid, ms_saransk, wb_saransk)
                try:
                    data = create_data_for_list(supplyId, warehouse=2)
                    if data:
                        create_pdf("list.pdf", data, warehouse=2)
                        logger.info("ВСЁ БЫЛО ОТПРАВЛЕНО САРАНСК 15:00, ОШИБОК НЕТ.")
                except Exception as e:
                    logger.error(f"Ошибка после Баркода САРАНСК: {e}")
            else:
                logger.debug('create_supply для склада Саранск вернул False')
                pass
        except Exception as e:
            log_error_with_context(f"ОШИБКА - {e}")

    elif start.hour == 8 and start.minute == 0:
        try:
            supplyId = create_supply(supplyNumber=1, warehouse=1)
            if supplyId:
                supplyId_1_1 = supplyId
                logger.debug(f"supplyId_1_1={supplyId}")
                time.sleep(10)
                # create_order(supplyId=supplyId, warehouse=1)
                supply_barcode(supplyId=supplyId, warehouse=1)
                try:
                    data = create_data_for_list(supplyId, warehouse=1)
                    if data:
                        create_pdf("list.pdf", data, warehouse=1)
                        logger.info("ВСЁ БЫЛО ОТПРАВЛЕНО ЭЛЕКТРОСТАЛЬ 08:00, ОШИБОК НЕТ.")
                except Exception as e:
                    logger.error(f"Ошибка после Баркода ЭЛЕКТРОСТАЛЬ: {e}")
            # ------------------------------------------------------------------
            supplyId = create_supply(supplyNumber=1, warehouse=2)
            if supplyId:
                supplyId_1_2 = supplyId
                logger.debug(f"supplyId_1_2={supplyId}")
                time.sleep(10)
                # create_order(supplyId=supplyId, warehouse=2)
                supply_barcode(supplyId=supplyId, warehouse=2)
                try:
                    data = create_data_for_list(supplyId, warehouse=2)
                    if data:
                        create_pdf("list.pdf", data, warehouse=2)
                        logger.info("ВСЁ БЫЛО ОТПРАВЛЕНО САРАНСК 08:00, ОШИБОК НЕТ.")
                except Exception as e:
                    logger.error(f"Ошибка после Баркода САРАНСК: {e}")
        except Exception as e:
            log_error_with_context(f"ОШИБКА - {e}")

    elif start.hour == 9 and start.minute == 0:
        if not supplyId_1_1 and supplyId_1_2:
            time.sleep(60)
        try:
            logger.debug(f"{supplyId_1_1=}")
            logger.debug(f"{supplyId_1_2=}")
            if supplyId_1_1:
                osn_uuid = create_order(supplyId=supplyId_1_1, warehouse=1)
                # process_order_move(osn_uuid, ms_osn, wb_vosk)
                supplyId_1_1 = None
            elif supplyId_1_2:
                sar_uuid = create_order(supplyId=supplyId_1_2, warehouse=2)
                # process_order_move(sar_uuid, ms_saransk, wb_saransk)
                supplyId_1_2 = None
            else:
                logger.info('В 8:00 поставки не были сформированы!')
        except Exception as e:
            log_error_with_context(f"ОШИБКА - {e}")

schedule.every().seconds.do(job)

while True:
    schedule.run_pending()
    time.sleep(30)

# now = datetime.now().replace(hour=15, minute=0)
# create_order(supplyId="WB-GI-142640210", warehouse=1)
# create_order(supplyId="WB-GI-142640699", warehouse=2)


