import { api } from "./core/api.js";
import {
  API_BASE,
  navAdmin,
  navStudent,
  navTeacher,
  publicRoutes,
  roleHome,
} from "./core/config.js";
import { state } from "./core/state.js";

const app = document.querySelector("#app");
const toast = document.querySelector("#toast");

document.documentElement.dataset.theme = state.theme;

window.addEventListener("popstate", render);
document.addEventListener("click", onDocumentClick);
document.addEventListener("submit", onDocumentSubmit);
document.addEventListener("change", onDocumentChange);
document.addEventListener("input", onDocumentInput);

render();

function onDocumentClick(event) {
  const link = event.target.closest("[data-link]");
  if (link) {
    event.preventDefault();
    navigate(link.getAttribute("href"));
    return;
  }

  const action = event.target.closest("[data-action]");
  if (!action) return;
  const name = action.dataset.action;

  if (name === "theme") {
    toggleTheme();
  } else if (name === "logout") {
    logout();
  } else if (name === "logout-all") {
    logoutAll();
  } else if (name === "lesson-progress") {
    updateLessonProgress(action.dataset.lessonId, action.dataset.status, action.dataset.progress);
  } else if (name === "use-hint") {
    state.taskAnswers.hintUsed = true;
    showToast(action.dataset.hint || "Подсказка открыта");
    action.disabled = true;
  } else if (name === "order-add") {
    const value = action.dataset.value;
    const list = state.taskAnswers.order || [];
    if (!list.includes(value)) list.push(value);
    state.taskAnswers.order = list;
    renderTaskAnswerBox();
  } else if (name === "order-remove") {
    const index = Number(action.dataset.index);
    state.taskAnswers.order = (state.taskAnswers.order || []).filter((_, i) => i !== index);
    renderTaskAnswerBox();
  } else if (name === "order-up") {
    moveOrder(Number(action.dataset.index), -1);
  } else if (name === "order-down") {
    moveOrder(Number(action.dataset.index), 1);
  } else if (name === "admin-tab") {
    state.adminTab = action.dataset.tab;
    render();
  } else if (name === "delete-admin") {
    deleteAdmin(action.dataset.kind, action.dataset.id);
  } else if (name === "open-thread") {
    loadThread(action.dataset.id);
  }
}

function onDocumentSubmit(event) {
  const form = event.target;
  if (!form.dataset.form) return;
  event.preventDefault();

  const forms = {
    login: submitLogin,
    register: submitRegister,
    task: submitTask,
    taskFilters: submitTaskFilters,
    discussion: submitDiscussion,
    message: submitMessage,
    assignment: submitAssignment,
    assignmentSubmit: submitAssignmentSubmit,
    adminBlock: submitAdminBlock,
    adminLesson: submitAdminLesson,
    adminTask: submitAdminTask,
    adminAchievement: submitAdminAchievement,
    adminBlockUpdate: submitAdminBlockUpdate,
    adminLessonUpdate: submitAdminLessonUpdate,
    adminTaskUpdate: submitAdminTaskUpdate,
    adminAchievementUpdate: submitAdminAchievementUpdate,
    adminVideo: submitAdminVideo,
  };
  forms[form.dataset.form]?.(form);
}

function onDocumentChange(event) {
  const target = event.target;
  if (target.matches("[data-teacher-class]")) {
    localStorage.setItem("volter_teacher_class", target.value.trim() || state.user?.class_name || "10");
    render();
  }
}

function onDocumentInput(event) {
  const target = event.target;
  if (target.matches("[data-check-login]")) {
    clearTimeout(state.loginCheckTimer);
    state.loginCheckTimer = setTimeout(() => checkLoginAvailability(target.value), 280);
  }
}

function navigate(path) {
  if (!path || path === location.pathname) return;
  history.pushState({}, "", path);
  render();
}

async function render() {
  const path = location.pathname;
  try {
    if (!publicRoutes.has(path)) {
      await ensureUser();
      renderShell(path);
      return;
    }

    if (path === "/") {
      renderPublic(renderLanding());
      return;
    }

    await loadUser({ silent: true });
    if (state.user) {
      navigate(roleHome[state.user.role] || "/app");
      return;
    }
    renderPublic(path === "/login" ? renderLogin() : renderRegister());
  } catch (error) {
    if (error.status === 401) {
      state.user = null;
      renderPublic(renderLogin("Войдите, чтобы продолжить"));
      if (path !== "/login") history.replaceState({}, "", "/login");
      return;
    }
    renderPublic(errorView(error));
  }
}

function renderPublic(content) {
  app.innerHTML = `
    <div class="public-shell">
      <div class="container">
        <nav class="public-nav">
          <a href="/" class="brand" data-link><span class="brand-mark">V</span> Volter</a>
          <div class="public-links">
            <a class="btn ghost" href="/login" data-link>Войти</a>
            <a class="btn primary" href="/register" data-link>Начать</a>
            <button class="icon-btn" type="button" data-action="theme" title="Тема">${state.theme === "dark" ? "☼" : "◐"}</button>
          </div>
        </nav>
      </div>
      ${content}
    </div>
  `;
}

function renderLanding() {
  const features = [
    ["Интерактивные задания", "Мгновенная проверка и объяснение после ответа."],
    ["Мини-игры", "Алгоритмы, код-пазлы и сборка ПК на реальных правилах."],
    ["Видеоуроки", "Теория, задания и прогресс в одной связке."],
    ["Рейтинг класса", "Очки, ранг и стрики без лишнего шума."],
    ["Достижения", "Бейджи за уроки, задачи и стабильность."],
    ["Адаптивная сложность", "Рекомендации по темам, где нужна практика."],
  ];
  return `
    <main>
      <section class="container hero">
        <div>
          <p class="caption">Информатика 7-11 классы</p>
          <h1>Информатика, в которую втягиваешься</h1>
          <p>Volter соединяет короткие уроки, интерактивные задания и личный прогресс в спокойный учебный ритм.</p>
          <div class="actions" style="margin-top: 30px">
            <a class="btn primary" href="/register" data-link>Начать учиться</a>
            <a class="btn ghost" href="/login" data-link>Войти</a>
          </div>
        </div>
        <div class="hero-board" aria-hidden="true">
          <div class="mastery-stage">
            <div class="mastery-card">
              ${ring(78, 220, '<div><div class="mastery-number">78</div><div class="caption">mastery</div></div>')}
            </div>
          </div>
          <div class="floating-card float-a"><strong>Алгоритмы</strong><span>3 урока в блоке</span></div>
          <div class="floating-card float-b"><strong>+15 очков</strong><span>Задача решена</span></div>
          <div class="floating-card float-c"><strong>Код-пазл</strong><span>Собери оператор</span></div>
        </div>
      </section>

      <section class="section">
        <div class="container">
          <div class="section-head"><h2>Точки входа</h2></div>
          <div class="grid">
            ${door("Я ученик", "Уроки, задания, рейтинг и достижения.", "/register")}
            ${door("Я учитель", "Аналитика класса, темы и экспорт CSV.", "/register")}
            ${door("Школа / админ", "Управление блоками, уроками, заданиями и видео.", "/login")}
          </div>
        </div>
      </section>

      <section class="section">
        <div class="container">
          <div class="section-head"><h2>Как это работает</h2></div>
          <div class="grid">
            ${step("01", "Проходишь урок", "Теория и видео собираются вокруг одной темы.")}
            ${step("02", "Решаешь задания", "Ответ проверяется сразу, прогресс обновляется автоматически.")}
            ${step("03", "Растёшь в рейтинге", "Очки, стрики и достижения показывают движение.")}
          </div>
        </div>
      </section>

      <section class="section">
        <div class="container">
          <div class="section-head"><h2>Что внутри</h2></div>
          <div class="grid">
            ${features.map(([title, text]) => `<div class="card"><h3>${esc(title)}</h3><p class="muted small">${esc(text)}</p></div>`).join("")}
          </div>
        </div>
      </section>

      <footer class="container public-footer">
        <a href="/" class="brand" data-link><span class="brand-mark">V</span> Volter</a>
        <div class="public-links">
          <a href="/login" data-link>Вход</a>
          <a href="/register" data-link>Регистрация</a>
          <button class="icon-btn" type="button" data-action="theme" title="Тема">${state.theme === "dark" ? "☼" : "◐"}</button>
        </div>
      </footer>
    </main>
  `;
}

