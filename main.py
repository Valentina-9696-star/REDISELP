import logging
import asyncio
import os
import json
import re
import random
from datetime import date

from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, FSInputFile
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Токен бота
API_TOKEN = '8471217952:AAGlvdJOEqnnV3JlgAlS4MO1qABpq8BVZL4'

# Инициализация бота и диспетчера
bot = Bot(token=API_TOKEN)
dp = Dispatcher()

# Пути к файлам
LOGOS_DIR = "logos"
PRODUCTS_FILE = "products.json"
TEXTS_FILE = "texts.json"
PRODUCT_FILES_DIR = "product_files"
PRODUCT_IMAGES_DIR = "product_images"
STATS_FILE = "stats.json"

# ID администраторов (ЗАМЕНИТЕ НА ВАШ TELEGRAM ID)
ADMIN_IDS = [713476634, 418384595, 960452498]

# Словарь для хранения последних message_id меню
user_menu_messages = {}
# Словарь для хранения состояния поиска по товарам
user_product_search = {}


# Функция для проверки администратора
def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS


# Функция для преобразования !!текст!! в цитаты и поддержки HTML разметки
def format_text_with_quotes(text: str) -> str:
    """
    Форматирует текст с поддержкой HTML разметки и специального синтаксиса:
    - !!текст!! → цитаты
    - [текст](URL) → ссылки
    - **текст** → жирный
    - *текст* → курсив
    - __текст__ → подчеркнутый
    """
    try:
        formatted_text = text

        # 1. Обрабатываем цитаты: !!текст!! → <blockquote expandable>текст</blockquote>
        formatted_text = re.sub(r'!!(.*?)!!', r'<blockquote expandable>\1</blockquote>', formatted_text)

        # 2. Обрабатываем ссылки: [текст](URL) → <a href="URL">текст</a>
        formatted_text = re.sub(r'\[([^\]]+)\]\(([^)]+)\)', r'<a href="\2">\1</a>', formatted_text)

        # 3. Обрабатываем жирный текст: **текст** → <b>текст</b>
        formatted_text = re.sub(r'\*\*(.*?)\*\*', r'<b>\1</b>', formatted_text)

        # 4. Обрабатываем курсив: *текст* → <i>текст</i>
        formatted_text = re.sub(r'\*(.*?)\*', r'<i>\1</i>', formatted_text)

        # 5. Обрабатываем подчеркнутый: __текст__ → <u>текст</u>
        formatted_text = re.sub(r'__(.*?)__', r'<u>\1</u>', formatted_text)

        return formatted_text

    except Exception as e:
        logger.error(f"Ошибка форматирования текста: {e}")
        return text


# Функция для числовой сортировки товаров по номеру
def numeric_sort_key(product):
    """
    Преобразует номер товара в числовой ключ для сортировки.
    Сравнивает только цифровую часть номера.
    """
    # Используем поле 'number' для сортировки
    if 'number' in product and product['number']:
        try:
            return int(product['number'])
        except (ValueError, TypeError):
            return float('inf')  # Нечисловые номера идут в конец
    else:
        return float('inf')  # Товары без номера идут в конец


