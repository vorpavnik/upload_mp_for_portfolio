from aiogram import Bot, Dispatcher, types
from aiogram.types import ParseMode, InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.dispatcher import FSMContext
from aiogram.dispatcher.filters import Command
from aiogram.contrib.middlewares.logging import LoggingMiddleware
from aiogram.contrib.fsm_storage.memory import MemoryStorage
from aiogram.dispatcher.filters.state import State, StatesGroup
from process_order import create_orders
import io
from loguru import logger
import psycopg2
import pandas as pd
import requests
from pprint import pprint
from mail import (
    send_email_with_attachment,
    send_email_with_attachment_dropshipping,
    send_invoice,
)
from datetime import datetime
import os
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove
from dotenv import load_dotenv

load_dotenv()

db_params = {
    "host": os.getenv("DB_HOST"),
    "database": os.getenv("DB_NAME"),
    "user": os.getenv("DB_USER"),
    "password": os.getenv("DB_PASSWORD"),
}

smtp_server = "smtp.mail.ru"
smtp_port = 587
smtp_username = os.getenv("SMTP_USERNAME")
smtp_password = os.getenv("SMTP_PASSWORD")
sender_email = "filkina_messenger@mail.ru"
receiver_email_2 = "fil_gramota@mail.ru"
receiver_email = "fil.sklad@mail.ru"
subject = "DROPSHIPPING"
body = "..."
file_path = "output.pdf"

API_TOKEN = os.getenv("API_TOKEN")

logger.add("debug.log", format="{time} {level} {message}", level="DEBUG")

