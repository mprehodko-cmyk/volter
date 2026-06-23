export const API_BASE = window.VOLTER_API_BASE || "";

export const roleHome = {
  student: "/app",
  teacher: "/teacher",
  admin: "/admin",
};

export const publicRoutes = new Set(["/", "/login", "/register"]);

export const navStudent = [
  ["/app", "⌂", "Главная"],
  ["/blocks", "▦", "Блоки"],
  ["/tasks", "□", "Практика"],
  ["/path", "◎", "Траектория"],
  ["/rating", "≡", "Рейтинг"],
  ["/achievements", "◇", "Достижения"],
  ["/history", "↺", "История"],
  ["/social", "◌", "Обсуждения"],
  ["/me", "○", "Профиль"],
];

export const navTeacher = [
  ["/teacher", "⌂", "Класс"],
  ["/teacher/topics", "▥", "Темы"],
  ["/teacher/timeline", "↺", "Динамика"],
  ["/social", "◌", "Группы"],
  ["/me", "○", "Профиль"],
];

export const navAdmin = [
  ["/admin", "▦", "Контент"],
  ["/teacher", "⌂", "Аналитика"],
  ["/social", "◌", "Группы"],
  ["/me", "○", "Профиль"],
];