# Функции для работы со статистикой
def load_stats():
    try:
        if os.path.exists(STATS_FILE):
            with open(STATS_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
    except Exception as e:
        logger.error(f"Ошибка загрузки статистики: {e}")

    # Статистика по умолчанию
    return {
        "section_views": {},
        "product_views": {},
        "file_downloads": {},
        "daily_stats": {}
    }


def save_stats(stats):
    try:
        with open(STATS_FILE, 'w', encoding='utf-8') as f:
            json.dump(stats, f, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        logger.error(f"Ошибка сохранения статистики: {e}")
        return False


def update_section_stats(section_name):
    """Обновление статистики просмотров разделов"""
    stats = load_stats()
    today = str(date.today())

    # Инициализация daily_stats
    if today not in stats["daily_stats"]:
        stats["daily_stats"][today] = {"section_views": {}, "product_views": {}, "file_downloads": {}}

    # Обновление общей статистики
    stats["section_views"][section_name] = stats["section_views"].get(section_name, 0) + 1

    # Обновление дневной статистики
    stats["daily_stats"][today]["section_views"][section_name] = stats["daily_stats"][today]["section_views"].get(
        section_name, 0) + 1

    save_stats(stats)


def update_product_stats(product_id):
    """Обновление статистика просмотров товаров"""
    stats = load_stats()
    today = str(date.today())

    # Инициализация daily_stats
    if today not in stats["daily_stats"]:
        stats["daily_stats"][today] = {"section_views": {}, "product_views": {}, "file_downloads": {}}

    # Обновление общей статистики
    stats["product_views"][str(product_id)] = stats["product_views"].get(str(product_id), 0) + 1

    # Обновление дневной статистики
    stats["daily_stats"][today]["product_views"][str(product_id)] = stats["daily_stats"][today]["product_views"].get(
        str(product_id), 0) + 1

    save_stats(stats)


def update_download_stats(product_id):
    """Обновление статистики скачиваний файлов"""
    stats = load_stats()
    today = str(date.today())

    # Инициализация daily_stats
    if today not in stats["daily_stats"]:
        stats["daily_stats"][today] = {"section_views": {}, "product_views": {}, "file_downloads": {}}

    # Обновление общей статистики
    stats["file_downloads"][str(product_id)] = stats["file_downloads"].get(str(product_id), 0) + 1

    # Обновление дневной статистики
    stats["daily_stats"][today]["file_downloads"][str(product_id)] = stats["daily_stats"][today][
                                                                         "file_downloads"].get(str(product_id),
                                                                                               0) + 1

    save_stats(stats)


def get_stats_summary():
    """Получение сводной статистики"""
    stats = load_stats()
    products = load_products()

    summary = "📊 <b>СТАТИСТИКА ПОСЕЩАЕМОСТИ</b>\n\n"

    # Статистика разделов
    summary += "<b>📈 ПОПУЛЯРНЫЕ РАЗДЕЛЫ:</b>\n"
    section_names = {
        "about": "🏢 О НАС",
        "promo": "🎁 АКЦИИ",
        "prices": "💎 ЦЕНЫ",
        "products": "📚 СПРАВОЧНИК",
        "delivery": "🚚 ДОСТАВКА",
        "contacts": "📞 КОНТАКТЫ"
    }

    if stats["section_views"]:
        sorted_sections = sorted(stats["section_views"].items(), key=lambda x: x[1], reverse=True)
        for section, count in sorted_sections[:5]:  # Топ-5 разделов
            display_name = section_names.get(section, section)
            summary += f"  {display_name}: {count} просмотров\n"
    else:
        summary += "  Нет данных\n"

    summary += "\n"

    # Статистика товаров
    summary += "<b>📦 ПОПУЛЯРНЫЕ ТОВАРЫ:</b>\n"
    if stats["product_views"]:
        # Сортируем по количеству просмотров
        sorted_products = sorted(stats["product_views"].items(), key=lambda x: x[1], reverse=True)

        for product_id, count in sorted_products[:5]:  # Топ-5 товаров
            try:
                product = next((p for p in products if str(p.get('id')) == product_id), None)
                if product:
                    product_name = product['name']
                    summary += f"  {product_name}: {count} просмотров\n"
            except (ValueError, IndexError):
                continue
    else:
        summary += "  Нет данных\n"

    summary += "\n"

    # Статистика скачиваний
    summary += "<b>📥 СКАЧИВАНИЯ ФАЙЛОВ:</b>\n"
    if stats["file_downloads"]:
        total_downloads = sum(stats["file_downloads"].values())
        summary += f"  Всего скачиваний: {total_downloads}\n"

        # Топ скачиваемых файлов
        sorted_downloads = sorted(stats["file_downloads"].items(), key=lambda x: x[1], reverse=True)
        for product_id, count in sorted_downloads[:3]:  # Топ-3 файла
            try:
                product = next((p for p in products if str(p.get('id')) == product_id), None)
                if product:
                    product_name = product['name']
                    summary += f"  {product_name}: {count} скачиваний\n"
            except (ValueError, IndexError):
                continue
    else:
        summary += "  Нет скачиваний\n"

    # Ежедневная статистика
    summary += "\n<b>📅 СТАТИСТИКА ЗА СЕГОДНЯ:</b>\n"
    today = str(date.today())
    if today in stats["daily_stats"]:
        today_stats = stats["daily_stats"][today]
        total_views = sum(today_stats["section_views"].values()) + sum(today_stats["product_views"].values())
        total_downloads = sum(today_stats["file_downloads"].values())
        summary += f"  Просмотры: {total_views}\n"
        summary += f"  Скачивания: {total_downloads}\n"
    else:
        summary += "  Сегодня активности нет\n"

    return summary


# Загрузка и сохранение текстов
def load_texts():
    try:
        if os.path.exists(TEXTS_FILE):
            with open(TEXTS_FILE, 'r', encoding='utf-8') as f:
                texts = json.load(f)
                # Проверяем наличие всех необходимых ключей
                default_texts = get_default_texts()
                for key in default_texts:
                    if key not in texts:
                        texts[key] = default_texts[key]
                return texts
    except Exception as e:
        logger.error(f"Ошибка загрузки текстов: {e}")

    # Возвращаем тексты по умолчанию
    return get_default_texts()


def get_default_texts():
    """Тексты по умолчанию"""
    return {
        "about": """<b>🏭 RE:DIESEL - ЭКСПЕРТЫ ПО ФОРСУНКАМ COMMON RAIL 🏭</b>

<blockquote expandable>Наши специалисты обучались в центрах BOSCH!</blockquote>

<b>✅ ПОЧЕМУ КЛИЕНТЫ ВЫБИРАЮТ НАС?</b>

<blockquote expandable>🔥 Бесплатная доставка - заберем/привезем ваши форсунки из любой точки РФ</blockquote>
<blockquote expandable>🔥 Фиксированная цена - ремонт по фиксированной цене с учетом запчастей</blockquote>
<blockquote expandable>🔥 Подарок - дарим ремонт одной форсунки БЕСПЛАТНО при ремонт полного комплекта</blockquote>""",

        "promo": """<b>⚠️ АКЦИИ ⚠️</b>
<blockquote expandable>🔥 Хотите ремонт форсунки за 5400 руб/шт ?</blockquote>""",

        "prices": """<b>💰 НАШ ПРАЙС 💰</b>
<blockquote expandable>⚠️ На текущий момент мы ремонтируем форсунки Common Rail системы BOSCH</blockquote>""",

        "products": """<b>📚 СПРАВОЧНИК ФОРСУНОК</b>
<blockquote expandable>Здесь вы найдете техническую информацию по различным типам форсунок Common Rail</blockquote>""",

        "delivery": """<b>🚚 БЕСПЛАТНАЯ ДОСТАВКА ПО ВСЕЙ РОССИИ 🚚</b>
<blockquote expandable>Мы заберем и доставим ваши форсунки абсолютно бесплатно!</blockquote>""",

        "contacts": """<b>📞 КОНТАКТНАЯ ИНФОРМАЦИЯ RE:DIESEL 📞</b>
<blockquote expandable>Свяжитесь с нами удобным способом:</blockquote>"""
    }


def save_texts(texts):
    try:
        with open(TEXTS_FILE, 'w', encoding='utf-8') as f:
            json.dump(texts, f, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        logger.error(f"Ошибка сохранения текстов: {e}")
        return False


# Функции для работы с товарами
def load_products():
    try:
        if os.path.exists(PRODUCTS_FILE):
            with open(PRODUCTS_FILE, 'r', encoding='utf-8') as f:
                products = json.load(f)
                # Добавляем ID для старых товаров, если их нет
                for product in products:
                    if 'id' not in product:
                        product['id'] = random.randint(100000, 999999)
                return products
    except Exception as e:
        logger.error(f"Ошибка загрузки товаров: {e}")
    return []


def save_products(products):
    try:
        with open(PRODUCTS_FILE, 'w', encoding='utf-8') as f:
            json.dump(products, f, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        logger.error(f"Ошибка сохранения товаров: {e}")
        return False


def find_product_by_id(product_id):
    """Найти товар по ID"""
    products = load_products()
    for product in products:
        if product.get('id') == product_id:
            return product
    return None


# Создание папок
def create_dirs():
    os.makedirs(LOGOS_DIR, exist_ok=True)
    os.makedirs(PRODUCT_FILES_DIR, exist_ok=True)
    os.makedirs(PRODUCT_IMAGES_DIR, exist_ok=True)


# Клавиатура главного меню
def get_main_menu():
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🏢 О НАС", callback_data="about"),
                InlineKeyboardButton(text="🎁 АКЦИИ", callback_data="promo")
            ],
            [
                InlineKeyboardButton(text="💎 ЦЕНЫ", callback_data="prices"),
                InlineKeyboardButton(text="📚 СПРАВОЧНИК", callback_data="products")
            ],
            [
                InlineKeyboardButton(text="🚚 ДОСТАВКА", callback_data="delivery"),
                InlineKeyboardButton(text="📞 КОНТАКТЫ", callback_data="contacts")
            ]
        ]
    )
    return keyboard


# Клавиатура админ-панели
def get_admin_keyboard():
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="📝 РЕДАКТИРОВАТЬ ТЕКСТЫ", callback_data="edit_texts")],
            [InlineKeyboardButton(text="🛍️ УПРАВЛЕНИЕ ТОВАРАМИ", callback_data="manage_products")],
            [InlineKeyboardButton(text="📊 СТАТИСТИКА", callback_data="view_stats")],
            [InlineKeyboardButton(text="🔙 ГЛАВНОЕ МЕНЮ", callback_data="main_menu")]
        ]
    )
    return keyboard


