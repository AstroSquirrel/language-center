// Кнопка меню на узком экране
const menuButton = document.querySelector(".menu-button");
menuButton.addEventListener("click", () => {
  const isOpen = document.getElementById("menu").classList.toggle("open");
  menuButton.setAttribute("aria-expanded", isOpen);
});

// После первой отправки кнопка выключается, чтобы двойной щелчок не создал дубль
document.querySelectorAll("form[method=post]").forEach((form) => {
  form.addEventListener("submit", () => {
    form.querySelector("button").disabled = true;
  });
});

// При возврате кнопкой «Назад» форма снова доступна
window.addEventListener("pageshow", () => {
  document.querySelectorAll("form button").forEach((button) => (button.disabled = false));
});
