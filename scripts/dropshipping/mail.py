import time
import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.application import MIMEApplication
from email.utils import encode_rfc2231
from loguru import logger

logger.add("debug_mail.log", format="{time} {level} {message}", level="DEBUG")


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
            encoded_filename = encode_rfc2231(attachment_name, charset="utf-8")
            part.add_header(
                "Content-Disposition", f'attachment; filename*="{encoded_filename}"'
            )
            message.attach(part)

            # part.add_header('Content-Disposition', f'attachment; filename={attachment_name}')
            # message.attach(part)
    # Подключение к серверу и отправка письма
    # with open(file_path_2, 'rb') as attachment:
    #     part = MIMEApplication(attachment.read())
    #     part.add_header('Content-Disposition', f'attachment; filename={attachment_name_2}')
    # message.attach(part)
    with smtplib.SMTP(smtp_server, smtp_port) as server:
        server.starttls()
        server.login(smtp_username, smtp_password)
        server.sendmail(sender_email, receiver_email, message.as_string())
        time.sleep(1)
        server.sendmail(sender_email, receiver_email_2, message.as_string())
        time.sleep(1)
        server.sendmail(sender_email, "sprut010@mail.ru", message.as_string())
        logger.debug("send_email_with_attachment: Письмо успешно отправлено!")


def send_email_with_attachment_dropshipping(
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
    for i in file_path:
        # if file_path != None:
        attachment_name = os.path.basename(i)
        with open(i, "rb") as attachment:
            part = MIMEApplication(attachment.read())
            encoded_filename = encode_rfc2231(attachment_name, charset="utf-8")
            part.add_header(
                "Content-Disposition", f'attachment; filename*="{encoded_filename}"'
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
        server.sendmail(sender_email, receiver_email, message.as_string())
        time.sleep(1)
        server.sendmail(sender_email, receiver_email_2, message.as_string())
        time.sleep(1)
        server.sendmail(sender_email, "sprut010@mail.ru", message.as_string())
        logger.debug(
            "send_email_with_attachment_dropshipping: Письмо успешно отправлено!"
        )


def send_invoice(
    smtp_server,
    smtp_port,
    smtp_username,
    smtp_password,
    sender_email,
    subject,
    body,
    file_path,
    email,
):  # , receiver_email_2):
    # Создание сообщения
    message = MIMEMultipart()
    message["From"] = sender_email
    message["To"] = email
    message["Subject"] = subject

    # Добавление текста письма (если необходимо)
    message.attach(MIMEText(body, "plain"))

    # Определение имени файла вложения

    # attachment_name_2 = os.path.basename(file_path)
    # Открытие файла и добавление его вложением
    if file_path is not None:
        attachment_name = (
            file_path  # "document.pdf"  # Вы можете установить имя файла вручную
        )
        with open(attachment_name, "rb") as attachment:
            part = MIMEApplication(attachment.read())
            encoded_filename = encode_rfc2231(attachment_name, charset="utf-8")
            part.add_header(
                "Content-Disposition", f'attachment; filename*="{encoded_filename}"'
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
        server.sendmail(sender_email, email, message.as_string())
        logger.debug("send_invoice: Письмо успешно отправлено!")