# Клавиатура управления текстами
def get_texts_keyboard():
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🏢 Текст 'О НАС'", callback_data="edit_about")],
            [InlineKeyboardButton(text="🎁 Текст 'АКЦИИ'", callback_data="edit_promo")],
            [InlineKeyboardButton(text="💎 Текст 'ЦЕНЫ'", callback_data="edit_prices")],
            [InlineKeyboardButton(text="📚 Текст 'СПРАВОЧНИК'", callback_data="edit_products")],
            [InlineKeyboardButton(text="🚚 Текст 'ДОСТАВКА'", callback_data="edit_delivery")],
            [InlineKeyboardButton(text="📞 Текст 'КОНТАКТЫ'", callback_data="edit_contacts")],
            [InlineKeyboardButton(text="🔙 В АДМИНКУ", callback_data="admin_panel")]
        ]
    )
    return keyboard


# Клавиатура управления товарами
def get_products_management_keyboard():
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="➕ ДОБАВИТЬ ТОВАР", callback_data="add_product")],
            [InlineKeyboardButton(text="📋 СПИСОК ТОВАРОВ", callback_data="list_products")],
            [InlineKeyboardButton(text="❌ УДАЛИТЬ ТОВАР", callback_data="delete_products")],
            [InlineKeyboardButton(text="🔙 В АДМИНКУ", callback_data="admin_panel")]
        ]
    )
    return keyboard


# Клавиатура со списком товаров для пользователей (с пагинацией)
def get_products_keyboard(page=0, search_query=None):
    # Сортируем товары по числовому значению номера
    products = sorted(load_products(), key=numeric_sort_key)

    # Применяем поиск если есть запрос
    if search_query:
        products = [p for p in products if search_query.lower() in p['name'].lower()]

    items_per_page = 10
    start_idx = page * items_per_page
    end_idx = start_idx + items_per_page

    total_pages = (len(products) + items_per_page - 1) // items_per_page

    keyboard = InlineKeyboardMarkup(inline_keyboard=[])

    # Добавляем товары текущей страницы
    for i in range(start_idx, min(end_idx, len(products))):
        product = products[i]
        # Отображаем номер и название товара
        display_name = f"{product['name']}".strip()
        keyboard.inline_keyboard.append([
            InlineKeyboardButton(text=display_name, callback_data=f"product_{product['id']}")
        ])

    # Добавляем кнопки пагинации
    pagination_buttons = []
    if page > 0:
        pagination_buttons.append(
            InlineKeyboardButton(text="⬅️ Назад", callback_data=f"products_page_{page - 1}_{search_query or ''}"))

    if end_idx < len(products):
        pagination_buttons.append(
            InlineKeyboardButton(text="Вперед ➡️", callback_data=f"products_page_{page + 1}_{search_query or ''}"))

    if pagination_buttons:
        keyboard.inline_keyboard.append(pagination_buttons)

    # Добавляем кнопку поиска
    keyboard.inline_keyboard.append([
        InlineKeyboardButton(text="🔍 Поиск форсунки", callback_data="search_products")
    ])

    # Добавляем кнопку "К ТОВАРАМ" после поиска
    if search_query:
        keyboard.inline_keyboard.append([
            InlineKeyboardButton(text="📚 К ТОВАРАМ", callback_data="products")
        ])

    keyboard.inline_keyboard.append([
        InlineKeyboardButton(text="🔙 ГЛАВНОЕ МЕНЮ", callback_data="main_menu")
    ])

    return keyboard, len(products), page, total_pages


# Клавиатура для выбора товара для редактирования
def get_edit_products_keyboard():
    products = sorted(load_products(), key=numeric_sort_key)
    keyboard = InlineKeyboardMarkup(inline_keyboard=[])

    for product in products:
        display_name = f"{product.get('number', '')} {product['name']}".strip()
        keyboard.inline_keyboard.append([
            InlineKeyboardButton(text=display_name, callback_data=f"edit_product_{product['id']}")
        ])

    keyboard.inline_keyboard.append([
        InlineKeyboardButton(text="🔙 НАЗАД", callback_data="manage_products")
    ])

    return keyboard


# Клавиатура для выбора товара для удаления
def get_delete_products_keyboard():
    products = sorted(load_products(), key=numeric_sort_key)
    keyboard = InlineKeyboardMarkup(inline_keyboard=[])

    for product in products:
        display_name = f"{product.get('number', '')} {product['name']}".strip()
        keyboard.inline_keyboard.append([
            InlineKeyboardButton(text=display_name, callback_data=f"delete_product_{product['id']}")
        ])

    keyboard.inline_keyboard.append([
        InlineKeyboardButton(text="🔙 НАЗАД", callback_data="manage_products")
    ])

    return keyboard


# Клавиатура для детальной страницы товара
def get_product_detail_keyboard(product_id):
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="📥 СКАЧАТЬ ТЕСТ-ПЛАН", callback_data=f"download_{product_id}")],
            [InlineKeyboardButton(text="🔙 К ТОВАРАМ", callback_data="products")],
            [InlineKeyboardButton(text="🔙 ГЛАВНОЕ МЕНЮ", callback_data="main_menu")]
        ]
    )
    return keyboard


# Функция для обновления меню
async def update_menu_message(chat_id: int, photo_path: str, caption: str, reply_markup: InlineKeyboardMarkup):
    try:
        if os.path.exists(photo_path):
            photo = FSInputFile(photo_path)
            message = await bot.send_photo(
                chat_id=chat_id,
                photo=photo,
                caption=caption,
                reply_markup=reply_markup,
                parse_mode="HTML"
            )
        else:
            message = await bot.send_message(
                chat_id=chat_id,
                text=caption,
                reply_markup=reply_markup,
                parse_mode="HTML"
            )

        if chat_id in user_menu_messages:
            try:
                await bot.delete_message(chat_id, user_menu_messages[chat_id])
            except Exception as e:
                logger.warning(f"Не удалось удалить старое меню: {e}")

        user_menu_messages[chat_id] = message.message_id
        return message.message_id

    except Exception as e:
        logger.error(f"Ошибка при обновлении меню: {e}")
        return None


