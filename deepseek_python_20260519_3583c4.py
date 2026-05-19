import logging
import sqlite3
import uuid
from datetime import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Конфигурация
TOKEN = '8890952667:AAEHcvB7qnPkhVXfNKlBFInN5WqrcBmXo5U'
ADMIN_IDS = [1554051346, 6103456806]
DB_NAME = 'moderator_bot.db'

# Инициализация базы данных
def init_db():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    # Таблица анкет
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS applications (
            id TEXT PRIMARY KEY,
            user_id INTEGER,
            username TEXT,
            age TEXT,
            description TEXT,
            status TEXT DEFAULT 'pending',
            admin_comment TEXT,
            created_at TIMESTAMP,
            updated_at TIMESTAMP
        )
    ''')
    
    # Таблица черного списка
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS blacklist (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            blocked_at TIMESTAMP,
            blocked_by INTEGER
        )
    ''')
    
    # Таблица шаблона анкеты
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS anketa_template (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            template_text TEXT
        )
    ''')
    
    # Вставляем дефолтный шаблон если его нет
    cursor.execute('SELECT COUNT(*) FROM anketa_template')
    if cursor.fetchone()[0] == 0:
        default_template = """📝 **Анкета кандидата в модераторы Aot:R**

1. Ваш игровой никнейм:
2. Ваш возраст:
3. Опыт модерации (если есть):
4. Почему вы хотите стать модератором?
5. Ваши сильные стороны:
6. Сколько времени готовы уделять модерации?"""
        cursor.execute('INSERT INTO anketa_template (id, template_text) VALUES (1, ?)', (default_template,))
    
    conn.commit()
    conn.close()

# Функции для работы с базой данных
def get_user_application(user_id):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM applications WHERE user_id = ? AND status != "deleted"', (user_id,))
    app = cursor.fetchone()
    conn.close()
    return app

def create_application(user_id, username, age, description):
    app_id = str(uuid.uuid4())[:8]
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute(
        'INSERT INTO applications (id, user_id, username, age, description, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)',
        (app_id, user_id, username, age, description, datetime.now(), datetime.now())
    )
    conn.commit()
    conn.close()
    return app_id

def update_application(user_id, age, description):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute(
        'UPDATE applications SET age = ?, description = ?, updated_at = ? WHERE user_id = ? AND status = "pending"',
        (age, description, datetime.now(), user_id)
    )
    conn.commit()
    conn.close()

def delete_application(user_id):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('UPDATE applications SET status = "deleted" WHERE user_id = ?', (user_id,))
    conn.commit()
    conn.close()

def get_all_applications():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM applications WHERE status = "pending" ORDER BY created_at DESC')
    apps = cursor.fetchall()
    conn.close()
    return apps

def get_application_by_id(app_id):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM applications WHERE id = ?', (app_id,))
    app = cursor.fetchone()
    conn.close()
    return app

def update_application_status(app_id, status, admin_comment=None):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    if admin_comment:
        cursor.execute(
            'UPDATE applications SET status = ?, admin_comment = ?, updated_at = ? WHERE id = ?',
            (status, admin_comment, datetime.now(), app_id)
        )
    else:
        cursor.execute(
            'UPDATE applications SET status = ?, updated_at = ? WHERE id = ?',
            (status, datetime.now(), app_id)
        )
    conn.commit()
    conn.close()

def add_to_blacklist(user_id, username, blocked_by):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute(
        'INSERT OR REPLACE INTO blacklist (user_id, username, blocked_at, blocked_by) VALUES (?, ?, ?, ?)',
        (user_id, username, datetime.now(), blocked_by)
    )
    conn.commit()
    conn.close()

def remove_from_blacklist(user_id):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('DELETE FROM blacklist WHERE user_id = ?', (user_id,))
    conn.commit()
    conn.close()

def is_blacklisted(user_id):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM blacklist WHERE user_id = ?', (user_id,))
    result = cursor.fetchone()
    conn.close()
    return result is not None

def get_blacklist():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM blacklist ORDER BY blocked_at DESC')
    users = cursor.fetchall()
    conn.close()
    return users

def get_anketa_template():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('SELECT template_text FROM anketa_template WHERE id = 1')
    template = cursor.fetchone()
    conn.close()
    return template[0] if template else ""

def update_anketa_template(new_template):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('UPDATE anketa_template SET template_text = ? WHERE id = 1', (new_template,))
    conn.commit()
    conn.close()

# Клавиатуры
def get_main_keyboard():
    keyboard = [
        [InlineKeyboardButton("📝 Моя анкета", callback_data='my_anketa')],
        [InlineKeyboardButton("📋 Мои заявки", callback_data='my_applications')],
        [InlineKeyboardButton("📊 Итоги теста", callback_data='test_results')]
    ]
    return InlineKeyboardMarkup(keyboard)

def get_admin_keyboard():
    keyboard = [
        [InlineKeyboardButton("📋 Заявки", callback_data='admin_applications')],
        [InlineKeyboardButton("🔍 Поиск кандидата по ID", callback_data='search_candidate')],
        [InlineKeyboardButton("🚫 Чёрный список", callback_data='blacklist_menu')],
        [InlineKeyboardButton("✏️ Редактировать анкетирование", callback_data='edit_template')]
    ]
    return InlineKeyboardMarkup(keyboard)

def get_anketa_management_keyboard(has_anketa):
    keyboard = []
    if has_anketa:
        keyboard.append([InlineKeyboardButton("✏️ Редактировать анкету", callback_data='edit_anketa')])
        keyboard.append([InlineKeyboardButton("🗑️ Удалить анкету", callback_data='delete_anketa')])
        keyboard.append([InlineKeyboardButton("📤 Отправить администраторам", callback_data='send_to_admins')])
    else:
        keyboard.append([InlineKeyboardButton("📝 Создать анкету", callback_data='create_anketa')])
    keyboard.append([InlineKeyboardButton("🔙 Назад", callback_data='back_to_main')])
    return InlineKeyboardMarkup(keyboard)

# Обработчики команд
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    
    if is_blacklisted(user_id):
        await update.message.reply_text("⛔ Вы заблокированы и не можете использовать бота.")
        return
    
    if user_id in ADMIN_IDS:
        await update.message.reply_text(
            "👑 Панель администратора\n\n"
            "Приветствую в программе по набору модеров в чат Aot:R",
            reply_markup=get_admin_keyboard()
        )
    else:
        await update.message.reply_text(
            "Приветствую в программе по набору модеров в чат Aot:R, "
            "вы должны будете заполнить вашу анкету.",
            reply_markup=get_main_keyboard()
        )

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    
    if is_blacklisted(user_id):
        await query.edit_message_text("⛔ Вы заблокированы и не можете использовать бота.")
        return
    
    data = query.data
    
    # Обработка кнопок пользователя
    if data == 'my_anketa':
        await show_my_anketa(query, user_id)
    elif data == 'my_applications':
        await show_my_applications(query, user_id)
    elif data == 'test_results':
        await show_test_results(query, user_id)
    elif data == 'create_anketa':
        await start_create_anketa(query)
    elif data == 'edit_anketa':
        await start_edit_anketa(query, user_id)
    elif data == 'delete_anketa':
        await delete_user_anketa(query, user_id)
    elif data == 'send_to_admins':
        await send_to_admins(query, user_id)
    elif data == 'back_to_main':
        await back_to_main(query, user_id)
    
    # Обработка кнопок администратора
    elif data == 'admin_applications':
        await show_admin_applications(query)
    elif data == 'search_candidate':
        await search_candidate_start(query)
    elif data == 'blacklist_menu':
        await show_blacklist_menu(query)
    elif data == 'edit_template':
        await edit_template_start(query)
    elif data == 'back_to_admin':
        await back_to_admin_menu(query)

async def show_my_anketa(query, user_id):
    app = get_user_application(user_id)
    
    if app:
        text = f"📝 **Ваша анкета**\n\n"
        text += f"🆔 ID: `{app[0]}`\n"
        text += f"👤 Ник: {app[2]}\n"
        text += f"🎂 Возраст: {app[3]}\n"
        text += f"📄 Описание:\n{app[4]}\n\n"
        text += f"📊 Статус: {app[5]}"
        
        keyboard = get_anketa_management_keyboard(True)
    else:
        text = "У вас пока нет анкеты. Хотите создать?"
        keyboard = get_anketa_management_keyboard(False)
    
    await query.edit_message_text(text, reply_markup=keyboard, parse_mode='Markdown')

async def show_my_applications(query, user_id):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM applications WHERE user_id = ? AND status != "deleted"', (user_id,))
    apps = cursor.fetchall()
    conn.close()
    
    if apps:
        text = "📋 **Ваши заявки:**\n\n"
        for app in apps:
            text += f"🆔 `{app[0]}` - Статус: {app[5]}\n"
    else:
        text = "У вас нет активных заявок."
    
    keyboard = [[InlineKeyboardButton("🔙 Назад", callback_data='back_to_main')]]
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode='Markdown')

async def show_test_results(query, user_id):
    app = get_user_application(user_id)
    
    if app and app[5] in ['approved', 'rejected']:
        text = f"📊 **Итоги рассмотрения заявки**\n\n"
        text += f"🆔 Заявки: `{app[0]}`\n"
        text += f"📊 Статус: {'✅ Одобрено' if app[5] == 'approved' else '❌ Отклонено'}\n"
        if app[6]:
            text += f"💬 Комментарий администратора:\n{app[6]}"
    else:
        text = "У вас пока нет рассмотренных заявок."
    
    keyboard = [[InlineKeyboardButton("🔙 Назад", callback_data='back_to_main')]]
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode='Markdown')

async def start_create_anketa(query):
    await query.edit_message_text(
        "📝 Для создания анкеты отправьте сообщение в формате:\n\n"
        "Возраст: [ваш возраст]\n"
        "О себе: [расскажите о себе и почему хотите стать модератором]\n\n"
        "Пример:\n"
        "Возраст: 20\n"
        "О себе: Люблю помогать людям, есть опыт модерации в других чатах",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад", callback_data='my_anketa')]])
    )
    context.user_data['creating_anketa'] = True

async def start_edit_anketa(query, user_id):
    await query.edit_message_text(
        "📝 Для редактирования анкеты отправьте новое сообщение в том же формате:\n\n"
        "Возраст: [ваш возраст]\n"
        "О себе: [расскажите о себе и почему хотите стать модератором]",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад", callback_data='my_anketa')]])
    )
    context.user_data['editing_anketa'] = True

async def delete_user_anketa(query, user_id):
    delete_application(user_id)
    await query.edit_message_text(
        "✅ Анкета успешно удалена!",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад", callback_data='my_anketa')]])
    )

async def send_to_admins(query, user_id):
    app = get_user_application(user_id)
    if not app:
        await query.edit_message_text(
            "❌ У вас нет анкеты для отправки!",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад", callback_data='my_anketa')]])
        )
        return
    
    # Отправляем анкету всем администраторам
    for admin_id in ADMIN_IDS:
        try:
            text = f"📨 **Новая заявка на модератора**\n\n"
            text += f"🆔 Заявки: `{app[0]}`\n"
            text += f"👤 Пользователь: @{app[2]}\n"
            text += f"🆔 Telegram ID: `{app[1]}`\n"
            text += f"🎂 Возраст: {app[3]}\n"
            text += f"📄 О себе:\n{app[4]}\n\n"
            text += f"📅 Создана: {app[7]}"
            
            keyboard = [
                [
                    InlineKeyboardButton("✅ Одобрить", callback_data=f'approve_{app[0]}'),
                    InlineKeyboardButton("❌ Отклонить", callback_data=f'reject_{app[0]}')
                ]
            ]
            await context.bot.send_message(
                admin_id, 
                text, 
                reply_markup=InlineKeyboardMarkup(keyboard),
                parse_mode='Markdown'
            )
        except Exception as e:
            logger.error(f"Ошибка отправки админу {admin_id}: {e}")
    
    await query.edit_message_text(
        "✅ Ваша анкета отправлена администраторам! Ожидайте решения.",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад", callback_data='back_to_main')]])
    )

async def back_to_main(query, user_id):
    if user_id in ADMIN_IDS:
        await query.edit_message_text(
            "👑 Панель администратора",
            reply_markup=get_admin_keyboard()
        )
    else:
        await query.edit_message_text(
            "Приветствую в программе по набору модеров в чат Aot:R, "
            "вы должны будете заполнить вашу анкету.",
            reply_markup=get_main_keyboard()
        )

# Административные функции
async def show_admin_applications(query):
    apps = get_all_applications()
    
    if apps:
        text = "📋 **Все заявки:**\n\n"
        for app in apps[:10]:  # Показываем последние 10
            text += f"🆔 `{app[0]}` - @{app[2]} - {app[5]}\n"
    else:
        text = "Нет активных заявок."
    
    keyboard = [[InlineKeyboardButton("🔙 Назад", callback_data='back_to_admin')]]
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode='Markdown')

async def search_candidate_start(query):
    await query.edit_message_text(
        "🔍 Отправьте ID заявки или Telegram ID пользователя для поиска:",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад", callback_data='back_to_admin')]])
    )
    context.user_data['searching_candidate'] = True

async def show_blacklist_menu(query):
    keyboard = [
        [InlineKeyboardButton("📋 Список заблокированных", callback_data='show_blocked')],
        [InlineKeyboardButton("🚫 Заблокировать пользователя", callback_data='block_user')],
        [InlineKeyboardButton("✅ Разблокировать пользователя", callback_data='unblock_user')],
        [InlineKeyboardButton("🔙 Назад", callback_data='back_to_admin')]
    ]
    await query.edit_message_text(
        "🚫 Управление чёрным списком",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def edit_template_start(query):
    template = get_anketa_template()
    await query.edit_message_text(
        f"✏️ Текущий шаблон анкеты:\n\n{template}\n\n"
        "Отправьте новый текст для шаблона анкеты:",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад", callback_data='back_to_admin')]])
    )
    context.user_data['editing_template'] = True

async def back_to_admin_menu(query):
    await query.edit_message_text(
        "👑 Панель администратора",
        reply_markup=get_admin_keyboard()
    )

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    text = update.message.text
    
    if is_blacklisted(user_id):
        await update.message.reply_text("⛔ Вы заблокированы и не можете использовать бота.")
        return
    
    # Обработка создания/редактирования анкеты
    if context.user_data.get('creating_anketa') or context.user_data.get('editing_anketa'):
        try:
            lines = text.split('\n')
            age = ""
            description = ""
            
            for line in lines:
                if line.lower().startswith('возраст:'):
                    age = line.split(':', 1)[1].strip()
                elif line.lower().startswith('о себе:'):
                    description = line.split(':', 1)[1].strip()
            
            if not age or not description:
                await update.message.reply_text(
                    "❌ Неверный формат. Убедитесь, что указали возраст и описание.\n"
                    "Формат:\n"
                    "Возраст: [ваш возраст]\n"
                    "О себе: [ваше описание]"
                )
                return
            
            username = update.effective_user.username or str(user_id)
            
            if context.user_data.get('creating_anketa'):
                app_id = create_application(user_id, username, age, description)
                context.user_data.pop('creating_anketa', None)
                await update.message.reply_text(
                    f"✅ Анкета успешно создана!\n"
                    f"🆔 ID вашей анкеты: `{app_id}`\n\n"
                    f"Вы можете отправить её администраторам через меню 'Моя анкета'.",
                    reply_markup=get_main_keyboard(),
                    parse_mode='Markdown'
                )
            else:
                update_application(user_id, age, description)
                context.user_data.pop('editing_anketa', None)
                await update.message.reply_text(
                    "✅ Анкета успешно обновлена!",
                    reply_markup=get_main_keyboard()
                )
        except Exception as e:
            await update.message.reply_text(f"❌ Ошибка: {e}")
        return
    
    # Обработка административных команд
    if user_id in ADMIN_IDS:
        # Поиск кандидата
        if context.user_data.get('searching_candidate'):
            app = get_application_by_id(text) if len(text) == 8 else None
            if app:
                result_text = f"🔍 **Найдена заявка:**\n\n"
                result_text += f"🆔: `{app[0]}`\n"
                result_text += f"👤 Пользователь: @{app[2]}\n"
                result_text += f"🆔 Telegram: `{app[1]}`\n"
                result_text += f"🎂 Возраст: {app[3]}\n"
                result_text += f"📄 Описание: {app[4]}\n"
                result_text += f"📊 Статус: {app[5]}"
                await update.message.reply_text(result_text, parse_mode='Markdown')
            else:
                await update.message.reply_text("❌ Заявка не найдена.")
            context.user_data.pop('searching_candidate', None)
            return
        
        # Редактирование шаблона
        if context.user_data.get('editing_template'):
            update_anketa_template(text)
            context.user_data.pop('editing_template', None)
            await update.message.reply_text(
                "✅ Шаблон анкеты обновлён!",
                reply_markup=get_admin_keyboard()
            )
            return
        
        # Блокировка пользователя
        if context.user_data.get('blocking_user'):
            try:
                target_id = int(text)
                add_to_blacklist(target_id, f"user{target_id}", user_id)
                try:
                    await context.bot.send_message(
                        target_id,
                        "⛔ Вы были заблокированы и больше не можете отправлять заявки."
                    )
                except:
                    pass
                await update.message.reply_text(
                    f"✅ Пользователь {target_id} заблокирован.",
                    reply_markup=get_admin_keyboard()
                )
            except:
                await update.message.reply_text("❌ Неверный ID пользователя.")
            context.user_data.pop('blocking_user', None)
            return
        
        # Разблокировка по команде
        if text.startswith('разбан '):
            try:
                target_id = int(text.split()[1])
                remove_from_blacklist(target_id)
                try:
                    await context.bot.send_message(
                        target_id,
                        "✅ Вы были разблокированы и снова можете отправлять заявки."
                    )
                except:
                    pass
                await update.message.reply_text(f"✅ Пользователь {target_id} разблокирован.")
            except:
                await update.message.reply_text("❌ Неверный формат. Используйте: разбан {ID}")
            return

async def admin_callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    
    if user_id not in ADMIN_IDS:
        return
    
    data = query.data
    
    # Одобрение/отклонение заявки
    if data.startswith('approve_') or data.startswith('reject_'):
        action = 'approve' if data.startswith('approve_') else 'reject'
        app_id = data.split('_')[1]
        
        if action == 'reject':
            context.user_data['rejecting_app'] = app_id
            await query.edit_message_text(
                "Введите причину отклонения (или отправьте 'нет' для отклонения без комментария):",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Отмена", callback_data='back_to_admin')]])
            )
        else:
            update_application_status(app_id, 'approved', 'Поздравляем! Ваша заявка одобрена!')
            app = get_application_by_id(app_id)
            if app:
                try:
                    await context.bot.send_message(
                        app[1],
                        "🎉 Поздравляем! Ваша заявка на модератора одобрена!\n"
                        "С вами свяжется администратор для дальнейших инструкций."
                    )
                except:
                    pass
            await query.edit_message_text(
                "✅ Заявка одобрена! Пользователь уведомлен.",
                reply_markup=get_admin_keyboard()
            )
    
    # Обработка причины отклонения
    elif context.user_data.get('rejecting_app'):
        app_id = context.user_data['rejecting_app']
        comment = update.message.text if update.message else "Без комментария"
        
        if comment.lower() == 'нет':
            comment = "Без комментария"
        
        update_application_status(app_id, 'rejected', comment)
        app = get_application_by_id(app_id)
        if app:
            try:
                await context.bot.send_message(
                    app[1],
                    f"❌ Ваша заявка на модератора отклонена.\n"
                    f"Причина: {comment}"
                )
            except:
                pass
        
        context.user_data.pop('rejecting_app', None)
        await query.edit_message_text(
            "❌ Заявка отклонена. Пользователь уведомлен.",
            reply_markup=get_admin_keyboard()
        )
    
    # Управление черным списком
    elif data == 'show_blocked':
        blocked = get_blacklist()
        if blocked:
            text = "🚫 **Заблокированные пользователи:**\n\n"
            for user in blocked:
                text += f"🆔 {user[0]} - @{user[1]} - {user[2]}\n"
        else:
            text = "Список заблокированных пуст."
        keyboard = [[InlineKeyboardButton("🔙 Назад", callback_data='blacklist_menu')]]
        await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode='Markdown')
    
    elif data == 'block_user':
        await query.edit_message_text(
            "Отправьте Telegram ID пользователя для блокировки:",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Отмена", callback_data='blacklist_menu')]])
        )
        context.user_data['blocking_user'] = True
    
    elif data == 'unblock_user':
        await query.edit_message_text(
            "Отправьте Telegram ID пользователя для разблокировки (или используйте команду: разбан {ID}):",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Отмена", callback_data='blacklist_menu')]])
        )
        context.user_data['unblocking_user'] = True

def main():
    # Инициализация базы данных
    init_db()
    
    # Создание приложения
    application = Application.builder().token(TOKEN).build()
    
    # Регистрация обработчиков
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CallbackQueryHandler(button_handler, pattern='^(?!approve_|reject_).*'))
    application.add_handler(CallbackQueryHandler(admin_callback_handler, pattern='^(approve_|reject_)'))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    
    # Запуск бота
    print("Бот запущен...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == '__main__':
    main()