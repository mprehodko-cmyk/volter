from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from .models import (
    Achievement,
    Block,
    Lesson,
    Task,
    TaskHint,
    TaskOption,
    User,
    UserAchievement,
    UserHistoryEvent,
    UserLessonProgress,
)


BLOCKS = [
    ("B01", "Алгоритмы", "Базовые алгоритмические конструкции и порядок действий."),
    ("B02", "Программирование", "Переменные, условия, циклы и разбор простых программ."),
    ("B03", "Устройство компьютера", "Компоненты ПК и принципы их совместной работы."),
    ("B04", "Данные и таблицы", "Типы данных, таблицы, простая обработка информации."),
    ("B05", "Сети и интернет", "Адресация, протоколы и безопасное поведение в сети."),
    ("B06", "Кибербезопасность", "Пароли, фишинг, приватность и базовая защита аккаунтов."),
]


LESSONS = [
    ("B01", "Что такое алгоритм", "Алгоритм как точное описание действий.", "easy", "algorithms"),
    ("B01", "Ветвления", "Условия и выбор разных путей выполнения.", "medium", "algorithms"),
    ("B01", "Циклы", "Повторение действий и остановка цикла.", "medium", "algorithms"),
    ("B02", "Переменные", "Как программа хранит и изменяет значения.", "easy", "programming"),
    ("B02", "Условия в коде", "Логические выражения и if/else.", "medium", "programming"),
    ("B02", "Отладка", "Как находить ошибки в простых программах.", "hard", "programming"),
    ("B03", "Компоненты ПК", "Процессор, память, накопитель, видеокарта и питание.", "easy", "hardware"),
    ("B03", "Собираем компьютер", "Как подобрать совместимые компоненты.", "medium", "hardware"),
    ("B04", "Типы данных", "Числа, строки, логические значения.", "easy", "data"),
    ("B05", "Как работает интернет", "Клиент, сервер, IP-адрес и DNS.", "medium", "networks"),
    ("B06", "Безопасные пароли", "Длина, уникальность и менеджеры паролей.", "easy", "security"),
    ("B06", "Фишинг", "Как распознать поддельные сообщения и сайты.", "medium", "security"),
]


ACHIEVEMENTS = [
    ("A01", "Первый шаг", "Заверши первый урок.", 10, "1", "progress", "completed_lessons", 1),
    ("A02", "Три урока", "Заверши три урока.", 20, "3", "progress", "completed_lessons", 3),
    ("A03", "Решатель", "Реши пять интерактивных заданий.", 30, "5", "tasks", "solved_tasks", 5),
    ("A04", "Сложная задача", "Реши сложное задание.", 40, "H", "challenge", "hard_tasks", 1),
    ("A05", "Скорость", "Реши задание быстрее половины лимита.", 25, "S", "speed", "fast_tasks", 1),
    ("A06", "Серия", "Занимайся три разных дня.", 25, "D", "regularity", "active_days", 3),
    ("A07", "Сто очков", "Набери 100 очков.", 50, "XP", "rating", "total_points", 100),
    ("A08", "Лидер класса", "Выйди на первое место в рейтинге класса.", 75, "L", "rating", "class_rank_top_1", 1),
]


def seed_content(db: Session) -> None:
    _seed_blocks_and_lessons(db)
    _seed_tasks(db)
    _seed_achievements(db)
    _seed_demo_progress(db)


def _seed_blocks_and_lessons(db: Session) -> None:
    if db.query(Block).count() == 0:
        for index, (code, title, description) in enumerate(BLOCKS, start=1):
            db.add(Block(code=code, title=title, description=description, order_index=index))
        db.commit()

    if db.query(Lesson).count() == 0:
        block_by_code = {block.code: block for block in db.query(Block).all()}
        order_by_block: dict[str, int] = {}
        for block_code, title, summary, difficulty, topic in LESSONS:
            order_by_block[block_code] = order_by_block.get(block_code, 0) + 1
            db.add(
                Lesson(
                    block_id=block_by_code[block_code].id,
                    title=title,
                    summary=summary,
                    content=(
                        f"{summary}\n\n"
                        "Изучи краткое объяснение, затем закрепи тему интерактивными заданиями. "
                        "Если ошибся, используй подсказку и попробуй ещё раз."
                    ),
                    video_url=f"https://example.com/videos/{topic}-{order_by_block[block_code]}.mp4",
                    duration_sec=240 + order_by_block[block_code] * 60,
                    grade_from=7,
                    grade_to=11,
                    difficulty=difficulty,
                    topic=topic,
                    order_index=order_by_block[block_code],
                )
            )
        db.commit()