# ==================== СОСТОЯНИЯ FSM ====================

class ProductStates(StatesGroup):
    waiting_for_number = State()  # Новое состояние для номера товара
    waiting_for_name = State()
    waiting_for_description = State()
    waiting_for_brand = State()
    waiting_for_image = State()
    waiting_for_file = State()


class EditProductStates(StatesGroup):
    waiting_for_number = State()
    waiting_for_name = State()
    waiting_for_description = State()
    waiting_for_brand = State()
    waiting_for_image = State()
    waiting_for_file = State()


class TextEditStates(StatesGroup):
    waiting_for_text = State()


class SearchStates(StatesGroup):
    waiting_for_query = State()


# ==================== ОСНОВНЫЕ ОБРАБОТЧИКИ ====================

@dp.message(Command("start"))
async def send_welcome(message: types.Message):
    texts = load_texts()
    welcome_text = """<b>⚡️ RE:DIESEL - ЦЕХ ПО РЕМОНТУ ТОПЛИВНЫХ ФОРСУНОК COMMON RAIL BOSCH ⚡️</b>

<blockquote expandable>🎯 ПРОФЕССИОНАЛЬНЫЙ РЕМОНТ ФОРСУНОК С ГАРАНТИЕЙ 6 МЕСЯЦЕВ</blockquote>"""

    start_photo_path = os.path.join(LOGOS_DIR, "START.jpg")
    await update_menu_message(message.chat.id, start_photo_path, welcome_text, get_main_menu())


@dp.message(Command("admin"))
async def admin_command(message: types.Message):
    if not is_admin(message.from_user.id):
        await message.answer("❌ У вас нет доступа к админ-панели")
        return

    admin_text = """<b>🛠️ АДМИН-ПАНЕЛЬ RE:DIESEL</b>

<blockquote expandable>Управление контентом и товарами</blockquote>"""

    admin_photo_path = os.path.join(LOGOS_DIR, "ADMIN.jpg")
    await update_menu_message(message.chat.id, admin_photo_path, admin_text, get_admin_keyboard())


# ==================== ОСНОВНЫЕ РАЗДЕЛЫ (с загрузкой текстов) ====================

@dp.callback_query(F.data == "about")
async def about_handler(callback: types.CallbackQuery):
    update_section_stats("about")
    texts = load_texts()
    about_photo_path = os.path.join(LOGOS_DIR, "О НАС.jpg")
    await update_menu_message(callback.message.chat.id, about_photo_path, texts["about"], get_main_menu())
    await callback.answer()


@dp.callback_query(F.data == "promo")
async def promo_handler(callback: types.CallbackQuery):
    update_section_stats("promo")
    texts = load_texts()
    promo_photo_path = os.path.join(LOGOS_DIR, "АКЦИИ.jpg")
    await update_menu_message(callback.message.chat.id, promo_photo_path, texts["promo"], get_main_menu())
    await callback.answer()


@dp.callback_query(F.data == "prices")
async def prices_handler(callback: types.CallbackQuery):
    update_section_stats("prices")
    texts = load_texts()
    prices_photo_path = os.path.join(LOGOS_DIR, "ЦЕНЫ.jpg")
    await update_menu_message(callback.message.chat.id, prices_photo_path, texts["prices"], get_main_menu())
    await callback.answer()


@dp.callback_query(F.data == "products")
async def products_handler(callback: types.CallbackQuery):
    update_section_stats("products")
    texts = load_texts()
    # Сортируем товары по числовому значению номера
    products = sorted(load_products(), key=numeric_sort_key)

    # Используем get() для безопасного доступа к ключу
    products_base_text = texts.get("products",
                                   "📚 <b>СПРАВОЧНИК ФОРСУНОК</b>\n\n<blockquote expandable>Здесь вы найдете техническую информацию по различным типам форсунок Common Rail</blockquote>")

    if not products:
        products_text = products_base_text + "\n\n<blockquote expandable>На данный момент товары отсутствуют</blockquote>"
        products_photo_path = os.path.join(LOGOS_DIR, "СПРАВОЧНИК.jpg")
        await update_menu_message(callback.message.chat.id, products_photo_path, products_text, get_main_menu())
    else:
        products_text = products_base_text + ""
        products_photo_path = os.path.join(LOGOS_DIR, "СПРАВОЧНИК.jpg")
        keyboard, total_count, current_page, total_pages = get_products_keyboard()

        # Добавляем информацию о пагинации
        if total_pages > 1:
            products_text += f"\n\nСтраница {current_page + 1} из {total_pages} (всего товаров: {total_count})"

        await update_menu_message(callback.message.chat.id, products_photo_path, products_text, keyboard)

    await callback.answer()


# Обработчик пагинации товаров
@dp.callback_query(F.data.startswith("products_page_"))
async def products_page_handler(callback: types.CallbackQuery):
    try:
        parts = callback.data.split("_")
        page = int(parts[2])
        search_query = parts[3] if len(parts) > 3 else None

        if search_query == "None":
            search_query = None

        texts = load_texts()
        products_base_text = texts.get("products",
                                       "📚 <b>СПРАВОЧНИК ФОРСУНОК</b>\n\n<blockquote expandable>Здесь вы найдете техническую информацию по различным типам форсунок Common Rail</blockquote>")
        products_text = products_base_text + "\n\n<blockquote expandable>Выберите товар для подробной информации:</blockquote>"
        products_photo_path = os.path.join(LOGOS_DIR, "СПРАВОЧНИК.jpg")
        keyboard, total_count, current_page, total_pages = get_products_keyboard(page, search_query)

        # Добавляем информацию о пагинации
        if total_pages > 1:
            products_text += f"\n\nСтраница {current_page + 1} из {total_pages} (всего товаров: {total_count})"

        if search_query:
            products_text += f"\n\n🔍 Результаты поиска по запросу: '{search_query}'"

        await update_menu_message(callback.message.chat.id, products_photo_path, products_text, keyboard)
    except Exception as e:
        logger.error(f"Ошибка в пагинации: {e}")
        await callback.answer("❌ Ошибка при загрузке страницы")
    await callback.answer()


