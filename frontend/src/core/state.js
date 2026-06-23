export const state = {
  user: null,
  theme: localStorage.getItem("volter_theme") || "light",
  loginCheckTimer: null,
  taskAnswers: {},
  adminTab: "blocks",
};
