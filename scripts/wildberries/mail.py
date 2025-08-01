# import smtplib
# from email.mime.text import MIMEText
# from email.mime.multipart import MIMEMultipart

# def send_email(sender_email, sender_password, receiver_email, subject, body):
#     # Формирование сообщения
#     message = MIMEMultipart()
#     message["From"] = sender_email
#     message["To"] = receiver_email
#     message["Subject"] = subject
#     message.attach(MIMEText(body, "plain"))

#     # Подключение к SMTP-серверу Mail.ru
#     with smtplib.SMTP("smtp.mail.ru", 587) as server:
#         server.starttls()
#         # Вход в учетную запись
#         server.login(sender_email, sender_password)
#         # Отправка письма
#         server.sendmail(sender_email, receiver_email, message.as_string())

#     print("Письмо успешно отправлено.")


# # Пример использования функции
# sender_email = "filkina_messenger@mail.ru"
# sender_password = "nibpSrDpF2efKQT1DbsE"
# receiver_email = "octanewise@protonmail.com"
# subject = "Тема письма"
# body = "Привет, это текст вашего письма.1111"

# send_email(sender_email, sender_password, receiver_email, subject, body)
import time
import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.application import MIMEApplication
from loguru import logger

logger.add("debug_mails.log", format="{time} {level} {message}", level="DEBUG")


def send_email_with_attachment(
    smtp_server,
    smtp_port,
    smtp_username,
    smtp_password,
    sender_email,
    receiver_email,
    subject,
    body,
    file_path,
    receiver_email_2,
    warehouse=1
):
    # Создание сообщения
    message = MIMEMultipart()
    message["From"] = sender_email
    message["To"] = receiver_email
    message["Subject"] = subject

    # Добавление текста письма (если необходимо)
    message.attach(MIMEText(body, "plain"))

    # Определение имени файла вложения

    # attachment_name_2 = os.path.basename(file_path)
    # Открытие файла и добавление его вложением
    if file_path != None:
        attachment_name = os.path.basename(file_path)
        with open(file_path, "rb") as attachment:
            part = MIMEApplication(attachment.read())
            part.add_header(
                "Content-Disposition", f"attachment; filename={attachment_name}"
            )
            message.attach(part)

    # Подключение к серверу и отправка письма
    # with open(file_path_2, 'rb') as attachment:
    #     part = MIMEApplication(attachment.read())
    #     part.add_header('Content-Disposition', f'attachment; filename={attachment_name_2}')
    # message.attach(part)
    with smtplib.SMTP(smtp_server, smtp_port) as server:
        server.starttls()
        server.login(smtp_username, smtp_password)
        # server.sendmail(sender_email, receiver_email, message.as_string())
        # time.sleep(1)
        # server.sendmail(sender_email, receiver_email_2, message.as_string())
        # time.sleep(1)
        # server.sendmail(sender_email, "fil.gramota@mail.ru", message.as_string())
        # time.sleep(1)
        # server.sendmail(sender_email, "sprut010@mail.ru", message.as_string())
        # time.sleep(1)
        if warehouse == 1:
            mails_fg = [
                "sprut010@mail.ru",
                "fil.sklad@mail.ru",
                "fill-gramota@mail.ru",
                "fil.gramota@mail.ru",
                "l89161204588@yandex.ru",
                "debug_outsource@mail.ru"
            ]
        elif warehouse == 2:
            mails_fg = [
                "sprut010@mail.ru",
                "Vitalya.knyazkin@yandex.ru",
                "den.makeev.1994@yandex.ru",
                "fil.gramota@mail.ru",
                "fill-gramota@mail.ru",
                "l89161204588@yandex.ru",
            ]
        for mail_fg in mails_fg:
            try:
                server.sendmail(sender_email, mail_fg, message.as_string())
            except Exception as e:
                logger.error(f"Ошибка отправки сообщения на почту {mail_fg}: {e}")
            finally:
                time.sleep(1)

    print("Письмо успешно отправлено!")


# Пример использования функции
# smtp_server = 'smtp.mail.ru'
# smtp_port = 587
# smtp_username = "filkina_messenger@mail.ru"
# smtp_password = "nibpSrDpF2efKQT1DbsE"
# sender_email = "filkina_messenger@mail.ru"
# receiver_email = 'sprut010@mail.ru'#'fil.gramota@mail.ru'
# subject = 'Поставщики'
# body = '...'
# file_path = 'output.pdf'#'Zakaz_postavshikam_05.02.2024.xlsx'
# file_path_2 = 'output.pdf'

# send_email_with_attachment(smtp_server, smtp_port, smtp_username, smtp_password,
#                            sender_email, receiver_email, subject, body, file_path)