# Обработчик поиска товаров
@dp.callback_query(F.data == "search_products")
async def search_products_handler(callback: types.CallbackQuery, state: FSMContext):
    await state.set_state(SearchStates.waiting_for_query)
    await update_menu_message(
        chat_id=callback.message.chat.id,
        photo_path="",  # несуществующий путь, чтобы отправить текст
        caption="🔍 <b>ПОИСК ФОРСУНКИ</b>\n\nВведите артикул форсунки для поиска:",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="🔙 ОТМЕНА", callback_data="products")]
            ]
        )
    )
    await callback.answer()


# Обработчик ввода запроса для поиска
@dp.message(SearchStates.waiting_for_query)
async def process_search_query(message: types.Message, state: FSMContext):
    search_query = message.text.strip()
    if not search_query:
        await message.answer("❌ Введите текст для поиска")
        return

    await state.clear()

    texts = load_texts()
    products_base_text = texts.get("products",
                                   "📚 <b>СПРАВОЧНИК ФОРСУНОК</b>\n\n<blockquote expandable>Здесь вы найдете техническую информацию по различным типам форсунок Common Rail</blockquote>")
    products_text = products_base_text + f"\n\n🔍 <b>Результаты поиска по запросу:</b> '{search_query}'"
    products_photo_path = os.path.join(LOGOS_DIR, "СПРАВОЧНИК.jpg")
    keyboard, total_count, current_page, total_pages = get_products_keyboard(0, search_query)

    if total_count == 0:
        products_text += "\n\n❌ Товары не найдены"
        # Создаем клавиатуру с кнопками для навигации
        keyboard = InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="📚 К ТОВАРАМ", callback_data="products")],
                [InlineKeyboardButton(text="🔍 ПОИСК ФОРСУНКИ", callback_data="search_products")],
                [InlineKeyboardButton(text="🔙 ГЛАВНОЕ МЕНЮ", callback_data="main_menu")]
            ]
        )

    await update_menu_message(message.chat.id, products_photo_path, products_text, keyboard)


@dp.callback_query(F.data == "delivery")
async def delivery_handler(callback: types.CallbackQuery):
    update_section_stats("delivery")
    texts = load_texts()
    delivery_photo_path = os.path.join(LOGOS_DIR, "ДОСТАВКА.jpg")
    await update_menu_message(callback.message.chat.id, delivery_photo_path, texts["delivery"], get_main_menu())
    await callback.answer()


@dp.callback_query(F.data == "contacts")
async def contacts_handler(callback: types.CallbackQuery):
    update_section_stats("contacts")
    texts = load_texts()
    contacts_photo_path = os.path.join(LOGOS_DIR, "CONTACTS.jpg")
    await update_menu_message(callback.message.chat.id, contacts_photo_path, texts["contacts"], get_main_menu())
    await callback.answer()


@dp.callback_query(F.data == "main_menu")
async def main_menu_handler(callback: types.CallbackQuery):
    menu_text = """<b>⚡️ ГЛАВНОЕ МЕНЮ RE:DIESEL ⚡️</b>
<blockquote expandable>Выберите нужный раздел:</blockquote>"""
    menu_photo_path = os.path.join(LOGOS_DIR, "START.jpg")
    await update_menu_message(callback.message.chat.id, menu_photo_path, menu_text, get_main_menu())
    await callback.answer()


# ==================== ОБРАБОТЧИК ДЕТАЛЕЙ ТОВАРА ====================

@dp.callback_query(F.data.startswith("product_"))
async def product_detail_handler(callback: types.CallbackQuery):
    product_id = int(callback.data.split("_")[1])
    product = find_product_by_id(product_id)

    if not product:
        await callback.answer("❌ Товар не найден")
        return

    # Обновляем статистику просмотра товара
    update_product_stats(product_id)

    # Формируем текст товара
    product_text = f"<b>{product['name']}</b>\n\n"
    if product.get('number'):
        product_text += f"<b>Номер:</b> {product['number']}\n"
    product_text += f"<b>Марка:</b> {product.get('brand', 'Не указана')}\n\n"
    product_text += f"<b>Описание:</b>\n{product['description']}"

    # Отправляем фото товара если есть
    if product.get('image_path') and os.path.exists(product['image_path']):
        photo = FSInputFile(product['image_path'])
        await bot.send_photo(
            chat_id=callback.message.chat.id,
            photo=photo,
            caption=product_text,
            reply_markup=get_product_detail_keyboard(product_id),
            parse_mode="HTML"
        )
    else:
        await bot.send_message(
            chat_id=callback.message.chat.id,
            text=product_text,
            reply_markup=get_product_detail_keyboard(product_id),
            parse_mode="HTML"
        )

    await callback.answer()


# ==================== ОБРАБОТЧИК СКАЧИВАНИЯ ФАЙЛА ====================

@dp.callback_query(F.data.startswith("download_"))
async def download_file_handler(callback: types.CallbackQuery):
    product_id = int(callback.data.split("_")[1])
    product = find_product_by_id(product_id)

    if not product:
        await callback.answer("❌ Товар не найден")
        return

    # Обновляем статистику скачиваний
    update_download_stats(product_id)

    if product.get('file_path') and os.path.exists(product['file_path']):
        file = FSInputFile(product['file_path'])
        await bot.send_document(
            chat_id=callback.from_user.id,
            document=file,
            caption=f"Файл для товара: {product['name']}"
        )
        await callback.answer("📥 Файл отправлен!")
    else:
        await callback.answer("❌ Файл не найден", show_alert=True)


# ==================== АДМИН-ПАНЕЛЬ ====================

@dp.callback_query(F.data == "admin_panel")
async def admin_panel_handler(callback: types.CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Нет доступа")
        return
    admin_text = """<b>🛠️ АДМИН-ПАНЕЛЬ RE:DIESEL</b>
<blockquote expandable>Управление контентом и товарами</blockquote>"""
    admin_photo_path = os.path.join(LOGOS_DIR, "ADMIN.jpg")
    await update_menu_message(callback.message.chat.id, admin_photo_path, admin_text, get_admin_keyboard())
    await callback.answer()


# ==================== СТАТИСТИКА ====================

@dp.callback_query(F.data == "view_stats")
async def view_stats_handler(callback: types.CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Нет доступа")
        return

    stats_summary = get_stats_summary()

    await callback.message.edit_text(
        stats_summary,
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="🔄 ОБНОВИТЬ", callback_data="view_stats")],
                [InlineKeyboardButton(text="🔙 В АДМИНКУ", callback_data="admin_panel")]
            ]
        )
    )
    await callback.answer()


# ==================== РЕДАКТИРОВАНИЕ ТЕКСТОВ ====================

