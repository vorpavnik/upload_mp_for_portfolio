import os
import time
import psycopg2
from psycopg2 import sql
import pandas as pd
import requests
from pprint import pprint
import json
import io
from typing import List, Dict
from loguru import logger
from dotenv import load_dotenv

load_dotenv()

headers = {"Authorization": os.getenv("MOY_SKLAD")}
db_params = {
    "host": os.getenv("DB_HOST"),
    "database": os.getenv("DB_NAME"),
    "user": os.getenv("DB_USER"),
    "password": os.getenv("DB_PASSWORD"),
}


# connection = psycopg2.connect(**db_params)
# cursor = connection.cursor()
# cursor.execute("""CREATE TABLE IF NOT EXISTS coefficient (
#     agent TEXT,
#     coefficient FLOAT
# );""")
# connection.commit()
# exit()
logger.add("debug_parsing.log", format="{time} {level} {message}", level="DEBUG")

certificates = [
    "Сертификат А-4 президента всемирного банка",
    "Сертификат А-4 на эликсир молодости и бессмертия",
    "Сертификат А-4 на царский титул",
    "Сертификат А-4 на удачу во всём",
    "Сертификат А-4 на тропический остров",
    "Сертификат А-4 на страну в подарок",
    "Сертификат А-4 на списание всех долгов",
    "Сертификат А-4 на сокровища затонувших кораблей",
    "Сертификат А-4 на силушку богатырскую",
    "Сертификат А-4 на право заниматься сексом с любым понравившимся мужчиной",
    "Сертификат А-4 на право заниматься сексом с любой понравившейся женщиной",
    "Сертификат А-4 на отстрел двух сотрудников",
    "Сертификат А-4 на освобождение от налогов",
    "Сертификат А-4 на один метр государственной границы",
    "Сертификат А-4 на один день президенства",
    "Сертификат А-4 на нефтяную вышку",
    "Сертификат А-4 на жизнь как в раю",
    "Сертификат А-4 на дом в Монте-Карло",
    "Сертификат А-4 на генеральские погоны",
    "Сертификат А-4 на гарем из девяноста девяти мужчин",
    "Сертификат А-4 на гарем из девяноста девяти женщин",
    "Сертификат А-4 на бриллиант",
    "Сертификат А-4 на бензозаправку",
    "Сертификат А-4 на 1000000 минут свободного",
]

oaths = [
    "Присяга сотрудницы",
    "Присяга сотрудника",
    "Присяга собрата по застолью",
    "Присяга рыбака",
    "Присяга начальника",
    "Присяга мужа",
    "Присяга лучшей подруги",
    "Присяга лучшего друга",
    "Присяга идеальной женщины",
    "Присяга идеального мужчины",
    "Присяга жены",
    "Присяга водителя",
]


def get_products(shop_url: str) -> List[Dict] | None:
    try:
        page: int = 1
        if "seller" in shop_url:
            supplier_id = shop_url.split("/")[-1]
            time.sleep(2)
            response_products: requests.Response = requests.get(
                f"https://catalog.wb.ru/sellers/v2/catalog?ab_testing=false&appType=1&curr=rub"
                f"&dest=-1185367&limit=300&sort=popular&spp=30&supplier={supplier_id}&uclusters=0&page={page}"
            )
            if response_products.status_code != 200:
                logger.error(
                    f"Не удалось спарсить товары для магазина {supplier_id=}. "
                    f"status_code={response_products.status_code} text: {response_products.text}"
                )
                return None

            products: List[Dict] | None = []
            while (
                response_products.status_code == 200
                and response_products.json()["data"]["products"] != []
            ):
                products += response_products.json()["data"]["products"]
                page += 1
                response_products = requests.get(
                    f"https://catalog.wb.ru/sellers/v2/catalog?ab_testing=false&appType=1&curr=rub"
                    f"&dest=-1185367&limit=300&sort=popular&spp=30&supplier={supplier_id}&uclusters=0&page={page}"
                )
                time.sleep(2)
            logger.debug(
                f"Статут response после while parsing: {response_products.status_code}, {response_products.text}"
            )
        elif "brands" in shop_url:
            brand_name = shop_url.split("/")[-1]
            r = requests.get(
                f"https://static-basket-01.wbbasket.ru/vol0/data/brands/{brand_name}.json"
            )
            brand_id = r.json()["id"]
            time.sleep(2)
            response_products: requests.Response = requests.get(
                f"https://catalog.wb.ru/brands/v2/catalog?ab_testing=false&appType=1&curr=rub&dest=-1185367&limit=300&"
                f"sort=popular&spp=30&brand={brand_id}&uclusters=0&page={page}"
            )
            if response_products.status_code != 200:
                logger.error(
                    f"Не удалось спарсить товары для магазина {brand_id=}. "
                    f"status_code={response_products.status_code} text: {response_products.text}"
                )
                return None

            products: List[Dict] | None = []
            while (
                response_products.status_code == 200
                and response_products.json()["data"]["products"] != []
            ):
                products += response_products.json()["data"]["products"]
                page += 1
                response_products = requests.get(
                    f"https://catalog.wb.ru/brands/v2/catalog?ab_testing=false&appType=1&curr=rub&dest=-1185367&limit=300&"
                    f"sort=popular&spp=30&brand={brand_id}&uclusters=0&page={page}"
                )
                time.sleep(2)
            logger.debug(
                f"Статут response после while parsing: {response_products.status_code}"
                f", {response_products.text}"
            )
        else:
            products = None
        return products

    except Exception as e:
        logger.error(f"Ошибка при парсинге товаров с ВБ магазина {shop_url}: {e}")


