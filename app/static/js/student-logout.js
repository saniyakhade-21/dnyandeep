import { initializeApp } from "https://www.gstatic.com/firebasejs/13.5.0/firebase-app.js";
import { getAuth, signOut } from "https://www.gstatic.com/firebasejs/13.5.0/firebase-auth.js";

const config = JSON.parse(document.querySelector("#firebase-web-config").textContent);
const auth = getAuth(initializeApp(config));
const form = document.querySelector(".student-logout-form");

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  try {
    await signOut(auth);
  } finally {
    form.submit();
  }
});
