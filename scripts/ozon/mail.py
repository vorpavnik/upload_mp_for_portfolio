import time
import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.application import MIMEApplication
from loguru import logger

logger.add("debug_mail.log", format="{time} {level} {message}", level="DEBUG")

def send_email_with_attachment(smtp_server, smtp_port, smtp_username, smtp_password,
                               sender_email, receiver_email, subject, body, file_path, receiver_email_2):
    # Создание сообщения
    message = MIMEMultipart()
    message['From'] = sender_email
    message['To'] = receiver_email
    message['Subject'] = subject

    message.attach(MIMEText(body, 'plain'))

    if file_path != None:
        attachment_name = os.path.basename(file_path)
        with open(file_path, 'rb') as attachment:
            part = MIMEApplication(attachment.read())
            part.add_header('Content-Disposition', f'attachment; filename={attachment_name}')
            message.attach(part)

    with smtplib.SMTP(smtp_server, smtp_port) as server:
        server.starttls()
        server.login(smtp_username, smtp_password)
        server.sendmail(sender_email, receiver_email, message.as_string())
        time.sleep(1)
        server.sendmail(sender_email, receiver_email_2, message.as_string())
        time.sleep(1)
        server.sendmail(sender_email, "fil.gramota@mail.ru", message.as_string())
        time.sleep(1)
        server.sendmail(sender_email, "sprut010@mail.ru", message.as_string())
        time.sleep(1)
        server.sendmail(sender_email, "fill-gramota@mail.ru", message.as_string())
        time.sleep(1)
        server.sendmail(sender_email, "l89161204588@yandex.ru", message.as_string())
    logger.debug('Письмо успешно отправлено!')