def parsing_dropshipping(chat_id: int | str, agent_url: str, excel_data: List[Dict]):
    try:
        logger.debug("parsing_dropshipping запустилась")
        connection = psycopg2.connect(**db_params)
        cursor = connection.cursor()
        cursor.execute(f"SELECT name FROM agents WHERE link=%s", (agent_url,))
        agent_name = cursor.fetchall()[0][0]

        cursor.execute(
            f"SELECT id FROM dropshipping_shops WHERE agent=%s", (agent_name,)
        )

        shop_url_fetchall = cursor.fetchall()
        if not shop_url_fetchall:
            logger.debug(
                f"Контрагент и его магазин ВБ не найден в таблице для парсинга. {chat_id=} '{agent_name}'"
            )
            return
        shop_url: str = shop_url_fetchall[0][0]
        parsing_before: Dict = {}
        for i in excel_data:
            parsing_before[i["Наименование"]] = {
                "Артикул продавца": i["Артикул продавца"]
            }
        cursor.execute("SELECT articles FROM dropshipping WHERE chatid=%s", (chat_id,))
        articles = cursor.fetchall()[0][0]
        if articles is not None and articles != []:
            articles = json.loads(articles.replace("'", '"'))
        else:
            articles = None
        # print(get_products(shop_url))
        parsing_result = {}
        for i in get_products(shop_url):
            if i["name"] in parsing_before:
                # parsing[i['name']]
                parsing_result[i["name"]] = {}
                parsing_result[i["name"]]["Артикул продавца"] = parsing_before[
                    i["name"]
                ]["Артикул продавца"]
                parsing_result[i["name"]]["Артикул WB"] = i["id"]
                parsing_result[i["name"]]["Цена WB"] = i["sizes"][0]["price"]["product"]
                parsing_result[i["name"]]["Контрагент"] = agent_name
                if (
                    articles is not None
                    and parsing_result[i["name"]]["Артикул продавца"] in articles
                ):
                    if (
                        "product"
                        in articles[parsing_result[i["name"]]["Артикул продавца"]]
                    ):
                        cursor.execute(
                            "SELECT article FROM products WHERE link=%s",
                            (articles[parsing_result[i["name"]]["Артикул продавца"]],),
                        )
                    elif (
                        "bundle"
                        in articles[parsing_result[i["name"]]["Артикул продавца"]]
                    ):
                        cursor.execute(
                            "SELECT article FROM bundles WHERE link=%s",
                            (articles[parsing_result[i["name"]]["Артикул продавца"]],),
                        )
                    article_fg = cursor.fetchall()
                    if article_fg:
                        parsing_result[i["name"]]["Артикул ФГ"] = article_fg[0][0]
                else:
                    parsing_result[i["name"]]["Артикул ФГ"] = parsing_result[i["name"]][
                        "Артикул продавца"
                    ]
        # print(parsing_result)
        for i in parsing_result:
            # print(parsing_result[i], i)
            cursor.execute(
                "DELETE FROM parsing_dropshipping WHERE article_seller=%s and agent=%s",
                (parsing_result[i]["Артикул продавца"], agent_name),
            )
            cursor.execute(
                "INSERT INTO parsing_dropshipping "
                "(title, article_fg, article_seller, article_wb, agent, price) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                (
                    i,
                    parsing_result[i]["Артикул ФГ"],
                    parsing_result[i]["Артикул продавца"],
                    parsing_result[i]["Артикул WB"],
                    agent_name,
                    parsing_result[i]["Цена WB"],
                ),
            )

        connection.commit()
        cursor.close()
        connection.close()
        logger.debug("parsing_dropshipping завершилась без ошибок")
    except Exception as e:
        logger.error(f"Ошибка при парсинге: {e}")