function door(title, text, href) {
  return `
    <a class="card clickable" href="${href}" data-link>
      <div class="caption">дверь</div>
      <h3>${esc(title)} →</h3>
      <p class="muted small">${esc(text)}</p>
      ${title.includes("учитель") || title.includes("админ") ? 
        '<p class="muted small" style="margin-top:12px">Учётную запись преподавателя выдаёт администратор школы.</p>' : ""}
    </a>
  `;
}

function step(number, title, text) {
  return `
    <div class="card">
      <div class="caption mono">${number}</div>
      <h3>${esc(title)}</h3>
      <p class="muted small">${esc(text)}</p>
    </div>
  `;
}

function renderLogin(message = "") {
  return `
    <main class="form-shell">
      <form class="auth-card form" data-form="login">
        <div>
          <h1>Вход</h1>
          <p class="muted small">Учётную запись преподавателя выдаёт администратор школы.</p>
        </div>
        ${message ? `<p class="error small">${esc(message)}</p>` : ""}
        <div class="field">
          <label for="login">Логин</label>
          <input id="login" name="login" minlength="3" required autocomplete="username" />
        </div>
        <div class="field">
          <label for="password">Пароль</label>
          <input id="password" name="password" type="password" required autocomplete="current-password" />
        </div>
        <button class="btn primary" type="submit">Войти</button>
        <p class="small muted">Нет аккаунта? <a class="success-text" href="/register" data-link>Зарегистрироваться</a></p>
      </form>
    </main>
  `;
}

function renderRegister() {
  return `
    <main class="form-shell">
      <form class="auth-card form" data-form="register">
        <div>
          <h1>Регистрация</h1>
          <p class="muted small">Выберите, кем вы хотите быть в системе.</p>
        </div>
        <div class="field">
          <label>Я регистрируюсь как</label>
          <select name="role" required>
            <option value="student">Ученик</option>
            <option value="teacher">Учитель</option>
          </select>
        </div>
        <div class="field">
          <label for="fullname">ФИО</label>
          <input id="fullname" name="fullname" minlength="3" required autocomplete="name" />
        </div>
        <div class="field">
          <label for="reg-login">Логин</label>
          <input id="reg-login" name="login" minlength="3" maxlength="64" required data-check-login autocomplete="username" />
          <span id="login-status" class="small muted"></span>
        </div>
        <div class="field">
          <label for="reg-password">Пароль</label>
          <input id="reg-password" name="password" type="password" minlength="4" required autocomplete="new-password" />
        </div>
        <div class="grid-2">
          <div class="field">
            <label for="class">Класс</label>
            <select id="class" name="class_name" required>
              ${[7, 8, 9, 10, 11].map((x) => `<option value="${x}">${x}</option>`).join("")}
            </select>
          </div>
          <div class="field">
            <label for="birthdate">Дата рождения</label>
            <input id="birthdate" name="birthdate" type="date" />
          </div>
        </div>
        <button class="btn primary" type="submit">Создать аккаунт</button>
        <p class="small muted">Уже есть аккаунт? <a class="success-text" href="/login" data-link>Войти</a></p>
      </form>
    </main>
  `;
}

function renderShell(path) {
  const nav = state.user.role === "admin" ? navAdmin : state.user.role === "teacher" ? navTeacher : navStudent;
  const currentTitle = titleForPath(path);
  app.innerHTML = `
    <div class="app-shell">
      <aside class="rail">
        <a href="${roleHome[state.user.role] || "/app"}" class="brand" data-link><span class="brand-mark">V</span> Volter</a>
        <nav class="rail-nav">${nav.map((item) => navLink(item, path)).join("")}</nav>
      </aside>
      <main class="main">
        <header class="topbar">
          <div>
            <p class="caption">Volter</p>
            <h2>${esc(currentTitle)}</h2>
          </div>
          <div class="row">
            <span class="chip accent">${state.user.total_points || 0} XP</span>
            <span class="chip">Стрик ${state.user.current_streak || 0}</span>
            <button class="icon-btn" type="button" data-action="theme" title="Тема">${state.theme === "dark" ? "☼" : "◐"}</button>
            ${ring(profilePct(), 48, initials(state.user.fullname))}
          </div>
        </header>
        <div class="content" id="page"><div class="empty"><h3>Загрузка</h3></div></div>
      </main>
      <nav class="bottom-nav">${nav.slice(0, 5).map((item) => navLink(item, path)).join("")}</nav>
    </div>
  `;
  renderRoute(path).catch((error) => {
    document.querySelector("#page").innerHTML = errorView(error);
  });
}

async function renderRoute(path) {
  const page = document.querySelector("#page");
  if (path === "/app") return renderDashboard(page);
  if (path === "/blocks") return renderBlocks(page);
  if (path === "/tasks") return renderTasksCatalog(page);
  if (/^\/blocks\/\d+$/.test(path)) return renderBlock(page, path.split("/")[2]);
  if (/^\/lessons\/\d+$/.test(path)) return renderLesson(page, path.split("/")[2]);
  if (/^\/tasks\/\d+$/.test(path)) return renderTask(page, path.split("/")[2]);
  if (path === "/path") return renderPath(page);
  if (path === "/rating") return renderRating(page);
  if (path === "/achievements") return renderAchievements(page);
  if (path === "/history") return renderHistory(page);
  if (path === "/social") return renderSocial(page);
  if (path === "/me") return renderMe(page);
  if (path === "/teacher") return renderTeacher(page, "overview");
  if (path === "/teacher/topics") return renderTeacher(page, "topics");
  if (path === "/teacher/timeline") return renderTeacher(page, "timeline");
  if (path === "/admin") return renderAdmin(page);
  page.innerHTML = notFound();
}