@dp.callback_query(F.data == "edit_texts")
async def edit_texts_handler(callback: types.CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Нет доступа")
        return
    texts = load_texts()
    texts_info = f"""<b>📝 РЕДАКТИРОВАНИЕ ТЕКСТОВ</b>

<blockquote expandable>Выберите раздел для редактирования:</blockquote>

<pre>🏢 О НАС: {len(texts['about'])} символов</pre>
<pre>🎁 АКЦИИ: {len(texts['promo'])} символов</pre>
<pre>💎 ЦЕНЫ: {len(texts['prices'])} символов</pre>
<pre>📚 СПРАВОЧНИК: {len(texts['products'])} символов</pre>
<pre>🚚 ДОСТАВКА: {len(texts['delivery'])} символов</pre>
<pre>📞 КОНТАКТЫ: {len(texts['contacts'])} символов</pre>

<b>💡 Подсказка по форматированию:</b>
- <b>Жирный текст</b>: **жирный текст**
- <i>Курсив</i>: *курсивный текст*  
- <u>Подчеркнутый</u>: __подчеркнутый текст__
- 🔗 Ссылка: [текст ссылки](https://example.com)
- ❗ Цитата: !!цитата текста!!"""

    await update_menu_message(callback.message.chat.id, os.path.join(LOGOS_DIR, "ADMIN.jpg"), texts_info,
                              get_texts_keyboard())
    await callback.answer()

# Обработчик ввода нового текста
@dp.message(TextEditStates.waiting_for_text)
async def process_new_text(message: types.Message, state: FSMContext):
    data = await state.get_data()
    text_type = data["text_type"]

    # Форматируем текст: заменяем !!текст!! на цитаты
    formatted_text = format_text_with_quotes(message.text)

    texts = load_texts()
    texts[text_type] = formatted_text

    if save_texts(texts):
        await message.answer("✅ Текст успешно обновлен!", reply_markup=get_texts_keyboard())
    else:
        await message.answer("❌ Ошибка при сохранении текста", reply_markup=get_texts_keyboard())

    await state.clear()


# Отмена редактирования текста
@dp.callback_query(F.data == "cancel_edit")
async def cancel_text_edit(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    await edit_texts_handler(callback)


# ==================== УПРАВЛЕНИЕ ТОВАРАМИ ====================

@dp.callback_query(F.data == "manage_products")
async def manage_products_handler(callback: types.CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Нет доступа")
        return

    products = sorted(load_products(), key=numeric_sort_key)
    products_info = f"""<b>🛍️ УПРАВЛЕНИЕ ТОВАРАМИ</b>

<blockquote expandable>Всего товаров: {len(products)}</blockquote>"""

    await update_menu_message(callback.message.chat.id, os.path.join(LOGOS_DIR, "ADMIN.jpg"), products_info,
                              get_products_management_keyboard())
    await callback.answer()


# Добавление товара - начало
@dp.callback_query(F.data == "add_product")
async def add_product_start(callback: types.CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Нет доступа")
        return

    await state.set_state(ProductStates.waiting_for_number)
    await callback.message.edit_text(
        "🔢 <b>Введите номер товара (только цифры):</b>\n\n"
        "Этот номер будет использоваться для сортировки товаров.",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text="🔙 ОТМЕНА", callback_data="cancel_add")]]
        )
    )
    await callback.answer()


# Обработчики состояний добавления товара
@dp.message(ProductStates.waiting_for_number)
async def process_product_number(message: types.Message, state: FSMContext):
    number = message.text.strip()

    # Проверяем, что введены только цифры
    if not number.isdigit():
        await message.answer(
            "❌ <b>Номер товара должен содержать только цифры!</b>\n\nПожалуйста, введите номер товара (только цифры):",
            parse_mode="HTML")
        return

    await state.update_data(number=number)
    await state.set_state(ProductStates.waiting_for_name)
    await message.answer("📝 <b>Введите название товара (текстовая часть):</b>\n\nЭта часть не влияет на сортировку.",
                         parse_mode="HTML")


@dp.message(ProductStates.waiting_for_name)
async def process_product_name(message: types.Message, state: FSMContext):
    name = message.text.strip()
    data = await state.get_data()
    number = data.get('number', '')

    # Сохраняем полное название как комбинацию номера и текста
    full_name = f"{number} {name}"

    await state.update_data(name=full_name, display_name=name)
    await state.set_state(ProductStates.waiting_for_description)
    await message.answer("📄 Введите описание товара:")


@dp.message(ProductStates.waiting_for_description)
async def process_product_description(message: types.Message, state: FSMContext):
    await state.update_data(description=message.text)
    await state.set_state(ProductStates.waiting_for_brand)
    await message.answer("🏷️ Введите марку товара (например: BOSCH, DELPHI):")


@dp.message(ProductStates.waiting_for_brand)
async def process_product_brand(message: types.Message, state: FSMContext):
    await state.update_data(brand=message.text)
    await state.set_state(ProductStates.waiting_for_image)
    await message.answer("🖼️ Отправьте фото товара (или любой текст чтобы пропустить):")


@dp.message(ProductStates.waiting_for_image)
async def process_product_image(message: types.Message, state: FSMContext):
    product_data = await state.get_data()

    # Обработка фото
    image_path = ""
    if message.photo:
        photo = message.photo[-1]
        file_id = photo.file_id
        file = await bot.get_file(file_id)
        file_path = file.file_path

        image_path = f"{PRODUCT_IMAGES_DIR}/{file_id}.jpg"
        await bot.download_file(file_path, image_path)

    await state.update_data(image_path=image_path)
    await state.set_state(ProductStates.waiting_for_file)

    await message.answer(
        "📎 Хотите приложить файл к товару? (техническая документация, инструкция и т.д.)\nОтправьте файл или любой текст чтобы пропустить:")