bot = Bot(token=API_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(bot, storage=storage)
dp.middleware.setup(LoggingMiddleware())

send_files_button = KeyboardButton("Отправить файлы")
cancel_send_files_button = KeyboardButton("Отменить отправку")
keyboard_files = (
    ReplyKeyboardMarkup(resize_keyboard=True)
    .add(send_files_button)
    .add(cancel_send_files_button)
)

# cursor.execute("1DROP TABLE custom_price")
# connection.commit()
# create_table_query = '''CREATE TABLE custom_price
#       (agent TEXT PRIMARY KEY     NOT NULL,
#       prices           TEXT    NOT NULL,
#       link TEXT NOT NULL);
#       '''

# cursor.execute(create_table_query)
# connection.commit()
# exit()
# Команда для администратора для вызова кнопки смены сайта

files = {}


class StartPricesDropshipping(StatesGroup):
    logger.debug('Состояние: StartPricesDropshipping')
    waiting_for_excel = State()


class StartParsingExcel(StatesGroup):
    logger.debug('Состояние: StartParsingExcel')
    waiting_for_excel = State()


class StartState(StatesGroup):
    logger.debug('Состояние: StartState')
    waiting_for_agent = State()


class ChangeState(StatesGroup):
    logger.debug('Состояние: ChangeState')
    waiting_for_change = State()


class LinkArticlesStates(StatesGroup):
    logger.debug('Состояние: LinkArticlesStates')
    WAITING_FOR_FILE = State()


class CoefficientState(StatesGroup):
    logger.debug('Состояние: CoefficientState')
    waiting_for_coefficient = State()


class CustomPrice(StatesGroup):
    logger.debug('Состояние: CustomPrice')
    waiting_for_price = State()


class LinkEmail(StatesGroup):
    logger.debug('Состояние: LinkEmail')
    waiting_from_email = State()


class CraftPackets(StatesGroup):
    logger.debug('Состояние: CraftPackets')
    waiting_packets = State()


# Функция старта
@dp.message_handler(commands=["start"])
async def start(message: types.Message):
    logger.debug('Функция start выполняется')
    await message.answer(
        "Привет! Укажите контрагента. (В точности скопируйте из сообщения от менеджера и пришлите его сюда.)"
    )
    await StartState.waiting_for_agent.set()


@dp.message_handler(commands=["info"])
async def info(message: types.Message):
    logger.debug('Функция info выполняется')
    message_info = """Для того чтобы пользоваться ботом необходимо сопоставить контрагента с нашей базой в МойСклад. Для этого пришлите боту в сообщении имя контрагента. Имя контрагента нужно получить у нас.
Далее бот пришлет сообщение о том, что контрагент успешно добавлен.

Затем, если у вас WB - вам необходимо отправить одним сообщением все 4 вида файлов, а именно:
Файл в формате .xlsx: «Лист подбора» с вашей торговой площадки, в котором обязательно в числе прочих должна присутствовать колонка "Артикул", с артикулами, которые есть в заказе. На основе этого файла будет сформирован заказ покупателя и бот отправит вам счет за этот заказ.
А также файлы в формате PDF: «Стикеры», «QR-код» и «Лист подбора» - эти файлы отправятся на склад.

Если у вас Ozon или другой магазин - вам необходимо отправить:
Файл в формате .xlsx, содержащий заказы с вашего магазина, в котором обязательно должны присутствовать колонки “Артикул” и “Количество” (колонки должны называться именно так). Так же вы можете прикрепить дополнительные файлы (например “Стикеры для склада”).

Если заказ создан то бот оповестит вас об этом, а так же отправит вам счет за этот заказ.

Если ваши артикулы отличаются от наших, то перед отправкой необходимо их сопоставить с нашими. Для этого нужно выбрать кнопку в меню «сопоставление артикулов» и прислать заполненный файл в формате .xlsx. Шаблон файла нужно запросить у нас. В этом файле нужно под артикулом продавца вставить артикул из вашего магазина. Заполненный файл нужно отправить боту. Если все было сделано верно, то бот оповестит вас об этом.

Если у вас остались вопросы - вы всегда можете с нами связаться здесь @robotopia_helpdesk"""
    await message.answer(message_info)


@dp.message_handler(state=StartState.waiting_for_agent)
async def process_agent(message: types.Message, state: FSMContext):
    logger.debug('Функция process_agent выполняется')
    agent = message.text
    # Проверяем контрагента
    connection = psycopg2.connect(**db_params)
    cursor = connection.cursor()
    cursor.execute(f"SELECT link FROM agents WHERE name='{agent}'")
    link_agent = cursor.fetchall()
    if not link_agent:  # замените check_agent() на вашу функцию проверки
        await message.answer(
            "Контрагент указан некорректно. Пожалуйста, укажите контрагента заново."
        )
        cursor.close()
        connection.close()
        return
    else:
        # Если контрагент корректен, выполняем необходимые действия
        cursor.execute(
            f"DELETE FROM dropshipping WHERE chatid='{message.from_user.id}'"
        )
        insert_query = f"INSERT INTO dropshipping (chatid, agent) VALUES (%s, %s);"
        cursor.execute(insert_query, (message.from_user.id, link_agent[0][0]))
        connection.commit()
        cursor.close()
        connection.close()
        logger.info(
            f"'{message.from_user.username}' {message.from_user.id} привязал '{agent}'"
        )
        await message.answer(f"Контрагент {agent} успешно указан.")
        # Здесь можно добавить вашу логику, которая выполняется после успешного указания контрагента
    await state.finish()


# Обработчик документов
@dp.message_handler(content_types=types.ContentType.DOCUMENT)
async def handle_document(message: types.Message, state: FSMContext):
    logger.debug('Функция handle_document запущена')
    connection = psycopg2.connect(**db_params)
    cursor = connection.cursor()
    # cursor.execute("SELECT * FROM assortment")
    # print(cursor.fetchall())
    # exit()
    # cursor.execute("""CREATE TABLE IF NOT EXISTS coefficient (
    #       agent TEXT,
    #       coefficient FLOAT
    # );""")
    # connection.commit()
    # exit()
    chatid = message.from_user.id

    cursor.execute(f"SELECT agent FROM dropshipping WHERE chatid='{chatid}'")
    agent = cursor.fetchall()
    if not agent:
        # print(agent)
        return

    agent = agent[0][0]
    # print(agent)
    document = message.document
    # print(document.mime_type)

    cursor.execute(f"SELECT name FROM agents where link='{agent}'")
    agent_name = cursor.fetchall()
    if agent_name:
        agent_name = agent_name[0][0]
    else:
        logger.error(
            f"Пользователь с chatid - {chatid} привязан к контрагенту, которого нет на МС"
        )
        await message.answer(
            "Вы привязаны к несуществующему контрагенту, свяжитесь с Филькиной Грамотой для уточнения."
        )
        return
    # Проверка на тип файла (Excel)
    logger.info(f"Пользователь с chatid - {chatid} отправил файл {document.mime_type}")
    if document.mime_type not in (
        "text/csv",
        "text/comma-separated-values",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ):
        try:
            if str(message.from_user.id) not in files:
                files[str(message.from_user.id)] = []

            file_id = document.file_id
            file_info = await bot.get_file(file_id)
            file_path = file_info.file_path

            # Скачивание файла на диск
            file_name = document.file_name.split('.')
            file_name = "".join(file_name[:-1]) + '_' + str(datetime.now().timestamp()) + '.' + file_name[-1]
            file_path_on_disk = os.path.join(os.getcwd(), file_name)
            await bot.download_file(file_path, file_path_on_disk)
            logger.info(
                f"{message.from_user.id=} {agent_name=} - {file_path_on_disk=} {file_name=}"
            )
            # Отправка файла по почте
            files[str(message.from_user.id)].append(file_path_on_disk)
            # send_email_with_attachment(smtp_server, smtp_port, smtp_username, smtp_password,
            #                       sender_email, receiver_email, subject, f"{agent_name}", file_path_on_disk, receiver_email_2)
            # os.remove(file_path_on_disk)
            count_of_files = len(files[str(message.from_user.id)])
            await message.answer(
                f"Файл принят. Общее кол-во файлов для отправки: {count_of_files}",
                reply_markup=keyboard_files,
            )
            logger.debug(
                f"{message.from_user.id} Файл принят. Общее кол-во файлов для отправки: {count_of_files}"
            )
            return
        except Exception as e:
            logger.error(f"ОШИБКА application/pdf - {e}")
    elif document.mime_type in (
        "text/csv",
        "text/comma-separated-values",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "application/vnd.ms-excel",
    ):
        try:
            file_id = message.document.file_id
            file_info = await bot.get_file(file_id)
            file_path = file_info.file_path

            downloaded_file = await bot.download_file(file_path)

            if document.mime_type in (
                "text/csv",
                "text/comma-separated-values",
                "application/vnd.ms-excel",
            ):
                df = pd.read_csv(
                    downloaded_file,
                    sep=";",
                    dtype={"Артикул": str, "Артикул продавца": str},
                )
            else:
                df = pd.read_excel(
                    downloaded_file, dtype={"Артикул": str, "Артикул продавца": str}
                )
            excel_data = df.to_dict(orient="records")
            for i in excel_data[0]:
                if "Дата: " in i:
                    logger.debug("Нашлась дата, обработка файла WB")
                    df = pd.read_excel(
                        downloaded_file,
                        dtype={"Артикул": str, "Артикул продавца": str},
                        skiprows=4,
                    )
                    excel_data = df.to_dict(orient="records")
                    break
                elif "Информация о заказе" in i:
                    df = pd.read_excel(
                        downloaded_file,
                        dtype={"Артикул": str, "Артикул продавца": str, "Ваш SKU": str},
                        skiprows=1,
                    )
                    excel_data = df.to_dict(orient="records")
                    break
            # print(excel_data)

            result_drop = create_orders(excel_data, message.from_user.id, agent_name)
            if not isinstance(result_drop, bytes):
                if "ошибка сопоставления" in result_drop:
                    await message.answer(result_drop[1])
                    logger.debug(
                        f"{message.from_user.id} {agent_name} Заказ покупателя не был создан! {result_drop[1]}"
                    )
                else:
                    if result_drop == (False, False):
                        await message.answer("Заказ покупателя не был создан!")
                        logger.debug(
                            f"{message.from_user.id} {agent_name} Заказ покупателя не был создан!"
                        )
                    elif result_drop == (True, False):
                        await message.answer("Заказ покупателя успешно создан.")
                        await message.answer(
                            "Некоторые товары отсутствуют на складе. Свяжитесь с Филькиной Грамотой для уточнения заказа."
                        )
                        logger.debug(
                            f"{message.from_user.id} {agent_name} Некоторые товары отсутствуют на складе. Свяжитесь с Филькиной Грамотой для уточнения заказа."
                        )
                        # await message.answer("Отгрузка и счёт не было создана, так как некоторые товары отсутсвуют на складе.")
                        send_email_with_attachment(
                            smtp_server,
                            smtp_port,
                            smtp_username,
                            smtp_password,
                            sender_email,
                            receiver_email,
                            subject,
                            f"Отгрузка и счёт не были созданы для '{agent_name}', так как некоторые товары отсутсвуют на складе.",
                            None,
                            receiver_email_2,
                        )
                    elif result_drop == (True, True, False):
                        await message.answer("Заказ покупателя успешно создан.")
                        logger.info(
                            f"{message.from_user.id} {agent_name=} Заказ покупателя успешно создан."
                        )
                        await message.answer(
                            "Счёт покупателя не был создан по неизвестной причине. Свяжитесь с Филькиной Грамотой для уточнения."
                        )
                        # await message.answer("Отгрузка и счёт не было создана, так как некоторые товары отсутсвуют на складе.")
                        logger.error(
                            f"{message.from_user.id} {agent_name=} Заказ и отгрузка создались, но счёт покупателя не был создан."
                        )
                        send_email_with_attachment(
                            smtp_server,
                            smtp_port,
                            smtp_username,
                            smtp_password,
                            sender_email,
                            receiver_email,
                            subject,
                            f"Счёт не был создан по неизвестной причине для '{agent_name}'",
                            None,
                            receiver_email_2,
                        )
            else:
                await message.answer("Заказ покупателя успешно создан.")
                logger.info(
                    f"{message.from_user.id} {agent_name=} Заказ покупателя успешно создан."
                )
                send_email_with_attachment(
                    smtp_server,
                    smtp_port,
                    smtp_username,
                    smtp_password,
                    sender_email,
                    receiver_email,
                    subject,
                    f"Заказ покупателя, отгрузка и счёт были успешно созданы для '{agent_name}'",
                    None,
                    receiver_email_2,
                )
                try:
                    with open(f"document_{message.from_user.id}.pdf", "rb") as file:
                        await bot.send_document(
                            message.from_user.id,
                            file,
                            caption="Счёт покупателя",
                            parse_mode=ParseMode.MARKDOWN,
                        )
                    logger.debug(
                        f"document_{message.from_user.id}.pdf счёт покупателя был отправлен для "
                        f"{agent_name=} chatid={message.from_user.id}"
                    )
                except Exception as e:
                    logger.error(
                        f"Ошибка отправки счёта дропшиппера {agent_name} {message.from_user.id}: {e}"
                    )
                    return
                cursor.execute(
                    f"SELECT email FROM emails_dropshipping WHERE chatid='{message.from_user.id}'"
                )
                email = cursor.fetchall()
                logger.debug(f"{email=}")
                if not email:
                    return
                email = email[0][0]
                send_invoice(
                    smtp_server,
                    smtp_port,
                    smtp_username,
                    smtp_password,
                    sender_email,
                    "Счёт покупателя",
                    "Счёт покупателя",
                    f"document_{message.from_user.id}.pdf",
                    email,
                )
                logger.debug(
                    f"document_{message.from_user.id}.pdf счёт покупателя был отправлен на почту {email=}"
                    f"для {agent_name=} chatid={message.from_user.id}"
                )

        except requests.exceptions.InvalidJSONError as e:
            await message.answer(
                f"В файле присутствуют некорректные данные, заказ покупателя не был создан."
            )
            logger.error(
                f"{message.from_user.username} {message.from_user.id} Произошла ошибка requests.exceptions.InvalidJSONErro, из-за которой заказ покупателя не был создан. {e}"
            )
        except KeyError as e:
            logger.error(f"KeyError: {e}")
            await message.answer(
                f"Заказ покупателя не был создан, так как в нём excel отсутствует колонка 'Артикул'"
            )
            logger.error(
                f"{message.from_user.id} Заказ покупателя не был создан, так как в нём excel отсутствует колонка 'Артикул'"
            )
        # except Exception as e:
        # logger.error(f"{message.from_user.username} {message.from_user.id} Произошла ошибка, из-за которой заказ покупателя не был создан. {e}")
        #   await message.answer(f"Произошла неизвестная ошибка, из-за которой заказ покупателя не был создан.")
        # finally:
        #  cursor.close()
        #  connection.close()


@dp.message_handler(lambda message: message.text == "Отправить файлы")
async def send_files(message: types.Message):
    logger.debug('Функция send_files запущена')
    connection = psycopg2.connect(**db_params)
    cursor = connection.cursor()
    chatid = message.from_user.id

    cursor.execute(f"SELECT agent FROM dropshipping WHERE chatid='{chatid}'")
    agent = cursor.fetchall()
    if not agent:
        # print(agent)
        return

    agent = agent[0][0]
    # print(agent)
    # document = message.document
    # print(document.mime_type)

    cursor.execute(f"SELECT name FROM agents where link='{agent}'")
    agent_name = cursor.fetchall()
    if agent_name:
        agent_name = agent_name[0][0]
    else:
        logger.error(
            f"Пользователь с chatid - {chatid} привязан к контрагенту, которого нет на МС"
        )
        await message.answer(
            "Вы привязаны к несуществующему контрагенту, свяжитесь с Филькиной Грамотой для уточнения.",
            reply_markup=ReplyKeyboardRemove(),
        )
        return

    if str(message.from_user.id) not in files or files[str(message.from_user.id)] == []:
        await message.answer(
            "Не найдено файлов для отправки на почту!",
            reply_markup=ReplyKeyboardRemove(),
        )
        logger.debug(f"{message.from_user.id} Не найдено файлов для отправки на почту!")
        return
    # print(files[str(message.from_user.id)])
    try:
        send_email_with_attachment_dropshipping(
            smtp_server,
            smtp_port,
            smtp_username,
            smtp_password,
            sender_email,
            receiver_email,
            subject,
            f"{agent_name}",
            files[str(message.from_user.id)],
            receiver_email_2,
        )
    except Exception as e:
        logger.error(
            f"Пользователь с chatid - {chatid}. Ошибка при отправке письма на почту: {e}"
        )
        await message.answer(
            f"Возникла ошибка при отправке письма на почту. Письмо не было отправлено!",
            reply_markup=ReplyKeyboardRemove(),
        )
    count_of_files = len(files[str(message.from_user.id)])
    for i in files[str(message.from_user.id)]:
        try:
            os.remove(i)
        except Exception as e:
            logger.error(
                f"Пользователь с chatid - {chatid}. Ошибка при удалении файла: {e}"
            )
            # await message.answer(f"Возникла ошибка после отправления файлов на почту!")
            files[str(message.from_user.id)] = []
            return
    await message.answer(
        "Файлы успешно отправлены на почту.", reply_markup=ReplyKeyboardRemove()
    )
    logger.debug(
        f"{message.from_user.id} Файлы успешно отправлены на почту в количестве {count_of_files} штук."
    )
    files[str(message.from_user.id)] = []


@dp.message_handler(lambda message: message.text == "Отменить отправку")
async def cancel_sending_files(message: types.Message):
    logger.debug('Функция cancel_sending_files запущена')
    if str(message.from_user.id) in files:
        files[str(message.from_user.id)] = []
        await message.answer("Отменено.", reply_markup=ReplyKeyboardRemove())


@dp.message_handler(commands=["link_email"])
async def link_email(message: types.Message):
    logger.debug('Функция link_email запущена')
    keyboard = InlineKeyboardMarkup()
    keyboard.add(InlineKeyboardButton("Отменить", callback_data="cancel_linking_email"))
    await message.reply(
        "Укажите email для отправки на него счёта покупателя.", reply_markup=keyboard
    )
    await LinkEmail.waiting_from_email.set()


@dp.callback_query_handler(
    lambda c: c.data == "cancel_linking_email", state=LinkEmail.waiting_from_email
)
async def cancel_linking_email(callback_query: types.CallbackQuery, state: FSMContext):
    logger.debug('Функция cancel_linking_email запущена')
    await callback_query.message.answer("Отменено.")
    await state.finish()


@dp.message_handler(state=LinkEmail.waiting_from_email)
async def process_email(message: types.Message, state: FSMContext):
    logger.debug('Функция process_email запущена')
    email = message.text
    # Проверяем контрагента
    connection = psycopg2.connect(**db_params)
    cursor = connection.cursor()

    # cursor.execute(f"SELECT link FROM agents WHERE name='{agent}'")
    # link_agent = cursor.fetchall()
    # if not link_agent:  # замените check_agent() на вашу функцию проверки
    #     await message.answer("Контрагент указан некорректно. Изменение отменено.")
    #     cursor.close()
    #     connection.close()
    #     await state.finish()
    #     return
    # else:
    # Если контрагент корректен, выполняем необходимые действия
    cursor.execute(
        f"DELETE FROM emails_dropshipping WHERE chatid='{message.from_user.id}'"
    )
    insert_query = f"INSERT INTO emails_dropshipping (chatid, email) VALUES (%s, %s);"
    cursor.execute(insert_query, (str(message.from_user.id), email))
    connection.commit()
    cursor.close()
    connection.close()

    await message.answer("""Почта успешно привязана.""")
    logger.info(f"{message.from_user.id} Почта успешно привязана на '{email}'.")
    # Здесь можно добавить вашу логику, которая выполняется после успешного указания контрагента
    await state.finish()


@dp.message_handler(commands=["link_articles"])
async def link_articles_start(message: types.Message):
    logger.debug('Функция link_articles_start запущена')
    keyboard = InlineKeyboardMarkup()
    keyboard.add(
        InlineKeyboardButton("Отменить сопоставление", callback_data="cancel_linking")
    )
    await message.reply(
        "Пришлите xlsx файл для сопоставления артикулов.", reply_markup=keyboard
    )
    await LinkArticlesStates.WAITING_FOR_FILE.set()


@dp.callback_query_handler(
    lambda c: c.data == "cancel_linking", state=LinkArticlesStates.WAITING_FOR_FILE
)
async def cancel_linking(callback_query: types.CallbackQuery, state: FSMContext):
    logger.debug('Функция cancel_linking запущена')
    await callback_query.message.answer("Сопоставление отменено.")
    await state.finish()


@dp.message_handler(
    content_types=types.ContentTypes.DOCUMENT, state=LinkArticlesStates.WAITING_FOR_FILE
)
async def handle_document_articles(message: types.Message, state: FSMContext):
    logger.debug('Функция handle_document_articles запущена')
    document = message.document
    # print(document.mime_type)
    if (
        not document.file_name.endswith(".xlsx")
        and document.mime_type
        != "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    ):
        await message.reply("Пожалуйста, отправьте файл в формате xlsx.")
        return
    try:
        file_id = message.document.file_id
        file_info = await bot.get_file(file_id)
        file_path = file_info.file_path

        # Скачивание файла в память
        downloaded_file = await bot.download_file(file_path)
        # Чтение файла .xlsx в память с помощью Pandas
        df = pd.read_excel(downloaded_file, dtype={"Артикул дропера": str})
        excel_data = df.to_dict(orient="records")
    except Exception as e:
        logger.error(
            f"При отправке xlsx файла для сопоставления произошла ошибка - {e}"
        )
        return

    connection = psycopg2.connect(**db_params)
    cursor = connection.cursor()

    cursor.execute("SELECT article, link FROM products")
    products = cursor.fetchall()
    cursor.execute("SELECT article, link FROM bundles")
    bundles = cursor.fetchall()
    dict_for_link_articles = {}
    dict_for_dropshipper = {}
    for article_and_link in products + bundles:
        dict_for_link_articles[article_and_link[0]] = article_and_link[1]
    # print(dict_for_link_articles)
    # print(len(products), len(bundles), len(dict_for_link_articles))
    for item in excel_data:
        if any(
            column not in item
            for column in ("Артикул Филькина Грамота", "Артикул дропера")
        ):
            await message.reply(
                "В файле отсутствуют колонки 'Артикул Филькина Грамота' и/или 'Артикул дропера'. Сопоставление отменено."
            )
            await state.finish()
            return
        if item["Артикул Филькина Грамота"] not in dict_for_link_articles:
            continue
        if str(item["Артикул дропера"]) in ("inf", "nan", "", " "):
            continue
        dict_for_dropshipper[item["Артикул дропера"]] = dict_for_link_articles[
            item["Артикул Филькина Грамота"]
        ]

    if len(dict_for_dropshipper) == 0:
        await message.reply(
            "В файле не было найдено ни одного артикула для сопоставления. Сопоставление отменено."
        )
        await state.finish()
        return
    cursor.execute(
        "UPDATE dropshipping SET articles = %s WHERE chatid = %s",
        (str(dict_for_dropshipper), message.from_user.id),
    )
    # print(dict_for_dropshipper)
    connection.commit()
    cursor.close()
    connection.close()
    logger.info(f"{message.from_user.id} сопоставил артикулы")
    await message.reply("Спасибо! Файл принят.")

    # Сбросим состояние FSM
    await state.finish()


@dp.message_handler(commands=["change_counterparty"])
async def change_counterparty(message: types.Message):
    logger.debug('Функция change_counterparty запущена')
    keyboard = InlineKeyboardMarkup()
    keyboard.add(
        InlineKeyboardButton(
            "Отменить изменение контрагента",
            callback_data="cancel_changing_counterparty",
        )
    )
    await message.reply(
        "Укажите контрагента для изменения. Все данные о сопоставлении артикулов будут удалены.",
        reply_markup=keyboard,
    )
    await ChangeState.waiting_for_change.set()


@dp.message_handler(state=ChangeState.waiting_for_change)
async def process_counterparty(message: types.Message, state: FSMContext):
    logger.debug('Функция process_counterparty запущена')
    agent = message.text
    # Проверяем контрагента
    connection = psycopg2.connect(**db_params)
    cursor = connection.cursor()

    cursor.execute(f"SELECT link FROM agents WHERE name='{agent}'")
    link_agent = cursor.fetchall()
    if not link_agent:  # замените check_agent() на вашу функцию проверки
        await message.answer("Контрагент указан некорректно. Изменение отменено.")
        cursor.close()
        connection.close()
        await state.finish()
        return
    else:
        # Если контрагент корректен, выполняем необходимые действия
        cursor.execute(
            f"DELETE FROM dropshipping WHERE chatid='{message.from_user.id}'"
        )
        insert_query = f"INSERT INTO dropshipping (chatid, agent) VALUES (%s, %s);"
        cursor.execute(insert_query, (message.from_user.id, link_agent[0][0]))
        connection.commit()
        cursor.close()
        connection.close()
        logger.info(
            f"'{message.from_user.username}' {message.from_user.id} изменил контрагента на '{agent}'"
        )
        await message.answer(
            f"""Контрагент успешно добавлен.
Теперь вы можете присылать  файлы (в формате .xlsx)  для автоматического добавления вашего заказа  в нашу систему.
Для получения дополнительной информации ознакомьтесь с инструкцией в меню или обратитесь в техподдержку @robotopia_helpdesk"""
        )
        # Здесь можно добавить вашу логику, которая выполняется после успешного указания контрагента
    await state.finish()


@dp.callback_query_handler(
    lambda c: c.data == "cancel_changing_counterparty",
    state=ChangeState.waiting_for_change,
)
async def cancel_changing_counterparty(
    callback_query: types.CallbackQuery, state: FSMContext
):
    logger.debug('Функция cancel_changing_counterparty запущена')
    await callback_query.message.answer("Изменение отменено.")
    await state.finish()


@dp.message_handler(commands=["discount"])
async def discount(message: types.Message):
    logger.debug('Функция discount запущена')
    keyboard = InlineKeyboardMarkup()
    keyboard.add(
        InlineKeyboardButton(
            "Отменить добавление/изменение скидок", callback_data="cancel_discount"
        )
    )
    await message.answer(
        "Пришлите файл с коэффициентами скидки для дропперов.", reply_markup=keyboard
    )
    await CoefficientState.waiting_for_coefficient.set()


@dp.message_handler(commands=["excel_parser"])
async def excel_parser(message: types.Message):
    logger.debug('Функция excel_parser запущена')
    keyboard = InlineKeyboardMarkup()
    keyboard.add(
        InlineKeyboardButton(
            "Отменить изменение таблицы", callback_data="cancel_parsing_excel"
        )
    )
    await message.answer(
        "Пришлите файл с магазинами дропшипперов.", reply_markup=keyboard
    )
    await StartParsingExcel.waiting_for_excel.set()


@dp.message_handler(commands=["prices_dropshipping"])
async def excel_dropshipping_prices(message: types.Message):
    logger.debug('Функция excel_dropshipping_prices запущена')
    keyboard = InlineKeyboardMarkup()
    keyboard.add(
        InlineKeyboardButton(
            "Отменить изменение цен", callback_data="cancel_dropshipping_prices_excel"
        )
    )
    await message.answer(
        "Пришлите файл с ценами дропшипперов с обязательными колонками 'Артикул продавца', "
        "'Рекомендуемая цена селлера со скидкой продавца' и 'Процент'.",
        reply_markup=keyboard,
    )
    await StartPricesDropshipping.waiting_for_excel.set()


@dp.message_handler(
    content_types=types.ContentTypes.DOCUMENT,
    state=StartPricesDropshipping.waiting_for_excel,
)
async def handle_excel_dropshipping_prices(message: types.Message, state: FSMContext):
    logger.debug('Функция handle_excel_dropshipping_prices запущена')
    document = message.document
    # print(document.mime_type)
    if (
        not document.file_name.endswith(".xlsx")
        and document.mime_type
        != "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    ):
        await message.reply("Пожалуйста, отправьте файл в формате xlsx.")
        return
    try:
        file_id = message.document.file_id
        file_info = await bot.get_file(file_id)
        file_path = file_info.file_path

        # Скачивание файла в память
        downloaded_file = await bot.download_file(file_path)
        # Чтение файла .xlsx в память с помощью Pandas
        df = pd.read_excel(
            downloaded_file,
            dtype={
                "Процент": float,
                "Рекомендуемая цена селлера со скидкой продавца": float,
            },
        )
        excel_data = df.to_dict(orient="records")
    except Exception as e:
        logger.error(
            f"При отправке xlsx файла магазинов дропперов произошла ошибка - {e}"
        )
        await message.reply("Изменение отменено.")
        await state.finish()
        return

    connection = psycopg2.connect(**db_params)
    cursor = connection.cursor()
    cursor.execute("DELETE FROM dropshipping_prices")
    # pprint(excel_data)
    for product in excel_data:
        try:

            insert_query = f"INSERT INTO dropshipping_prices (article, price, percent) VALUES (%s, %s, %s);"
            cursor.execute(
                insert_query,
                (
                    product["Артикул продавца"],
                    product["Рекомендуемая цена селлера со скидкой продавца"],
                    product["Процент"],
                ),
            )

        except KeyError:
            await message.answer(
                "В файле отсутствуют нужные колонки. Изменение отменено."
            )
            await state.finish()
            cursor.close()
            connection.close()
            return
        except Exception as e:
            await message.answer(
                "Неизвестная ошибка. Проверьте корректность данных в таблице. Изменение отменено."
            )
            await state.finish()
            logger.debug(
                f"Неизвестная ошибка при изменении цен для парсера дропшипперов: {e}"
            )
            cursor.close()
            connection.close()
            return

    connection.commit()
    cursor.close()
    connection.close()
    await message.answer("Цены успешно установлены.")
    logger.debug("Цены дропшипперов изменены успешно!")
    # Сбросим состояние FSM
    await state.finish()


@dp.callback_query_handler(
    lambda c: c.data == "cancel_dropshipping_prices_excel",
    state=StartPricesDropshipping.waiting_for_excel,
)
async def cancel_dropshipping_prices_excel(
    callback_query: types.CallbackQuery, state: FSMContext
):
    logger.debug('Функция cancel_dropshipping_prices_excel запущена')
    await callback_query.message.answer("Изменение отменено.")
    await state.finish()


@dp.message_handler(
    content_types=types.ContentTypes.DOCUMENT, state=StartParsingExcel.waiting_for_excel
)
async def handle_excel_parser(message: types.Message, state: FSMContext):
    logger.debug('Функция handle_excel_parser запущена')
    document = message.document
    # print(document.mime_type)
    if (
        not document.file_name.endswith(".xlsx")
        and document.mime_type
        != "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    ):
        await message.reply("Пожалуйста, отправьте файл в формате xlsx.")
        return
    try:
        file_id = message.document.file_id
        file_info = await bot.get_file(file_id)
        file_path = file_info.file_path

        # Скачивание файла в память
        downloaded_file = await bot.download_file(file_path)
        # Чтение файла .xlsx в память с помощью Pandas
        df = pd.read_excel(downloaded_file)
        excel_data = df.to_dict(orient="records")
    except Exception as e:
        logger.error(
            f"При отправке xlsx файла магазинов дропперов произошла ошибка - {e}"
        )
        await message.reply("Изменение отменено.")
        await state.finish()
        return

    connection = psycopg2.connect(**db_params)
    cursor = connection.cursor()
    cursor.execute("DELETE FROM dropshipping_shops")
    pprint(excel_data)
    for agent in excel_data:
        try:

            insert_query = (
                f"INSERT INTO dropshipping_shops (agent, id) VALUES (%s, %s);"
            )
            cursor.execute(insert_query, (agent["Контрагент"], agent["ВБ"]))

        except KeyError:
            await message.answer(
                "В файле отсутствуют нужные колонки. Изменения не были произведены."
            )
            await state.finish()
            return
    connection.commit()
    cursor.close()
    connection.close()
    await message.answer("Магазины успешно установлены.")
    logger.debug("Магазины дропшипперов изменены успешно!")
    # Сбросим состояние FSM
    await state.finish()


@dp.callback_query_handler(
    lambda c: c.data == "cancel_parsing_excel",
    state=StartParsingExcel.waiting_for_excel,
)
async def cancel_parsing_excel(callback_query: types.CallbackQuery, state: FSMContext):
    logger.debug('Функция cancel_parsing_excel запущена')
    await callback_query.message.answer("Изменение отменено.")
    await state.finish()


@dp.message_handler(
    content_types=types.ContentTypes.DOCUMENT,
    state=CoefficientState.waiting_for_coefficient,
)
async def handle_document_discount(message: types.Message, state: FSMContext):
    logger.debug('Функция handle_document_discount запущена')
    document = message.document
    # print(document.mime_type)
    if (
        not document.file_name.endswith(".xlsx")
        and document.mime_type
        != "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    ):
        await message.reply("Пожалуйста, отправьте файл в формате xlsx.")
        return
    try:
        file_id = message.document.file_id
        file_info = await bot.get_file(file_id)
        file_path = file_info.file_path

        # Скачивание файла в память
        downloaded_file = await bot.download_file(file_path)
        # Чтение файла .xlsx в память с помощью Pandas
        df = pd.read_excel(downloaded_file, dtype={"Коэффициент": float})
        excel_data = df.to_dict(orient="records")
    except Exception as e:
        logger.error(f"При отправке xlsx файла скидок дропперов произошла ошибка - {e}")
        await message.reply("Изменение отменено.")
        await state.finish()
        return

    connection = psycopg2.connect(**db_params)
    cursor = connection.cursor()
    cursor.execute("DELETE FROM coefficient")
    pprint(excel_data)
    for agent in excel_data:
        try:
            cursor.execute(
                f"""SELECT link FROM agents WHERE name='{agent["Контрагент"]}'"""
            )
            link_agent = cursor.fetchall()
            if not link_agent:
                continue

            insert_query = (
                f"INSERT INTO coefficient (agent, coefficient) VALUES (%s, %s);"
            )
            cursor.execute(insert_query, (link_agent[0][0], agent["Коэффициент"]))

        except KeyError:
            await message.answer(
                "В файле отсутствуют нужные колонки. Изменения не были произведены."
            )
            await state.finish()
            return
    connection.commit()
    cursor.close()
    connection.close()
    await message.answer("Скидки успешно установлены.")
    # Сбросим состояние FSM
    await state.finish()


@dp.callback_query_handler(
    lambda c: c.data == "cancel_discount",
    state=CoefficientState.waiting_for_coefficient,
)
async def cancel_discount(callback_query: types.CallbackQuery, state: FSMContext):
    logger.debug('Функция cancel_discount запущена')
    await callback_query.message.answer("Изменение отменено.")
    await state.finish()


@dp.message_handler(commands=["set_custom_price"])
async def handle_custom_price(message: types.Message):
    logger.debug('Функция handle_custom_price запущена')
    keyboard = InlineKeyboardMarkup()
    keyboard.add(
        InlineKeyboardButton("Отменить", callback_data="cancel_setting_custom_price")
    )
    custom_price_message = """Если вы хотите установить индивидуальные цены для данного контрагента - пришлите файл (в формате . xlsx) в котором в числе прочих обязательно должны присутствовать колонки "Контрагент", "Артикул" и "Цена".  (В колонке "Цена"  укажите фиксированную цену для данного контрагента.)"""
    await message.reply(custom_price_message, reply_markup=keyboard)
    await CustomPrice.waiting_for_price.set()


@dp.callback_query_handler(
    lambda c: c.data == "cancel_setting_custom_price",
    state=CustomPrice.waiting_for_price,
)
async def cancel_custom_price(callback_query: types.CallbackQuery, state: FSMContext):
    logger.debug('Функция cancel_custom_price запущена')
    await callback_query.message.answer("Отменено.")
    await state.finish()


@dp.message_handler(
    content_types=types.ContentTypes.DOCUMENT, state=CustomPrice.waiting_for_price
)
async def set_custom_price(message: types.Message, state: FSMContext):
    logger.debug('Функция set_custom_price запущена')
    document = message.document
    # print(document.mime_type)
    if (
        not document.file_name.endswith(".xlsx")
        and document.mime_type
        != "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    ):
        await message.reply("Пожалуйста, отправьте файл в формате xlsx.")
        return
    try:
        file_id = message.document.file_id
        file_info = await bot.get_file(file_id)
        file_path = file_info.file_path

        # Скачивание файла в память
        downloaded_file = await bot.download_file(file_path)
        # Чтение файла .xlsx в память с помощью Pandas
        df = pd.read_excel(downloaded_file, dtype={"Цена": float})
        excel_data = df.to_dict(orient="records")
    except Exception as e:
        logger.error(f"При отправке xlsx файла цен дропперов произошла ошибка - {e}")
        await message.reply("Изменение отменено.")
        await state.finish()
        return

    connection = psycopg2.connect(**db_params)
    cursor = connection.cursor()
    cursor.execute("DELETE FROM custom_price")
    # pprint(excel_data)
    unique_agents = {}
    for agent in excel_data:
        try:
            if agent["Контрагент"] not in unique_agents:
                unique_agents[agent["Контрагент"]] = {}
        except KeyError:
            await message.answer(
                "В файле отсутствует колонка 'Контрагент'. Возможно, она написана с пробелом, проверьте!"
            )
    for agent in excel_data:
        try:
            unique_agents[agent["Контрагент"]][agent["Артикул"]] = float(agent["Цена"])
        except KeyError:
            await message.answer(
                "В файле отсутствует колонка 'Артикул' или 'Цена'. Возможно, она написана с пробелом, проверьте!"
            )
        except:
            await message.answer(
                "Значение в колонке 'Цена' не является числом, проверьте!"
            )
    pprint(unique_agents)

    # try:
    # cursor.execute(f"""SELECT link FROM agents WHERE name='{agent["Контрагент"]}'""")
    # link_agent = cursor.fetchall()
    # if not link_agent:
    #   continue
    for agent in unique_agents:
        cursor.execute(f"""SELECT link FROM agents WHERE name='{agent}'""")
        link_agent = cursor.fetchall()
        insert_query = (
            f"INSERT INTO custom_price (agent, link, prices) VALUES (%s, %s, %s);"
        )
        cursor.execute(
            insert_query, (agent, link_agent[0][0], f"{unique_agents[agent]}")
        )

    # except KeyError:
    #   await message.answer("В файле отсутствуют нужные колонки. Изменения не были произведены.")
    #   await state.finish()
    #   return
    connection.commit()
    cursor.close()
    connection.close()
    await message.answer("Цены успешно установлены.")
    # Сбросим состояние FSM
    await state.finish()


@dp.message_handler(commands=["set_craft_packages"])
async def handle_craft_packages(message: types.Message):
    logger.debug('Функция handle_craft_packages запущена')
    keyboard = InlineKeyboardMarkup()
    keyboard.add(
        InlineKeyboardButton("Отменить", callback_data="cancel_setting_craft_packages")
    )
    custom_price_message = """Если вы хотите установить контрагентов для крафт пакетов - пришлите файл (в формате .xlsx), в котором должна присутствовать колонка 'Контрагент'."""
    await message.reply(custom_price_message, reply_markup=keyboard)
    await CraftPackets.waiting_packets.set()


@dp.callback_query_handler(
    lambda c: c.data == "cancel_setting_craft_packages",
    state=CraftPackets.waiting_packets,
)
async def cancel_craft_packages(callback_query: types.CallbackQuery, state: FSMContext):
    logger.debug('Функция cancel_craft_packages запущена')
    await callback_query.message.answer("Отменено.")
    await state.finish()


@dp.message_handler(
    content_types=types.ContentTypes.DOCUMENT, state=CraftPackets.waiting_packets
)
async def set_craft_packages(message: types.Message, state: FSMContext):
    logger.debug('Функция set_craft_packages запущена')
    document = message.document
    # print(document.mime_type)
    if (
        not document.file_name.endswith(".xlsx")
        and document.mime_type
        != "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    ):
        await message.reply("Пожалуйста, отправьте файл в формате xlsx.")
        return
    try:
        file_id = message.document.file_id
        file_info = await bot.get_file(file_id)
        file_path = file_info.file_path

        # Скачивание файла в память
        downloaded_file = await bot.download_file(file_path)
        # Чтение файла .xlsx в память с помощью Pandas
        df = pd.read_excel(downloaded_file, dtype={"Контрагент": str})
        excel_data = df.to_dict()
    except Exception as e:
        logger.error(
            f"При отправке xlsx файла контрагентов для крафт пакетов произошла ошибка - {e}"
        )
        await message.reply("Отменено.")
        await state.finish()
        return

    connection = psycopg2.connect(**db_params)
    cursor = connection.cursor()
    cursor.execute("DELETE FROM craft_packages")
    # pprint(excel_data)

    # try:
    # cursor.execute(f"""SELECT link FROM agents WHERE name='{agent["Контрагент"]}'""")
    # link_agent = cursor.fetchall()
    # if not link_agent:
    #   continue
    pprint(excel_data)
    if "Контрагент" not in excel_data:
        await message.reply("В файле отсутствует колонка 'Контрагент'.")
        await message.reply("Отменено.")
        await state.finish()
        return

    for agent in excel_data["Контрагент"]:
        try:
            insert_query = f"INSERT INTO craft_packages (agent) VALUES (%s);"
            cursor.execute(insert_query, (excel_data["Контрагент"][agent],))
        except Exception as e:
            logger.error(
                f"Установка контрагентов для крафт пакетов - отменено по неизвестной ошибке. {e}"
            )
            await message.reply("Отменено по неизвестной ошибке.")
            cursor.close()
            connection.close()
            await state.finish()
            return

    # except KeyError:
    #   await message.answer("В файле отсутствуют нужные колонки. Изменения не были произведены.")
    #   await state.finish()
    #   return
    connection.commit()
    cursor.close()
    connection.close()
    await message.answer("Контрагенты для крафт пакетов успешно установлены.")
    # Сбросим состояние FSM
    await state.finish()


if __name__ == "__main__":
    from aiogram import executor

    # Запуск бота
    executor.start_polling(dp, skip_updates=True)