async function renderDashboard(page) {
  requireRole(["student", "admin"]);
  const [rating, path, recommended, achievements, history, leaderboard, summary] = await Promise.all([
    api("/api/ratings/me"),
    api("/api/tasks/path"),
    api("/api/tasks/recommended?limit=5"),
    api("/api/achievements"),
    api("/api/history"),
    api("/api/ratings/class?limit=3"),
    api("/api/learning/summary"),
  ]);
  const firstStep = path.steps?.[0];
  page.innerHTML = `
    <section class="page-head">
      <div>
        <h1>С возвращением, ${esc(firstName(state.user.fullname))}</h1>
        <p class="muted">Следующий учебный шаг уже подобран по прогрессу.</p>
      </div>
    </section>
    ${stats([
      ["Очки", rating.total_points],
      ["Ранг в классе", rating.class_rank ? `#${rating.class_rank}` : "—"],
      ["Решено задач", rating.solved_tasks],
      ["Стрик", rating.current_streak],
    ])}
    <section style="margin-top:24px" class="grid-2">
      <div class="panel">
        <div class="row" style="justify-content:space-between; align-items:flex-start">
          <div>
            <p class="caption">Продолжить</p>
            <h2>${esc(firstStep?.lesson_title || "Начни первый блок")}</h2>
            <p class="muted">${esc(path.current_focus_reason || "Выбери блок и пройди первый урок.")}</p>
          </div>
          ${ring(firstStep?.mastery_pct || 0, 76, `${firstStep?.mastery_pct || 0}%`)}
        </div>
        <div class="actions" style="margin-top:20px">
          <a class="btn primary" href="${firstStep?.next_task ? `/tasks/${firstStep.next_task.id}` : firstStep ? `/lessons/${firstStep.lesson_id}` : "/blocks"}" data-link>Продолжить</a>
          <a class="btn ghost" href="/path" data-link>Траектория</a>
        </div>
      </div>
      <div class="panel">
        <p class="caption">Достижения</p>
        <div class="row" style="margin-top:10px">
          ${ring(achievements.progress_pct, 76, `${achievements.unlocked}/${achievements.total}`)}
          <div>
            <h3>${esc(achievements.last_unlocked?.title || "Первое достижение впереди")}</h3>
            <p class="muted small">${esc(achievements.last_unlocked?.description || "Реши задания и заверши уроки.")}</p>
          </div>
        </div>
      </div>
    </section>
    <section style="margin-top:24px" class="grid-2">
      <div>
        <div class="section-head"><h2>Рекомендованные задания</h2></div>
        <div class="list">${taskCards(recommended.recommended_tasks)}</div>
      </div>
      <div class="grid" style="grid-template-columns:1fr">
        <div class="panel">
          <p class="caption">Сводка обучения</p>
          <div class="list" style="margin-top:12px">
            ${summary.purpose.map((item) => `<div><strong>${esc(item)}</strong></div>`).join("")}
            ${summary.recent.map((item) => `<div><strong>${esc(item.title)}</strong><p class="muted small">${esc(item.lesson_topic)} · ${esc(item.brief)}</p></div>`).join("")}
          </div>
        </div>
        <div class="panel">
          <p class="caption">Недавняя активность</p>
          <div class="list" style="margin-top:12px">${historyRows(history.items.slice(0, 4))}</div>
        </div>
        <div class="panel">
          <p class="caption">Топ класса</p>
          <div class="list" style="margin-top:12px">${leaderboardRows(leaderboard.items)}</div>
          <p class="muted small" style="margin-top:12px">Ты на ${leaderboard.current_user_rank || "—"} месте</p>
        </div>
      </div>
    </section>
  `;
}

async function renderBlocks(page) {
  const blocks = await api("/api/blocks");
  page.innerHTML = `
    <section class="page-head">
      <div><h1>Каталог блоков</h1><p class="muted">Темы отсортированы по учебной программе.</p></div>
    </section>
    <div class="grid">
      ${blocks.map((block) => `
        <a class="card clickable" href="/blocks/${block.id}" data-link>
          <div class="row" style="justify-content:space-between">
            <span class="caption mono">${esc(block.code)}</span>
            <span class="chip">${block.lessons_count} уроков</span>
          </div>
          <h3 style="margin-top:12px">${esc(block.title)}</h3>
          <p class="muted small">${esc(block.description)}</p>
        </a>
      `).join("")}
    </div>
  `;
}

async function renderTasksCatalog(page, filters = {}) {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(filters)) {
    if (value) params.set(key, value);
  }
  const tasks = await api(`/api/tasks${params.toString() ? `?${params}` : ""}`);
  page.innerHTML = `
    <section class="page-head">
      <div><h1>Практика</h1><p class="muted">Все активные задания с фильтрами backend API.</p></div>
    </section>
    <form class="panel form" data-form="taskFilters" style="margin-bottom:20px">
      <div class="grid">
        <select name="topic">
          <option value="">Все темы</option>
          ${["algorithms", "programming", "hardware", "data", "networks", "security", "general"].map((topic) => `<option value="${topic}" ${filters.topic === topic ? "selected" : ""}>${esc(topicLabel(topic))}</option>`).join("")}
        </select>
        <select name="difficulty">
          <option value="">Любая сложность</option>
          ${["easy", "medium", "hard"].map((difficulty) => `<option value="${difficulty}" ${filters.difficulty === difficulty ? "selected" : ""}>${esc(difficulty)}</option>`).join("")}
        </select>
        <select name="type">
          <option value="">Любой тип</option>
          ${["single_choice", "multiple_choice", "ordering_algorithm", "code_puzzle", "pc_assembly", "quiz"].map((type) => `<option value="${type}" ${filters.type === type ? "selected" : ""}>${esc(typeLabel(type))}</option>`).join("")}
        </select>
      </div>
      <button class="btn primary" type="submit">Применить фильтры</button>
    </form>
    <div class="list">${taskCards(tasks)}</div>
  `;
}

async function renderBlock(page, id) {
  const [block, detail] = await Promise.all([
    api(`/api/learning/blocks/${id}`),
    api(`/api/blocks/${id}`),
  ]);
  page.innerHTML = `
    <section class="page-head">
      <div>
        <p class="caption mono">${esc(block.code)}</p>
        <h1>${esc(block.title)}</h1>
        <p class="muted">${esc(block.description)}</p>
        <p class="muted small" style="margin-top:8px">Всего в базовом каталоге: ${detail.lessons.length} уроков</p>
      </div>
      ${ring(block.progress_pct, 88, `${block.progress_pct}%`)}
    </section>
    <div class="panel">
      <div class="row" style="justify-content:space-between">
        <h2>${block.completed_lessons}/${block.total_lessons} уроков</h2>
        <a class="btn ghost" href="/blocks" data-link>Все блоки</a>
      </div>
      <div class="lesson-track" style="margin-top:18px">
        ${block.lessons.map((lesson) => `
          <a class="list-row clickable" href="/lessons/${lesson.id}" data-link>
            <span class="chip mono">${lesson.order_index}</span>
            <div>
              <h3>${esc(lesson.title)}</h3>
              <p class="muted small">${esc(lesson.summary)}</p>
              <div class="progress" style="margin-top:10px"><span style="width:${lesson.progress_pct}%"></span></div>
            </div>
            ${statusChip(lesson.status)}
          </a>
        `).join("")}
      </div>
    </div>
  `;
}

async function renderLesson(page, id) {
  const lesson = await api(`/api/blocks/lessons/${id}`);
  api(`/api/learning/lessons/${id}/start`, { method: "POST" }).catch(() => {});
  const tasks = await api(`/api/tasks?lesson_id=${id}`);
  const solved = tasks.filter((task) => task.solved).length;
  const pct = tasks.length ? Math.round((solved / tasks.length) * 100) : 0;
  page.innerHTML = `
    <section class="page-head">
      <div>
        <p class="caption">Урок ${lesson.order_index}</p>
        <h1>${esc(lesson.title)}</h1>
        <div class="meta-row" style="margin-top:12px">
          <span class="chip accent">${esc(topicLabel(lesson.topic))}</span>
          ${difficultyChip(lesson.difficulty)}
          ${lesson.duration_sec ? `<span class="chip">${Math.round(lesson.duration_sec / 60)} мин</span>` : ""}
        </div>
      </div>
      <div class="actions">
        <button class="btn ghost" type="button" data-action="lesson-progress" data-lesson-id="${lesson.id}" data-status="in_progress" data-progress="50">50%</button>
        <button class="btn primary" type="button" data-action="lesson-progress" data-lesson-id="${lesson.id}" data-status="completed" data-progress="100">Завершить</button>
        <a class="btn ghost" href="/blocks/${lesson.block_id}" data-link>К блоку</a>
      </div>
    </section>
    <div class="grid-2" style="align-items:start">
      <article class="panel lesson-article">
        ${lesson.video_url ? `<div class="video-frame"><video controls src="${escAttr(lesson.video_url)}"></video></div>` : ""}
        <div style="margin-top:24px">${formatContent(lesson.content)}</div>
      </article>
      <aside class="panel">
        <div class="row" style="justify-content:space-between"><h2>Задания</h2><span class="chip">${solved}/${tasks.length}</span></div>
        <div class="progress" style="margin:14px 0 16px"><span style="width:${pct}%"></span></div>
        <div class="list">${taskCards(tasks)}</div>
      </aside>
    </div>
  `;
}

async function renderTask(page, id) {
  state.taskAnswers = { hintUsed: false };
  sessionStorage.setItem(`task_started_${id}`, String(Date.now()));
  const task = await api(`/api/tasks/${id}`);
  page.innerHTML = `
    <section class="page-head">
      <div>
        <p class="caption mono">${esc(task.code)}</p>
        <h1>${esc(task.title)}</h1>
        <div class="meta-row" style="margin-top:12px">
          ${difficultyChip(task.difficulty)}
          <span class="chip accent">${task.points} XP</span>
          <span class="chip">${esc(typeLabel(task.type))}</span>
          ${task.solved ? '<span class="chip success">Решено</span>' : ""}
        </div>
      </div>
      <a class="btn ghost" href="/lessons/${task.lesson_id}" data-link>К уроку</a>
    </section>
    <form class="task-layout" data-form="task" data-task-id="${task.id}" data-lesson-id="${task.lesson_id}" data-task-type="${escAttr(task.type)}">
      <section class="panel">
        <p class="muted">${esc(task.prompt)}</p>
        <div style="margin-top:22px">${taskAnswerControl(task)}</div>
        <div id="task-result" style="margin-top:22px"></div>
        <div class="actions" style="margin-top:22px">
          <button class="btn primary" type="submit">Проверить</button>
          ${task.hints?.length ? `<button class="btn ghost" type="button" data-action="use-hint" data-hint="${escAttr(task.hints[0].text)}">Подсказка</button>` : ""}
        </div>
      </section>
      <aside class="panel">
        ${ring(task.best_score ? 100 : 0, 84, `${task.best_score}/${task.points}`)}
        <h3 style="margin-top:14px">Попытки: ${task.attempts_count}</h3>
        <p class="muted small">Подсказка уменьшает возможный балл, но помогает быстрее найти правильную идею.</p>
      </aside>
    </form>
  `;
}

function taskAnswerControl(task) {
  if (["single_choice", "quiz"].includes(task.type)) {
    return `<div class="option-list">${task.options.map((option) => `
      <label class="option">
        <input type="radio" name="answer" value="${escAttr(option.label || String(option.id))}" required />
        <span><strong>${esc(option.label)}</strong> ${esc(option.text)}</span>
      </label>
    `).join("")}</div>`;
  }
  if (task.type === "multiple_choice") {
    return `<div class="option-list">${task.options.map((option) => `
      <label class="option">
        <input type="checkbox" name="answer" value="${escAttr(option.label || String(option.id))}" />
        <span><strong>${esc(option.label)}</strong> ${esc(option.text)}</span>
      </label>
    `).join("")}</div>`;
  }
  if (task.type === "ordering_algorithm") {
    const blocks = task.config?.blocks || [];
    return `
      <p class="caption">Доступные шаги</p>
      <div class="pill-board">${blocks.map((block) => `<button class="pill" type="button" data-action="order-add" data-value="${escAttr(block)}">${esc(block)}</button>`).join("")}</div>
      <p class="caption" style="margin-top:16px">Твой порядок</p>
      <div id="order-answer" class="pill-board"></div>
    `;
  }
  if (task.type === "code_puzzle") {
    const fragments = task.config?.fragments || [];
    return `<div class="option-list">${fragments.map((fragment) => `
      <label class="option">
        <input type="radio" name="answer" value="${escAttr(fragment)}" required />
        <span class="mono">${esc(fragment)}</span>
      </label>
    `).join("")}</div>`;
  }
  if (task.type === "pc_assembly") {
    const components = task.config?.components || [];
    return `<div class="option-list">${components.map((component) => `
      <label class="option">
        <input type="checkbox" name="answer" value="${escAttr(component)}" />
        <span>${esc(component)}</span>
      </label>
    `).join("")}</div>`;
  }
  return `<input name="answer" required placeholder="Ответ" />`;
}

function renderTaskAnswerBox() {
  const box = document.querySelector("#order-answer");
  if (!box) return;
  const list = state.taskAnswers.order || [];
  box.innerHTML = list.length
    ? list.map((item, index) => `
      <span class="pill">
        ${esc(item)}
        <button type="button" data-action="order-up" data-index="${index}" title="Выше">↑</button>
        <button type="button" data-action="order-down" data-index="${index}" title="Ниже">↓</button>
        <button type="button" data-action="order-remove" data-index="${index}" title="Убрать">×</button>
      </span>
    `).join("")
    : '<span class="muted small">Добавь шаги в нужном порядке</span>';
}

function moveOrder(index, shift) {
  const list = state.taskAnswers.order || [];
  const next = index + shift;
  if (next < 0 || next >= list.length) return;
  [list[index], list[next]] = [list[next], list[index]];
  state.taskAnswers.order = list;
  renderTaskAnswerBox();
}

async function renderPath(page) {
  const path = await api("/api/tasks/path?limit=12");
  page.innerHTML = `
    <section class="page-head">
      <div><h1>Моя траектория</h1><p class="muted">${esc(path.current_focus_reason || "План строится по прогрессу и ответам.")}</p></div>
    </section>
    <div class="list">
      ${path.steps.map((step) => `
        <a class="list-row clickable" href="${step.next_task ? `/tasks/${step.next_task.id}` : `/lessons/${step.lesson_id}`}" data-link>
          ${ring(step.mastery_pct, 58, `${step.mastery_pct}%`)}
          <div>
            <h3>${esc(step.lesson_title)}</h3>
            <p class="muted small">${esc(step.reason)} · ${esc(topicLabel(step.topic))}</p>
            <div class="progress" style="margin-top:10px"><span style="width:${step.progress_pct}%"></span></div>
          </div>
          ${statusChip(step.status)}
        </a>
      `).join("") || empty("Траектория появится после создания уроков.")}
    </div>
  `;
}

async function renderRating(page) {
  const [classBoard, globalBoard] = await Promise.all([
    api("/api/ratings/class?limit=20"),
    api("/api/ratings/global?limit=20"),
  ]);
  page.innerHTML = `
    <section class="page-head"><div><h1>Рейтинг</h1><p class="muted">Класс и глобальная таблица по очкам.</p></div></section>
    <div class="grid-2">
      ${ratingTable("Класс", classBoard)}
      ${ratingTable("Глобально", globalBoard)}
    </div>
  `;
}

async function renderAchievements(page) {
  const data = await api("/api/achievements");
  page.innerHTML = `
    <section class="page-head">
      <div><h1>Достижения</h1><p class="muted">${data.unlocked}/${data.total} открыто</p></div>
      ${ring(data.progress_pct, 88, `${data.progress_pct}%`)}
    </section>
    <div class="grid">
      ${data.items.map((item) => `
        <div class="card">
          <div class="row" style="justify-content:space-between">
            <span class="chip ${item.unlocked ? "success" : ""}">${esc(item.badge_text)}</span>
            <span class="chip">${item.points} XP</span>
          </div>
          <h3 style="margin-top:14px">${esc(item.title)}</h3>
          <p class="muted small">${esc(item.description)}</p>
          <p class="small ${item.unlocked ? "success-text" : "muted"}" style="margin-top:12px">${item.unlocked ? "Открыто" : "Не открыто"}</p>
        </div>
      `).join("")}
    </div>
  `;
}

async function renderHistory(page) {
  const data = await api("/api/history");
  page.innerHTML = `
    <section class="page-head"><div><h1>История активности</h1><p class="muted">Последние события учёбы.</p></div></section>
    <div class="list">${historyRows(data.items) || empty("Активность появится после первых заданий.")}</div>
  `;
}

async function renderSocial(page) {
  const [threads, assignments] = await Promise.all([
    api("/api/social/discussions"),
    api("/api/social/assignments"),
  ]);
  const teacherTools = ["teacher", "admin"].includes(state.user.role);
  page.innerHTML = `
    <section class="page-head"><div><h1>Обсуждения и группы</h1><p class="muted">Вопросы по урокам и групповые задания.</p></div></section>
    <div class="grid-2" style="align-items:start">
      <section class="panel">
        <h2>Обсуждения</h2>
        <form class="form" data-form="discussion" style="margin:16px 0">
          <input name="title" placeholder="Тема" required />
          <textarea name="body" placeholder="Сообщение" required></textarea>
          <button class="btn primary" type="submit">Создать тему</button>
        </form>
        <div class="list">${threads.map((thread) => `
          <button class="list-row clickable" type="button" data-action="open-thread" data-id="${thread.id}">
            <span class="chip">${thread.messages_count}</span>
            <span><strong>${esc(thread.title)}</strong><br><span class="muted small">${esc(thread.author_name)}</span></span>
            <span class="muted small">${formatDate(thread.created_at)}</span>
          </button>
        `).join("") || empty("Тем пока нет.")}</div>
        <div id="thread-detail" style="margin-top:16px"></div>
      </section>
      <section class="panel">
        <h2>Групповые задания</h2>
        ${teacherTools ? `
          <form class="form" data-form="assignment" style="margin:16px 0">
            <input name="class_name" value="${escAttr(state.user.class_name || "10")}" required />
            <input name="title" placeholder="Название" required />
            <textarea name="description" placeholder="Описание" required></textarea>
            <button class="btn primary" type="submit">Выдать</button>
          </form>
        ` : ""}
        <div class="list">${assignments.map((assignment) => `
          <div class="card">
            <div class="row" style="justify-content:space-between"><h3>${esc(assignment.title)}</h3><span class="chip">${esc(assignment.class_name)}</span></div>
            <p class="muted small">${esc(assignment.description)}</p>
            ${state.user.role === "student" ? `
              <form class="form" data-form="assignmentSubmit" data-assignment-id="${assignment.id}" style="margin-top:12px">
                <textarea name="body" placeholder="Ответ" required></textarea>
                <button class="btn ghost" type="submit">Отправить</button>
              </form>
            ` : ""}
          </div>
        `).join("") || empty("Групповых заданий нет.")}</div>
      </section>
    </div>
  `;
}

async function loadThread(id) {
  const data = await api(`/api/social/discussions/${id}`);
  const box = document.querySelector("#thread-detail");
  box.innerHTML = `
    <div class="card">
      <h3>${esc(data.title)}</h3>
      <div class="list" style="margin-top:12px">
        ${data.messages.map((message) => `<div><strong>${esc(message.author_name)}</strong><p class="muted small">${esc(message.body)}</p></div>`).join("")}
      </div>
      <form class="form" data-form="message" data-thread-id="${data.id}" style="margin-top:14px">
        <textarea name="body" placeholder="Ответить" required></textarea>
        <button class="btn ghost" type="submit">Ответить</button>
      </form>
    </div>
  `;
}

async function renderMe(page) {
  page.innerHTML = `
    <section class="page-head"><div><h1>Профиль</h1><p class="muted">${esc(state.user.login)}</p></div></section>
    <div class="grid-2">
      <div class="panel">
        <div class="row">
          ${ring(profilePct(), 84, initials(state.user.fullname))}
          <div><h2>${esc(state.user.fullname)}</h2><p class="muted">${esc(roleLabel(state.user.role))} · ${esc(state.user.class_name)} класс</p></div>
        </div>
      </div>
      <div class="panel">
        <h2>Настройки</h2>
        <div class="actions" style="margin-top:16px">
          <button class="btn ghost" type="button" data-action="theme">Переключить тему</button>
          <button class="btn ghost" type="button" data-action="logout-all">Выйти везде</button>
          <button class="btn danger" type="button" data-action="logout">Выйти</button>
        </div>
      </div>
    </div>
  `;
}

async function renderTeacher(page, mode) {
  requireRole(["teacher", "admin"]);
  const className = localStorage.getItem("volter_teacher_class") || state.user.class_name || "10";
  const tabs = `
    <div class="actions">
      <a class="btn ${mode === "overview" ? "primary" : "ghost"}" href="/teacher" data-link>Обзор</a>
      <a class="btn ${mode === "topics" ? "primary" : "ghost"}" href="/teacher/topics" data-link>Темы</a>
      <a class="btn ${mode === "timeline" ? "primary" : "ghost"}" href="/teacher/timeline" data-link>Динамика</a>
      <select data-teacher-class style="max-width:120px">${[7, 8, 9, 10, 11].map((x) => `<option value="${x}" ${String(x) === String(className) ? "selected" : ""}>${x}</option>`).join("")}</select>
    </div>
  `;
  if (mode === "topics") {
    const data = await api(`/api/teacher/classes/${encodeURIComponent(className)}/analytics/topics`);
    page.innerHTML = `${teacherHead(className, tabs)}<div class="panel"><h2>Проседающие темы</h2><div class="chart" style="margin-top:16px">${data.topics.map(topicChart).join("") || empty("Данных по темам пока нет.")}</div></div>`;
    return;
  }
  if (mode === "timeline") {
    const data = await api(`/api/teacher/classes/${encodeURIComponent(className)}/analytics/timeline?days=30`);
    page.innerHTML = `${teacherHead(className, tabs)}
      <div class="panel">
        <div class="row" style="justify-content:space-between">
          <h2>Динамика</h2>
          <a class="btn ghost" href="${API_BASE}/api/teacher/classes/${encodeURIComponent(className)}/analytics/export.csv">CSV</a>
        </div>
        <div class="chart" style="margin-top:16px">${data.days.map(dayChart).join("") || empty("Активности за период нет.")}</div>
      </div>`;
    return;
  }
  const data = await api(`/api/teacher/classes/${encodeURIComponent(className)}/analytics`);
  page.innerHTML = `
    ${teacherHead(className, tabs)}
    ${stats([
      ["Учеников", data.students_count],
      ["Средний XP", data.avg_points],
      ["Точность", `${data.avg_accuracy_pct}%`],
      ["Класс", data.class_name],
    ])}
    <div style="margin-top:24px">${studentsTable(data.students)}</div>
  `;
}

function teacherHead(className, tabs) {
  return `<section class="page-head"><div><h1>Аналитика ${esc(className)} класса</h1><p class="muted">Успеваемость, темы и динамика.</p></div>${tabs}</section>`;
}

async function renderAdmin(page) {
  requireRole(["admin"]);
  const [blocks, lessons, tasks, achievements, videos] = await Promise.all([
    api("/api/admin/blocks"),
    api("/api/admin/lessons"),
    api("/api/admin/tasks"),
    api("/api/admin/achievements"),
    api("/api/admin/videos"),
  ]);
  const data = { blocks, lessons, tasks, achievements, videos };
  page.innerHTML = `
    <section class="page-head"><div><h1>Управление контентом</h1><p class="muted">Блоки, уроки, задания, достижения и видео.</p></div></section>
    ${adminTabs()}
    ${adminPanel(data)}
  `;
}

function adminTabs() {
  return `
    <div class="admin-tabs">
      ${["blocks", "lessons", "tasks", "achievements", "videos"].map((tab) => `<button class="btn ${state.adminTab === tab ? "primary" : "ghost"}" type="button" data-action="admin-tab" data-tab="${tab}">${adminTabLabel(tab)}</button>`).join("")}
    </div>
  `;
}

function adminPanel(data) {
  if (state.adminTab === "lessons") return adminLessons(data.blocks, data.lessons);
  if (state.adminTab === "tasks") return adminTasks(data.lessons, data.tasks);
  if (state.adminTab === "achievements") return adminAchievements(data.achievements);
  if (state.adminTab === "videos") return adminVideos(data.lessons, data.videos);
  return adminBlocks(data.blocks);
}

function adminBlocks(blocks) {
  return `
    <div class="grid-2" style="align-items:start">
      <form class="panel form" data-form="adminBlock">
        <h2>Новый блок</h2>
        <input name="code" placeholder="Код" required />
        <input name="title" placeholder="Название" required />
        <textarea name="description" placeholder="Описание"></textarea>
        <input name="order_index" type="number" value="0" />
        <button class="btn primary" type="submit">Создать</button>
      </form>
      <div class="list">${blocks.map(adminBlockEditor).join("")}</div>
    </div>
  `;
}

function adminLessons(blocks, lessons) {
  return `
    <div class="grid-2" style="align-items:start">
      <form class="panel form" data-form="adminLesson">
        <h2>Новый урок</h2>
        <select name="block_id" required>${blocks.map((b) => `<option value="${b.id}">${esc(b.code)} · ${esc(b.title)}</option>`).join("")}</select>
        <input name="title" placeholder="Название" required />
        <textarea name="summary" placeholder="Краткое описание"></textarea>
        <textarea name="content" placeholder="Теория"></textarea>
        <input name="video_url" placeholder="URL видео" />
        <div class="grid-2"><input name="difficulty" value="easy" /><input name="topic" value="general" /></div>
        <input name="order_index" type="number" value="0" />
        <button class="btn primary" type="submit">Создать</button>
      </form>
      <div class="list">${lessons.map((lesson) => adminLessonEditor(blocks, lesson)).join("")}</div>
    </div>
  `;
}

function adminTasks(lessons, tasks) {
  return `
    <div class="grid-2" style="align-items:start">
      <form class="panel form" data-form="adminTask">
        <h2>Новое задание</h2>
        <select name="lesson_id" required>${lessons.map((l) => `<option value="${l.id}">${esc(l.title)}</option>`).join("")}</select>
        <input name="code" placeholder="Код" required />
        <select name="type"><option>single_choice</option><option>multiple_choice</option><option>ordering_algorithm</option><option>code_puzzle</option><option>pc_assembly</option></select>
        <input name="title" placeholder="Название" required />
        <textarea name="prompt" placeholder="Условие"></textarea>
        <textarea name="explanation" placeholder="Объяснение"></textarea>
        <div class="grid-2"><input name="difficulty" value="easy" /><input name="topic" value="general" /></div>
        <div class="grid-2"><input name="points" type="number" value="10" /><input name="order_index" type="number" value="0" /></div>
        <input name="correct_answer" placeholder="Правильный ответ или порядок через запятую" />
        <textarea name="options_text" placeholder="Варианты: A | Текст варианта | верно"></textarea>
        <textarea name="blocks_text" placeholder="Шаги алгоритма / фрагменты кода / компоненты: по одному в строке"></textarea>
        <textarea name="required_text" placeholder="Обязательные компоненты: по одному в строке"></textarea>
        <textarea name="forbidden_text" placeholder="Запрещённые компоненты: по одному в строке"></textarea>
        <textarea name="hints_text" placeholder="Подсказки: текст | штраф"></textarea>
        <button class="btn primary" type="submit">Создать</button>
      </form>
      <div class="list">${tasks.map((task) => adminTaskEditor(lessons, task)).join("")}</div>
    </div>
  `;
}

function adminAchievements(items) {
  return `
    <div class="grid-2" style="align-items:start">
      <form class="panel form" data-form="adminAchievement">
        <h2>Новое достижение</h2>
        <input name="code" placeholder="Код" required />
        <input name="title" placeholder="Название" required />
        <textarea name="description" placeholder="Описание"></textarea>
        <div class="grid-2"><input name="points" type="number" value="10" /><input name="badge_text" value="D" /></div>
        <div class="grid-2"><input name="category" value="progress" /><input name="trigger_metric" placeholder="metric" /></div>
        <input name="trigger_threshold" type="number" placeholder="Порог" />
        <button class="btn primary" type="submit">Создать</button>
      </form>
      <div class="list">${items.map(adminAchievementEditor).join("")}</div>
    </div>
  `;
}

function adminVideos(lessons, videos) {
  return `
    <div class="grid-2" style="align-items:start">
      <form class="panel form" data-form="adminVideo">
        <h2>Загрузить видео</h2>
        <select name="lesson_id"><option value="">Без урока</option>${lessons.map((l) => `<option value="${l.id}">${esc(l.title)}</option>`).join("")}</select>
        <input name="file" type="file" accept="video/*" required />
        <button class="btn primary" type="submit">Загрузить</button>
      </form>
      <div class="list">${videos.map((v) => `<div class="card"><h3>${esc(v.original_filename)}</h3><p class="muted small">${esc(v.content_type)} · ${Math.round(v.size_bytes / 1024)} KB</p><a class="success-text small" href="${escAttr(v.url)}" target="_blank" rel="noreferrer">Открыть</a></div>`).join("") || empty("Видео ещё не загружены.")}</div>
    </div>
  `;
}

function adminItem(kind, id, title, meta) {
  return `
    <div class="list-row">
      <span class="chip mono">#${id}</span>
      <span><strong>${esc(title)}</strong><br><span class="muted small">${esc(meta)}</span></span>
      <button class="btn ghost" type="button" data-action="delete-admin" data-kind="${kind}" data-id="${id}">Удалить</button>
    </div>
  `;
}

function adminBlockEditor(block) {
  return `
    <form class="card form" data-form="adminBlockUpdate" data-id="${block.id}">
      <div class="row" style="justify-content:space-between"><h3>${esc(block.code)} · ${esc(block.title)}</h3><span class="chip">${block.lessons_count} уроков</span></div>
      <div class="grid-2"><input name="code" value="${escAttr(block.code)}" required /><input name="title" value="${escAttr(block.title)}" required /></div>
      <textarea name="description">${esc(block.description)}</textarea>
      <input name="order_index" type="number" value="${block.order_index}" />
      <div class="actions"><button class="btn primary" type="submit">Сохранить</button><button class="btn ghost" type="button" data-action="delete-admin" data-kind="blocks" data-id="${block.id}">Удалить</button></div>
    </form>
  `;
}

function adminLessonEditor(blocks, lesson) {
  return `
    <form class="card form" data-form="adminLessonUpdate" data-id="${lesson.id}">
      <h3>${esc(lesson.title)}</h3>
      <select name="block_id" required>${blocks.map((b) => `<option value="${b.id}" ${b.id === lesson.block_id ? "selected" : ""}>${esc(b.code)} · ${esc(b.title)}</option>`).join("")}</select>
      <input name="title" value="${escAttr(lesson.title)}" required />
      <textarea name="summary">${esc(lesson.summary)}</textarea>
      <input name="video_url" value="${escAttr(lesson.video_url || "")}" placeholder="URL видео" />
      <div class="grid-2"><input name="difficulty" value="${escAttr(lesson.difficulty)}" /><input name="topic" value="${escAttr(lesson.topic)}" /></div>
      <input name="order_index" type="number" value="${lesson.order_index}" />
      <div class="actions"><button class="btn primary" type="submit">Сохранить</button><button class="btn ghost" type="button" data-action="delete-admin" data-kind="lessons" data-id="${lesson.id}">Удалить</button></div>
    </form>
  `;
}

function adminTaskEditor(lessons, task) {
  return `
    <form class="card form" data-form="adminTaskUpdate" data-id="${task.id}">
      <h3>${esc(task.code)} · ${esc(task.title)}</h3>
      <select name="lesson_id" required>${lessons.map((l) => `<option value="${l.id}" ${l.id === task.lesson_id ? "selected" : ""}>${esc(l.title)}</option>`).join("")}</select>
      <div class="grid-2"><input name="code" value="${escAttr(task.code)}" required /><input name="type" value="${escAttr(task.type)}" required /></div>
      <input name="title" value="${escAttr(task.title)}" required />
      <textarea name="prompt">${esc(task.prompt)}</textarea>
      <div class="grid-2"><input name="difficulty" value="${escAttr(task.difficulty)}" /><input name="topic" value="${escAttr(task.topic)}" /></div>
      <div class="grid-2"><input name="points" type="number" value="${task.points}" /><input name="order_index" type="number" value="${task.order_index}" /></div>
      <input name="time_limit_sec" type="number" value="${task.time_limit_sec || ""}" placeholder="Лимит секунд" />
      <input name="correct_answer" value="${escAttr(task.config?.correct_answer || "")}" placeholder="Новый правильный ответ" />
      <textarea name="options_text" placeholder="Новые варианты: A | Текст варианта | верно"></textarea>
      <textarea name="blocks_text" placeholder="Новые шаги / фрагменты / компоненты: по одному в строке"></textarea>
      <textarea name="required_text" placeholder="Новые обязательные компоненты: по одному в строке"></textarea>
      <textarea name="forbidden_text" placeholder="Новые запрещённые компоненты: по одному в строке"></textarea>
      <textarea name="hints_text" placeholder="Новые подсказки: текст | штраф"></textarea>
      <div class="actions"><button class="btn primary" type="submit">Сохранить</button><button class="btn ghost" type="button" data-action="delete-admin" data-kind="tasks" data-id="${task.id}">Удалить</button></div>
    </form>
  `;
}

function adminAchievementEditor(item) {
  return `
    <form class="card form" data-form="adminAchievementUpdate" data-id="${item.id}">
      <h3>${esc(item.code)} · ${esc(item.title)}</h3>
      <div class="grid-2"><input name="code" value="${escAttr(item.code)}" required /><input name="title" value="${escAttr(item.title)}" required /></div>
      <textarea name="description">${esc(item.description)}</textarea>
      <div class="grid-2"><input name="points" type="number" value="${item.points}" /><input name="badge_text" value="${escAttr(item.badge_text)}" /></div>
      <div class="actions"><button class="btn primary" type="submit">Сохранить</button><button class="btn ghost" type="button" data-action="delete-admin" data-kind="achievements" data-id="${item.id}">Удалить</button></div>
    </form>
  `;
}

async function submitLogin(form) {
  await submitAuth(form, "/api/auth/login");
}

async function submitRegister(form) {
  const data = formJSON(form);
  if (!data.birthdate) delete data.birthdate;
  await submitAuthPayload(form, "/api/auth/register", data, "Добро пожаловать! Начни с первого блока.");
}

async function submitAuth(form, url, successMessage) {
  await submitAuthPayload(form, url, formJSON(form), successMessage);
}

async function submitAuthPayload(form, url, payload, successMessage) {
  setFormError(form, "");
  try {
    await api(url, { method: "POST", body: payload });
    await loadUser();
    if (successMessage) showToast(successMessage);
    navigate(roleHome[state.user.role] || "/app");
  } catch (error) {
    if (error.status === 401) setFormError(form, "Неверный логин или пароль");
    else if (error.status === 409) setFormError(form, "Логин занят");
    else if (error.status === 429) setFormError(form, "Слишком много попыток, подождите минуту");
    else setFormError(form, error.message);
  }
}

async function submitTask(form) {
  const taskId = form.dataset.taskId;
  const type = form.dataset.taskType;
  const answer = collectTaskAnswer(form, type);
  const started = Number(sessionStorage.getItem(`task_started_${taskId}`) || Date.now());
  const timeSpent = Math.max(0, Math.round((Date.now() - started) / 1000));
  try {
    const result = await api(`/api/tasks/${taskId}/submit`, {
      method: "POST",
      body: {
        answer,
        time_spent_sec: timeSpent,
        hint_used: Boolean(state.taskAnswers.hintUsed),
      },
    });
    document.querySelector("#task-result").innerHTML = `
      <div class="card" style="border-color:${result.correct ? "var(--success)" : "var(--danger)"}">
        <h3 class="${result.correct ? "success-text" : "error"}">${result.correct ? "Верно" : "Пока неверно"}</h3>
        <p class="muted">${esc(result.explanation || result.hint || "")}</p>
        <div class="actions" style="margin-top:14px">
          ${result.next_task ? `<a class="btn primary" href="/tasks/${result.next_task.id}" data-link>Следующее задание</a>` : `<a class="btn ghost" href="/lessons/${form.dataset.lessonId}" data-link>К уроку</a>`}
        </div>
      </div>
    `;
    await loadUser({ silent: true });
    if (result.unlocked_achievements?.length) showToast(`Открыто достижение: ${result.unlocked_achievements[0].title}`);
  } catch (error) {
    showToast(error.message);
  }
}

async function submitTaskFilters(form) {
  const filters = formJSON(form);
  await renderTasksCatalog(document.querySelector("#page"), filters);
}

async function updateLessonProgress(lessonId, status, progressPct) {
  await api(`/api/learning/lessons/${lessonId}/progress`, {
    method: "POST",
    body: {
      status,
      progress_pct: Number(progressPct),
    },
  });
  showToast(status === "completed" ? "Урок завершён" : "Прогресс обновлён");
  render();
}

function collectTaskAnswer(form, type) {
  if (type === "ordering_algorithm") return state.taskAnswers.order || [];
  const values = [...form.querySelectorAll("[name='answer']:checked")].map((x) => x.value);
  if (["multiple_choice", "pc_assembly"].includes(type)) return values;
  if (values.length) return values[0];
  return form.querySelector("[name='answer']")?.value || "";
}

async function submitDiscussion(form) {
  await api("/api/social/discussions", { method: "POST", body: formJSON(form) });
  showToast("Тема создана");
  render();
}

async function submitMessage(form) {
  await api(`/api/social/discussions/${form.dataset.threadId}/messages`, { method: "POST", body: formJSON(form) });
  await loadThread(form.dataset.threadId);
}

async function submitAssignment(form) {
  await api("/api/social/assignments", { method: "POST", body: formJSON(form) });
  showToast("Задание выдано");
  render();
}

async function submitAssignmentSubmit(form) {
  await api(`/api/social/assignments/${form.dataset.assignmentId}/submit`, { method: "POST", body: formJSON(form) });
  showToast("Ответ отправлен");
  form.reset();
}

async function submitAdminBlock(form) {
  await api("/api/admin/blocks", { method: "POST", body: numberize(formJSON(form), ["order_index"]) });
  showToast("Блок создан");
  render();
}

async function submitAdminBlockUpdate(form) {
  await api(`/api/admin/blocks/${form.dataset.id}`, {
    method: "PATCH",
    body: numberize(formJSON(form), ["order_index"]),
  });
  showToast("Блок обновлён");
  render();
}

async function submitAdminLesson(form) {
  const data = numberize(formJSON(form), ["block_id", "order_index"]);
  if (!data.video_url) delete data.video_url;
  await api("/api/admin/lessons", { method: "POST", body: data });
  showToast("Урок создан");
  render();
}

async function submitAdminLessonUpdate(form) {
  const data = numberize(formJSON(form), ["block_id", "order_index"]);
  if (!data.video_url) data.video_url = null;
  await api(`/api/admin/lessons/${form.dataset.id}`, { method: "PATCH", body: data });
  showToast("Урок обновлён");
  render();
}

async function submitAdminTask(form) {
  const data = taskPayload(form, { includeEmptyChildren: true });
  await api("/api/admin/tasks", { method: "POST", body: data });
  showToast("Задание создано");
  render();
}

async function submitAdminTaskUpdate(form) {
  const data = taskPayload(form, { includeEmptyChildren: false });
  await api(`/api/admin/tasks/${form.dataset.id}`, { method: "PATCH", body: data });
  showToast("Задание обновлено");
  render();
}

async function submitAdminAchievement(form) {
  const data = numberize(formJSON(form), ["points", "trigger_threshold"]);
  if (!data.trigger_metric) delete data.trigger_metric;
  if (data.trigger_threshold === "") delete data.trigger_threshold;
  await api("/api/admin/achievements", { method: "POST", body: data });
  showToast("Достижение создано");
  render();
}

async function submitAdminAchievementUpdate(form) {
  const data = numberize(formJSON(form), ["points"]);
  await api(`/api/admin/achievements/${form.dataset.id}`, { method: "PATCH", body: data });
  showToast("Достижение обновлено");
  render();
}

async function submitAdminVideo(form) {
  const body = new FormData(form);
  if (!body.get("lesson_id")) body.delete("lesson_id");
  await api("/api/admin/videos", { method: "POST", body });
  showToast("Видео загружено");
  render();
}

async function deleteAdmin(kind, id) {
  if (!confirm("Удалить запись?")) return;
  await api(`/api/admin/${kind}/${id}`, { method: "DELETE" });
  showToast("Удалено");
  render();
}

async function checkLoginAvailability(login) {
  const node = document.querySelector("#login-status");
  if (!node) return;
  if (!login || login.length < 3) {
    node.textContent = "";
    return;
  }
  try {
    const data = await api(`/api/auth/check-login?login=${encodeURIComponent(login)}`);
    node.className = data.available ? "small success-text" : "small error";
    node.textContent = data.available ? "Логин свободен" : "Логин занят";
  } catch {
    node.textContent = "";
  }
}

async function logout() {
  await api("/api/auth/logout", { method: "POST" }).catch(() => {});
  state.user = null;
  navigate("/");
}

async function logoutAll() {
  await api("/api/auth/logout-all", { method: "POST" }).catch(() => {});
  state.user = null;
  navigate("/");
}

async function ensureUser() {
  if (!state.user) await loadUser();
}

async function loadUser({ silent = false } = {}) {
  try {
    state.user = await api("/api/me");
    return state.user;
  } catch (error) {
    state.user = null;
    if (!silent) throw error;
  }
}

function requireRole(roles) {
  if (!roles.includes(state.user.role)) {
    const destination = roleHome[state.user.role] || "/app";
    history.replaceState({}, "", destination);
    throw Object.assign(new Error("Недостаточно прав"), { status: 403 });
  }
}

function navLink([href, icon, label], path) {
  const active = path === href || (href !== "/app" && path.startsWith(`${href}/`));
  return `<a class="nav-link ${active ? "active" : ""}" href="${href}" data-link><span>${icon}</span><span>${label}</span></a>`;
}

function titleForPath(path) {
  if (path.startsWith("/blocks/")) return "Блок";
  if (path.startsWith("/lessons/")) return "Урок";
  if (path.startsWith("/tasks/")) return "Задание";
  const map = {
    "/app": "Главная",
    "/blocks": "Блоки",
    "/tasks": "Практика",
    "/path": "Траектория",
    "/rating": "Рейтинг",
    "/achievements": "Достижения",
    "/history": "История",
    "/social": "Обсуждения",
    "/me": "Профиль",
    "/teacher": "Аналитика",
    "/teacher/topics": "Темы",
    "/teacher/timeline": "Динамика",
    "/admin": "Админ",
  };
  return map[path] || "Volter";
}

function ring(value, size, content) {
  const safe = Math.max(0, Math.min(100, Number(value || 0)));
  return `<span class="ring" style="--value:${safe};--size:${size}px"><span class="ring-inner">${content}</span></span>`;
}

function stats(items) {
  return `<div class="stats">${items.map(([label, value]) => `<div class="stat"><strong>${esc(value)}</strong><span class="muted small">${esc(label)}</span></div>`).join("")}</div>`;
}

function taskCards(tasks) {
  if (!tasks?.length) return empty("Нет заданий.");
  return tasks.map((task) => `
    <a class="list-row clickable" href="/tasks/${task.id}" data-link>
      <span class="chip">${esc(typeLabel(task.type))}</span>
      <span><strong>${esc(task.title)}</strong><br><span class="muted small">${esc(topicLabel(task.topic))} · ${task.points} XP</span></span>
      ${task.solved ? '<span class="chip success">Решено</span>' : difficultyChip(task.difficulty)}
    </a>
  `).join("");
}

function historyRows(items) {
  if (!items?.length) return "";
  return items.map((item) => `
    <div class="list-row">
      <span class="chip">${eventIcon(item.event_type)}</span>
      <span><strong>${esc(item.title)}</strong><br><span class="muted small">${esc(item.detail || "")}</span></span>
      <span class="muted small">${formatDate(item.created_at)}</span>
    </div>
  `).join("");
}

function leaderboardRows(items) {
  if (!items?.length) return empty("Рейтинг пока пуст.");
  return items.map((item) => `
    <div class="list-row">
      <span class="chip mono">#${item.rank}</span>
      <span><strong>${esc(item.fullname)}</strong><br><span class="muted small">${item.solved_tasks} задач</span></span>
      <span class="chip accent">${item.total_points}</span>
    </div>
  `).join("");
}

function ratingTable(title, data) {
  return `
    <section class="panel">
      <div class="row" style="justify-content:space-between"><h2>${esc(title)}</h2><span class="chip">ты #${data.current_user_rank || "—"}</span></div>
      <div class="table-wrap" style="margin-top:16px">
        <table>
          <thead><tr><th>#</th><th>Ученик</th><th>XP</th><th>Уроки</th><th>Задачи</th></tr></thead>
          <tbody>${data.items.map((item) => `<tr><td>${item.rank}</td><td>${esc(item.fullname)}</td><td>${item.total_points}</td><td>${item.completed_lessons}</td><td>${item.solved_tasks}</td></tr>`).join("")}</tbody>
        </table>
      </div>
    </section>
  `;
}

function studentsTable(items) {
  return `
    <div class="table-wrap">
      <table>
        <thead><tr><th>Ученик</th><th>XP</th><th>Точность</th><th>Уроки</th><th>Задачи</th><th>Стрик</th></tr></thead>
        <tbody>${items.map((item) => `<tr><td>${esc(item.fullname)}</td><td>${item.total_points}</td><td>${item.accuracy_pct}%</td><td>${item.completed_lessons}</td><td>${item.solved_tasks}</td><td>${item.current_streak}</td></tr>`).join("")}</tbody>
      </table>
    </div>
  `;
}

function topicChart(item) {
  const cls = item.accuracy_pct < 50 ? "var(--danger)" : item.accuracy_pct < 75 ? "var(--warning)" : "var(--success)";
  return `<div class="chart-row"><strong>${esc(topicLabel(item.topic))}</strong><div class="bar"><span style="width:${item.accuracy_pct}%;background:${cls}"></span></div><span class="chip">${item.accuracy_pct}%</span></div>`;
}

function dayChart(item) {
  const value = Math.min(100, Number(item.tasks_completed || 0) * 12 + Number(item.lessons_completed || 0) * 20);
  return `<div class="chart-row"><strong>${esc(item.date)}</strong><div class="bar"><span style="width:${value}%"></span></div><span class="chip">${item.active_students} акт.</span></div>`;
}

function statusChip(status) {
  const labels = { completed: "Завершён", in_progress: "В работе", not_started: "Не начат" };
  const cls = status === "completed" ? "success" : status === "in_progress" ? "accent" : "";
  return `<span class="chip ${cls}">${labels[status] || status}</span>`;
}

function difficultyChip(value) {
  const map = { easy: "Лёгкое", medium: "Среднее", hard: "Сложное" };
  const cls = value === "hard" ? "danger" : value === "medium" ? "warning" : "success";
  return `<span class="chip ${cls}">${map[value] || esc(value)}</span>`;
}

function eventIcon(type) {
  if (type?.includes("completed")) return "✓";
  if (type?.includes("failed")) return "!";
  if (type?.includes("achievement")) return "◇";
  return "•";
}

function typeLabel(type) {
  const map = {
    single_choice: "Выбор",
    quiz: "Квиз",
    multiple_choice: "Мультивыбор",
    ordering_algorithm: "Алгоритм",
    code_puzzle: "Код-пазл",
    pc_assembly: "Сборка ПК",
  };
  return map[type] || type;
}

function topicLabel(topic) {
  const map = {
    algorithms: "Алгоритмы",
    programming: "Программирование",
    hardware: "Устройство ПК",
    data: "Данные",
    networks: "Сети",
    security: "Безопасность",
    general: "Общее",
  };
  return map[topic] || topic;
}

function roleLabel(role) {
  return { student: "Ученик", teacher: "Учитель", admin: "Администратор" }[role] || role;
}

function adminTabLabel(tab) {
  return { blocks: "Блоки", lessons: "Уроки", tasks: "Задания", achievements: "Достижения", videos: "Видео" }[tab];
}

function formatContent(content) {
  const paragraphs = String(content || "").split(/\n{2,}/).filter(Boolean);
  return paragraphs.map((part) => {
    if (part.trim().startsWith("```")) return `<pre>${esc(part.replaceAll("```", ""))}</pre>`;
    return `<p style="margin-bottom:16px">${esc(part)}</p>`;
  }).join("");
}