@dp.message(ProductStates.waiting_for_file)
async def process_product_file(message: types.Message, state: FSMContext):
    product_data = await state.get_data()

    # Обработка файла
    file_path = ""
    file_name = ""
    if message.document:
        file_id = message.document.file_id
        file = await bot.get_file(file_id)
        file_path_server = file.file_path

        file_name = message.document.file_name
        file_path = f"{PRODUCT_FILES_DIR}/{file_id}_{file_name}"
        await bot.download_file(file_path_server, file_path)

    # Создаем объект товара
    product = {
        "id": random.randint(100000, 999999),
        "number": product_data["number"],
        "name": product_data["name"],
        "description": product_data["description"],
        "brand": product_data["brand"],
        "image_path": product_data["image_path"],
        "file_path": file_path,
        "file_name": file_name
    }

    # Добавляем товар в список
    products = load_products()
    products.append(product)

    if save_products(products):
        await message.answer(
            f"✅ Товар успешно добавлен!\n\n"
            f"<b>Номер:</b> {product['number']}\n"
            f"<b>Название:</b> {product['name']}\n"
            f"<b>Марка:</b> {product['brand']}\n"
            f"<b>Файл:</b> {product['file_name'] if product['file_name'] else 'Не приложен'}",
            parse_mode="HTML",
            reply_markup=get_products_management_keyboard()
        )
    else:
        await message.answer("❌ Ошибка при сохранении товара", reply_markup=get_products_management_keyboard())

    await state.clear()


# Отмена добавления товара
@dp.callback_query(F.data == "cancel_add")
async def cancel_add_product(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    await manage_products_handler(callback)


# Список товаров
@dp.callback_query(F.data == "list_products")
async def list_products(callback: types.CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Нет доступа")
        return

    products = sorted(load_products(), key=numeric_sort_key)

    if not products:
        text = "📦 Список товаров пуст"
    else:
        text = "📦 <b>СПИСОК ТОВАРОВ (отсортировано по номеру):</b>\n\n"
        for i, product in enumerate(products, 1):
            text += f"{i}. <b>{product['name']}</b>\n"
            text += f"   Номер: {product.get('number', 'Не указан')}\n"
            text += f"   Марка: {product.get('brand', 'Не указана')}\n"
            text += f"   Файл: {product.get('file_name', 'Нет')}\n"
            text += f"   Описание: {product['description'][:50]}...\n\n"

    await callback.message.edit_text(
        text,
        reply_markup=get_products_management_keyboard(),
        parse_mode="HTML"
    )
    await callback.answer()


# ==================== РЕДАКТИРОВАНИЕ ТОВАРОВ ====================

@dp.callback_query(F.data == "edit_products")
async def edit_products_handler(callback: types.CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Нет доступа")
        return

    products = sorted(load_products(), key=numeric_sort_key)

    if not products:
        await callback.message.edit_text(
            "❌ Нет товаров для редактирования",
            reply_markup=get_products_management_keyboard()
        )
        return

    await callback.message.edit_text(
        "📝 <b>Выберите товар для редактирования:</b>",
        parse_mode="HTML",
        reply_markup=get_edit_products_keyboard()
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("edit_product_"))
async def edit_product_selected(callback: types.CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Нет доступа")
        return

    product_id = int(callback.data.split("_")[2])
    product = find_product_by_id(product_id)

    if not product:
        await callback.answer("❌ Товар не найден")
        return

    await state.update_data(product_id=product_id, product=product)
    await state.set_state(EditProductStates.waiting_for_number)

    await callback.message.edit_text(
        f"📝 <b>Редактирование товара:</b> {product['name']}\n\n"
        f"Текущий номер: <b>{product.get('number', 'Не указан')}</b>\n\n"
        "Введите новый номер (только цифры, или отправьте '-' чтобы оставить текущий):",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text="🔙 ОТМЕНА", callback_data="cancel_edit_product")]]
        )
    )
    await callback.answer()


@dp.message(EditProductStates.waiting_for_number)
async def process_edit_number(message: types.Message, state: FSMContext):
    data = await state.get_data()
    product_id = data["product_id"]
    product = data["product"]

    new_number = message.text.strip()

    if new_number != "-":
        # Проверяем, что введены только цифры
        if not new_number.isdigit():
            await message.answer(
                "❌ <b>Номер товара должен содержать только цифры!</b>\n\nПожалуйста, введите номер товара (только цифры):",
                parse_mode="HTML")
            return

        # Обновляем номер
        product["number"] = new_number

    await state.update_data(product=product)
    await state.set_state(EditProductStates.waiting_for_name)

    # Извлекаем текстовую часть из текущего названия
    current_name = product["name"]
    if product.get('number'):
        # Удаляем номер из названия чтобы получить текстовую часть
        text_part = current_name.replace(product['number'], '').strip()
    else:
        text_part = current_name

    await message.answer(
        f"Текущее название (текстовая часть): {text_part}\n\n"
        "Введите новое название (текстовая часть, или отправьте '-' чтобы оставить текущее):"
    )


@dp.message(EditProductStates.waiting_for_name)
async def process_edit_name(message: types.Message, state: FSMContext):
    data = await state.get_data()
    product_id = data["product_id"]
    product = data["product"]

    if message.text != "-":
        # Обновляем название
        number = product.get('number', '')
        product["name"] = f"{number} {message.text}".strip()

    await state.update_data(product=product)
    await state.set_state(EditProductStates.waiting_for_description)

    await message.answer(
        f"Текущее описание: {product['description']}\n\n"
        "Введите новое описание (или отправьте '-' чтобы оставить текущее):"
    )


@dp.message(EditProductStates.waiting_for_description)
async def process_edit_description(message: types.Message, state: FSMContext):
    data = await state.get_data()
    product_id = data["product_id"]
    product = data["product"]

    if message.text != "-":
        product["description"] = message.text

    await state.update_data(product=product)
    await state.set_state(EditProductStates.waiting_for_brand)

    await message.answer(
        f"Текущая марка: {product.get('brand', 'Не указана')}\n\n"
        "Введите новую марку (или отправьте '-' чтобы оставить текущую):"
    )


@dp.message(EditProductStates.waiting_for_brand)
async def process_edit_brand(message: types.Message, state: FSMContext):
    data = await state.get_data()
    product_id = data["product_id"]
    product = data["product"]

    if message.text != "-":
        product["brand"] = message.text

    await state.update_data(product=product)
    await state.set_state(EditProductStates.waiting_for_image)

    await message.answer("🖼️ Отправьте новое фото товара (или любой текст чтобы оставить текущее):")


@dp.message(EditProductStates.waiting_for_image)
async def process_edit_image(message: types.Message, state: FSMContext):
    data = await state.get_data()
    product_id = data["product_id"]
    product = data["product"]

    # Обработка нового фото
    if message.photo:
        # Удаляем старое фото если оно есть
        if product.get('image_path') and os.path.exists(product['image_path']):
            try:
                os.remove(product['image_path'])
            except Exception as e:
                logger.warning(f"Не удалось удалить старое фото: {e}")

        # Сохраняем новое фото
        photo = message.photo[-1]
        file_id = photo.file_id
        file = await bot.get_file(file_id)
        file_path = file.file_path

        image_path = f"{PRODUCT_IMAGES_DIR}/{file_id}.jpg"
        await bot.download_file(file_path, image_path)
        product["image_path"] = image_path

    await state.update_data(product=product)
    await state.set_state(EditProductStates.waiting_for_file)

    await message.answer("📎 Отправьте новый файл для товара (или любой текст чтобы оставить текущий):")


