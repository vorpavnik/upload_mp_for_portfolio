import os
import pytz

# Часовые пояса
MOSCOW_TZ = pytz.timezone('Europe/Moscow')
UTC_TZ = pytz.timezone('UTC')

# Директории
ROOT_DIR = os.path.abspath(os.path.dirname(__file__)) # Корневая директория
DOC_DIR = os.path.join(ROOT_DIR, 'documents') # Папка documents
DOC_OZON_DIR = os.path.join(ROOT_DIR, 'documents', 'ozon') # Папка documents/ozon
DOC_WB_DIR = os.path.join(ROOT_DIR, 'documents', 'wildberries') # Папка documents/wildberries
DOC_DS_DIR = os.path.join(ROOT_DIR, 'documents', 'dropshipping') # Папка documents/dropshipping