function formatDate(value) {
  if (!value) return "";
  return new Intl.DateTimeFormat("ru-RU", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }).format(new Date(value));
}

function firstName(fullname) {
  return String(fullname || "").trim().split(/\s+/)[1] || String(fullname || "").split(/\s+/)[0] || "ученик";
}

function initials(fullname) {
  const parts = String(fullname || "V").trim().split(/\s+/);
  return esc((parts[0]?.[0] || "V") + (parts[1]?.[0] || ""));
}

function profilePct() {
  const points = Number(state.user?.total_points || 0);
  return Math.max(8, Math.min(100, points));
}

function formJSON(form) {
  return Object.fromEntries(new FormData(form).entries());
}

function numberize(data, keys) {
  const next = { ...data };
  for (const key of keys) {
    if (next[key] !== "" && next[key] !== undefined) next[key] = Number(next[key]);
  }
  return next;
}

function taskPayload(form, { includeEmptyChildren }) {
  const raw = formJSON(form);
  const data = numberize(raw, ["lesson_id", "points", "order_index", "time_limit_sec"]);
  for (const key of ["correct_answer", "options_text", "blocks_text", "required_text", "forbidden_text", "hints_text"]) {
    delete data[key];
  }
  if (data.time_limit_sec === "") data.time_limit_sec = null;

  const config = taskConfig(raw);
  if (Object.keys(config).length) {
    data.config = config;
  } else if (includeEmptyChildren) {
    data.config = {};
  }

  const options = parseOptions(raw.options_text);
  if (options.length || includeEmptyChildren) data.options = options;

  const hints = parseHints(raw.hints_text);
  if (hints.length || includeEmptyChildren) data.hints = hints;

  return data;
}