def _seed_tasks(db: Session) -> None:
    if db.query(Task).count() > 0:
        return

    lessons = {lesson.title: lesson for lesson in db.query(Lesson).all()}

    _add_choice_task(
        db,
        lessons["Что такое алгоритм"],
        code="ALG-001",
        title="Определи алгоритм",
        prompt="Что лучше всего описывает алгоритм?",
        difficulty="easy",
        points=10,
        options=[
            ("A", "Набор точных шагов для решения задачи", True),
            ("B", "Любой текст в учебнике", False),
            ("C", "Только программа на Python", False),
        ],
        hint="Ищи вариант, где есть последовательность действий.",
        explanation="Алгоритм задаёт точный порядок действий, который приводит к результату.",
    )
    _add_order_task(
        db,
        lessons["Что такое алгоритм"],
        code="ALG-002",
        title="Собери алгоритм бутерброда",
        prompt="Расставь действия в правильном порядке.",
        difficulty="easy",
        points=15,
        blocks=["Взять хлеб", "Положить сыр", "Накрыть вторым ломтиком", "Подать"],
        correct_order=["Взять хлеб", "Положить сыр", "Накрыть вторым ломтиком", "Подать"],
    )
    _add_choice_task(
        db,
        lessons["Ветвления"],
        code="ALG-003",
        title="Условие",
        prompt="Какая конструкция нужна, если программа должна выбрать один из двух путей?",
        difficulty="medium",
        points=15,
        options=[("A", "if/else", True), ("B", "print", False), ("C", "input", False)],
        hint="Вспомни английское слово 'если'.",
        explanation="Ветвление обычно записывается через if/else.",
    )
    _add_order_task(
        db,
        lessons["Циклы"],
        code="ALG-004",
        title="Цикл с проверкой",
        prompt="Собери порядок работы цикла.",
        difficulty="medium",
        points=20,
        blocks=["Проверить условие", "Выполнить тело цикла", "Вернуться к проверке", "Завершить"],
        correct_order=["Проверить условие", "Выполнить тело цикла", "Вернуться к проверке", "Завершить"],
    )
    _add_choice_task(
        db,
        lessons["Переменные"],
        code="PRG-001",
        title="Значение переменной",
        prompt="Что выведет код: x = 2; x = x + 3; print(x)?",
        difficulty="easy",
        points=10,
        options=[("A", "2", False), ("B", "3", False), ("C", "5", True)],
        hint="Новое значение x считается от старого.",
        explanation="x становится равным 5.",
    )
    _add_code_puzzle(
        db,
        lessons["Условия в коде"],
        code="PRG-002",
        title="Почини условие",
        prompt="Выбери правильный оператор сравнения для проверки равенства в Python.",
        difficulty="medium",
        points=20,
        correct_answer="==",
        fragments=["=", "==", "=>"],
    )
    _add_code_puzzle(
        db,
        lessons["Отладка"],
        code="PRG-003",
        title="Найди ошибку",
        prompt="В коде print('hello' не хватает одного символа. Введи его.",
        difficulty="hard",
        points=30,
        correct_answer=")",
        fragments=[")", "]", "}"],
    )
    _add_pc_task(
        db,
        lessons["Компоненты ПК"],
        code="HW-001",
        title="Базовая сборка ПК",
        prompt="Выбери минимальный набор компонентов, без которых компьютер не стартует.",
        difficulty="easy",
        points=15,
        components=["CPU", "RAM", "Motherboard", "PSU", "SSD", "RGB strip"],
        required=["CPU", "RAM", "Motherboard", "PSU"],
        forbidden=["RGB strip"],
    )
    _add_pc_task(
        db,
        lessons["Собираем компьютер"],
        code="HW-002",
        title="Совместимость",
        prompt="Выбери компоненты для рабочей офисной сборки.",
        difficulty="medium",
        points=25,
        components=["CPU", "RAM", "Motherboard", "PSU", "SSD", "Broken GPU"],
        required=["CPU", "RAM", "Motherboard", "PSU", "SSD"],
        forbidden=["Broken GPU"],
    )
    _add_choice_task(
        db,
        lessons["Безопасные пароли"],
        code="SEC-001",
        title="Хороший пароль",
        prompt="Какой пароль безопаснее?",
        difficulty="easy",
        points=10,
        options=[
            ("A", "qwerty123", False),
            ("B", "уникальная длинная фраза из нескольких слов", True),
            ("C", "дата рождения", False),
        ],
        hint="Длина и уникальность важнее хитрой замены букв.",
        explanation="Длинная уникальная фраза устойчивее коротких популярных паролей.",
    )
    db.commit()


def _add_choice_task(
    db: Session,
    lesson: Lesson,
    *,
    code: str,
    title: str,
    prompt: str,
    difficulty: str,
    points: int,
    options: list[tuple[str, str, bool]],
    hint: str,
    explanation: str,
) -> None:
    task = Task(
        lesson_id=lesson.id,
        code=code,
        type="single_choice",
        title=title,
        prompt=prompt,
        explanation=explanation,
        difficulty=difficulty,
        topic=lesson.topic,
        points=points,
        order_index=db.query(Task).filter(Task.lesson_id == lesson.id).count() + 1,
        time_limit_sec=90,
        config={"ui": "radio"},
    )
    db.add(task)
    db.flush()
    for index, (label, text, is_correct) in enumerate(options, start=1):
        db.add(TaskOption(task_id=task.id, label=label, text=text, is_correct=is_correct, order_index=index))
    db.add(TaskHint(task_id=task.id, text=hint, penalty_points=2, order_index=1))


