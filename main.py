import os

import telebot
import psycopg2
from dotenv import load_dotenv
from sqlalchemy import create_engine, text, exc
from sqlalchemy.orm import sessionmaker
from random import shuffle
from Models import create_tables, User, User_Words, Word, drop_tables
from word_list import words_list

load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")
DB_PASSWORD = os.getenv("DB_PASSWORD")
DB_NAME = os.getenv("DB_NAME")

DB_URL = f"postgresql://{os.getenv('DB_USER')}:{DB_PASSWORD}@{os.getenv('DB_HOST')}:{os.getenv('DB_PORT')}/{DB_NAME}"
engine = create_engine(DB_URL)
# drop_tables(engine)
create_tables(engine)
Session = sessionmaker(bind=engine)

if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN не существует в файле .env")

bot = telebot.TeleBot(BOT_TOKEN, parse_mode=None)


def create_db():
    conn = psycopg2.connect(dbname="postgres", user="postgres", password=DB_PASSWORD, host="localhost")
    cursor = conn.cursor()
    conn.autocommit = True
    try:
        sql = f"CREATE DATABASE {DB_NAME}"
        cursor.execute(sql)
        print("База данных успешно создана")
        cursor.close()
        conn.close()
    except psycopg2.errors.DuplicateDatabase:
        print("Такая база данных уже создана")

def add_users(user_id, username, first_name):
    session = Session()
    try:
        user = session.query(User).filter(User.id == user_id).first()
        if not user:
            user = User(
                id=user_id,
                user_name=username,
                first_name=first_name
            )
            session.add(user)
            session.commit()

        word_count = session.query(User_Words).filter(User_Words.user_id == user_id).count()
        if word_count == 0:
            all_words = session.query(Word).all()
            for word in all_words:
                user_word = User_Words(
                    user_id=user_id,
                    word_id=word.id
                )
                session.add(user_word)
            session.commit()
    finally:
        session.close()

def get_random_word(user_id):
    session = Session()
    try:
        result = session.execute(text("""
            SELECT w.russian_word, w.english_word
            FROM user_words uw
            JOIN words w ON uw.word_id = w.id
            WHERE uw.user_id = :user_id
            ORDER BY RANDOM()
            LIMIT 1        
        """), {"user_id": user_id}).fetchone()

        if not result:
            return None, None, []
        russian_word, right_answer = result

        wrong_answers = session.execute(text("""
            SELECT english_word
            FROM words
            WHERE english_word != :right_answer
            ORder BY RANDOM()
            LIMIT 3
            """), {"right_answer": right_answer}).fetchall()

        options = [right_answer] + [answer[0] for answer in wrong_answers]
        shuffle(options)
        return russian_word, right_answer, options
    finally:
        session.close()

def add_user_word(user_id, russian_word_user, english_word_user):
    session = Session()
    try:
        word = session.query(Word).filter(
            Word.russian_word.ilike(russian_word_user),
            Word.english_word.ilike(english_word_user)
        ).first()
        if not word:
            word = Word(
                russian_word=russian_word_user,
                english_word=english_word_user
            )
            session.add(word)
            session.commit()
        user_word = User_Words(user_id=user_id, word_id=word.id)
        session.add(user_word)
        session.commit()
    finally:
        session.close()

def delete_user_word(user_id, russian_word_user, english_word_user):
    session = Session()
    try:
        word = session.query(Word).filter(
            Word.russian_word.ilike(russian_word_user),
            Word.english_word.ilike(english_word_user)
        ).first()
        if word:
            session.query(User_Words).filter(
                User_Words.user_id == user_id,
                User_Words.word_id == word.id
            ).delete()
            session.commit()
    finally:
        session.close()

def find_translation(word):
    session = Session()
    try:
        result = session.query(Word).filter(Word.russian_word.ilike(word)).first()
        if result:
            return result.russian_word, result.english_word
        result = session.query(Word).filter(Word.english_word.ilike(word)).first()
        if result:
            return result.russian_word, result.english_word
        return None
    finally:
        session.close()

def count_user_words(user_id):
    session = Session()
    try:
        return session.query(User_Words).filter(User_Words.user_id == user_id).count()
    finally:
        session.close()

def add_standart_words():
    session = Session()
    try:
        for word in words_list:
            new_word = Word(
                russian_word=word['russian'],
                english_word=word['english']
            )
            session.add(new_word)
        session.commit()
        print("Слова успешно добавлены в базу данных!")
    except exc.IntegrityError:
        print("Эти слова уже добавлены в базу данных!")
    finally:
        session.close()

@bot.message_handler(commands=["start"])
def start(message):
    add_users(
        message.from_user.id,
        message.from_user.username,
        message.from_user.first_name
    )
    markup = telebot.types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.add("Дальше ▶", "Добавить слово ➕", "Удалить слово ❌")
    bot.send_message(
        message.chat.id,
        f"Привет, {message.from_user.first_name}! 👋\n"
        "Давай попрактикуемся в английском языке. Тренировки можешь проходить в удобном для себя темпе.\n"
        "Нажми 'Дальше ▶', чтобы начать тест.\n"
        "Или просто напиши любое слово для перевода!",
        reply_markup=markup,
    )