def discount(tags):
    discounts_folders = {}
    discounts = {}
    url = "https://api.moysklad.ru/api/remap/1.2/entity/discount"
    r = requests.get(url, headers=headers)
    if r.status_code != 200:
        return False
    for i in r.json()["rows"]:
        if (
            i["meta"]["type"] == "specialpricediscount"
            and any(tag in i["agentTags"] for tag in tags)
            and i["active"] == True
        ):
            # discounts_folders[i['name']] = []
            for folder in i["productFolders"]:
                r = requests.get(f"{folder['meta']['href']}", headers=headers)

                discounts[r.json()["name"]] = i["discount"]
            # for folder in i['productFolders']:
            #     discounts_folders[folder['meta']['href']] = i['name']
    # return discounts_folders, discounts
    return discounts


def create_orders(excel_data: List[Dict], chatid: int | str, agent_name: str):
    connection = psycopg2.connect(**db_params)
    cursor = connection.cursor()
    # cursor.execute(f"SELECT agent FROM dropshipping WHERE chatid='{chatid}'")
    cursor.execute(f"SELECT agent FROM dropshipping WHERE chatid=%s", (chatid,))
    agent_href = cursor.fetchall()[0][0]

    # request_discount = requests.get(agent_href, headers=headers)
    # special_price_discount = 0
    # if 'discounts' in request_discount.json():
    #     for disc in request_discount.json()['discounts']:
    #         print(f"{disc=}")
    #         if "personalDiscount" in disc:
    #             special_price_discount = disc["personalDiscount"]
    # print(request_discount.json()['tags'])
    # discounts = discount(request_discount.json()['tags'])
    # pprint(f"{special_price_discount=}")
    # "href": "https://api.moysklad.ru/api/remap/1.2/entity/organization/e381fed3-3913-11ee-0a80-05e8001ae96b", Ширяев Филипп
    ms_data = {
        "organization": {
            "meta": {
                "href": "https://api.moysklad.ru/api/remap/1.2/entity/organization/dd4d4116-ccc4-11ef-0a80-03a00050b2c9",
                # ИП Бабкова Дарья Сергеевна
                "type": "organization",
                "mediaType": "application/json",
            }
        },
        "agent": {
            "meta": {
                "href": agent_href,
                # "https://api.moysklad.ru/api/remap/1.2/entity/counterparty/6b7902ef-7a1e-11ee-0a80-0b8b00078aa0",  #тестовый контрагент
                "type": "counterparty",
                "mediaType": "application/json",
            }
        },
        "positions": [],
    }
    # ms_data['positions'] = []

    # cursor.execute(f"SELECT articles FROM dropshipping WHERE chatid='{chatid}'")
    cursor.execute(f"SELECT articles FROM dropshipping WHERE chatid=%s", (chatid,))
    articles_str = cursor.fetchall()[0][0]

    # cursor.execute(f"""SELECT prices FROM custom_price WHERE link='{agent_href}'""")
    cursor.execute(f"""SELECT prices FROM custom_price WHERE link=%s""", (agent_href,))
    prices = cursor.fetchall()
    if prices:
        prices = json.loads(prices[0][0].replace("'", '"'))

    # print(f"{prices=}")

    coefficient = 1
    # cursor.execute(f"""SELECT coefficient FROM coefficient WHERE agent='{agent_href}'""")
    cursor.execute(
        f"""SELECT coefficient FROM coefficient WHERE agent=%s""", (agent_href,)
    )
    db_coefficient = cursor.fetchall()
    if db_coefficient:
        coefficient = db_coefficient[0][0]

    # data = pd.read_excel(excel_name)
    # excel_data = data.to_dict(orient='records')
    articles = None
    # print(articles_str, type(articles_str))
    if articles_str is not None:
        articles = json.loads(articles_str.replace("'", '"'))
    # print(articles)
    # print(f"{coefficient=}")
    if len(excel_data) != 0:
        if "Артикул продавца" in excel_data[0]:
            parsing_dropshipping(
                chat_id=chatid, agent_url=agent_href, excel_data=excel_data
            )

    for product in excel_data:
        pprint(product)
        if not any(i in product for i in ("Артикул", "Артикул продавца", "Ваш SKU")):
            raise KeyError
        if "Артикул продавца" in product:
            product["Артикул"] = product["Артикул продавца"]

        elif "Ваш SKU" in product:
            product["Артикул"] = product["Ваш SKU"]
        # print(product["Артикул"])
        # # print(product)
        # product["Артикул"]
        # product["Количество"]
        if articles is not None and product["Артикул"] in articles:

            try:
                cursor.execute(
                    f"""SELECT value FROM sale_price WHERE link='{articles[product["Артикул"]]}'"""
                )
                sale_price = cursor.fetchall()[0][0]
            except Exception as e:
                logger.error(
                    f"Ошибка в создании заказа {agent_name} артикул:{product['Артикул']} ссылка:{articles[product['Артикул']]}"
                )
                return (
                    "ошибка сопоставления",
                    f"Ошибка при создании заказа. Артикул: {product['Артикул']}",
                )

            if "product" in articles[product["Артикул"]]:
                cursor.execute(
                    f"""SELECT value FROM products WHERE link='{articles[product["Артикул"]]}'"""
                )
                value = cursor.fetchall()[0][0]
                ms_data["positions"].append(
                    {
                        "quantity": (
                            1
                            if "Количество" not in product
                            else int(product["Количество"])
                        ),
                        # product['Количество'],
                        "price": (
                            sale_price
                            if product["Артикул"] not in prices
                            else prices[product["Артикул"]] * 100
                        ),
                        # *coefficient,
                        # "discount": (1-coefficient)*100 if product["Артикул"] not in prices else 0,
                        "assortment": {
                            "meta": {
                                "href": articles[product["Артикул"]],
                                "type": "product",
                                "mediaType": "application/json",
                            }
                        },
                    }
                )
            elif "bundle" in articles[product["Артикул"]]:
                cursor.execute(
                    f"""SELECT value FROM bundles WHERE link='{articles[product["Артикул"]]}'"""
                )
                value = cursor.fetchall()[0][0]
                ms_data["positions"].append(
                    {
                        "quantity": (
                            1
                            if "Количество" not in product
                            else int(product["Количество"])
                        ),
                        # product['Количество'],
                        "price": (
                            sale_price
                            if product["Артикул"] not in prices
                            else prices[product["Артикул"]] * 100
                        ),
                        # *coefficient,
                        # "discount": (1-coefficient)*100 if product["Артикул"] not in prices else 0,
                        "assortment": {
                            "meta": {
                                "href": articles[product["Артикул"]],
                                "type": "bundle",
                                "mediaType": "application/json",
                            }
                        },
                    }
                )
            continue
        cursor.execute(
            f"""SELECT link,value FROM products WHERE article='{product["Артикул"]}'"""
        )

        try:
            fetch = cursor.fetchall()
            fetch = fetch[0]
            link, value = fetch
            request_tags = requests.get(link, headers=headers)
            request_tags = request_tags.json()
            cursor.execute(f"""SELECT value FROM sale_price WHERE link='{link}'""")
            sale_price = cursor.fetchall()[0][0]
            position = {
                "quantity": (
                    1 if "Количество" not in product else int(product["Количество"])
                ),  # product['Количество'],
                "price": (
                    sale_price
                    if product["Артикул"] not in prices
                    else prices[product["Артикул"]] * 100
                ),
                # *coefficient,
                # "discount": (1-coefficient)*100 if product["Артикул"] not in prices else 0,
                "assortment": {
                    "meta": {
                        "href": link,
                        "type": "product",
                        "mediaType": "application/json",
                    }
                },
            }
            # product_path_tag = request_tags['pathName'].split('/')[0]
            # print(f"{product_path_tag=}")
            # if product_path_tag in discounts:
            #     print("127857657165167152")
            #     position['discount'] = discounts[product_path_tag]

            # print(product["Артикул"], cursor.fetchall())
            # print(request_tags['productFolder']['meta']['href'])
            # return (False, False)
            ms_data["positions"].append(position)
        except Exception as e:
            logger.error(f"Error in processing sale_price products: {e}")
            if fetch == []:
                cursor.execute(
                    f"""SELECT link,value FROM bundles WHERE article='{product["Артикул"]}'"""
                )

                fetch = cursor.fetchall()
                try:
                    fetch = fetch[0]
                    # print(fetch, 1111)
                    link, value = fetch
                    cursor.execute(
                        f"""SELECT value FROM sale_price WHERE link='{link}'"""
                    )
                    sale_price = cursor.fetchall()[0][0]

                    ms_data["positions"].append(
                        {
                            "quantity": (
                                1
                                if "Количество" not in product
                                else int(product["Количество"])
                            ),
                            # product['Количество'],
                            "price": (
                                sale_price
                                if product["Артикул"] not in prices
                                else prices[product["Артикул"]] * 100
                            ),
                            # *coefficient,
                            # "discount": (1-coefficient)*100 if product["Артикул"] not in prices else 0,
                            "assortment": {
                                "meta": {
                                    "href": link,
                                    "type": "bundle",
                                    "mediaType": "application/json",
                                }
                            },
                        }
                    )
                except Exception as e:
                    # print("EXCEPT 173", product)
                    logger.error(f"Error in processing sale_price bundle: {e}")
    # count_positions = len(ms_data["positions"])

    count_positions = 0
    for product in ms_data["positions"]:
        count_positions += product["quantity"]
    price_for_service = 2000
    flag_ozon = False
    ozon_orders = set()
    for i in excel_data:
        if all(t in i for t in ["Номер заказа", "Номер отправления", "OZON id"]):
            flag_ozon = True
            break
    if flag_ozon:
        count_positions = 0
        logger.debug(f"{agent_name} отправил ozon xlsx файл")
        price_for_service = 2000
        for i in excel_data:
            ozon_orders.add(i["Номер заказа"])
            #count_positions += 1
        count_positions = len(ozon_orders) #1#i["Количество"]  # len(ozon_orders)
    else:
        logger.debug(f"{agent_name} отправил НЕ ozon xlsx файл")
    ms_data["positions"].append(
        {
            "quantity": count_positions,
            "price": price_for_service,
            "discount": 0,
            "assortment": {
                "meta": {
                    "href": "https://api.moysklad.ru/api/remap/1.2/entity/service/cf927f3d-66aa-11ee-0a80-13b00052b0c1",
                    "type": "service",
                    "mediaType": "application/json",
                }
            },
        }
    )
    logger.debug(f"Цена на переупаковку {price_for_service/100} для {agent_name}")
    links = []
    for link in ms_data["positions"]:
        links.append(link["assortment"]["meta"]["href"])
    query = sql.SQL("SELECT name, link FROM assortment WHERE link IN ({})").format(
        sql.SQL(", ").join(sql.Placeholder() * len(links))
    )
    cursor.execute(query, links)
    cursor_links_fetchall = cursor.fetchall()
    cursor_links = {}
    for name_link in cursor_links_fetchall:
        cursor_links[name_link[1]] = name_link[0]

    cursor.execute(f"SELECT * FROM craft_packages WHERE agent='{agent_name}'")
    if cursor.fetchall():
        logger.debug(f"контрагент {agent_name} найден в базе craft_packages")
        count_of_packets = 0

        for name_link in ms_data["positions"]:
            if name_link["assortment"]["meta"]["href"] in cursor_links:
                if (
                    "грамота"
                    in cursor_links[name_link["assortment"]["meta"]["href"]].lower()
                    or "грамот"
                    in cursor_links[name_link["assortment"]["meta"]["href"]].lower()
                ):
                    count_of_packets += name_link["quantity"]
                elif cursor_links[name_link["assortment"]["meta"]["href"]] in oaths:
                    count_of_packets += name_link["quantity"]
                elif (
                    cursor_links[name_link["assortment"]["meta"]["href"]]
                    in certificates
                ):
                    count_of_packets += name_link["quantity"]
        if count_of_packets != 0:
            ms_data["positions"].append(
                {
                    "quantity": count_of_packets,
                    "price": 2500,
                    # "discount": (1-coefficient)*100 if product["Артикул"] not in prices else 0,
                    "assortment": {
                        "meta": {
                            "href": "https://api.moysklad.ru/api/remap/1.2/entity/product/14a862ee-8dce-11ee-0a80-0c59000ed334",
                            "type": "product",
                            "mediaType": "application/json",
                        }
                    },
                }
            )
            logger.debug(f"Кол-во крафт конвертов для {agent_name}: {count_of_packets}")
    ms_data_with_discount = requests.post(
        "https://api.moysklad.ru/api/remap/1.2/wizard/demand?action=evaluate_discount",
        headers=headers,
        json=ms_data,
    )
    ms_data_with_discount = ms_data_with_discount.json()
    # print(f"{type(ms_data_with_discount['positions'])=}")
    ms_data = ms_data_with_discount
    for position in range(len(ms_data["positions"])):
        # print(position, ms_data['positions'][position]['assortment']['meta']['href'])
        if (
            ms_data["positions"][position]["assortment"]["meta"]["href"]
            == "https://api.moysklad.ru/api/remap/1.2/entity/product/14a862ee-8dce-11ee-0a80-0c59000ed334"
        ):
            ms_data["positions"][position]["price"] = 2500
            ms_data["positions"][position]["discount"] = 0
    # return (False, False)
    response_customerorder = requests.post(
        "https://api.moysklad.ru/api/remap/1.2/entity/customerorder",
        headers=headers,
        json=ms_data,
    )
    # print(response_customerorder.text, response_customerorder)
    if response_customerorder.status_code != 200:
        return (False, False)
    ms_data["store"] = {
        "meta": {
            "href": "https://api.moysklad.ru/api/remap/1.2/entity/store/e3843376-3913-11ee-0a80-05e8001ae96d",
            "type": "store",
            "mediaType": "application/json",
        }
    }
    response_demand = requests.post(
        "https://api.moysklad.ru/api/remap/1.2/entity/demand",
        headers=headers,
        json=ms_data,
    )
    # print(response_demand.json())
    if response_demand.status_code != 200:
        return (True, False)
    json_put = {
        "customerOrder": {
            "meta": {
                "href": response_customerorder.json()["meta"]["href"],
                "type": "customerorder",
            }
        }
    }
    response_put = requests.put(
        response_demand.json()["meta"]["href"], headers=headers, json=json_put
    )
    response_state = requests.put(
        response_customerorder.json()["meta"]["href"],
        headers=headers,
        json={
            "state": {
                "meta": {
                    "href": "https://api.moysklad.ru/api/remap/1.2/entity/customerorder/metadata/states/e3be57d0-3913-11ee-0a80-05e8001ae99a",
                    "type": "state",
                }
            }
        },
    )
    del ms_data["store"]
    respone_invoiceout = requests.post(
        "https://api.moysklad.ru/api/remap/1.2/entity/invoiceout",
        headers=headers,
        json=ms_data,
    )
    if respone_invoiceout.status_code != 200:
        return (True, True, False)
    json_put = {
        "customerOrder": {
            "meta": {
                "href": response_customerorder.json()["meta"]["href"],
                "type": "customerorder",
            }
        }
    }
    response_put = requests.put(
        respone_invoiceout.json()["meta"]["href"], headers=headers, json=json_put
    )
    "https://api.moysklad.ru/api/remap/1.2/entity/invoiceout/metadata/embeddedtemplate/6f3c9a47-6772-4944-9723-92d0d7be2a9c"
    response_pdf = requests.post(
        f"{respone_invoiceout.json()['meta']['href']}/export/",
        headers=headers,
        json={
            "template": {
                "meta": {
                    "href": "https://api.moysklad.ru/api/remap/1.2/entity/invoiceout/metadata/embeddedtemplate/6f3c9a47-6772-4944-9723-92d0d7be2a9c",
                    "type": "embeddedtemplate",
                    "mediaType": "application/json",
                }
            },
            "extension": "pdf",
        },
    )
    # pprint(response_pdf.content)
    pdf_io = response_pdf.content

    with open(f"document_{chatid}.pdf", "wb") as file:
        file.write(pdf_io)
    logger.debug(f"создан документ счета 'document_{chatid}.pdf'")
    return pdf_io