def _add_order_task(
    db: Session,
    lesson: Lesson,
    *,
    code: str,
    title: str,
    prompt: str,
    difficulty: str,
    points: int,
    blocks: list[str],
    correct_order: list[str],
) -> None:
    task = Task(
        lesson_id=lesson.id,
        code=code,
        type="ordering_algorithm",
        title=title,
        prompt=prompt,
        explanation="Верный алгоритм сохраняет причинно-следственный порядок действий.",
        difficulty=difficulty,
        topic=lesson.topic,
        points=points,
        order_index=db.query(Task).filter(Task.lesson_id == lesson.id).count() + 1,
        time_limit_sec=120,
        config={"blocks": blocks, "correct_order": correct_order},
    )
    db.add(task)
    db.flush()
    db.add(TaskHint(task_id=task.id, text="Начинай с действия, без которого остальные невозможны.", penalty_points=3, order_index=1))


def _add_code_puzzle(
    db: Session,
    lesson: Lesson,
    *,
    code: str,
    title: str,
    prompt: str,
    difficulty: str,
    points: int,
    correct_answer: str,
    fragments: list[str],
) -> None:
    task = Task(
        lesson_id=lesson.id,
        code=code,
        type="code_puzzle",
        title=title,
        prompt=prompt,
        explanation="Головоломка проверяет внимательность к синтаксису.",
        difficulty=difficulty,
        topic=lesson.topic,
        points=points,
        order_index=db.query(Task).filter(Task.lesson_id == lesson.id).count() + 1,
        time_limit_sec=120,
        config={"fragments": fragments, "correct_answer": correct_answer},
    )
    db.add(task)
    db.flush()
    db.add(TaskHint(task_id=task.id, text="Сравни фрагменты с тем, как это пишется в Python.", penalty_points=4, order_index=1))


def _add_pc_task(
    db: Session,
    lesson: Lesson,
    *,
    code: str,
    title: str,
    prompt: str,
    difficulty: str,
    points: int,
    components: list[str],
    required: list[str],
    forbidden: list[str],
) -> None:
    task = Task(
        lesson_id=lesson.id,
        code=code,
        type="pc_assembly",
        title=title,
        prompt=prompt,
        explanation="Для старта ПК нужны совместимые базовые компоненты и питание.",
        difficulty=difficulty,
        topic=lesson.topic,
        points=points,
        order_index=db.query(Task).filter(Task.lesson_id == lesson.id).count() + 1,
        time_limit_sec=180,
        config={
            "components": components,
            "required_components": required,
            "forbidden_components": forbidden,
        },
    )
    db.add(task)
    db.flush()
    db.add(TaskHint(task_id=task.id, text="Отбрось декоративные или явно сломанные детали.", penalty_points=5, order_index=1))


def _seed_achievements(db: Session) -> None:
    if db.query(Achievement).count() > 0:
        return
    for index, (code, title, description, points, badge, category, metric, threshold) in enumerate(ACHIEVEMENTS, start=1):
        db.add(
            Achievement(
                code=code,
                title=title,
                description=description,
                points=points,
                badge_text=badge,
                category=category,
                trigger_metric=metric,
                trigger_threshold=threshold,
                order_index=index,
            )
        )
    db.commit()


def _seed_demo_progress(db: Session) -> None:
    users = db.query(User).all()
    lessons = db.query(Lesson).order_by(Lesson.id.asc()).limit(2).all()
    achievements = db.query(Achievement).order_by(Achievement.order_index.asc()).limit(1).all()

    for user in users:
        if not db.query(UserHistoryEvent).filter(UserHistoryEvent.user_id == user.id).first() and lessons:
            now = datetime.utcnow()
            for index, lesson in enumerate(lessons):
                db.add(
                    UserHistoryEvent(
                        user_id=user.id,
                        event_type="lesson_completed",
                        title=f"Завершён {lesson.title}",
                        detail=f"Краткая инфо: {lesson.summary}",
                        payload={"lesson_id": lesson.id, "block_id": lesson.block_id},
                        created_at=now - timedelta(hours=index + 1),
                    )
                )

        for lesson in lessons:
            if not db.query(UserLessonProgress).filter(
                UserLessonProgress.user_id == user.id,
                UserLessonProgress.lesson_id == lesson.id,
            ).first():
                db.add(
                    UserLessonProgress(
                        user_id=user.id,
                        lesson_id=lesson.id,
                        status="completed",
                        progress_pct=100,
                        updated_at=datetime.utcnow(),
                        completed_at=datetime.utcnow(),
                    )
                )

        for achievement in achievements:
            if not db.query(UserAchievement).filter(
                UserAchievement.user_id == user.id,
                UserAchievement.achievement_id == achievement.id,
            ).first():
                db.add(
                    UserAchievement(
                        user_id=user.id,
                        achievement_id=achievement.id,
                        unlocked_at=datetime.utcnow(),
                    )
                )
    db.commit()