function taskConfig(raw) {
  const type = raw.type;
  const answer = String(raw.correct_answer || "").trim();
  const lines = lineList(raw.blocks_text);
  const required = lineList(raw.required_text);
  const forbidden = lineList(raw.forbidden_text);
  const config = {};

  if (["single_choice", "multiple_choice", "quiz"].includes(type)) config.ui = type === "multiple_choice" ? "checkbox" : "radio";
  if (type === "ordering_algorithm") {
    if (lines.length) config.blocks = lines;
    if (answer) config.correct_order = answer.split(",").map((x) => x.trim()).filter(Boolean);
  }
  if (type === "code_puzzle") {
    if (lines.length) config.fragments = lines;
    if (answer) config.correct_answer = answer;
  }
  if (type === "pc_assembly") {
    if (lines.length) config.components = lines;
    if (required.length) config.required_components = required;
    if (forbidden.length) config.forbidden_components = forbidden;
  }
  if (!["single_choice", "multiple_choice", "quiz", "ordering_algorithm", "code_puzzle", "pc_assembly"].includes(type) && answer) {
    config.correct_answer = answer;
  }
  return config;
}

function parseOptions(text) {
  return lineList(text).map((line, index) => {
    const [label = "", optionText = "", correct = ""] = line.split("|").map((x) => x.trim());
    return {
      label,
      text: optionText || label,
      is_correct: ["true", "1", "yes", "да", "верно", "+"].includes(correct.toLowerCase()),
      order_index: index + 1,
    };
  });
}