@dp.message(EditProductStates.waiting_for_file)
async def process_edit_file(message: types.Message, state: FSMContext):
    data = await state.get_data()
    product_id = data["product_id"]
    product = data["product"]

    # Обработка нового файла
    if message.document:
        # Удаляем старый файл если он есть
        if product.get('file_path') and os.path.exists(product['file_path']):
            try:
                os.remove(product['file_path'])
            except Exception as e:
                logger.warning(f"Не удалось удалить старый файл: {e}")

        # Сохраняем новый файл
        file_id = message.document.file_id
        file = await bot.get_file(file_id)
        file_path_server = file.file_path

        file_name = message.document.file_name
        file_path = f"{PRODUCT_FILES_DIR}/{file_id}_{file_name}"
        await bot.download_file(file_path_server, file_path)
        product["file_path"] = file_path
        product["file_name"] = file_name

    # Сохраняем изменения в списке товаров
    products = load_products()
    for i, p in enumerate(products):
        if p.get('id') == product_id:
            products[i] = product
            break

    # Сохраняем изменения
    if save_products(products):
        await message.answer(
            f"✅ Товар успешно обновлен!\n\n"
            f"<b>Номер:</b> {product.get('number', 'Не указан')}\n"
            f"<b>Название:</b> {product['name']}\n"
            f"<b>Марка:</b> {product.get('brand', 'Не указана')}\n"
            f"<b>Файл:</b> {product.get('file_name', 'Не приложен')}",
            parse_mode="HTML",
            reply_markup=get_products_management_keyboard()
        )
    else:
        await message.answer("❌ Ошибка при сохранении товара", reply_markup=get_products_management_keyboard())

    await state.clear()


@dp.callback_query(F.data == "cancel_edit_product")
async def cancel_edit_product(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    await edit_products_handler(callback)


# ==================== УДАЛЕНИЕ ТОВАРОВ ====================

@dp.callback_query(F.data == "delete_products")
async def delete_products_handler(callback: types.CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Нет доступа")
        return

    products = sorted(load_products(), key=numeric_sort_key)

    if not products:
        await callback.message.edit_text(
            "❌ Нет товаров для удаления",
            reply_markup=get_products_management_keyboard()
        )
        return

    await callback.message.edit_text(
        "🗑️ <b>Выберите товар для удаления:</b>",
        parse_mode="HTML",
        reply_markup=get_delete_products_keyboard()
    )
    await callback.answer()

@dp.callback_query(F.data.startswith("edit_"))
async def edit_text_start(callback: types.CallbackQuery, state: FSMContext):
    try:
        if not is_admin(callback.from_user.id):
            await callback.answer("❌ Нет доступа")
            return

        text_type = callback.data.replace("edit_", "")
        texts = load_texts()

        # Проверяем, что text_type есть в texts
        if text_type not in texts:
            await callback.answer("❌ Неизвестный тип текста")
            return

        await state.update_data(text_type=text_type)
        await state.set_state(TextEditStates.waiting_for_text)

        text_names = {
            "about": "О НАС",
            "promo": "АКЦИИ",
            "prices": "ЦЕНЫ",
            "products": "СПРАВОЧНИК",
            "delivery": "ДОСТАВКА",
            "contacts": "КОНТАКТЫ"
        }

        current_text = texts.get(text_type, "")

        await callback.message.edit_text(
            f"📝 <b>Редактирование текста '{text_names.get(text_type, text_type)}'</b>\n\n"
            f"Текущий текст:\n{current_text}\n\n"
            "Отправьте новый текст:\n\n"
            "<b>💡 Подсказка по форматированию:</b>\n"
            "- <b>Жирный текст</b>: **жирный текст**\n"
            "- <i>Курсив</i>: *курсивный текст*\n" 
            "- <u>Подчеркнутый</u>: __подчеркнутый текст__\n"
            "- 🔗 Ссылка: [текст ссылки](https://example.com)\n"
            "- ❗ Цитата: !!цитата текста!!",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[[InlineKeyboardButton(text="🔙 ОТМЕНА", callback_data="cancel_edit")]]
            )
        )
        await callback.answer()
    except Exception as e:
        logger.error(f"Ошибка в edit_text_start: {e}")
        await callback.answer("❌ Произошла ошибка при редактировании текста")
@dp.callback_query(F.data.startswith("delete_product_"))
async def delete_product_selected(callback: types.CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Нет доступа")
        return

    product_id = int(callback.data.split("_")[2])
    products = load_products()

    product = None
    for p in products:
        if p.get('id') == product_id:
            product = p
            break

    if not product:
        await callback.answer("❌ Товар не найден")
        return

    # Удаляем связанные файлы
    if product.get('image_path') and os.path.exists(product['image_path']):
        try:
            os.remove(product['image_path'])
        except Exception as e:
            logger.warning(f"Не удалось удалить фото товара: {e}")

    if product.get('file_path') and os.path.exists(product['file_path']):
        try:
            os.remove(product['file_path'])
        except Exception as e:
            logger.warning(f"Не удалось удалить файл товара: {e}")

    # Удаляем товар из списка
    products = [p for p in products if p.get('id') != product_id]

    if save_products(products):
        await callback.message.edit_text(
            f"✅ Товар <b>{product['name']}</b> успешно удален!",
            parse_mode="HTML",
            reply_markup=get_products_management_keyboard()
        )
    else:
        await callback.message.edit_text(
            "❌ Ошибка при удалении товара",
            reply_markup=get_products_management_keyboard()
        )
    await callback.answer()


# Обработчик всех остальных сообщений
@dp.message()
async def echo_handler(message: types.Message):
    menu_text = """<b>⚡️ RE:DIESEL - ПРОФЕССИОНАЛЬНЫЙ РЕМОНТ ФОРСУНОК ⚡️</b>
<blockquote expandable>Используйте меню ниже для навигации 👇</blockquote>"""
    await update_menu_message(message.chat.id, os.path.join(LOGOS_DIR, "START.jpg"), menu_text, get_main_menu())


# Запуск бота
async def main():
    create_dirs()
    logger.info("Бот RE:DIESEL запущен!")
    await dp.start_polling(bot)


if __name__ == '__main__':
    asyncio.run(main())