@bot.message_handler(func=lambda m: m.text == "Дальше ▶")
def next_word(message):
    result = get_random_word(message.from_user.id)
    if not result[0]:
        bot.send_message(message.chat.id, "У тебя пока нет слов.")
        return

    russian_word, correct_answer, options = result
    markup = telebot.types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    buttons = [telebot.types.KeyboardButton(opt) for opt in options]
    markup.add(*buttons)
    markup.add("Дальше ▶", "Добавить слово ➕", "Удалить слово ❌")
    bot.send_message(
        message.chat.id,
        f"Что значит: {russian_word}?",
        reply_markup=markup
    )
    bot.set_state(message.from_user.id, correct_answer, message.chat.id)

@bot.message_handler(func=lambda m: m.text == "Добавить слово ➕")
def add_prompt(message):
    bot.send_message(
        message.chat.id,
        "Отправь в формате:\nрусское | английский\nПример: Машина | Car"
    )

@bot.message_handler(func=lambda m: "|" in m.text and m.text.count("|") == 1)
def add_word(message):
    try:
        parts = message.text.split("|")
        ru = parts[0].strip()
        en = parts[1].strip()
        if not ru or not en:
            raise ValueError("Пустые поля")

        add_user_word(message.from_user.id, ru, en)
        total = count_user_words(message.from_user.id)
        bot.send_message(
            message.chat.id,
            f"✅ '{ru}' → '{en}' добавлено!\nТеперь у тебя {total} слов(а)."
        )
    except Exception as e:
        bot.send_message(message.chat.id, f"❌ Ошибка: {e}")

@bot.message_handler(func=lambda m: m.text == "Удалить слово ❌")
def del_prompt(message):
    # Отправляем запрос пользователю
    bot.send_message(
        message.chat.id,
        "Введите русское слово, которое хотите удалить:",
        reply_markup=telebot.types.ReplyKeyboardRemove()  # Убираем предыдущую клавиатуру
    )
    # Переходим к следующему шагу обработки
    bot.register_next_step_handler(message, delete_word)
    bot.register_next_step_handler(message, next_word)


def delete_word(message):
    user_input = message.text
    session = Session()
    try:
        # Проверяем существование слова у пользователя
        result = session.execute(text("""
            SELECT COUNT(*)
            FROM user_words uw
            JOIN words w ON uw.word_id = w.id
            WHERE uw.user_id = :user_id
            AND w.russian_word = :word
        """), {
            "user_id": message.from_user.id,
            "word": user_input
        }).scalar()

        if result > 0:
            # Удаляем слово
            session.execute(text("""
                DELETE FROM user_words
                WHERE user_id = :user_id
                AND word_id = (
                    SELECT id FROM words WHERE russian_word = :word
                )
            """), {
                "user_id": message.from_user.id,
                "word": user_input
            })
            session.commit()
            bot.send_message(message.chat.id, f"Слово '{user_input}' успешно удалено!")
        else:
            bot.send_message(message.chat.id, "Такое слово не найдено в вашем списке.")

    except Exception as e:
        bot.send_message(message.chat.id, "Произошла ошибка при удалении слова.")
        print(f"Ошибка при удалении слова: {str(e)}")

    finally:
        session.close()

# @bot.message_handler(func=lambda m: m.text == "Удалить слово ❌")
# def del_prompt(message):
#     session = Session()
#     try:
#         words = session.execute(text("""
#             SELECT w.russian_word, w.english_word
#             FROM user_words uw
#             JOIN words w ON uw.word_id = w.id
#             WHERE uw.user_id = :user_id
#         """), {"user_id": message.from_user.id}).fetchall()
#     finally:
#         session.close()
#
#     if not words:
#         bot.send_message(message.chat.id, "Нечего удалять.")
#         return
#
#     markup = telebot.types.ReplyKeyboardMarkup(resize_keyboard=True)
#     for ru, en in words:
#         markup.add(f"Удалить: {ru} → {en}")
#     bot.send_message(message.chat.id, "Выбери слово:", reply_markup=markup)

# @bot.message_handler(func=lambda m: m.text.startswith("Удалить: "))
# def delete_word(message):
#     text = message.text.replace("Удалить: ", "")
#     try:
#         ru, en = text.split(" → ", 1)
#         delete_user_word(message.from_user.id, ru, en)
#         bot.send_message(message.chat.id, "✅ Слово удалено.")
#     except Exception:
#         bot.send_message(message.chat.id, "❌ Ошибка.")

@bot.message_handler(func=lambda m: True)
def handle_message(message):
    text = message.text.strip()
    user_id = message.from_user.id

    correct = bot.get_state(user_id, message.chat.id)
    if correct and text not in ["Дальше ▶", "Добавить слово ➕", "Удалить слово ❌"]:
        if text.lower() == correct.lower():
            bot.send_message(message.chat.id, "❤️ Верно!")
            bot.delete_state(user_id, message.chat.id)
            next_word(message)
            return
        else:
            bot.send_message(message.chat.id, "❌ Неверно. Попробуй ещё раз.")
        return

    if text in ["Дальше ▶", "Добавить слово ➕", "Удалить слово ❌"]:
        return

    translation = find_translation(text)
    if translation:
        ru, en = translation
        if text.lower() == ru.lower():
            bot.send_message(message.chat.id, f"🇬🇧 {en}")
        else:
            bot.send_message(message.chat.id, f"🇷🇺 {ru}")
    else:
        bot.send_message(message.chat.id, "🔍 Слово не найдено в словаре.")


if __name__ == "__main__":
    create_db()
    add_standart_words()
    print("Бот запущен!")
    bot.polling(none_stop=True)