function parseHints(text) {
  return lineList(text).map((line, index) => {
    const [hintText = "", penalty = "0"] = line.split("|").map((x) => x.trim());
    return {
      text: hintText,
      penalty_points: Number(penalty || 0),
      order_index: index + 1,
    };
  });
}

function lineList(text) {
  return String(text || "")
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean);
}

function setFormError(form, message) {
  let node = form.querySelector("[data-form-error]");
  if (!node) {
    node = document.createElement("p");
    node.dataset.formError = "true";
    node.className = "error small";
    form.insertBefore(node, form.querySelector("button[type='submit']"));
  }
  node.textContent = message;
}

function toggleTheme() {
  state.theme = state.theme === "dark" ? "light" : "dark";
  localStorage.setItem("volter_theme", state.theme);
  document.documentElement.dataset.theme = state.theme;
  render();
}

function showToast(message) {
  toast.textContent = message;
  toast.classList.add("show");
  clearTimeout(showToast.timer);
  showToast.timer = setTimeout(() => toast.classList.remove("show"), 3200);
}

function empty(text) {
  return `<div class="empty"><p class="muted">${esc(text)}</p></div>`;
}

function notFound() {
  return `<div class="empty"><h1>Страница не найдена</h1><a class="btn primary" href="/" data-link>На главную</a></div>`;
}

function errorView(error) {
  return `<div class="empty"><h1>Ошибка</h1><p class="muted">${esc(error.message || "Не удалось загрузить данные")}</p></div>`;
}

function esc(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function escAttr(value) {
  return esc(value).replaceAll("\n", " ");
}
